from django.shortcuts import render

from orders.cart import Cart

from .engine import recommend_for_user
from .models import RecommendationEvent
from .tracking import log_impressions


def for_you(request):
    products = recommend_for_user(request.user, limit=12, extra_history=Cart(request).product_ids())
    log_impressions(request, products, RecommendationEvent.Source.FOR_YOU)
    hp = getattr(request.user, "health_profile", None) if request.user.is_authenticated else None
    return render(request, "recommender/for_you.html", {"products": products, "hp": hp})
