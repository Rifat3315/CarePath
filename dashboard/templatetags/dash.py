from django import template
from django.db.models import Sum

register = template.Library()


@register.simple_tag
def admin_stats():
    """Four numbers for the top of the admin home page."""
    from catalog.models import Product
    from hospitals.models import Hospital
    from orders.models import Order

    paid = Order.objects.filter(status__in=["confirmed", "shipped", "delivered"])
    return {
        "revenue": paid.aggregate(s=Sum("total"))["s"] or 0,
        "pending": Order.objects.filter(status="pending").count(),
        "low_stock": Product.objects.available().filter(stock__lte=10).count(),
        "hospitals": Hospital.objects.filter(is_active=True).count(),
    }
