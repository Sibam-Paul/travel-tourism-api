# apps/bookings/views.py
from decimal import Decimal

from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdminRole, IsAgency, IsTourist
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
            .select_related("package", "package__destination", "agency")
            .order_by("-created_at")
        )
        return Response(TouristBookingSerializer(bookings, many=True).data)

    def post(self, request):
        serializer = BookingCreateSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        booking = serializer.save()
        return Response(
            TouristBookingSerializer(booking).data, status=status.HTTP_201_CREATED
        )


class TouristBookingCancelView(APIView):
    permission_classes = [IsTourist]

    def patch(self, request, pk):
        booking = get_object_or_404(Booking, pk=pk, tourist=request.user)
        if booking.status == Booking.Status.COMPLETED:
            return Response(
                {"detail": "Completed trips cannot be cancelled."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if booking.status != Booking.Status.CANCELLED:
            booking.status = Booking.Status.CANCELLED
            booking.save(update_fields=["status", "updated_at"])
        return Response(TouristBookingSerializer(booking).data)


class AgencyDashboardView(APIView):
    """Tenant-isolated KPIs & Passenger Manifest for the authenticated Agency."""

    permission_classes = [IsAgency]

    def get(self, request):
        agency = request.user.agency
        base_qs = Booking.objects.filter(agency=agency).select_related("tourist", "package")

        active_qs = base_qs.exclude(status=Booking.Status.CANCELLED)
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
        if booking_status in {"CONFIRMED", "CANCELLED", "COMPLETED"}:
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

        return Response(
            {
                "agency": {
                    "id": agency.id,
                    "name": agency.name,
                    "destination_name": destination_label,
                    "rating": str(agency.rating),
                    "contact_email": agency.contact_email,
                    "phone": agency.phone,
                },
                "kpis": {
                    "active_bookings": active_qs.count(),
                    "total_travelers": aggregates["total_travelers"] or 0,
                    "veg_travelers": aggregates["veg_travelers"] or 0,
                    "non_veg_travelers": aggregates["non_veg_travelers"] or 0,
                    "confirmed_revenue": str(aggregates["confirmed_revenue"] or Decimal("0.00")),
                },
                "bookings": AgencyBookingSerializer(filtered_qs, many=True).data,
            }
        )


class AgencyBookingStatusView(APIView):
    permission_classes = [IsAgency]

    def patch(self, request, pk):
        booking = get_object_or_404(Booking, pk=pk, agency=request.user.agency)
        new_status = str(request.data.get("status", "")).upper()
        if new_status not in {Booking.Status.CONFIRMED, Booking.Status.COMPLETED}:
            return Response(
                {"status": "Agencies can only set status to CONFIRMED or COMPLETED."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if booking.status == Booking.Status.CANCELLED:
            return Response(
                {"detail": "Cannot modify a booking cancelled by the tourist."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        booking.status = new_status
        booking.save(update_fields=["status", "updated_at"])
        return Response(AgencyBookingSerializer(booking).data)


class AdminOverviewView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        active_bookings = Booking.objects.exclude(status=Booking.Status.CANCELLED)
        agg = active_bookings.aggregate(
            total_travelers=Sum("num_travelers"),
            gross_revenue=Sum("total_amount"),
        )
        all_bookings = Booking.objects.select_related("tourist", "agency", "package").order_by(
            "-created_at"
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