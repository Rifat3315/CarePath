from django.db import models
from django.urls import reverse

from .locations import haversine_km


class Hospital(models.Model):
    class FacilityType(models.TextChoices):
        DISTRICT = "district", "Government General Hospital"
        MEDICAL_COLLEGE = "medical_college", "Medical College Hospital"
        SPECIALISED = "specialised", "Specialised Hospital / Institute"
        PRIVATE = "private", "Private Hospital"
        CLINIC = "clinic", "Clinic / Diagnostic Centre"

    slug = models.SlugField(unique=True, max_length=120)
    name = models.CharField(max_length=180)
    facility_type = models.CharField(max_length=20, choices=FacilityType.choices, default=FacilityType.PRIVATE)
    area = models.CharField(max_length=80, blank=True, help_text="Dhaka area, e.g. Mirpur, Dhanmondi")
    address = models.CharField(max_length=255)
    phone = models.CharField(max_length=40, blank=True)
    has_emergency = models.BooleanField(default=False)
    specialties = models.ManyToManyField("health.Specialty", related_name="hospitals", blank=True)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    website = models.URLField(blank=True)
    source = models.CharField(max_length=60, blank=True, help_text="Where this record came from")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("hospitals:detail", args=[self.slug])

    @property
    def has_location(self):
        return self.latitude is not None and self.longitude is not None

    def distance_km(self, lat, lng):
        """Straight-line distance from (lat, lng) to this hospital, or None if either point is unknown."""
        if not self.has_location or lat is None or lng is None:
            return None
        return haversine_km(lat, lng, self.latitude, self.longitude)
