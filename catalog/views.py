from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Avg, Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from core.i18n import loc, tr

from health.models import DietTag
from orders.models import OrderItem
from recommender.engine import frequently_bought_together, similar_products
from recommender.models import RecommendationEvent
from recommender.tracking import log_click, log_impressions

from .forms import ReviewForm
from .models import Category, Product

SORTS = {
    "name": "name",
    "price_low": "price",
    "price_high": "-price",
    "rating": "-avg_rating",
    "popular": "-n_orders",
}


def product_list(request):
    qs = (Product.objects.available().select_related("category").prefetch_related("tags")
          .annotate(avg_rating=Avg("reviews__rating"), n_orders=Count("order_items", distinct=True)))
    q = request.GET.get("q", "").strip()
    category = request.GET.get("category", "")
    tag = request.GET.get("tag", "")
    sort = request.GET.get("sort", "name")
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(description__icontains=q) | Q(tags__name__icontains=q) | Q(category__name__icontains=q)).distinct()
    if category:
        qs = qs.filter(category__slug=category)
    if tag:
        qs = qs.filter(tags__slug=tag)
    if request.GET.get("in_stock"):
        qs = qs.filter(stock__gt=0)
    qs = qs.order_by(SORTS.get(sort, "name"), "name")
    page = Paginator(qs, 16).get_page(request.GET.get("page"))
    ctx = {
        "page": page, "q": q, "category": category, "tag": tag, "sort": sort,
        "categories": Category.objects.filter(is_medicine=False),
        "tags": DietTag.objects.filter(products__isnull=False).distinct(),
        "querystring": _querystring(request),
    }
    template = "catalog/_product_grid.html" if request.headers.get("HX-Request") else "catalog/product_list.html"
    return render(request, template, ctx)


def _querystring(request):
    params = request.GET.copy()
    params.pop("page", None)
    return params.urlencode()


def product_detail(request, slug):
    product = get_object_or_404(Product.objects.available().select_related("category").prefetch_related("tags", "allergens"), slug=slug)
    log_click(request, product)
    together = frequently_bought_together(product, request.user, limit=3)
    similar = [p for p in similar_products(product, request.user, limit=8) if p not in together][:4]
    log_impressions(request, similar, RecommendationEvent.Source.SIMILAR)
    log_impressions(request, together, RecommendationEvent.Source.TOGETHER)

    can_review = False
    my_review = None
    if request.user.is_authenticated:
        can_review = OrderItem.objects.filter(order__user=request.user, product=product, order__status="delivered").exists()
        my_review = product.reviews.filter(user=request.user).first()
    warnings = []
    if request.user.is_authenticated and hasattr(request.user, "health_profile") and request.user.health_profile.consent:
        hp = request.user.health_profile
        bad_allergens = set(product.allergens.all()) & set(hp.allergies.all())
        if bad_allergens:
            warnings.append(tr("Contains {items}, which is listed in your allergies.").format(items=", ".join(tr(a.name) for a in bad_allergens)))
        for c in hp.conditions.all():
            clash = set(product.tags.all()) & set(c.avoid_tags.all())
            if clash:
                warnings.append(tr("Usually limited for {condition} ({tags}).").format(condition=loc(c, "name"), tags=", ".join(loc(t, "name") for t in clash)))
    return render(request, "catalog/product_detail.html", {
        "product": product, "similar": similar, "together": together,
        "reviews": product.reviews.select_related("user")[:10], "rating": product.rating(),
        "review_form": ReviewForm(instance=my_review), "can_review": can_review, "my_review": my_review,
        "warnings": warnings,
    })


@login_required
@require_POST
def add_review(request, slug):
    product = get_object_or_404(Product.objects.available(), slug=slug)
    if not OrderItem.objects.filter(order__user=request.user, product=product, order__status="delivered").exists():
        messages.error(request, tr("You can review a product after it has been delivered to you."))
        return redirect(product)
    instance = product.reviews.filter(user=request.user).first()
    form = ReviewForm(request.POST, instance=instance)
    if form.is_valid():
        review = form.save(commit=False)
        review.product, review.user = product, request.user
        review.save()
        messages.success(request, tr("Thanks for your review!"))
    else:
        messages.error(request, tr("Please choose a rating."))
    return redirect(product)
