# apps/payments/service.py
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from urllib.parse import quote

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.bookings.models import Booking
from apps.catalog.models import Agency
from apps.payments.models import Payment, generate_receipt_number

UPI_DAILY_CAP_INR = Decimal("100000.00")
UPI_ID_REGEX = re.compile(r"^[a-zA-Z0-9.\-_]{2,64}@[a-zA-Z0-9]{2,32}$")
UTR_REGEX = re.compile(r"^\d{12}$")
PAYABLE_BOOKING_STATUSES = {
    Booking.Status.PENDING_PAYMENT,
    Booking.Status.CONFIRMED,
    Booking.Status.ONGOING,
}
PHONE_DIGITS_MIN = 10
PHONE_DIGITS_MAX = 15
RAZORPAY_ACC_REGEX = re.compile(r"^acc_[A-Za-z0-9]+$")
RAZORPAY_KEY_REGEX = re.compile(r"^rzp_(test|live)_[A-Za-z0-9]+$")


class PaymentServiceError(Exception):
    def __init__(self, message: str, *, code: str = "PAYMENT_ERROR"):
        super().__init__(message)
        self.message = message
        self.code = code


def validate_upi_id(upi_id: str) -> str:
    cleaned = (upi_id or "").strip()
    if cleaned and not UPI_ID_REGEX.match(cleaned):
        raise PaymentServiceError(
            "Enter a valid UPI ID (e.g., agencyname@okicici or agency@okaxis).",
            code="INVALID_UPI_ID",
        )
    return cleaned


def validate_gpay_phone(phone: str) -> str:
    cleaned = (phone or "").strip()
    if not cleaned:
        return ""
    digits = re.sub(r"\D", "", cleaned)
    if len(digits) < PHONE_DIGITS_MIN or len(digits) > PHONE_DIGITS_MAX:
        raise PaymentServiceError(
            "Enter a valid 10-digit Google Pay mobile number (e.g., +91 98300 00000).",
            code="INVALID_GPAY_PHONE",
        )
    return cleaned[:25]


def validate_razorpay_fields(account_id: str, key_id: str) -> tuple[str, str]:
    acc = (account_id or "").strip()
    key = (key_id or "").strip()
    if acc and not RAZORPAY_ACC_REGEX.match(acc):
        raise PaymentServiceError(
            "Razorpay Account ID must start with 'acc_' (e.g., acc_P9x12345).",
            code="INVALID_RAZORPAY_ACCOUNT",
        )
    if key and not RAZORPAY_KEY_REGEX.match(key):
        raise PaymentServiceError(
            "Razorpay Key ID must start with 'rzp_test_' or 'rzp_live_'.",
            code="INVALID_RAZORPAY_KEY",
        )
    return acc[:64], key[:64]


def build_upi_uri(*, agency: Agency, amount_inr: Decimal, booking_ref: str) -> str:
    upi_id = (agency.upi_id or "").strip()
    if not upi_id or amount_inr <= Decimal("0.00"):
        return ""
    payee_name = quote(agency.effective_upi_name[:50])
    note = quote(f"BharatYatra {booking_ref}")
    amount_str = f"{amount_inr.quantize(Decimal('0.01'))}"
    return (
        f"upi://pay?pa={quote(upi_id)}&pn={payee_name}"
        f"&am={amount_str}&cu=INR&tn={note}"
    )


def serialize_agency_payment_profile(agency: Agency) -> dict:
    return {
        "preferred_payment_provider": agency.preferred_payment_provider,
        "agency_name": agency.name,
        "agency_phone": agency.phone or "",
        "gpay_phone": agency.gpay_phone or "",
        "effective_gpay_phone": agency.effective_gpay_phone,
        "upi_id": agency.upi_id or "",
        "upi_display_name": agency.upi_display_name or "",
        "effective_upi_name": agency.effective_upi_name,
        "razorpay_account_id": agency.razorpay_account_id or "",
        "razorpay_key_id": agency.razorpay_key_id or "",
        "has_payment_profile": agency.has_payment_profile,
    }


