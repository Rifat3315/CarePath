"""
Rule-based diet & wellness suggestions (no machine learning).

How a suggestion is chosen, in plain words:

  1. Find the user's conditions (from the symptom checker or their health profile).
  2. Each condition lists HELPFUL diet tags (e.g. Dengue -> "hydrating", "vitamin C")
     and tags to AVOID (e.g. Diabetes -> "high sugar").
  3. Score every product = how many helpful tags it has. More matching tags = higher.
  4. SAFETY FILTER (always runs last, cannot be skipped):
       - medicine categories are never shown
       - products with the user's allergens are removed
       - products carrying an "avoid" tag for the user's conditions are removed
       - non-vegetarian items are removed for vegetarians
       - inactive and out-of-stock products are removed

Other suggestions on the site are also simple counts:
  * similar_products           -> same category, most diet tags in common
  * frequently_bought_together -> products that appear in the same orders most often
  * popular                    -> products ordered most often
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from django.db.models import Count, Q

from catalog.models import Product


# ---------------------------------------------------------------------------
# Who is the user? (conditions, allergies, diet)
# ---------------------------------------------------------------------------
@dataclass
class UserContext:
    conditions: list        # Condition objects
    allergen_ids: set
    avoid_tag_ids: set
    helpful_tag_ids: set
    vegetarian: bool = False
    bought: set = None      # product ids already bought (not suggested again)


def context_for(user=None, conditions=None) -> UserContext:
    from orders.models import Order, OrderItem

    conds, allergens, vegetarian, bought = list(conditions or []), set(), False, set()
    if user is not None and user.is_authenticated:
        bought = set(
            OrderItem.objects.filter(order__user=user).exclude(order__status=Order.Status.CANCELLED)
            .values_list("product_id", flat=True)
        )
        profile = getattr(user, "health_profile", None)
        if profile and profile.consent:          # health data used only with consent
            conds += list(profile.conditions.all())
            allergens = set(profile.allergies.values_list("id", flat=True))
            vegetarian = profile.diet_preference == "vegetarian"
    helpful, avoid = set(), set()
    for c in conds:
        helpful |= set(c.helpful_tags.values_list("id", flat=True))
        avoid |= set(c.avoid_tags.values_list("id", flat=True))
    return UserContext(conds, allergens, avoid, helpful, vegetarian, bought)


# ---------------------------------------------------------------------------
# Safety filter
# ---------------------------------------------------------------------------
def is_safe(product, ctx: UserContext | None) -> bool:
    if product.category.is_medicine or not product.is_active or product.stock <= 0:
        return False
    if ctx is None:
        return True
    if ctx.allergen_ids & {a.id for a in product.allergens.all()}:
        return False
    if ctx.avoid_tag_ids & {t.id for t in product.tags.all()}:
        return False
    if ctx.vegetarian and not product.is_vegetarian:
        return False
    return True


def _candidates():
    return Product.objects.available().select_related("category").prefetch_related("tags", "allergens")


def _safe(products, ctx, limit, exclude=()):
    out = []
    for p in products:
        if p.pk in exclude or not is_safe(p, ctx):
            continue
        out.append(p)
        if len(out) >= limit:
            break
    return out


# ---------------------------------------------------------------------------
# The rules
# ---------------------------------------------------------------------------
def diet_support_for_conditions(conditions, user=None, limit=8):
    """Foods that support the given conditions (used on the symptom-checker result page).

    Score = number of the conditions' helpful tags the product carries.
    """
    ctx = context_for(user, conditions=conditions)
    if not ctx.helpful_tag_ids:
        return []
    products = (
        _candidates()
        .annotate(matches=Count("tags", filter=Q(tags__in=ctx.helpful_tag_ids), distinct=True))
        .filter(matches__gt=0)
        .order_by("-matches", "name")
    )
    return _safe(products, ctx, limit)


def popular_products(ctx=None, limit=8, exclude=()):
    """Most-ordered products first (a simple count)."""
    products = _candidates().annotate(n_orders=Count("order_items", distinct=True)).order_by("-n_orders", "name")
    return _safe(products, ctx, limit, exclude)


def recommend_for_user(user=None, limit=8, extra_history=None):
    """'Recommended for you': condition-based foods first, then popular items to fill the list."""
    ctx = context_for(user)
    picks = diet_support_for_conditions(ctx.conditions, user=user, limit=limit) if ctx.conditions else []
    picks = [p for p in picks if p.pk not in ctx.bought]
    if len(picks) < limit:
        taken = {p.pk for p in picks} | ctx.bought | set(extra_history or [])
        picks += popular_products(ctx, limit - len(picks), exclude=taken)
    return picks


def similar_products(product, user=None, limit=6):
    """Same category, ranked by how many diet tags they share with this product."""
    tag_ids = list(product.tags.values_list("id", flat=True))
    products = (
        _candidates().filter(category=product.category).exclude(pk=product.pk)
        .annotate(shared=Count("tags", filter=Q(tags__in=tag_ids), distinct=True))
        .order_by("-shared", "name")
    )
    return _safe(products, context_for(user), limit)


def frequently_bought_together(product, user=None, limit=4, min_count=2):
    """Products that were in the same orders as this one, most often first."""
    from orders.models import Order, OrderItem

    order_ids = (
        OrderItem.objects.filter(product=product).exclude(order__status=Order.Status.CANCELLED)
        .values_list("order_id", flat=True)
    )
    counts = Counter(
        OrderItem.objects.filter(order_id__in=list(order_ids)).exclude(product=product)
        .values_list("product_id", flat=True)
    )
    ids = [pid for pid, n in counts.most_common() if n >= min_count]
    by_id = {p.pk: p for p in _candidates().filter(pk__in=ids)}
    return _safe([by_id[i] for i in ids if i in by_id], context_for(user), limit)
