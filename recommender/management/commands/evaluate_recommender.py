"""
Offline evaluation of the recommender (leave-last-basket-out).

For every customer with at least 2 non-cancelled orders, the most recent order is hidden.
Each method recommends K items from the remaining history; we measure how many hidden
items were found.

    python manage.py evaluate_recommender --k 5
"""
from collections import defaultdict
from datetime import datetime

import numpy as np
from django.conf import settings
from django.core.management.base import BaseCommand

from orders.models import Order, OrderItem
from recommender import engine

METHODS = {
    "Content-based only": {"content": 1.0, "collab": 0.0, "condition": 0.0},
    "Collaborative only": {"content": 0.0, "collab": 1.0, "condition": 0.0},
    "Condition-based only": {"content": 0.0, "collab": 0.0, "condition": 1.0},
    "Hybrid (selected weights {content:.2f} / {collab:.2f} / {condition:.2f})".format(**engine.WEIGHTS): engine.WEIGHTS,
}


class Command(BaseCommand):
    help = "Compare content, collaborative, condition-based and hybrid recommenders with Precision@K / Recall@K."

    def add_arguments(self, parser):
        parser.add_argument("--k", type=int, default=5)
        parser.add_argument("--tune", action="store_true", help="Grid-search hybrid weights (steps of 0.1) and report the best 5.")

    def handle(self, *args, **opts):
        k = opts["k"]
        orders = defaultdict(list)
        for o in Order.objects.exclude(status=Order.Status.CANCELLED).order_by("created_at").values("id", "user_id"):
            orders[o["user_id"]].append(o["id"])
        items = defaultdict(set)
        for oi in OrderItem.objects.values("order_id", "product_id"):
            items[oi["order_id"]].add(oi["product_id"])

        test_users = {u: ids for u, ids in orders.items() if len(ids) >= 2}
        if not test_users:
            self.stderr.write("Not enough order history. Run: python manage.py seed_demo")
            return
        hidden_orders = {ids[-1] for ids in test_users.values()}

        # train space WITHOUT the hidden orders (no leakage)
        interactions = [(u, pid, 1.0, f"o{oid}") for u, ids in orders.items() for oid in ids
                        if oid not in hidden_orders for pid in items[oid]]
        space = engine.build_space(interactions)

        from accounts.models import User

        methods = dict(METHODS)
        if opts["tune"]:
            grid = [(a / 10, b / 10, round(1 - a / 10 - b / 10, 1)) for a in range(11) for b in range(11 - a)]
            for a, b, c in grid:
                methods[f"Hybrid {a:.1f}/{b:.1f}/{c:.1f}"] = {"content": a, "collab": b, "condition": c}

        results = {}
        for name, weights in methods.items():
            precisions, recalls, hits = [], [], 0
            for uid, ids in test_users.items():
                history = [pid for oid in reversed(ids[:-1]) for pid in items[oid]]
                target = items[ids[-1]] - set(history)
                if not target:
                    continue
                user = User.objects.get(pk=uid)
                ctx = engine.context_for(None)
                profile = getattr(user, "health_profile", None)
                if profile and profile.consent:
                    ctx = engine.context_for(None, conditions=list(profile.conditions.all()))
                    ctx.allergen_ids = set(profile.allergies.values_list("id", flat=True))
                ctx.history = list(dict.fromkeys(history))
                ranked = engine.rank(space, ctx, weights=weights)
                recs = [p.pk for p in engine.safe_products(ranked, ctx, k)]
                found = len(set(recs) & target)
                precisions.append(found / k)
                recalls.append(found / len(target))
                hits += 1 if found else 0
            results[name] = (np.mean(precisions), np.mean(recalls), hits / max(1, len(precisions)), len(precisions))

        lines = [
            "# Recommender evaluation",
            "",
            f"Generated: {datetime.now():%Y-%m-%d %H:%M}  ",
            f"Protocol: leave-last-order-out, {len(test_users)} customers, K = {k}. The safety filter is applied to every method.",
            "",
            f"| Method | Precision@{k} | Recall@{k} | Hit rate@{k} | Users |",
            "|---|---|---|---|---|",
        ]
        shown = {n: v for n, v in results.items() if n in METHODS}
        if opts["tune"]:
            best = sorted((kv for kv in results.items() if kv[0] not in METHODS), key=lambda kv: (-kv[1][1], -kv[1][0]))[:5]
            shown.update(dict(best))
        for name, (p, r, h, n) in shown.items():
            lines.append(f"| {name} | {p:.3f} | {r:.3f} | {h:.3f} | {n} |")
            self.stdout.write(f"  {name:<30} P@{k} {p:.3f} | R@{k} {r:.3f} | HR@{k} {h:.3f}")
        if opts["tune"]:
            lines += ["", "Rows named `Hybrid a/b/c` are the 5 best weight combinations (content / collaborative / condition) from the grid search, "
                      "ranked by Recall@K. Copy the best into `WEIGHTS` in recommender/engine.py."]
        lines += ["", "Note: demo order data is synthetic (generated from customer personas). Re-run after collecting real orders."]
        out = settings.REPORTS_DIR
        out.mkdir(parents=True, exist_ok=True)
        (out / "recommender_report.md").write_text("\n".join(lines), encoding="utf-8")
        self.stdout.write(self.style.SUCCESS(f"Report: {out / 'recommender_report.md'}"))
