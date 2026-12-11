# apps/catalog/views.py
from django.db.models import Count, Min, Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdminRole
from apps.catalog.models import Agency, Destination, TourPackage
from apps.catalog.serializers import (
    AdminAgencyCreateSerializer,
    AdminDestinationSerializer,
    AdminTourPackageSerializer,
    AgencySummarySerializer,
    DestinationListSerializer,
    TourPackageDetailSerializer,
    TourPackageListSerializer,
)
from apps.catalog.storage import upload_destination_image


class DestinationListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = DestinationListSerializer
    pagination_class = None

    def get_queryset(self):
        return Destination.objects.filter(is_active=True).annotate(
            agency_count=Count(
                "agencies", filter=Q(agencies__is_active=True), distinct=True
            ),
            min_price=Min(
                "packages__base_price_per_person",
                filter=Q(packages__is_active=True, packages__agency__is_active=True),
            ),
        )


class DestinationPackagesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, slug):
        destination = get_object_or_404(Destination, slug=slug, is_active=True)

        packages = TourPackage.objects.filter(
            destination=destination,
            is_active=True,
            agency__is_active=True,
        ).select_related("agency", "destination")

        month = request.query_params.get("month", "").strip()
        if month:
            packages = packages.filter(available_months__icontains=f'"{month}"')

        food = request.query_params.get("food", "").strip().upper()
        if food == "VEG":
            packages = packages.filter(food_options__in=["VEG", "BOTH"])
        elif food == "NON_VEG":
            packages = packages.filter(food_options__in=["NON_VEG", "BOTH"])

        min_days = request.query_params.get("min_days", "").strip()
        if min_days.isdigit():
            packages = packages.filter(days__gte=int(min_days))

        sort = request.query_params.get("sort", "price_asc").strip()
        sort_map = {
            "price_asc": "base_price_per_person",
            "price_desc": "-base_price_per_person",
            "rating_desc": "-agency__rating",
            "days_desc": "-days",
        }
        packages = packages.order_by(sort_map.get(sort, "base_price_per_person"))

        dest_data = DestinationListSerializer(destination).data
        dest_data["agency_count"] = packages.values("agency_id").distinct().count()

        return Response(
            {
                "destination": dest_data,
                "packages": TourPackageListSerializer(packages, many=True).data,
            }
        )


class PackageDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = TourPackageDetailSerializer

    def get_queryset(self):
        return TourPackage.objects.filter(
            is_active=True, agency__is_active=True, destination__is_active=True
        ).select_related("agency", "destination")


# --- Admin CMS Views ---


class AdminDestinationListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsAdminRole]
    serializer_class = AdminDestinationSerializer
    pagination_class = None

    def get_queryset(self):
        return Destination.objects.annotate(
            agency_count=Count("agencies", distinct=True)
        ).order_by("-is_active", "name")


class AdminDestinationDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [IsAdminRole]
    serializer_class = AdminDestinationSerializer
    queryset = Destination.objects.all()

    def perform_destroy(self, instance):
        # Soft-archive instead of deleting so historical bookings stay intact
        instance.is_active = False
        instance.save(update_fields=["is_active", "updated_at"])


class AdminImageUploadView(APIView):
    permission_classes = [IsAdminRole]
    parser_classes = [MultiPartParser]

    def post(self, request):
        file_obj = request.FILES.get("file")
        if not file_obj:
            return Response({"file": "No image file provided."}, status=status.HTTP_400_BAD_REQUEST)
        public_url = upload_destination_image(file_obj)
        return Response({"image_url": public_url}, status=status.HTTP_201_CREATED)


class AdminAgencyListCreateView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        agencies = Agency.objects.select_related("destination", "owner").order_by(
            "destination__name", "name"
        )
        data = [
            {
                **AgencySummarySerializer(a).data,
                "destination_id": a.destination_id,
                "destination_name": a.destination.name,
                "login_email": a.owner.email if a.owner else a.contact_email,
                "is_active": a.is_active,
            }
            for a in agencies
        ]
        return Response(data)

    def post(self, request):
        serializer = AdminAgencyCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        agency = serializer.save()
        return Response(
            {
                **AgencySummarySerializer(agency).data,
                "destination_id": agency.destination_id,
                "destination_name": agency.destination.name,
                "login_email": agency.owner.email,
                "is_active": agency.is_active,
            },
            status=status.HTTP_201_CREATED,
        )


class AdminPackageListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsAdminRole]
    serializer_class = AdminTourPackageSerializer
    pagination_class = None

    def get_queryset(self):
        return TourPackage.objects.select_related("agency", "destination").order_by(
            "destination__name", "base_price_per_person"
        )


class AdminPackageDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [IsAdminRole]
    serializer_class = AdminTourPackageSerializer
    queryset = TourPackage.objects.select_related("agency", "destination")

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=["is_active", "updated_at"])