def serialize_payment(p: Payment) -> dict:
    return {
        "id": p.id,
        "booking_id": p.booking_id,
        "booking_ref": p.booking.booking_ref,
        "package_title": p.booking.package_title_snapshot,
        "booking_status": p.booking.status,
        "booking_total_amount": str(p.booking.total_amount),
        "installment_number": p.installment_number,
        "provider": p.provider,
        "amount_inr": str(p.amount_inr),
        "sender_name": p.sender_name,
        "sender_phone": p.sender_phone,
        "sender_upi_id": p.sender_upi_id,
        "receiver_name": p.receiver_name,
        "receiver_phone": p.receiver_phone,
        "receiver_upi_id": p.receiver_upi_id,
        "utr_number": p.utr_number,
        "proof_image_url": p.proof_image_url,
        "status": p.status,
        "auto_verified": p.status == Payment.Status.VERIFIED and p.verified_by_id is None,
        "receipt_number": p.receipt_number,
        "tourist_note": p.tourist_note,
        "rejection_reason": p.rejection_reason,
        "submitted_at": p.submitted_at.isoformat() if p.submitted_at else None,
        "verified_at": p.verified_at.isoformat() if p.verified_at else None,
    }


def compute_booking_payment_summary(booking: Booking, payments: list[Payment] | None = None) -> dict:
    """
    Computes exact per-booking money breakdown (Total, Verified Paid, Pending Verification,
    Remaining Balance, Submittable Balance) plus Google Pay transfer instructions.
    Handles legacy pre-payment bookings cleanly without requiring a backfill.
    """
    if payments is None:
        payments = list(booking.payments.all())

    total = Decimal(str(booking.total_amount)).quantize(Decimal("0.01"))
    is_legacy_paid = len(payments) == 0 and booking.status in Booking.ACTIVE_REVENUE_STATUSES

    if is_legacy_paid:
        verified_paid = total
        pending_amount = Decimal("0.00")
        rejected_count = 0
        verified_count = 0
        pending_count = 0
        latest_receipt = f"RCPT-LEGACY-{booking.booking_ref}"
    else:
        verified_paid = sum(
            (p.amount_inr for p in payments if p.status == Payment.Status.VERIFIED),
            Decimal("0.00"),
        ).quantize(Decimal("0.01"))
        pending_amount = sum(
            (p.amount_inr for p in payments if p.status == Payment.Status.SUBMITTED),
            Decimal("0.00"),
        ).quantize(Decimal("0.01"))
        verified_count = sum(1 for p in payments if p.status == Payment.Status.VERIFIED)
        pending_count = sum(1 for p in payments if p.status == Payment.Status.SUBMITTED)
        rejected_count = sum(1 for p in payments if p.status == Payment.Status.REJECTED)
        verified_receipts = [
            p.receipt_number
            for p in payments
            if p.status == Payment.Status.VERIFIED and p.receipt_number
        ]
        latest_receipt = verified_receipts[-1] if verified_receipts else None

    remaining_balance = max(total - verified_paid, Decimal("0.00")).quantize(Decimal("0.01"))
    submittable_balance = max(total - verified_paid - pending_amount, Decimal("0.00")).quantize(
        Decimal("0.01")
    )

    if booking.status == Booking.Status.CANCELLED:
        payment_state = "CANCELLED"
    elif remaining_balance == Decimal("0.00"):
        payment_state = "PAID"
    elif pending_amount > Decimal("0.00") and submittable_balance == Decimal("0.00"):
        payment_state = "AWAITING_VERIFICATION"
    elif verified_paid > Decimal("0.00") or pending_amount > Decimal("0.00"):
        payment_state = "PARTIALLY_PAID"
    else:
        payment_state = "UNPAID"

    suggested_installment = min(submittable_balance, UPI_DAILY_CAP_INR).quantize(Decimal("0.01"))
    can_submit_payment = (
        booking.status in PAYABLE_BOOKING_STATUSES
        and submittable_balance > Decimal("0.00")
    )
    agency = booking.agency
    upi_uri = build_upi_uri(
        agency=agency,
        amount_inr=suggested_installment,
        booking_ref=booking.booking_ref,
    )

    return {
        "payment_state": payment_state,
        "can_submit_payment": can_submit_payment,
        "total_amount": str(total),
        "verified_paid_amount": str(verified_paid),
        "pending_verification_amount": str(pending_amount),
        "remaining_balance": str(remaining_balance),
        "submittable_balance": str(submittable_balance),
        "verified_installments": verified_count,
        "pending_installments": pending_count,
        "rejected_installments": rejected_count,
        "total_installments": len(payments),
        "is_legacy_paid": is_legacy_paid,
        "receipt_ready": bool(latest_receipt),
        "latest_receipt_number": latest_receipt,
        "needs_split": submittable_balance > UPI_DAILY_CAP_INR,
        "upi_daily_cap": str(UPI_DAILY_CAP_INR),
        "gpay_instructions": {
            "provider": agency.preferred_payment_provider,
            "receiver_name": agency.effective_upi_name,
            "receiver_phone": agency.effective_gpay_phone,
            "receiver_upi_id": agency.upi_id or "",
            "suggested_amount": str(suggested_installment),
            "upi_uri": upi_uri,
            "has_upi_id": bool((agency.upi_id or "").strip()),
        },
    }


