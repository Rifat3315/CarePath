from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email, password, **extra):
        if not email:
            raise ValueError("Email is required")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra)
        user.set_password(password)  # stored as a salted hash, never plain text
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra):
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra)

    def create_superuser(self, email, password=None, **extra):
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        return self._create_user(email, password, **extra)


class User(AbstractUser):
    """Users log in with their email address."""

    username = None
    email = models.EmailField("email address", unique=True)
    full_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=20, blank=True)
    address = models.TextField(blank=True)
    district = models.CharField(max_length=30, blank=True, help_text="District, used to suggest the nearest hospitals.")
    area = models.CharField(max_length=60, blank=True, help_text="Area in Dhaka (only for Dhaka users).")

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]

    objects = UserManager()

    def __str__(self):
        return self.full_name or self.email

    @property
    def first_name_display(self):
        return (self.full_name or self.email).split(" ")[0]


class HealthProfile(models.Model):
    """Optional health information used ONLY to personalise and filter food suggestions."""

    class AgeGroup(models.TextChoices):
        CHILD = "child", "Under 12"
        TEEN = "teen", "12–17"
        ADULT = "adult", "18–59"
        SENIOR = "senior", "60+"

    class Diet(models.TextChoices):
        ANY = "any", "No preference"
        VEGETARIAN = "vegetarian", "Vegetarian"

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="health_profile")
    age_group = models.CharField(max_length=10, choices=AgeGroup.choices, blank=True)
    conditions = models.ManyToManyField(
        "health.Condition", blank=True, limit_choices_to={"selectable_in_profile": True},
        help_text="Known long-term conditions (used to hide foods you should avoid).",
    )
    allergies = models.ManyToManyField("health.Allergen", blank=True)
    diet_preference = models.CharField(max_length=12, choices=Diet.choices, default=Diet.ANY)
    consent = models.BooleanField(
        default=False, help_text="I agree that this information is used to personalise suggestions on this site."
    )
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Health profile of {self.user}"

    @property
    def is_active(self):
        return self.consent
