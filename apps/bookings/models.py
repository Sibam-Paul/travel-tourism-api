# apps/bookings/models.py
import secrets
import uuid

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


def generate_booking_ref() -> str:
    year = timezone.now().strftime("%y")
    token = secrets.token_hex(3).upper()
    return f"TRP-{year}-{token}"


class Booking(models.Model):
    class FoodChoice(models.TextChoices):
        VEG = "VEG", "Veg"
        NON_VEG = "NON_VEG", "Non-Veg"

    class Status(models.TextChoices):
        CONFIRMED = "CONFIRMED", "Confirmed"
        CANCELLED = "CANCELLED", "Cancelled"
        COMPLETED = "COMPLETED", "Completed"

    booking_ref = models.CharField(
        max_length=24, unique=True, default=generate_booking_ref, editable=False
    )
    idempotency_key = models.UUIDField(default=uuid.uuid4)

    tourist = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="bookings"
    )
    package = models.ForeignKey(
        "catalog.TourPackage", on_delete=models.PROTECT, related_name="bookings"
    )
    agency = models.ForeignKey(
        "catalog.Agency", on_delete=models.PROTECT, related_name="bookings"
    )

    start_date = models.DateField()
    travel_month = models.CharField(max_length=20, db_index=True)
    num_travelers = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(12)]
    )
    selected_food = models.CharField(max_length=10, choices=FoodChoice.choices)
    special_requests = models.TextField(blank=True, default="")

    # Immutable snapshots (protects history if Admin later edits package/price)
    package_title_snapshot = models.CharField(max_length=200)
    destination_name_snapshot = models.CharField(max_length=120)
    agency_name_snapshot = models.CharField(max_length=150)
    days_snapshot = models.PositiveSmallIntegerField()
    nights_snapshot = models.PositiveSmallIntegerField()
    base_price_snapshot = models.DecimalField(max_digits=10, decimal_places=2)
    food_surcharge_snapshot = models.DecimalField(max_digits=8, decimal_places=2, default=0)

    subtotal_amount = models.DecimalField(max_digits=12, decimal_places=2)
    tax_amount = models.DecimalField(max_digits=12, decimal_places=2)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)

    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.CONFIRMED, db_index=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["tourist", "idempotency_key"], name="unique_tourist_idempotency"
            ),
            models.CheckConstraint(
                condition=models.Q(num_travelers__gte=1, num_travelers__lte=12),
                name="booking_travelers_1_to_12",
            ),
        ]
        indexes = [
            models.Index(fields=["agency", "travel_month", "status"]),
            models.Index(fields=["tourist", "-created_at"]),
        ]

    def __str__(self):
        return f"{self.booking_ref} | {self.tourist.full_name} -> {self.agency_name_snapshot}"