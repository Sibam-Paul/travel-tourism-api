# apps/payments/views.py
from __future__ import annotations

from decimal import Decimal

from django.db.models import Sum
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAgency, IsTourist
from apps.bookings.models import Booking
from apps.bookings.serializers import AgencyBookingSerializer, TouristBookingSerializer
from apps.catalog.models import Agency
from apps.catalog.views import AdminImageUploadView
from apps.payments.models import Payment
from apps.payments.service import (
    PaymentServiceError,
    build_booking_receipt,
    compute_booking_payment_summary,
    reject_agency_payment,
    serialize_agency_payment_profile,
    serialize_payment,
    submit_tourist_payment,
    validate_gpay_phone,
    validate_razorpay_fields,
    validate_upi_id,
    verify_agency_payment,
)


def _error_response(exc: PaymentServiceError) -> Response:
    http_status = (
        status.HTTP_404_NOT_FOUND
        if exc.code == "NOT_FOUND"
        else status.HTTP_400_BAD_REQUEST
    )
    return Response({"detail": exc.message, "code": exc.code}, status=http_status)


def _get_active_agency(request) -> Agency | None:
    try:
        agency = request.user.agency
    except Agency.DoesNotExist:
        return None
    if not agency.is_active or not request.user.is_active:
        return None
    return agency


class TouristPaymentSubmitView(APIView):
    """POST /api/bookings/<pk>/payments/submit/ — submit full or split GPay UTR transfer."""

    permission_classes = [IsTourist]

    def post(self, request, pk):
        data = request.data or {}
        try:
            payment, booking = submit_tourist_payment(
                booking_id=pk,
                tourist_user=request.user,
                amount_inr=data.get("amount_inr"),
                sender_phone=data.get("sender_phone") or "",
                utr_number=data.get("utr_number") or "",
                sender_name=data.get("sender_name") or "",
                sender_upi_id=data.get("sender_upi_id") or "",
                proof_image_url=data.get("proof_image_url") or "",
                tourist_note=data.get("tourist_note") or "",
            )
        except PaymentServiceError as exc:
            return _error_response(exc)

        booking = (
            Booking.objects.select_related("package", "package__destination", "agency", "tourist")
            .prefetch_related("payments")
            .get(pk=booking.pk)
        )
        summary = compute_booking_payment_summary(booking)
        remaining = Decimal(summary["remaining_balance"])
        detail_msg = (
            f"Payment verified ({payment.receipt_number}). Booking is paid in full!"
            if remaining <= Decimal("0.00")
            else f"Payment verified ({payment.receipt_number}). Remaining balance: ₹{remaining}."
        )
        return Response(
            {
                "detail": detail_msg,
                "payment": serialize_payment(payment),
                "booking": TouristBookingSerializer(booking).data,
            },
            status=status.HTTP_201_CREATED,
        )


class BookingReceiptView(APIView):
    """GET /api/bookings/<pk>/receipt/ — official itemized payment receipt."""

    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        booking = get_object_or_404(
            Booking.objects.select_related("tourist", "agency", "package", "package__destination")
            .prefetch_related("payments"),
            pk=pk,
        )
        user = request.user
        is_owner = booking.tourist_id == user.id
        is_booking_agency = (
            user.role == "AGENCY"
            and hasattr(user, "agency")
            and user.agency.id == booking.agency_id
        )
        is_admin = user.role == "ADMIN"

        if not (is_owner or is_booking_agency or is_admin):
            return Response({"detail": "Receipt not found."}, status=status.HTTP_404_NOT_FOUND)

        try:
            receipt = build_booking_receipt(booking)
        except PaymentServiceError as exc:
            return _error_response(exc)

        return Response(receipt)


class PaymentProofUploadView(AdminImageUploadView):
    """POST /api/payments/upload-proof/ — tourist uploads optional GPay screenshot."""

    permission_classes = [IsTourist]


