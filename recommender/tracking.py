from .models import RecommendationEvent


def _user(request):
    return request.user if request.user.is_authenticated else None


def log_impressions(request, products, source):
    if not products:
        return
    RecommendationEvent.objects.bulk_create(
        [RecommendationEvent(user=_user(request), product=p, source=source, kind=RecommendationEvent.Kind.IMPRESSION) for p in products]
    )


def log_click(request, product):
    """Product links from a recommendation carry ?rec=<source>."""
    source = request.GET.get("rec")
    if source in RecommendationEvent.Source.values:
        RecommendationEvent.objects.create(user=_user(request), product=product, source=source, kind=RecommendationEvent.Kind.CLICK)
