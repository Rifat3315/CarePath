"""
Hybrid diet & wellness recommender (weights: 0.50 content, 0.30 collaborative, 0.20 condition).

Three signals, each scored 0..1 per product, then combined:
  * content-based  : TF-IDF of name, category, description and diet tags, cosine similarity
  * collaborative  : item-item cosine similarity from who bought / rated what
  * condition-based: products carrying diet tags that support the user's conditions

A SAFETY FILTER runs last and cannot be bypassed:
  - medicine categories are never returned
  - products containing the user's allergens are removed
  - products tagged with a diet tag the user's conditions should avoid are removed
  - vegetarian preference, inactive and out-of-stock products are respected
"""
from __future__ import annotations

import hashlib
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import combinations

import numpy as np
from django.core.cache import cache
from django.db.models import Count, Max
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from catalog.models import Product

# Tuned with `python manage.py evaluate_recommender --tune` (best recall while keeping the health signal)
WEIGHTS = {"content": 0.50, "collab": 0.30, "condition": 0.20}
CONDITION_WEIGHT_ONLY = {"content": 0.0, "collab": 0.0, "condition": 1.0}


# ---------------------------------------------------------------------------
# Building the item matrices (cached; rebuilt when products or orders change)
# ---------------------------------------------------------------------------
@dataclass
class ItemSpace:
    ids: list
    index: dict
    content_sim: np.ndarray
    collab_sim: np.ndarray
    together: dict  # product_id -> Counter(product_id -> co-purchase count)
    order_count: dict  # product_id -> number of orders containing it
    popularity: dict
    n_baskets: int = 0


def _version_key():
    from orders.models import OrderItem

    p = Product.objects.aggregate(n=Count("id"), t=Max("updated_at"))
    o = OrderItem.objects.aggregate(n=Count("id"), m=Max("id"))
    raw = f"{p['n']}:{p['t']}:{o['n']}:{o['m']}"
    return "recspace:" + hashlib.md5(raw.encode()).hexdigest()


def product_document(p):
    tags = " ".join(t.name for t in p.tags.all())
    return f"{p.name} {p.name} {p.category.name} {tags} {tags} {p.description} {p.nutrition_note}"


def build_space(interactions=None) -> ItemSpace:
    """interactions: optional list of (user_id, product_id, weight, basket_id) for offline evaluation."""
    products = list(Product.objects.available().select_related("category").prefetch_related("tags"))
    ids = [p.pk for p in products]
    index = {pid: i for i, pid in enumerate(ids)}
    n = len(ids)
    if n == 0:
        return ItemSpace([], {}, np.zeros((0, 0)), np.zeros((0, 0)), {}, {}, {}, 0)

    tfidf = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), min_df=1, sublinear_tf=True)
    content_sim = cosine_similarity(tfidf.fit_transform([product_document(p) for p in products]))
    np.fill_diagonal(content_sim, 0)

    if interactions is None:
        interactions = list(_db_interactions())
    users = sorted({u for u, _, _, _ in interactions})
    uindex = {u: i for i, u in enumerate(users)}
    R = np.zeros((len(users), n))
    baskets = defaultdict(set)
    for u, pid, w, basket in interactions:
        if pid in index:
            R[uindex[u], index[pid]] = max(R[uindex[u], index[pid]], w)
            baskets[basket].add(pid)
    collab_sim = cosine_similarity(R.T) if len(users) else np.zeros((n, n))
    np.fill_diagonal(collab_sim, 0)

    together = defaultdict(Counter)
    order_count = Counter()
    order_baskets = [items for key, items in baskets.items() if str(key).startswith("o")]
    for items in order_baskets:
        for pid in items:
            order_count[pid] += 1
        for a, b in combinations(sorted(items), 2):
            together[a][b] += 1
            together[b][a] += 1
    popularity = {pid: float(R[:, index[pid]].sum()) for pid in ids} if len(users) else {pid: 0.0 for pid in ids}
    return ItemSpace(ids, index, content_sim, collab_sim, dict(together), dict(order_count), popularity, len(order_baskets))


def _db_interactions():
    """Implicit feedback: a purchase = 1.0, a rating of r = r/5 (both kept as the max)."""
    from catalog.models import Review
    from orders.models import Order, OrderItem

    for oi in OrderItem.objects.exclude(order__status=Order.Status.CANCELLED).values("order__user_id", "product_id", "order_id"):
        yield oi["order__user_id"], oi["product_id"], 1.0, f"o{oi['order_id']}"
    for r in Review.objects.values("user_id", "product_id", "rating"):
        yield r["user_id"], r["product_id"], r["rating"] / 5.0, f"r{r['user_id']}-{r['product_id']}"


def get_space() -> ItemSpace:
    key = _version_key()
    space = cache.get(key)
    if space is None:
        space = build_space()
        cache.set(key, space, 60 * 30)
    return space


# ---------------------------------------------------------------------------
# User context & safety
# ---------------------------------------------------------------------------
@dataclass
class UserContext:
    history: list  # product ids the user bought / rated / has in cart
    conditions: list  # Condition objects (from profile or symptom checker)
    allergen_ids: set
    avoid_tag_ids: set
    helpful_tag_ids: set
    vegetarian: bool = False