class AgencyPaymentSettingsView(APIView):
    """GET / PATCH /api/agency/payment-settings/ — manage GPay & Razorpay details."""

    permission_classes = [IsAgency]

    def get(self, request):
        agency = _get_active_agency(request)
        if agency is None:
            return Response(
                {"detail": "Active agency profile required."},
                status=status.HTTP_403_FORBIDDEN,
            )
        return Response(serialize_agency_payment_profile(agency))

    def patch(self, request):
        agency = _get_active_agency(request)
        if agency is None:
            return Response(
                {"detail": "Active agency profile required."},
                status=status.HTTP_403_FORBIDDEN,
            )

        data = request.data or {}
        provider = str(
            data.get("preferred_payment_provider") or agency.preferred_payment_provider
        ).strip().upper()
        if provider not in Agency.PaymentProvider.values:
            return Response(
                {"detail": "Payment provider must be DIRECT_UPI_GPAY or RAZORPAY."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        def _raw_field(key: str, current: str) -> str:
            if key not in data:
                return current
            return str(data[key] or "")

        try:
            gpay_phone = validate_gpay_phone(_raw_field("gpay_phone", agency.gpay_phone))
            upi_id = validate_upi_id(_raw_field("upi_id", agency.upi_id))
            razorpay_account_id, razorpay_key_id = validate_razorpay_fields(
                _raw_field("razorpay_account_id", agency.razorpay_account_id),
                _raw_field("razorpay_key_id", agency.razorpay_key_id),
            )
        except PaymentServiceError as exc:
            return _error_response(exc)

        upi_display_name = _raw_field("upi_display_name", agency.upi_display_name).strip()[:150]

        if not gpay_phone and not upi_id and not agency.phone:
            return Response(
                {"detail": "Provide at least a Google Pay mobile number or UPI ID."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        agency.preferred_payment_provider = provider
        agency.gpay_phone = gpay_phone
        agency.upi_id = upi_id
        agency.upi_display_name = upi_display_name
        agency.razorpay_account_id = razorpay_account_id
        agency.razorpay_key_id = razorpay_key_id
        agency.save(
            update_fields=[
                "preferred_payment_provider",
                "gpay_phone",
                "upi_id",
                "upi_display_name",
                "razorpay_account_id",
                "razorpay_key_id",
            ]
        )
        return Response(serialize_agency_payment_profile(agency))


class AgencyPaymentListView(APIView):
    """GET /api/agency/payments/ — incoming GPay installments & verification ledger."""

    permission_classes = [IsAgency]

    def get(self, request):
        agency = _get_active_agency(request)
        if agency is None:
            return Response(
                {"detail": "Active agency profile required."},
                status=status.HTTP_403_FORBIDDEN,
            )

        base_qs = Payment.objects.filter(agency=agency).select_related(
            "booking", "tourist", "agency"
        )
        filtered_qs = base_qs

        status_filter = request.query_params.get("status", "").strip().upper()
        if status_filter in Payment.Status.values:
            filtered_qs = filtered_qs.filter(status=status_filter)

        booking_id = request.query_params.get("booking_id", "").strip()
        if booking_id.isdigit():
            filtered_qs = filtered_qs.filter(booking_id=int(booking_id))

        filtered_qs = filtered_qs.order_by("-submitted_at", "-created_at")

        awaiting_agg = base_qs.filter(status=Payment.Status.SUBMITTED).aggregate(
            total=Sum("amount_inr")
        )
        verified_agg = base_qs.filter(status=Payment.Status.VERIFIED).aggregate(
            total=Sum("amount_inr")
        )

        awaiting_total = Decimal(str(awaiting_agg["total"] or "0.00")).quantize(
            Decimal("0.01")
        )
        verified_total = Decimal(str(verified_agg["total"] or "0.00")).quantize(
            Decimal("0.01")
        )

        return Response(
            {
                "summary": {
                    "awaiting_verification_count": base_qs.filter(
                        status=Payment.Status.SUBMITTED
                    ).count(),
                    "awaiting_verification_amount": str(awaiting_total),
                    "verified_count": base_qs.filter(status=Payment.Status.VERIFIED).count(),
                    "verified_total_amount": str(verified_total),
                    "rejected_count": base_qs.filter(status=Payment.Status.REJECTED).count(),
                },
                "payments": [serialize_payment(p) for p in filtered_qs],
            }
        )


class AgencyPaymentVerifyView(APIView):
    """PATCH /api/agency/payments/<pk>/verify/ — verify GPay UTR & auto-confirm if fully paid."""

    permission_classes = [IsAgency]

    def patch(self, request, pk):
        agency = _get_active_agency(request)
        if agency is None:
            return Response(
                {"detail": "Active agency profile required."},
                status=status.HTTP_403_FORBIDDEN,
            )

        try:
            payment, booking = verify_agency_payment(
                payment_id=pk,
                agency_id=agency.id,
                actor=request.user,
            )
        except PaymentServiceError as exc:
            return _error_response(exc)

        booking = (
            Booking.objects.select_related("tourist", "package", "agency")
            .prefetch_related("payments")
            .get(pk=booking.pk)
        )
        summary = compute_booking_payment_summary(booking)
        remaining = Decimal(summary["remaining_balance"])
        if remaining <= Decimal("0.00"):
            detail_msg = "Payment verified. Booking is now paid in full and confirmed."
        else:
            detail_msg = (
                f"Payment verified and booking confirmed. "
                f"Remaining due balance: ₹{remaining}."
            )

        return Response(
            {
                "detail": detail_msg,
                "payment": serialize_payment(payment),
                "booking": AgencyBookingSerializer(booking).data,
            }
        )


class AgencyPaymentRejectView(APIView):
    """PATCH /api/agency/payments/<pk>/reject/ — reject UTR with reason so tourist can retry."""

    permission_classes = [IsAgency]

    def patch(self, request, pk):
        agency = _get_active_agency(request)
        if agency is None:
            return Response(
                {"detail": "Active agency profile required."},
                status=status.HTTP_403_FORBIDDEN,
            )

        reason = (request.data or {}).get("reason") or ""
        try:
            payment, booking = reject_agency_payment(
                payment_id=pk,
                agency_id=agency.id,
                actor=request.user,
                reason=reason,
            )
        except PaymentServiceError as exc:
            return _error_response(exc)

        booking = (
            Booking.objects.select_related("tourist", "package", "agency")
            .prefetch_related("payments")
            .get(pk=booking.pk)
        )
        return Response(
            {
                "detail": "Payment reverted. Balance due has been restored and the tourist was notified.",
                "payment": serialize_payment(payment),
                "booking": AgencyBookingSerializer(booking).data,
            }
        )
