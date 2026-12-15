import json
from datetime import timedelta

from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Count, F, Q, Sum
from django.db.models.functions import TruncDate
from django.shortcuts import render
from django.utils import timezone

from accounts.models import User
from catalog.models import Product
from chatbot.models import SafetyLog
from health.models import SymptomCheck
from orders.models import Order, OrderItem
from core.i18n import tr
from recommender.models import RecommendationEvent

REVENUE_STATUSES = [Order.Status.CONFIRMED, Order.Status.SHIPPED, Order.Status.DELIVERED]


@staff_member_required
def index(request):
    now = timezone.now()
    since = now - timedelta(days=29)
    orders = Order.objects.all()
    revenue = orders.filter(status__in=REVENUE_STATUSES).aggregate(s=Sum("total"))["s"] or 0

    # revenue per day, last 30 days (missing days filled with 0)
    daily = dict(
        orders.filter(status__in=REVENUE_STATUSES, created_at__gte=since)
        .annotate(d=TruncDate("created_at")).values("d").annotate(s=Sum("total")).values_list("d", "s")
    )
    days = [(since + timedelta(days=i)).date() for i in range(30)]
    revenue_series = {"labels": [d.strftime("%d %b") for d in days], "values": [float(daily.get(d, 0) or 0) for d in days]}

    status_counts = dict(orders.values_list("status").annotate(n=Count("id")))
    status_series = {"labels": [tr(Order.Status(s).label) for s in Order.Status.values],
                     "values": [status_counts.get(s, 0) for s in Order.Status.values]}

    top = (OrderItem.objects.filter(order__status__in=REVENUE_STATUSES).values("product_name")
           .annotate(qty=Sum("quantity"), sales=Sum(F("quantity") * F("unit_price"))).order_by("-sales")[:6])
    top_series = {"labels": [t["product_name"] for t in top], "values": [float(t["sales"]) for t in top]}

    ctr_rows = []
    for source, label in RecommendationEvent.Source.choices:
        agg = RecommendationEvent.objects.filter(source=source).aggregate(
            shown=Count("id", filter=Q(kind="impression")), clicks=Count("id", filter=Q(kind="click")))
        ctr = (agg["clicks"] / agg["shown"] * 100) if agg["shown"] else 0
        ctr_rows.append({"label": label, "shown": agg["shown"], "clicks": agg["clicks"], "ctr": ctr})

    safety = dict(SafetyLog.objects.values_list("kind").annotate(n=Count("id")))
    safety_rows = [{"label": label, "n": safety.get(kind, 0)} for kind, label in SafetyLog.Kind.choices]

    triage = dict(SymptomCheck.objects.values_list("urgency").annotate(n=Count("id")))
    triage_series = {"labels": [tr("Emergency"), tr("See a doctor soon"), tr("Mild: self-care")],
                     "values": [triage.get("emergency", 0), triage.get("doctor", 0), triage.get("mild", 0)]}
    top_specialties = (SymptomCheck.objects.exclude(specialty=None).values("specialty__name")
                       .annotate(n=Count("id")).order_by("-n")[:5])

    ctx = {
        "kpi": {
            "revenue": revenue,
            "orders": orders.count(),
            "pending": status_counts.get(Order.Status.PENDING, 0),
            "users": User.objects.filter(is_staff=False).count(),
            "checks": SymptomCheck.objects.count(),
            "blocked": safety.get("medicine_input", 0) + safety.get("medicine_output", 0),
        },
        "low_stock": Product.objects.available().filter(stock__lte=10).order_by("stock")[:8],
        "recent_orders": orders.select_related("user")[:6],
        "ctr_rows": ctr_rows, "safety_rows": safety_rows, "top_specialties": top_specialties,
        "charts": json.dumps({"revenue": revenue_series, "status": status_series, "top": top_series, "triage": triage_series}),
    }
    return render(request, "dashboard/index.html", ctx)
