from __future__ import annotations

import secrets
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone


def generate_receipt_number() -> str:
    year = timezone.localdate().strftime("%y")
    token = secrets.token_hex(3).upper()
    return f"RCPT-{year}-{token}"


class Payment(models.Model):
    """
    Immutable installment ledger entry for a Booking.
    Supports both single full payments and split GPay transfers (e.g., > ₹1,00,000 UPI cap),
    with provider fields ready for future Razorpay integration.
    """

    class Provider(models.TextChoices):
        DIRECT_UPI_GPAY = "DIRECT_UPI_GPAY", "Google Pay (Direct UPI)"
        RAZORPAY = "RAZORPAY", "Razorpay"

    class Status(models.TextChoices):
        SUBMITTED = "SUBMITTED", "Awaiting Verification"
        VERIFIED = "VERIFIED", "Verified"
        REJECTED = "REJECTED", "Rejected"
        REFUNDED = "REFUNDED", "Refunded"

    booking = models.ForeignKey(
        "bookings.Booking",
        on_delete=models.PROTECT,
        related_name="payments",
    )
    agency = models.ForeignKey(
        "catalog.Agency",
        on_delete=models.PROTECT,
        related_name="payments",
    )
    tourist = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="payments",
    )

    installment_number = models.PositiveSmallIntegerField(default=1)
    provider = models.CharField(
        max_length=24,
        choices=Provider.choices,
        default=Provider.DIRECT_UPI_GPAY,
    )
    amount_inr = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("1.00"))],
    )

    # Sender -> Receiver GPay/UPI Snapshot (preserved even if user/agency edits phone later)
    sender_name = models.CharField(max_length=150, blank=True, default="")
    sender_phone = models.CharField(max_length=25)
    sender_upi_id = models.CharField(max_length=100, blank=True, default="")
    receiver_name = models.CharField(max_length=150, blank=True, default="")
    receiver_phone = models.CharField(max_length=25)
    receiver_upi_id = models.CharField(max_length=100, blank=True, default="")

    # GPay UTR Proof & Future Razorpay IDs
    utr_number = models.CharField(max_length=32, blank=True, default="", db_index=True)
    proof_image_url = models.URLField(max_length=500, blank=True, default="")
    provider_order_id = models.CharField(max_length=100, blank=True, default="")
    provider_payment_id = models.CharField(max_length=100, blank=True, default="")

    # Verification & Official Receipt Stamp
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.SUBMITTED,
        db_index=True,
    )
    receipt_number = models.CharField(
        max_length=32,
        unique=True,
        null=True,
        blank=True,
    )
    tourist_note = models.CharField(max_length=280, blank=True, default="")
    rejection_reason = models.CharField(max_length=280, blank=True, default="")

    submitted_at = models.DateTimeField(default=timezone.now)
    verified_at = models.DateTimeField(null=True, blank=True)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="verified_payments",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["installment_number", "created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(amount_inr__gt=0),
                name="payment_amount_positive",
            ),
            # Prevents reusing the same GPay 12-digit UTR across two active/verified bookings,
            # while still letting a tourist resubmit if an agency rejected a mistyped UTR.
            models.UniqueConstraint(
                fields=["utr_number"],
                condition=Q(status__in=["SUBMITTED", "VERIFIED"]) & ~Q(utr_number=""),
                name="unique_active_payment_utr",
            ),
        ]
        indexes = [
            models.Index(fields=["agency", "status", "-created_at"]),
            models.Index(fields=["booking", "status"]),
        ]

    def __str__(self):
        return f"{self.booking.booking_ref} #{self.installment_number} · ₹{self.amount_inr} ({self.status})"
