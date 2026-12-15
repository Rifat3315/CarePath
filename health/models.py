from django.conf import settings
from django.db import models
from django.urls import reverse


class Urgency(models.TextChoices):
    EMERGENCY = "emergency", "Emergency — go to a hospital now"
    DOCTOR = "doctor", "See a doctor"
    MILD = "mild", "Mild — self-care, see a doctor if it gets worse"


URGENCY_RANK = {Urgency.MILD: 0, Urgency.DOCTOR: 1, Urgency.EMERGENCY: 2}


class Specialty(models.Model):
    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=120)
    name_bn = models.CharField("Bangla name", max_length=120, blank=True)
    description = models.TextField(blank=True)
    description_bn = models.TextField("Description (Bangla)", blank=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "specialties"

    def __str__(self):
        return self.name


class DietTag(models.Model):
    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=80)
    name_bn = models.CharField("Bangla name", max_length=80, blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Allergen(models.Model):
    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=80)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Symptom(models.Model):
    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=120)
    name_bn = models.CharField("Bangla name", max_length=120, blank=True)
    is_red_flag = models.BooleanField(
        default=False, help_text="Red-flag symptoms always trigger an emergency alert, whatever the model says."
    )
    keywords = models.TextField(blank=True, help_text="Comma-separated words (English, Banglish, Bangla) for free-text matching.")

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def keyword_list(self):
        return [k.strip().lower() for k in self.keywords.split(",") if k.strip()]


class Condition(models.Model):
    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=150)
    name_bn = models.CharField("Bangla name", max_length=150, blank=True)
    group = models.CharField(max_length=80, blank=True)
    description = models.TextField(blank=True)
    description_bn = models.TextField("Description (Bangla)", blank=True)
    specialty = models.ForeignKey(Specialty, on_delete=models.PROTECT, related_name="conditions")
    urgency = models.CharField(max_length=12, choices=Urgency.choices, default=Urgency.DOCTOR)
    symptoms = models.ManyToManyField(Symptom, related_name="conditions", blank=True)
    helpful_tags = models.ManyToManyField(DietTag, related_name="helpful_for", blank=True)
    avoid_tags = models.ManyToManyField(DietTag, related_name="avoid_for", blank=True)
    self_care = models.TextField(blank=True, help_text="Non-drug advice only. Never name a medicine here.")
    self_care_bn = models.TextField("Self-care (Bangla)", blank=True)
    selectable_in_profile = models.BooleanField(default=False, help_text="Users can add this as a known long-term condition.")

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class SymptomCheck(models.Model):
    """A log of each symptom-checker use (no personal data beyond the optional user link)."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    symptoms = models.ManyToManyField(Symptom, blank=True)
    free_text = models.CharField(max_length=500, blank=True)
    top_condition = models.ForeignKey(Condition, null=True, blank=True, on_delete=models.SET_NULL)
    confidence = models.FloatField(default=0)
    urgency = models.CharField(max_length=12, choices=Urgency.choices)
    specialty = models.ForeignKey(Specialty, null=True, blank=True, on_delete=models.SET_NULL)
    red_flag_triggered = models.BooleanField(default=False)
    low_confidence = models.BooleanField(default=False)
    ranked = models.JSONField(default=list, blank=True, help_text="[[condition_slug, probability], ...]")
    message = models.TextField(blank=True)
    message_bn = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Check #{self.pk} — {self.get_urgency_display()}"

    def get_absolute_url(self):
        return reverse("health:result", args=[self.pk])
