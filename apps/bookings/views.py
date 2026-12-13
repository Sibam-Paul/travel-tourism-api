# apps/bookings/views.py
from decimal import Decimal

from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdminRole, IsAgency, IsTourist
from apps.bookings.lifecycle import (
    BookingLifecycleError,
    cancel_booking_by_tourist,
    transition_booking_status,
)
from apps.bookings.models import Booking
from apps.bookings.pricing import calculate_booking_price
from apps.bookings.serializers import (
    AdminBookingSerializer,
    AgencyBookingSerializer,
    BookingCreateSerializer,
    PricePreviewSerializer,
    TouristBookingSerializer,
)
from apps.catalog.models import Agency, Destination, TourPackage
from apps.payments.models import Payment
from apps.payments.service import (
    compute_booking_payment_summary,
    serialize_agency_payment_profile,
)


class PackagePricePreviewView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        package = get_object_or_404(TourPackage, pk=pk, is_active=True)
        serializer = PricePreviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        selected_food = serializer.validated_data["selected_food"]
        if package.food_options == TourPackage.FoodOption.VEG and selected_food != "VEG":
            return Response(
                {"selected_food": "This package only supports Pure Veg meals."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if package.food_options == TourPackage.FoodOption.NON_VEG and selected_food != "NON_VEG":
            return Response(
                {"selected_food": "This package only supports Non-Veg meals."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        breakdown = calculate_booking_price(
            base_price_per_person=package.base_price_per_person,
            num_travelers=serializer.validated_data["num_travelers"],
            selected_food=selected_food,
            non_veg_surcharge_per_person=package.non_veg_surcharge_per_person,
        )
        return Response(
            {
                "base_price_per_person": str(breakdown.base_price_per_person),
                "food_surcharge_per_person": str(breakdown.food_surcharge_per_person),
                "subtotal_amount": str(breakdown.subtotal_amount),
                "tax_amount": str(breakdown.tax_amount),
                "total_amount": str(breakdown.total_amount),
            }
        )


class TouristBookingListCreateView(APIView):
    permission_classes = [IsTourist]

    def get(self, request):
        bookings = (
            Booking.objects.filter(tourist=request.user)
            .select_related("package", "package__destination", "agency", "tourist")
            .prefetch_related("payments")
            .order_by("-created_at")
        )
        return Response(TouristBookingSerializer(bookings, many=True).data)

    def post(self, request):
        serializer = BookingCreateSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        booking = serializer.save()
        booking = (
            Booking.objects.select_related("package", "package__destination", "agency", "tourist")
            .prefetch_related("payments")
            .get(pk=booking.pk)
        )
        return Response(
            TouristBookingSerializer(booking).data, status=status.HTTP_201_CREATED
        )


class TouristBookingCancelView(APIView):
    permission_classes = [IsTourist]

    def patch(self, request, pk):
        try:
            booking = cancel_booking_by_tourist(booking_id=pk, tourist_user=request.user)
        except BookingLifecycleError as exc:
            http_status = (
                status.HTTP_404_NOT_FOUND
                if exc.code == "NOT_FOUND"
                else status.HTTP_400_BAD_REQUEST
            )
            return Response(
                {"detail": exc.message, "code": exc.code},
                status=http_status,
            )
        booking = (
            Booking.objects.select_related("package", "package__destination", "agency", "tourist")
            .prefetch_related("payments")
            .get(pk=booking.pk)
        )
        return Response(TouristBookingSerializer(booking).data)


class AgencyDashboardView(APIView):
    """Tenant-isolated KPIs & Passenger Manifest for the authenticated Agency."""

    permission_classes = [IsAgency]

    def get(self, request):
        agency = request.user.agency
        base_qs = (
            Booking.objects.filter(agency=agency)
            .select_related("tourist", "package", "agency")
            .prefetch_related("payments")
        )

        active_qs = base_qs.filter(status__in=Booking.ACTIVE_REVENUE_STATUSES)
        aggregates = active_qs.aggregate(
            total_travelers=Sum("num_travelers"),
            veg_travelers=Sum("num_travelers", filter=Q(selected_food="VEG")),
            non_veg_travelers=Sum("num_travelers", filter=Q(selected_food="NON_VEG")),
            confirmed_revenue=Sum("total_amount"),
        )

        # Apply optional table filters
        filtered_qs = base_qs
        month = request.query_params.get("month", "").strip()
        if month:
            filtered_qs = filtered_qs.filter(travel_month__iexact=month)

        booking_status = request.query_params.get("status", "").strip().upper()
        if booking_status == "WILL_BEGIN":
            booking_status = Booking.Status.CONFIRMED
        if booking_status in Booking.Status.values:
            filtered_qs = filtered_qs.filter(status=booking_status)

        search = request.query_params.get("search", "").strip()
        if search:
            filtered_qs = filtered_qs.filter(
                Q(booking_ref__icontains=search)
                | Q(tourist__full_name__icontains=search)
                | Q(tourist__email__icontains=search)
                | Q(tourist__phone__icontains=search)
            )

        destination_label = ", ".join(
            sorted(
                set(
                    agency.packages.filter(is_active=True).values_list(
                        "destination__name", flat=True
                    )
                )
            )
        ) or (agency.destination.name if agency.destination_id else "Multi-Destination")

        pending_payments_qs = Payment.objects.filter(
            agency=agency, status=Payment.Status.SUBMITTED
        )
        pending_payments_total = Decimal(
            str(pending_payments_qs.aggregate(total=Sum("amount_inr"))["total"] or "0.00")
        ).quantize(Decimal("0.01"))

        active_bookings_list = list(active_qs)
        collected_revenue = Decimal("0.00")
        pending_dues_amount = Decimal("0.00")
        for active_b in active_bookings_list:
            ps = compute_booking_payment_summary(active_b)
            collected_revenue += Decimal(ps["verified_paid_amount"])
            pending_dues_amount += Decimal(ps["remaining_balance"])

        return Response(
            {
                "agency": {
                    "id": agency.id,
                    "name": agency.name,
                    "destination_name": destination_label,
                    "rating": str(agency.rating),
                    "contact_email": agency.contact_email,
                    "phone": agency.phone,
                    "payment_profile": serialize_agency_payment_profile(agency),
                },
                "kpis": {
                    "active_bookings": len(active_bookings_list),
                    "upcoming_bookings": base_qs.filter(status=Booking.Status.CONFIRMED).count(),
                    "ongoing_bookings": base_qs.filter(status=Booking.Status.ONGOING).count(),
                    "completed_bookings": base_qs.filter(status=Booking.Status.COMPLETED).count(),
                    "pending_payment_bookings": base_qs.filter(
                        status=Booking.Status.PENDING_PAYMENT
                    ).count(),
                    "awaiting_verification_count": pending_payments_qs.count(),
                    "awaiting_verification_amount": str(pending_payments_total),
                    "total_travelers": aggregates["total_travelers"] or 0,
                    "veg_travelers": aggregates["veg_travelers"] or 0,
                    "non_veg_travelers": aggregates["non_veg_travelers"] or 0,
                    "confirmed_revenue": str(collected_revenue.quantize(Decimal("0.01"))),
                    "pending_dues_amount": str(pending_dues_amount.quantize(Decimal("0.01"))),
                },
                "bookings": AgencyBookingSerializer(filtered_qs, many=True).data,
            }
        )


class AgencyBookingStatusView(APIView):
    permission_classes = [IsAgency]

    def patch(self, request, pk):
        agency = getattr(request.user, "agency", None)
        if agency is None or not getattr(agency, "is_active", True):
            return Response(
                {"detail": "Active agency profile required.", "code": "AGENCY_INACTIVE"},
                status=status.HTTP_403_FORBIDDEN,
            )

        new_status = str(request.data.get("status", "")).strip().upper()
        note = (
            str(request.data["trip_status_note"])
            if "trip_status_note" in request.data and request.data["trip_status_note"] is not None
            else None
        )

        try:
            booking = transition_booking_status(
                booking_id=pk,
                target_status=new_status,
                actor=request.user,
                note=note,
                enforce_agency_id=agency.id,
            )
        except BookingLifecycleError as exc:
            http_status = (
                status.HTTP_404_NOT_FOUND
                if exc.code == "NOT_FOUND"
                else status.HTTP_400_BAD_REQUEST
            )
            return Response(
                {"detail": exc.message, "code": exc.code},
                status=http_status,
            )

        booking = (
            Booking.objects.select_related("tourist", "package", "agency")
            .prefetch_related("payments")
            .get(pk=booking.pk)
        )
        return Response(AgencyBookingSerializer(booking).data)


class AdminOverviewView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        active_bookings = Booking.objects.filter(status__in=Booking.ACTIVE_REVENUE_STATUSES)
        agg = active_bookings.aggregate(
            total_travelers=Sum("num_travelers"),
            gross_revenue=Sum("total_amount"),
        )
        all_bookings = (
            Booking.objects.select_related("tourist", "agency", "package")
            .prefetch_related("payments")
            .order_by("-created_at")
        )

        return Response(
            {
                "kpis": {
                    "total_destinations": Destination.objects.count(),
                    "active_destinations": Destination.objects.filter(is_active=True).count(),
                    "total_agencies": Agency.objects.filter(is_active=True).count(),
                    "total_packages": TourPackage.objects.filter(is_active=True).count(),
                    "active_bookings": active_bookings.count(),
                    "total_travelers": agg["total_travelers"] or 0,
                    "gross_revenue": str(agg["gross_revenue"] or Decimal("0.00")),
                },
                "bookings": AdminBookingSerializer(all_bookings, many=True).data,
            }
        )