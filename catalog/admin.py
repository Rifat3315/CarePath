from django.contrib import admin
from django.utils.html import format_html

from .models import Category, Product, Review


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "slug", "is_medicine", "ordering"]
    list_editable = ["ordering"]
    prepopulated_fields = {"slug": ["name"]}


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ["name", "category", "price", "unit", "stock_badge", "is_vegetarian", "is_active"]
    list_filter = ["category", "is_active", "is_vegetarian", "tags"]
    search_fields = ["name", "description"]
    list_editable = ["is_active"]
    filter_horizontal = ["tags", "allergens"]
    prepopulated_fields = {"slug": ["name"]}

    @admin.display(description="Stock", ordering="stock")
    def stock_badge(self, obj):
        color = "#b42318" if obj.stock == 0 else "#b54708" if obj.stock <= 10 else "#067647"
        return format_html('<b style="color:{}">{}</b>', color, obj.stock)


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ["product", "user", "rating", "created_at"]
    list_filter = ["rating"]
    search_fields = ["product__name", "user__email", "comment"]
