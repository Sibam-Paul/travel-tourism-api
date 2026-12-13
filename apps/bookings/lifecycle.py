# apps/bookings/lifecycle.py
from __future__ import annotations

from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.bookings.models import Booking


class BookingLifecycleError(Exception):
    def __init__(self, message: str, code: str = "INVALID_TRANSITION"):
        super().__init__(message)
        self.message = message
        self.code = code


@transaction.atomic
def transition_booking_status(
    *,
    booking_id: int,
    target_status: str,
    actor,
    note: str | None = None,
    enforce_agency_id: int | None = None,
) -> Booking:
    """
    Atomically transitions a Booking across the agency lifecycle state machine.
    Uses row-level locking on Booking only (`of=("self",)`) without joins.
    """
    qs = Booking.objects.select_for_update(of=("self",))
    if enforce_agency_id is not None:
        qs = qs.filter(agency_id=enforce_agency_id)

    booking = qs.filter(pk=booking_id).first()
    if booking is None:
        raise BookingLifecycleError("Booking not found.", code="NOT_FOUND")

    target = (target_status or "").strip().upper()
    if target not in Booking.Status.values:
        raise BookingLifecycleError(
            f"Unsupported booking status '{target_status}'.",
            code="INVALID_STATUS",
        )

    if booking.status == target:
        raise BookingLifecycleError(
            f"Booking is already {booking.get_status_display().lower()}.",
            code="NO_OP_TRANSITION",
        )

    allowed = Booking.ALLOWED_AGENCY_TRANSITIONS.get(booking.status, set())
    if target not in allowed:
        raise BookingLifecycleError(
            f"Cannot move a {booking.get_status_display().lower()} booking to "
            f"{Booking.Status(target).label.lower()}.",
            code="INVALID_TRANSITION",
        )

    now = timezone.now()
    today = timezone.localdate()

    # Enforce 24-hour pre-departure check-in window for CONFIRMED -> ONGOING
    if target == Booking.Status.ONGOING:
        allow_early = getattr(settings, "ALLOW_EARLY_TRIP_START", False)
        if not allow_early and today < booking.checkin_opens_on:
            unlock_label = booking.checkin_opens_on.strftime("%d %b %Y")
            raise BookingLifecycleError(
                f"Trip check-in opens 24 hours before departure ({unlock_label}).",
                code="CHECKIN_WINDOW_LOCKED",
            )
        booking.trip_started_at = now

    elif target == Booking.Status.COMPLETED:
        from apps.payments.service import compute_booking_payment_summary

        pay_summary = compute_booking_payment_summary(booking)
        remaining_due = Decimal(pay_summary["remaining_balance"])
        if remaining_due > Decimal("0.00"):
            raise BookingLifecycleError(
                f"₹{remaining_due} balance is still due. Verify the guest's remaining GPay payment before marking this trip completed.",
                code="UNPAID_BALANCE_DUE",
            )
        booking.trip_completed_at = now

    booking.status = target
    booking.status_updated_at = now
    booking.status_updated_by = actor

    update_fields = [
        "status",
        "status_updated_at",
        "status_updated_by",
    ]
    if target == Booking.Status.ONGOING:
        update_fields.append("trip_started_at")
    elif target == Booking.Status.COMPLETED:
        update_fields.append("trip_completed_at")

    if note is not None:
        cleaned_note = " ".join(note.strip().split())[:280]
        booking.trip_status_note = cleaned_note
        update_fields.append("trip_status_note")

    booking.save(update_fields=update_fields)
    return booking


@transaction.atomic
def cancel_booking_by_tourist(*, booking_id: int, tourist_user) -> Booking:
    """
    Atomically cancels a tourist's own booking. Rejects cancellation once the
    agency has started or completed the trip.
    """
    booking = (
        Booking.objects.select_for_update(of=("self",))
        .filter(pk=booking_id)
        .first()
    )
    if booking is None:
        raise BookingLifecycleError("Booking not found.", code="NOT_FOUND")

    if booking.tourist_id != tourist_user.id:
        raise BookingLifecycleError("Booking not found.", code="NOT_FOUND")

    if booking.status not in {Booking.Status.PENDING_PAYMENT, Booking.Status.CONFIRMED}:
        if booking.status == Booking.Status.ONGOING:
            raise BookingLifecycleError(
                "This trip is already ongoing and can no longer be cancelled.",
                code="TRIP_ALREADY_STARTED",
            )
        raise BookingLifecycleError(
            f"Cannot cancel a {booking.get_status_display().lower()} booking.",
            code="INVALID_TRANSITION",
        )

    booking.status = Booking.Status.CANCELLED
    booking.status_updated_at = timezone.now()
    booking.status_updated_by = tourist_user
    booking.save(update_fields=["status", "status_updated_at", "status_updated_by"])
    return booking
