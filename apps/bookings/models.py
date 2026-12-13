# apps/bookings/models.py
import secrets
import uuid
from datetime import timedelta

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
        PENDING_PAYMENT = "PENDING_PAYMENT", "Pending Payment"
        CONFIRMED = "CONFIRMED", "Confirmed"
        ONGOING = "ONGOING", "Ongoing"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    ACTIVE_REVENUE_STATUSES = (
        Status.CONFIRMED,
        Status.ONGOING,
        Status.COMPLETED,
    )

    ALLOWED_AGENCY_TRANSITIONS = {
        Status.PENDING_PAYMENT: {Status.CANCELLED},
        Status.CONFIRMED: {Status.ONGOING, Status.CANCELLED},
        Status.ONGOING: {Status.COMPLETED},
        Status.COMPLETED: set(),
        Status.CANCELLED: set(),
    }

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
    trip_started_at = models.DateTimeField(null=True, blank=True)
    trip_completed_at = models.DateTimeField(null=True, blank=True)
    trip_status_note = models.CharField(max_length=280, blank=True, default="")
    status_updated_at = models.DateTimeField(null=True, blank=True)
    status_updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="booking_status_updates",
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
            models.Index(fields=["agency", "status", "start_date"]),
        ]

    @property
    def trip_phase(self) -> str:
        if self.status == self.Status.PENDING_PAYMENT:
            return "PENDING_PAYMENT"
        if self.status == self.Status.CONFIRMED:
            return "WILL_BEGIN"
        return self.status  # ONGOING | COMPLETED | CANCELLED

    @property
    def end_date(self):
        total_days = max(self.days_snapshot or 1, 1)
        return self.start_date + timedelta(days=total_days - 1)

    @property
    def checkin_opens_on(self):
        return self.start_date - timedelta(days=1)

    @property
    def days_until_departure(self) -> int:
        return (self.start_date - timezone.localdate()).days

    @property
    def is_departure_due(self) -> bool:
        return (
            self.status == self.Status.CONFIRMED
            and timezone.localdate() >= self.start_date
        )

    @property
    def can_start_trip(self) -> bool:
        if self.status != self.Status.CONFIRMED:
            return False
        if getattr(settings, "ALLOW_EARLY_TRIP_START", False):
            return True
        return timezone.localdate() >= self.checkin_opens_on

    @property
    def can_complete_trip(self) -> bool:
        return self.status == self.Status.ONGOING

    @property
    def is_early_completion(self) -> bool:
        return (
            self.status == self.Status.ONGOING
            and timezone.localdate() < self.end_date
        )

    @property
    def can_cancel(self) -> bool:
        return self.status in {self.Status.PENDING_PAYMENT, self.Status.CONFIRMED}

    @property
    def current_trip_day(self) -> int | None:
        if self.status != self.Status.ONGOING:
            return None
        total_days = max(self.days_snapshot or 1, 1)
        elapsed = (timezone.localdate() - self.start_date).days + 1
        return min(max(elapsed, 1), total_days)

    def __str__(self):
        return f"{self.booking_ref} | {self.tourist.full_name} -> {self.agency_name_snapshot}"
