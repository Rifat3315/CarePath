from django.db import models
from django.urls import reverse

from .locations import DISTRICT_CHOICES, DIVISION_CHOICES, district_point, haversine_km


class Hospital(models.Model):
    class FacilityType(models.TextChoices):
        UPAZILA = "uhc", "Upazila Health Complex"
        DISTRICT = "district", "District / General Hospital"
        MEDICAL_COLLEGE = "medical_college", "Medical College Hospital"
        SPECIALISED = "specialised", "Specialised Hospital / Institute"
        PRIVATE = "private", "Private Hospital"
        CLINIC = "clinic", "Clinic / Diagnostic Centre"

    # Level in Bangladesh's public referral system: higher = more specialised
    LEVEL = {"clinic": 1, "uhc": 1, "district": 2, "private": 2, "medical_college": 3, "specialised": 3}

    slug = models.SlugField(unique=True, max_length=120)
    name = models.CharField(max_length=180)
    facility_type = models.CharField(max_length=20, choices=FacilityType.choices, default=FacilityType.PRIVATE)
    division = models.CharField(max_length=20, choices=DIVISION_CHOICES, blank=True)
    district = models.CharField(max_length=30, choices=DISTRICT_CHOICES, blank=True, db_index=True)
    upazila = models.CharField(max_length=60, blank=True, help_text="Upazila / thana")
    area = models.CharField(max_length=80, blank=True, help_text="Dhaka area, e.g. Mirpur, Dhanmondi")
    address = models.CharField(max_length=255)
    phone = models.CharField(max_length=40, blank=True)
    has_emergency = models.BooleanField(default=False)
    specialties = models.ManyToManyField("health.Specialty", related_name="hospitals", blank=True)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    website = models.URLField(blank=True)
    dghs_code = models.CharField("DGHS facility code", max_length=20, blank=True, db_index=True)
    source = models.CharField(max_length=60, blank=True, help_text="Where this record came from")
    is_demo = models.BooleanField(default=False, help_text="Sample entry: verify before real use.")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("hospitals:detail", args=[self.slug])

    @property
    def level(self):
        return self.LEVEL.get(self.facility_type, 2)

    @property
    def has_location(self):
        """True when we have the hospital's exact map point."""
        return self.latitude is not None and self.longitude is not None

    def point(self):
        """Exact map point, or the district town as an approximation."""
        if self.has_location:
            return self.latitude, self.longitude
        return district_point(self.district)

    def place(self):
        """Short place text: 'Mirpur, Dhaka' or 'Sadar, Bogura'."""
        parts = [p for p in [self.area or self.upazila, self.district] if p]
        return list(dict.fromkeys(parts))

    def distance_km(self, lat, lng):
        """Straight-line distance from (lat, lng), approximate when the hospital has no map point."""
        pt = self.point()
        if pt is None or lat is None or lng is None:
            return None
        return haversine_km(lat, lng, pt[0], pt[1])
