from django.contrib import admin

from .models import KnowledgeArticle, SafetyLog


@admin.register(KnowledgeArticle)
class KnowledgeArticleAdmin(admin.ModelAdmin):
    list_display = ["title", "topic", "is_published", "updated_at"]
    list_filter = ["topic", "is_published"]
    search_fields = ["title", "body"]


@admin.register(SafetyLog)
class SafetyLogAdmin(admin.ModelAdmin):
    list_display = ["created_at", "kind", "excerpt", "detail", "user"]
    list_filter = ["kind"]
    search_fields = ["excerpt", "detail"]
    date_hierarchy = "created_at"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