def _next_unique_receipt_number() -> str:
    for _ in range(10):
        candidate = generate_receipt_number()
        if not Payment.objects.filter(receipt_number=candidate).exists():
            return candidate
    raise PaymentServiceError("Could not allocate a unique receipt number.", code="RECEIPT_GEN_FAILED")


@transaction.atomic
def submit_tourist_payment(
    *,
    booking_id: int,
    tourist_user,
    amount_inr,
    sender_phone: str,
    utr_number: str,
    sender_name: str = "",
    sender_upi_id: str = "",
    proof_image_url: str = "",
    tourist_note: str = "",
) -> tuple[Payment, Booking]:
    """
    Records and automatically verifies a tourist's GPay transfer installment
    (full or partial) against a payable booking, stamps an immutable receipt_number,
    deducts from the balance, and confirms the booking on the first payment.
    """
    booking = (
        Booking.objects.select_for_update(of=("self",))
        .select_related("agency", "tourist", "package", "package__destination")
        .filter(pk=booking_id)
        .first()
    )
    if booking is None or booking.tourist_id != tourist_user.id:
        raise PaymentServiceError("Booking not found.", code="NOT_FOUND")

    if booking.status == Booking.Status.CANCELLED:
        raise PaymentServiceError(
            "Cannot submit payment for a cancelled booking.",
            code="BOOKING_CANCELLED",
        )
    if booking.status == Booking.Status.COMPLETED:
        raise PaymentServiceError(
            "This trip is already completed and closed.",
            code="BOOKING_COMPLETED",
        )
    if booking.status not in PAYABLE_BOOKING_STATUSES:
        raise PaymentServiceError(
            "Payments are closed for this booking.",
            code="PAYMENT_CLOSED",
        )

    try:
        amount = Decimal(str(amount_inr)).quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise PaymentServiceError(
            "Enter a valid INR payment amount.",
            code="INVALID_AMOUNT",
        ) from exc

    if amount <= Decimal("0.00"):
        raise PaymentServiceError(
            "Payment amount must be greater than ₹0.",
            code="INVALID_AMOUNT",
        )

    existing_payments = list(
        Payment.objects.filter(booking=booking).order_by("installment_number")
    )
    summary = compute_booking_payment_summary(booking, existing_payments)
    remaining = Decimal(summary["remaining_balance"])
    submittable = Decimal(summary["submittable_balance"])

    if remaining <= Decimal("0.00"):
        raise PaymentServiceError(
            "This booking is already paid in full.",
            code="ALREADY_PAID",
        )
    if submittable <= Decimal("0.00"):
        raise PaymentServiceError(
            "The remaining balance has already been submitted.",
            code="NOTHING_DUE",
        )
    if amount > submittable:
        raise PaymentServiceError(
            f"Amount ₹{amount} exceeds the remaining payable balance of ₹{submittable}.",
            code="OVERPAYMENT",
        )

    cleaned_phone = (sender_phone or "").strip() or (tourist_user.phone or "").strip()
    if not cleaned_phone or len(re.sub(r"\D", "", cleaned_phone)) < 10:
        raise PaymentServiceError(
            "Provide the 10-digit Google Pay mobile number used to send this transfer.",
            code="INVALID_SENDER_PHONE",
        )

    cleaned_utr = re.sub(r"[\s\-]", "", str(utr_number or "").strip())
    if not UTR_REGEX.match(cleaned_utr):
        raise PaymentServiceError(
            "Enter the exact 12-digit UPI Transaction ID (UTR) shown in Google Pay.",
            code="INVALID_UTR",
        )

    cleaned_sender_upi = validate_upi_id(sender_upi_id)
    cleaned_proof = (proof_image_url or "").strip()
    if not cleaned_proof:
        raise PaymentServiceError(
            "Upload your Google Pay payment screenshot before submitting.",
            code="PROOF_REQUIRED",
        )
    if not (cleaned_proof.startswith("https://") or cleaned_proof.startswith("http://")):
        raise PaymentServiceError(
            "Payment proof URL must start with http:// or https://.",
            code="INVALID_PROOF_URL",
        )

    agency = booking.agency
    next_installment = len(existing_payments) + 1
    now = timezone.now()
    receipt_no = _next_unique_receipt_number()

    try:
        with transaction.atomic():
            payment = Payment.objects.create(
                booking=booking,
                agency=agency,
                tourist=tourist_user,
                installment_number=next_installment,
                provider=Payment.Provider.DIRECT_UPI_GPAY,
                amount_inr=amount,
                sender_name=(sender_name or tourist_user.full_name or "").strip()[:150],
                sender_phone=cleaned_phone[:25],
                sender_upi_id=cleaned_sender_upi[:100],
                receiver_name=agency.effective_upi_name[:150],
                receiver_phone=agency.effective_gpay_phone[:25],
                receiver_upi_id=(agency.upi_id or "")[:100],
                utr_number=cleaned_utr,
                proof_image_url=cleaned_proof[:500],
                status=Payment.Status.VERIFIED,
                receipt_number=receipt_no,
                tourist_note=" ".join((tourist_note or "").strip().split())[:280],
                submitted_at=now,
                verified_at=now,
                verified_by=None,
            )
    except IntegrityError as exc:
        raise PaymentServiceError(
            "This 12-digit UPI Transaction ID (UTR) has already been used for another payment.",
            code="DUPLICATE_UTR",
        ) from exc

    # Automatically confirm the booking on the first verified payment
    if booking.status == Booking.Status.PENDING_PAYMENT:
        booking.status = Booking.Status.CONFIRMED
        booking.status_updated_at = now
        booking.status_updated_by = None
        booking.save(
            update_fields=[
                "status",
                "status_updated_at",
                "status_updated_by",
                "updated_at",
            ]
        )

    return payment, booking