def context_for(user=None, extra_history=None, conditions=None) -> UserContext:
    from catalog.models import Review
    from orders.models import Order, OrderItem

    history, conds, allergens, vegetarian = [], list(conditions or []), set(), False
    if user is not None and user.is_authenticated:
        history = list(
            OrderItem.objects.filter(order__user=user).exclude(order__status=Order.Status.CANCELLED)
            .order_by("-order__created_at").values_list("product_id", flat=True)
        )
        history += list(Review.objects.filter(user=user, rating__gte=4).values_list("product_id", flat=True))
        profile = getattr(user, "health_profile", None)
        if profile and profile.consent:
            conds += list(profile.conditions.all())
            allergens = set(profile.allergies.values_list("id", flat=True))
            vegetarian = profile.diet_preference == "vegetarian"
    history = list(dict.fromkeys(list(extra_history or []) + history))
    avoid, helpful = set(), set()
    for c in conds:
        avoid |= set(c.avoid_tags.values_list("id", flat=True))
        helpful |= set(c.helpful_tags.values_list("id", flat=True))
    return UserContext(history, conds, allergens, avoid, helpful, vegetarian)


def is_safe(product, ctx: UserContext | None) -> bool:
    if product.category.is_medicine or not product.is_active or product.stock <= 0:
        return False
    if ctx is None:
        return True
    if ctx.allergen_ids and ctx.allergen_ids & {a.id for a in product.allergens.all()}:
        return False
    if ctx.avoid_tag_ids and ctx.avoid_tag_ids & {t.id for t in product.tags.all()}:
        return False
    if ctx.vegetarian and not product.is_vegetarian:
        return False
    return True


def safe_products(ids, ctx, limit):
    """Fetch, keep order, and apply the safety filter."""
    if not ids:
        return []
    objs = Product.objects.available().filter(pk__in=ids).select_related("category").prefetch_related("tags", "allergens")
    by_id = {p.pk: p for p in objs}
    out = []
    for pid in ids:
        p = by_id.get(pid)
        if p is not None and is_safe(p, ctx):
            out.append(p)
        if len(out) >= limit:
            break
    return out


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------
def _normalise(v):
    m = v.max() if v.size else 0
    return v / m if m > 0 else v


def score_vectors(space: ItemSpace, ctx: UserContext, tag_lookup=None):
    n = len(space.ids)
    content = np.zeros(n)
    collab = np.zeros(n)
    condition = np.zeros(n)
    hist_idx = [space.index[h] for h in ctx.history if h in space.index]
    if hist_idx:
        # recent items count more
        decay = np.array([0.85 ** k for k in range(len(hist_idx))])
        content = _normalise((space.content_sim[hist_idx].T * decay).sum(axis=1))
        collab = _normalise((space.collab_sim[hist_idx].T * decay).sum(axis=1))
    if ctx.helpful_tag_ids:
        tag_lookup = tag_lookup or _tag_lookup(space)
        for pid, tags in tag_lookup.items():
            overlap = len(tags & ctx.helpful_tag_ids)
            if overlap:
                condition[space.index[pid]] = overlap
        condition = _normalise(condition)
    return content, collab, condition


def _tag_lookup(space):
    lookup = defaultdict(set)
    for pid, tid in Product.tags.through.objects.filter(product_id__in=space.ids).values_list("product_id", "diettag_id"):
        lookup[pid].add(tid)
    return {pid: lookup.get(pid, set()) for pid in space.ids}


def rank(space, ctx, weights=WEIGHTS, exclude=()):
    if not space.ids:
        return []
    content, collab, condition = score_vectors(space, ctx)
    active = {k: w for k, w in weights.items() if w > 0}
    # if a signal is empty for this user, share its weight among the others (cold start)
    signals = {"content": content, "collab": collab, "condition": condition}
    present = {k: w for k, w in active.items() if signals[k].any()}
    if not present:
        return []
    total = sum(present.values())
    score = sum(signals[k] * (w / total) for k, w in present.items())
    seen = set(ctx.history) | set(exclude)
    order = [space.ids[i] for i in np.argsort(-score) if score[i] > 0 and space.ids[i] not in seen]
    return order


# ---------------------------------------------------------------------------
# Public API used by views
# ---------------------------------------------------------------------------
def recommend_for_user(user=None, limit=8, extra_history=None):
    space = get_space()
    ctx = context_for(user, extra_history=extra_history)
    ids = rank(space, ctx)
    if len(ids) < limit:  # top up with popular items
        pop = sorted(space.popularity, key=lambda pid: -space.popularity[pid])
        ids += [p for p in pop if p not in ids and p not in ctx.history]
    return safe_products(ids, ctx, limit)


def similar_products(product, user=None, limit=6):
    space = get_space()
    if product.pk not in space.index:
        return []
    i = space.index[product.pk]
    score = 0.6 * _normalise(space.content_sim[i]) + 0.4 * _normalise(space.collab_sim[i])
    ids = [space.ids[j] for j in np.argsort(-score) if space.ids[j] != product.pk and score[j] > 0]
    return safe_products(ids, context_for(user), limit)


def frequently_bought_together(product, user=None, limit=4, min_support=2):
    """Simple association rules: confidence(A -> B) = count(A and B) / count(A); ranked by lift."""
    space = get_space()
    co = space.together.get(product.pk, Counter())
    n_a = space.order_count.get(product.pk, 0)
    total_orders = max(1, space.n_baskets)
    rules = []
    for b, n_ab in co.items():
        if n_ab < min_support or n_a == 0:
            continue
        confidence = n_ab / n_a
        support_b = space.order_count.get(b, 1) / total_orders
        lift = confidence / support_b if support_b else 0
        rules.append((b, confidence, lift))
    rules.sort(key=lambda r: (-r[2], -r[1]))
    return safe_products([b for b, _, _ in rules], context_for(user), limit)


def diet_support_for_conditions(conditions, user=None, limit=8):
    """Foods & wellness items that support the given conditions (used by the symptom checker)."""
    space = get_space()
    ctx = context_for(user, conditions=conditions)
    ids = rank(space, ctx, weights=CONDITION_WEIGHT_ONLY)
    return safe_products(ids, ctx, limit)
