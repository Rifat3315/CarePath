from datetime import timedelta
from decimal import Decimal

from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Count, F, Q, Sum
from django.db.models.functions import TruncDate
from django.shortcuts import render
from django.utils import timezone

from accounts.models import User
from catalog.models import Product
from chatbot.models import SafetyLog
from core.i18n import area, tr
from health.models import SymptomCheck
from hospitals.models import Hospital
from orders.models import Order, OrderItem
from recommender.models import RecommendationEvent

from .charts import bars, donut, line_chart

REVENUE_STATUSES = [Order.Status.CONFIRMED, Order.Status.SHIPPED, Order.Status.DELIVERED]
STATUS_COLOURS = {"pending": "#d97706", "confirmed": "#0f766e", "shipped": "#2563eb", "delivered": "#15803d", "cancelled": "#9aa8b1"}


def _change(now_value, before_value):
    """% change vs the previous period, or None when there is nothing to compare."""
    if not before_value:
        return None
    return round((float(now_value) - float(before_value)) / float(before_value) * 100)


@staff_member_required
def index(request):
    now = timezone.now()
    since = now - timedelta(days=29)
    month_ago, two_months_ago = now - timedelta(days=30), now - timedelta(days=60)
    orders = Order.objects.all()
    paid = orders.filter(status__in=REVENUE_STATUSES)

    revenue = paid.aggregate(s=Sum("total"))["s"] or Decimal(0)
    rev_30 = paid.filter(created_at__gte=month_ago).aggregate(s=Sum("total"))["s"] or Decimal(0)
    rev_prev = paid.filter(created_at__gte=two_months_ago, created_at__lt=month_ago).aggregate(s=Sum("total"))["s"] or Decimal(0)
    orders_30 = orders.filter(created_at__gte=month_ago).count()
    orders_prev = orders.filter(created_at__gte=two_months_ago, created_at__lt=month_ago).count()
    users_30 = User.objects.filter(is_staff=False, date_joined__gte=month_ago).count()
    paid_count = paid.count()

    # revenue per day, last 30 days (missing days = 0)
    daily = dict(paid.filter(created_at__gte=since).annotate(d=TruncDate("created_at"))
                 .values("d").annotate(s=Sum("total")).values_list("d", "s"))
    days = [(since + timedelta(days=i)).date() for i in range(30)]
    revenue_chart = line_chart([d.strftime("%d %b") for d in days], [float(daily.get(d, 0) or 0) for d in days], money=True)

    status_counts = dict(orders.values_list("status").annotate(n=Count("id")))
    status_donut = donut([(tr(Order.Status(s).label), status_counts.get(s, 0), STATUS_COLOURS[s]) for s in Order.Status.values])

    pay_counts = dict(orders.values_list("payment_method").annotate(n=Count("id")))
    pay_bars = bars([(tr(Order.PaymentMethod(m).label), pay_counts.get(m, 0)) for m in Order.PaymentMethod.values
                     if pay_counts.get(m)])

    top = (OrderItem.objects.filter(order__status__in=REVENUE_STATUSES).values("product_name")
           .annotate(qty=Sum("quantity"), sales=Sum(F("quantity") * F("unit_price"))).order_by("-sales")[:6])
    top_bars = bars([(t["product_name"], float(t["sales"])) for t in top], money=True)

    triage = dict(SymptomCheck.objects.values_list("urgency").annotate(n=Count("id")))
    triage_donut = donut([(tr("Emergency"), triage.get("emergency", 0), "#b91c1c"),
                          (tr("See a doctor soon"), triage.get("doctor", 0), "#d97706"),
                          (tr("Mild: self-care"), triage.get("mild", 0), "#15803d")])
    specialty_bars = bars([(r["specialty__name"], r["n"]) for r in SymptomCheck.objects.exclude(specialty=None)
                           .values("specialty__name").annotate(n=Count("id")).order_by("-n")[:6]])
    district_bars = bars([(area(r["district"]), r["n"]) for r in User.objects.exclude(district="")
                          .values("district").annotate(n=Count("id")).order_by("-n")[:6]])

    ctr_rows = []
    for source, label in RecommendationEvent.Source.choices:
        agg = RecommendationEvent.objects.filter(source=source).aggregate(
            shown=Count("id", filter=Q(kind="impression")), clicks=Count("id", filter=Q(kind="click")))
        ctr = (agg["clicks"] / agg["shown"] * 100) if agg["shown"] else 0
        ctr_rows.append({"label": label, "shown": agg["shown"], "clicks": agg["clicks"], "ctr": ctr})

    safety = dict(SafetyLog.objects.values_list("kind").annotate(n=Count("id")))
    safety_rows = [{"label": label, "n": safety.get(kind, 0)} for kind, label in SafetyLog.Kind.choices]

    ctx = {
        "kpi": {
            "revenue": revenue, "rev_30": rev_30, "rev_change": _change(rev_30, rev_prev),
            "orders": orders.count(), "orders_30": orders_30, "orders_change": _change(orders_30, orders_prev),
            "aov": (revenue / paid_count) if paid_count else 0,
            "pending": status_counts.get(Order.Status.PENDING, 0),
            "users": User.objects.filter(is_staff=False).count(), "users_30": users_30,
            "checks": SymptomCheck.objects.count(), "emergencies": triage.get("emergency", 0),
            "blocked": safety.get("medicine_input", 0) + safety.get("medicine_output", 0),
            "hospitals": Hospital.objects.filter(is_active=True).count(),
            "districts": Hospital.objects.filter(is_active=True).values("district").distinct().count(),
            "products": Product.objects.available().count(),
        },
        "revenue_chart": revenue_chart, "status_donut": status_donut, "pay_bars": pay_bars, "top_bars": top_bars,
        "triage_donut": triage_donut, "specialty_bars": specialty_bars, "district_bars": district_bars,
        "low_stock": Product.objects.available().filter(stock__lte=10).order_by("stock")[:8],
        "pending_orders": orders.filter(status=Order.Status.PENDING).select_related("user")[:6],
        "recent_orders": orders.select_related("user")[:8],
        "ctr_rows": ctr_rows, "safety_rows": safety_rows,
    }
    return render(request, "dashboard/index.html", ctx)
