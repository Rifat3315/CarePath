import re

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Avg
from django.urls import reverse


class Category(models.Model):
    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=80)
    name_bn = models.CharField("Bangla name", max_length=80, blank=True)
    icon = models.CharField(max_length=40, default="bi-basket", help_text="Bootstrap icon class, e.g. bi-apple")
    description = models.CharField(max_length=255, blank=True)
    description_bn = models.CharField("Description (Bangla)", max_length=255, blank=True)
    is_medicine = models.BooleanField(
        default=False,
        help_text="Medicine categories are NEVER recommended by the AI and are hidden from the shop.",
    )
    ordering = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["ordering", "name"]
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name


class ProductQuerySet(models.QuerySet):
    def available(self):
        """Products that may be shown and sold: active and never in a medicine category."""
        return self.filter(is_active=True, category__is_medicine=False)


class Product(models.Model):
    class Unit(models.TextChoices):
        KG = "kg", "per kg"
        PIECE = "piece", "per piece"
        PACK = "pack", "per pack"
        LITRE = "litre", "per litre"
        DOZEN = "dozen", "per dozen"

    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products")
    name = models.CharField(max_length=150)
    name_bn = models.CharField("Bangla name", max_length=150, blank=True)
    slug = models.SlugField(unique=True)
    description = models.TextField()
    description_bn = models.TextField("Description (Bangla)", blank=True)
    nutrition_note = models.CharField(max_length=255, blank=True, help_text="Short, factual nutrition highlight.")
    nutrition_note_bn = models.CharField("Nutrition note (Bangla)", max_length=255, blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    unit = models.CharField(max_length=10, choices=Unit.choices, default=Unit.KG)
    stock = models.PositiveIntegerField(default=0)
    image = models.ImageField(upload_to="products/", blank=True)
    emoji = models.CharField(max_length=8, blank=True, help_text="Shown when there is no image.")
    tags = models.ManyToManyField("health.DietTag", blank=True, related_name="products")
    allergens = models.ManyToManyField("health.Allergen", blank=True, related_name="products")
    is_vegetarian = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = ProductQuerySet.as_manager()

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("catalog:detail", args=[self.slug])

    @property
    def name_en(self):
        """English part of the name: 'Guava (Peyara)' -> 'Guava' when a Bangla name exists."""
        if self.name_bn:
            return re.sub(r"\s*\([A-Za-z][^)]*\)$", "", self.name)
        return self.name

    @property
    def in_stock(self):
        return self.stock > 0

    @property
    def low_stock(self):
        return 0 < self.stock <= 10

    def rating(self):
        return self.reviews.aggregate(avg=Avg("rating"))["avg"]


class Review(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="reviews")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reviews")
    rating = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.TextField(blank=True, max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["product", "user"], name="one_review_per_user")]

    def __str__(self):
        return f"{self.rating}★ {self.product} by {self.user}"
