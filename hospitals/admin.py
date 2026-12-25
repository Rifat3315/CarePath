from django.contrib import admin

from .models import Hospital


@admin.register(Hospital)
class HospitalAdmin(admin.ModelAdmin):
    list_display = ["name", "facility_type", "district", "area", "has_emergency", "is_demo", "is_active"]
    list_filter = ["division", "facility_type", "has_emergency", "is_demo", "is_active", "specialties", "district"]
    search_fields = ["name", "district", "upazila", "area", "address", "dghs_code"]
    filter_horizontal = ["specialties"]
    prepopulated_fields = {"slug": ["name"]}
    fieldsets = (
        (None, {"fields": ("name", "slug", "facility_type", "specialties", "has_emergency", "is_active")}),
        ("Location", {"fields": ("division", "district", "upazila", "area", "address", "latitude", "longitude")}),
        ("Contact & source", {"fields": ("phone", "website", "dghs_code", "source", "is_demo")}),
    )