@transaction.atomic
def verify_agency_payment(*, payment_id: int, agency_id: int, actor) -> tuple[Payment, Booking]:
    """
    Agency verifies receipt of a submitted GPay transfer in their account.
    Stamps an immutable receipt_number and promotes Booking -> CONFIRMED once fully settled.
    """
    payment = (
        Payment.objects.select_for_update(of=("self",))
        .select_related("booking", "agency", "tourist")
        .filter(pk=payment_id, agency_id=agency_id)
        .first()
    )
    if payment is None:
        raise PaymentServiceError("Payment record not found.", code="NOT_FOUND")

    if payment.status == Payment.Status.VERIFIED:
        raise PaymentServiceError("This payment is already verified.", code="ALREADY_VERIFIED")
    if payment.status != Payment.Status.SUBMITTED:
        raise PaymentServiceError(
            f"Cannot verify a {payment.get_status_display().lower()} payment.",
            code="INVALID_PAYMENT_STATE",
        )

    booking = (
        Booking.objects.select_for_update(of=("self",))
        .select_related("agency", "tourist", "package", "package__destination")
        .get(pk=payment.booking_id)
    )
    if booking.status == Booking.Status.CANCELLED:
        raise PaymentServiceError("Cannot verify payment for a cancelled booking.", code="BOOKING_CANCELLED")

    now = timezone.now()
    payment.status = Payment.Status.VERIFIED
    payment.verified_at = now
    payment.verified_by = actor
    payment.rejection_reason = ""
    payment.receipt_number = _next_unique_receipt_number()
    payment.save(
        update_fields=[
            "status",
            "verified_at",
            "verified_by",
            "rejection_reason",
            "receipt_number",
            "updated_at",
        ]
    )

    # First verified deposit confirms the booking; remaining installments can follow during CONFIRMED/ONGOING
    all_payments = list(Payment.objects.filter(booking=booking))
    verified_total = sum(
        (p.amount_inr for p in all_payments if p.status == Payment.Status.VERIFIED),
        Decimal("0.00"),
    )
    if (
        booking.status == Booking.Status.PENDING_PAYMENT
        and verified_total > Decimal("0.00")
    ):
        booking.status = Booking.Status.CONFIRMED
        booking.status_updated_at = now
        booking.status_updated_by = actor
        booking.save(
            update_fields=["status", "status_updated_at", "status_updated_by", "updated_at"]
        )

    return payment, booking


