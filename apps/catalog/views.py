# apps/catalog/views.py
from decimal import Decimal, InvalidOperation

from django.db.models import Count, F, Min, Q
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


def _active_package_filter(prefix: str = "") -> Q:
    """Packages that are active and owned by an active agency + active user account."""
    return Q(
        **{
            f"{prefix}is_active": True,
            f"{prefix}agency__is_active": True,
        }
    ) & (
        Q(**{f"{prefix}agency__owner__isnull": True})
        | Q(**{f"{prefix}agency__owner__is_active": True})
    )


VALID_FOOD_FILTERS = {"VEG", "NON_VEG", "BOTH"}

DESTINATION_SORT_MAP = {
    "newest": ("-created_at", "-id"),
    "oldest": ("created_at", "id"),
    "price_asc": (F("min_price").asc(nulls_last=True), "-created_at", "-id"),
    "price_desc": (F("min_price").desc(nulls_last=True), "-created_at", "-id"),
    "name_asc": ("name", "id"),
}

BUDGET_RANGES: dict[str, tuple[Decimal | None, Decimal | None]] = {
    "affordable": (None, Decimal("30000")),
    "mid": (Decimal("30000"), Decimal("45000")),
    "premium": (Decimal("45000"), None),
}


def _parse_decimal(raw: str | None) -> Decimal | None:
    if not raw:
        return None
    try:
        value = Decimal(raw.strip())
        return value if value >= 0 else None
    except (InvalidOperation, ValueError):
        return None


def _build_budget_q(params, prefix: str = "") -> Q:
    """
    Builds a Q filter on base_price_per_person from either a named `budget` tier
    (affordable / mid / premium) or explicit `min_price` / `max_price` query params.
    """
    q = Q()
    field = f"{prefix}base_price_per_person"

    budget = (params.get("budget") or "").strip().lower()
    if budget in BUDGET_RANGES:
        lower, upper = BUDGET_RANGES[budget]
        if lower is not None:
            q &= Q(**{f"{field}__gt": lower})
        if upper is not None:
            q &= Q(**{f"{field}__lte": upper})

    min_price = _parse_decimal(params.get("min_price"))
    max_price = _parse_decimal(params.get("max_price"))
    if min_price is not None:
        q &= Q(**{f"{field}__gte": min_price})
    if max_price is not None:
        q &= Q(**{f"{field}__lte": max_price})

    return q


class DestinationListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = DestinationListSerializer
    pagination_class = None

    def get_queryset(self):
        pkg_filter = _active_package_filter("packages__")

        food = self.request.query_params.get("food", "").strip().upper()
        if food in VALID_FOOD_FILTERS:
            pkg_filter &= Q(packages__food_options=food)

        month = self.request.query_params.get("month", "").strip()
        if month:
            pkg_filter &= Q(packages__available_months__icontains=f'"{month}"')

        budget_q = _build_budget_q(self.request.query_params, prefix="packages__")
        if budget_q:
            pkg_filter &= budget_q

        qs = (
            Destination.objects.filter(is_active=True)
            .annotate(
                agency_count=Count("packages__agency", filter=pkg_filter, distinct=True),
                package_count=Count("packages", filter=pkg_filter, distinct=True),
                min_price=Min("packages__base_price_per_person", filter=pkg_filter),
            )
            .filter(package_count__gt=0)
        )

        search = self.request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(
                Q(name__icontains=search)
                | Q(state__icontains=search)
                | Q(tagline__icontains=search)
            )

        sort_key = self.request.query_params.get("sort", "newest").strip().lower()
        order_fields = DESTINATION_SORT_MAP.get(sort_key, DESTINATION_SORT_MAP["newest"])
        return qs.order_by(*order_fields)

class DestinationPackagesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, slug):
        destination = get_object_or_404(Destination, slug=slug, is_active=True)

        base_packages = TourPackage.objects.filter(
            _active_package_filter(),
            destination=destination,
        ).select_related("agency", "destination")

        packages = base_packages

        month = request.query_params.get("month", "").strip()
        if month:
            packages = packages.filter(available_months__icontains=f'"{month}"')

        food = request.query_params.get("food", "").strip().upper()
        if food in VALID_FOOD_FILTERS:
            packages = packages.filter(food_options=food)

        budget_q = _build_budget_q(request.query_params)
        if budget_q:
            packages = packages.filter(budget_q)

        min_days = request.query_params.get("min_days", "").strip()
        if min_days.isdigit():
            packages = packages.filter(days__gte=int(min_days))

        sort = request.query_params.get("sort", "price_asc").strip()
        sort_map = {
            "price_asc": "base_price_per_person",
            "price_desc": "-base_price_per_person",
            "rating_desc": "-agency__rating",
            "days_asc": "days",
            "days_desc": "-days",
        }
        packages = packages.order_by(sort_map.get(sort, "base_price_per_person"))

        agg = base_packages.aggregate(
            agency_count=Count("agency_id", distinct=True),
            min_price=Min("base_price_per_person"),
        )
        dest_data = DestinationListSerializer(destination).data
        dest_data["agency_count"] = agg["agency_count"] or 0
        dest_data["package_count"] = base_packages.count()
        dest_data["min_price"] = (
            str(agg["min_price"]) if agg["min_price"] is not None else None
        )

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
            _active_package_filter(),
            destination__is_active=True,
        ).select_related("agency", "destination")


# --- Admin CMS Views ---


class AdminDestinationListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsAdminRole]
    serializer_class = AdminDestinationSerializer
    pagination_class = None

    def get_queryset(self):
        pkg_filter = _active_package_filter("packages__")
        return Destination.objects.annotate(
            agency_count=Count("packages__agency", filter=pkg_filter, distinct=True),
            package_count=Count("packages", filter=pkg_filter, distinct=True),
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
        file_obj = request.FILES.get("file") or request.FILES.get("image")
        if not file_obj:
            return Response(
                {"file": "No image file provided."}, status=status.HTTP_400_BAD_REQUEST
            )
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
                "destination_name": a.destination.name if a.destination else None,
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
                "destination_name": agency.destination.name if agency.destination else None,
                "login_email": agency.owner.email if agency.owner else agency.contact_email,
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