from django.conf import settings
from django.db import models


class RecommendationEvent(models.Model):
    """Impressions and clicks of recommended items, used to measure click-through rate (CTR)."""

    class Kind(models.TextChoices):
        IMPRESSION = "impression", "Shown"
        CLICK = "click", "Clicked"

    class Source(models.TextChoices):
        FOR_YOU = "for_you", "Recommended for you"
        SIMILAR = "similar", "Similar items"
        TOGETHER = "together", "Frequently bought together"
        CONDITION = "condition", "Diet support (symptom checker)"
        POPULAR = "popular", "Popular"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    product = models.ForeignKey("catalog.Product", on_delete=models.CASCADE, related_name="rec_events")
    source = models.CharField(max_length=12, choices=Source.choices)
    kind = models.CharField(max_length=12, choices=Kind.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["source", "kind"])]