@transaction.atomic
def reject_agency_payment(
    *, payment_id: int, agency_id: int, actor, reason: str
) -> tuple[Payment, Booking]:
    """
    Reverts a VERIFIED (or legacy SUBMITTED) payment with a mandatory reason,
    voiding its receipt, restoring the remaining balance, and freeing the UTR.
    Demotes CONFIRMED -> PENDING_PAYMENT if verified paid drops to ₹0.
    """
    cleaned_reason = " ".join((reason or "").strip().split())[:280]
    if not cleaned_reason:
        raise PaymentServiceError(
            "Provide a brief reason so the tourist knows why this payment was reverted.",
            code="REASON_REQUIRED",
        )

    payment = (
        Payment.objects.select_for_update(of=("self",))
        .select_related("booking", "agency", "tourist")
        .filter(pk=payment_id, agency_id=agency_id)
        .first()
    )
    if payment is None:
        raise PaymentServiceError("Payment record not found.", code="NOT_FOUND")

    if payment.status not in {Payment.Status.SUBMITTED, Payment.Status.VERIFIED}:
        raise PaymentServiceError(
            f"Only active or verified payments can be reverted (currently {payment.get_status_display().lower()}).",
            code="INVALID_PAYMENT_STATE",
        )

    booking = (
        Booking.objects.select_for_update(of=("self",))
        .select_related("agency", "tourist", "package", "package__destination")
        .get(pk=payment.booking_id)
    )
    if booking.status == Booking.Status.COMPLETED:
        raise PaymentServiceError(
            "Cannot revert a payment after the trip has been marked completed.",
            code="BOOKING_COMPLETED",
        )

    now = timezone.now()
    payment.status = Payment.Status.REJECTED
    payment.receipt_number = None
    payment.rejection_reason = cleaned_reason
    payment.verified_at = now
    payment.verified_by = actor
    payment.save(
        update_fields=[
            "status",
            "receipt_number",
            "rejection_reason",
            "verified_at",
            "verified_by",
            "updated_at",
        ]
    )

    # Recalculate verified total; demote CONFIRMED -> PENDING_PAYMENT if ₹0 remains verified
    remaining_verified = sum(
        (
            p.amount_inr
            for p in Payment.objects.filter(booking=booking, status=Payment.Status.VERIFIED)
        ),
        Decimal("0.00"),
    )
    if (
        booking.status == Booking.Status.CONFIRMED
        and remaining_verified <= Decimal("0.00")
    ):
        booking.status = Booking.Status.PENDING_PAYMENT
        booking.status_updated_at = now
        booking.status_updated_by = actor
        booking.save(
            update_fields=[
                "status",
                "status_updated_at",
                "status_updated_by",
                "updated_at",
            ]
        )

    return payment, booking


