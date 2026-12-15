from django.contrib import admin

from .models import Allergen, Condition, DietTag, Specialty, Symptom, SymptomCheck


@admin.register(Specialty)
class SpecialtyAdmin(admin.ModelAdmin):
    list_display = ["name", "slug"]
    prepopulated_fields = {"slug": ["name"]}


@admin.register(Symptom)
class SymptomAdmin(admin.ModelAdmin):
    list_display = ["name", "name_bn", "is_red_flag"]
    list_filter = ["is_red_flag"]
    search_fields = ["name", "name_bn", "keywords"]
    prepopulated_fields = {"slug": ["name"]}


@admin.register(Condition)
class ConditionAdmin(admin.ModelAdmin):
    list_display = ["name", "group", "specialty", "urgency", "selectable_in_profile"]
    list_filter = ["urgency", "specialty", "selectable_in_profile"]
    search_fields = ["name", "group"]
    filter_horizontal = ["symptoms", "helpful_tags", "avoid_tags"]
    prepopulated_fields = {"slug": ["name"]}


@admin.register(DietTag)
class DietTagAdmin(admin.ModelAdmin):
    list_display = ["name", "slug"]
    prepopulated_fields = {"slug": ["name"]}


@admin.register(Allergen)
class AllergenAdmin(admin.ModelAdmin):
    list_display = ["name", "slug"]
    prepopulated_fields = {"slug": ["name"]}


@admin.register(SymptomCheck)
class SymptomCheckAdmin(admin.ModelAdmin):
    list_display = ["id", "created_at", "urgency", "top_condition", "confidence", "specialty", "red_flag_triggered", "low_confidence"]
    list_filter = ["urgency", "red_flag_triggered", "low_confidence", "specialty"]
    readonly_fields = [f.name for f in SymptomCheck._meta.fields] + ["symptoms"]
    date_hierarchy = "created_at"

    def has_add_permission(self, request):
        return False
