from django.contrib import admin

from .models import RecommendationEvent


@admin.register(RecommendationEvent)
class RecommendationEventAdmin(admin.ModelAdmin):
    list_display = ["created_at", "source", "kind", "product", "user"]
    list_filter = ["source", "kind"]
    date_hierarchy = "created_at"