def build_booking_receipt(booking: Booking) -> dict:
    """Builds the official printable BharatYatra Payment Receipt payload for a booking."""
    payments = list(booking.payments.all().order_by("installment_number", "created_at"))
    summary = compute_booking_payment_summary(booking, payments)

    if not summary["receipt_ready"]:
        raise PaymentServiceError(
            "Payment receipt is issued once at least one installment is verified by the agency.",
            code="RECEIPT_NOT_READY",
        )

    verified_payments = [p for p in payments if p.status == Payment.Status.VERIFIED]
    issued_at = (
        verified_payments[-1].verified_at.isoformat()
        if verified_payments and verified_payments[-1].verified_at
        else booking.created_at.isoformat()
    )

    return {
        "receipt_number": summary["latest_receipt_number"],
        "issued_at": issued_at,
        "booking_ref": booking.booking_ref,
        "booking_status": booking.status,
        "payment_state": summary["payment_state"],
        "is_legacy_paid": summary["is_legacy_paid"],
        "tourist": {
            "full_name": booking.tourist.full_name,
            "email": booking.tourist.email,
            "phone": booking.tourist.phone,
        },
        "agency": {
            "name": booking.agency_name_snapshot,
            "contact_email": booking.agency.contact_email,
            "phone": booking.agency.phone,
            "gpay_phone": booking.agency.effective_gpay_phone,
            "upi_id": booking.agency.upi_id or "",
        },
        "trip": {
            "package_title": booking.package_title_snapshot,
            "destination_name": booking.destination_name_snapshot,
            "start_date": booking.start_date.isoformat(),
            "end_date": booking.end_date.isoformat(),
            "travel_month": booking.travel_month,
            "days": booking.days_snapshot,
            "nights": booking.nights_snapshot,
            "num_travelers": booking.num_travelers,
            "selected_food": booking.selected_food,
        },
        "money_breakdown": {
            "base_price_per_person": str(booking.base_price_snapshot),
            "food_surcharge_per_person": str(booking.food_surcharge_snapshot),
            "subtotal_amount": str(booking.subtotal_amount),
            "gst_rate_pct": "5.00",
            "tax_amount": str(booking.tax_amount),
            "total_amount": str(booking.total_amount),
            "verified_paid_amount": summary["verified_paid_amount"],
            "pending_verification_amount": summary["pending_verification_amount"],
            "remaining_balance": summary["remaining_balance"],
        },
        "installments": [
            {
                "installment_number": p.installment_number,
                "receipt_number": p.receipt_number,
                "provider": p.get_provider_display(),
                "amount_inr": str(p.amount_inr),
                "utr_number": p.utr_number,
                "sender_name": p.sender_name,
                "sender_phone": p.sender_phone,
                "sender_upi_id": p.sender_upi_id,
                "receiver_name": p.receiver_name,
                "receiver_phone": p.receiver_phone,
                "receiver_upi_id": p.receiver_upi_id,
                "verified_at": p.verified_at.isoformat() if p.verified_at else None,
            }
            for p in verified_payments
        ],
    }
