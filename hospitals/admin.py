from django.contrib import admin

from .models import Hospital


@admin.register(Hospital)
class HospitalAdmin(admin.ModelAdmin):
    list_display = ["name", "facility_type", "area", "has_emergency", "is_active"]
    list_filter = ["facility_type", "has_emergency", "is_active", "specialties"]
    search_fields = ["name", "area", "address"]
    filter_horizontal = ["specialties"]
    prepopulated_fields = {"slug": ["name"]}
    fieldsets = (
        (None, {"fields": ("name", "slug", "facility_type", "specialties", "has_emergency", "is_active")}),
        ("Location", {"fields": ("area", "address", "latitude", "longitude")}),
        ("Contact & source", {"fields": ("phone", "website", "source")}),
    )
