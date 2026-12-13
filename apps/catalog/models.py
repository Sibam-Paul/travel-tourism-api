# apps/catalog/models.py
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Destination(models.Model):
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=140, unique=True)
    state = models.CharField(max_length=120)
    tagline = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    best_season = models.CharField(max_length=120, default="October – March")
    # Supports both local static key ("kashmir") and external/Supabase CDN URL
    image_key = models.CharField(max_length=80, blank=True, default="")
    image_url = models.URLField(max_length=500, blank=True, default="")
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["is_active", "-created_at", "-id"]),
        ]

    def __str__(self):
        return f"{self.name} ({self.state})"


class Agency(models.Model):
    # Optional primary region; TourPackage.destination is the source of truth per plan
    destination = models.ForeignKey(
        Destination,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="agencies",
    )
    owner = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="agency",
    )
    name = models.CharField(max_length=150, unique=True)
    slug = models.SlugField(max_length=170, unique=True)
    rating = models.DecimalField(
        max_digits=3,
        decimal_places=1,
        default=Decimal("4.5"),
        validators=[MinValueValidator(Decimal("1.0")), MaxValueValidator(Decimal("5.0"))],
    )
    contact_email = models.EmailField()
    phone = models.CharField(max_length=25)
    years_operating = models.PositiveSmallIntegerField(default=5)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "Agencies"
        ordering = ["-rating", "name"]

    def __str__(self):
        region = self.destination.name if self.destination_id else "Multi-Destination"
        return f"{self.name} ({region})"


class TourPackage(models.Model):
    class FoodOption(models.TextChoices):
        VEG = "VEG", "Pure Veg"
        NON_VEG = "NON_VEG", "Non-Veg"
        BOTH = "BOTH", "Veg & Non-Veg"

    agency = models.ForeignKey(Agency, on_delete=models.PROTECT, related_name="packages")
    destination = models.ForeignKey(Destination, on_delete=models.PROTECT, related_name="packages")
    title = models.CharField(max_length=200)
    days = models.PositiveSmallIntegerField(validators=[MinValueValidator(5)])
    nights = models.PositiveSmallIntegerField(validators=[MinValueValidator(4)])
    base_price_per_person = models.DecimalField(max_digits=10, decimal_places=2)
    food_options = models.CharField(
        max_length=10, choices=FoodOption.choices, default=FoodOption.BOTH
    )
    non_veg_surcharge_per_person = models.DecimalField(
        max_digits=8, decimal_places=2, default=0
    )
    available_months = models.JSONField(default=list)
    inns_summary = models.CharField(max_length=500)
    highlights = models.JSONField(default=list)
    itinerary_days = models.JSONField(default=list)
    # Optional package-specific cover photo; falls back to destination.image_url on UI
    image_url = models.URLField(max_length=500, blank=True, default="")
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["base_price_per_person"]
        constraints = [
            models.CheckConstraint(condition=models.Q(days__gte=5), name="package_min_5_days"),
            models.CheckConstraint(condition=models.Q(nights__gte=4), name="package_min_4_nights"),
        ]
        indexes = [
            models.Index(fields=["destination", "is_active", "base_price_per_person"]),
        ]

    def clean(self):
        super().clean()
        if self.days and self.nights and self.nights >= self.days:
            raise ValidationError({"nights": "Nights must be fewer than days (e.g., 6D / 5N)."})

    def __str__(self):
        return f"{self.title} - {self.agency.name} ({self.days}D/{self.nights}N)"