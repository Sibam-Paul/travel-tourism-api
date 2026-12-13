# apps/catalog/agency_views.py
from __future__ import annotations

from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAgency
from apps.bookings.models import Booking
from apps.catalog.models import Agency, Destination, TourPackage
from apps.catalog.publish_views import _serialize_package
from apps.catalog.validators import find_timeline_conflict
from apps.catalog.views import AdminImageUploadView

CANONICAL_MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
MONTH_LOOKUP = {m.lower(): m for m in CANONICAL_MONTHS}


class PackagePayloadError(Exception):
    def __init__(self, message: str, *, code: str = "INVALID_PAYLOAD", extra: dict | None = None):
        super().__init__(message)
        self.message = message
        self.code = code
        self.extra = extra or {}


def _get_active_agency(request) -> Agency | None:
    try:
        agency = request.user.agency
    except Agency.DoesNotExist:
        return None
    if not agency.is_active or not request.user.is_active:
        return None
    return agency


def _normalize_months(raw_months) -> list[str]:
    if not isinstance(raw_months, list):
        raise PackagePayloadError("Available months must be a list of month names.")
    seen: set[str] = set()
    normalized: list[str] = []
    for item in raw_months:
        key = str(item or "").strip().lower()
        canonical = MONTH_LOOKUP.get(key)
        if not canonical:
            raise PackagePayloadError(f"Invalid departure month: '{item}'.")
        if canonical not in seen:
            seen.add(canonical)
            normalized.append(canonical)
    if not normalized:
        raise PackagePayloadError("Select at least one available departure month.")
    return normalized


def _normalize_itinerary(raw_days, expected_days: int) -> list[dict]:
    if not isinstance(raw_days, list) or len(raw_days) != expected_days:
        raise PackagePayloadError(
            f"Provide a day-by-day itinerary with exactly {expected_days} day entries."
        )
    cleaned: list[dict] = []
    for idx, row in enumerate(raw_days, start=1):
        if not isinstance(row, dict):
            raise PackagePayloadError(f"Itinerary Day {idx} must be an object.")
        title = str(row.get("title") or "").strip()
        if not title:
            raise PackagePayloadError(f"Itinerary Day {idx} requires a title.")
        raw_places = row.get("places_visited") or []
        if isinstance(raw_places, str):
            places = [p.strip() for p in raw_places.split(",") if p.strip()]
        elif isinstance(raw_places, list):
            places = [str(p).strip() for p in raw_places if str(p).strip()]
        else:
            places = []
        cleaned.append(
            {
                "day": idx,
                "title": title[:160],
                "places_visited": places,
                "inn_name": str(row.get("inn_name") or "").strip()[:160],
                "meals": str(row.get("meals") or "").strip()[:160],
            }
        )
    return cleaned


def _validate_package_fields(
    payload: dict,
    *,
    existing: TourPackage | None = None,
) -> dict:
    """
    Validates create (existing=None) or partial/full edit (existing=TourPackage) payloads.
    Enforces days >= 5, nights == days - 1, positive INR pricing, canonical months,
    and complete day-wise itineraries.
    """
    title = str(payload.get("title", existing.title if existing else "")).strip()
    if not title:
        raise PackagePayloadError("Package title is required.")
    if len(title) > 200:
        raise PackagePayloadError("Package title cannot exceed 200 characters.")

    raw_days = payload.get("days", existing.days if existing else None)
    try:
        days = int(raw_days)
    except (TypeError, ValueError):
        raise PackagePayloadError("Trip duration (days) must be a valid integer.")
    if days < 5 or days > 30:
        raise PackagePayloadError("Tour plans must be between 5 and 30 days.")

    if "nights" in payload and payload["nights"] is not None:
        try:
            nights = int(payload["nights"])
        except (TypeError, ValueError):
            raise PackagePayloadError("Nights must be a valid integer.")
    elif "days" in payload or existing is None:
        nights = days - 1
    else:
        nights = existing.nights

    if nights != days - 1:
        raise PackagePayloadError(f"For a {days}-day trip, nights must be {days - 1}.")

    raw_price = payload.get(
        "base_price_per_person",
        existing.base_price_per_person if existing else None,
    )
    raw_surcharge = payload.get(
        "non_veg_surcharge_per_person",
        existing.non_veg_surcharge_per_person if existing else Decimal("0"),
    )
    try:
        base_price = Decimal(str(raw_price)).quantize(Decimal("0.01"))
        non_veg_surcharge = Decimal(str(raw_surcharge or "0")).quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError, ValueError):
        raise PackagePayloadError("INR prices must be valid numbers.")

    if base_price <= 0:
        raise PackagePayloadError("Base price per person must be greater than ₹0.")
    if non_veg_surcharge < 0:
        raise PackagePayloadError("Non-veg surcharge cannot be negative.")

    food_options = str(
        payload.get("food_options", existing.food_options if existing else "BOTH")
    ).strip().upper()
    if food_options not in TourPackage.FoodOption.values:
        raise PackagePayloadError("Meal option must be VEG, NON_VEG, or BOTH.")
    if food_options == TourPackage.FoodOption.VEG:
        non_veg_surcharge = Decimal("0.00")

    raw_months = payload.get(
        "available_months",
        existing.available_months if existing else [],
    )
    available_months = _normalize_months(raw_months)

    inns_summary = str(
        payload.get("inns_summary", existing.inns_summary if existing else "")
    ).strip()
    if not inns_summary:
        raise PackagePayloadError("Stays / Inns summary is required.")
    if len(inns_summary) > 500:
        raise PackagePayloadError("Stays / Inns summary cannot exceed 500 characters.")

    raw_highlights = payload.get(
        "highlights",
        existing.highlights if existing else [],
    )
    if isinstance(raw_highlights, str):
        highlights = [h.strip() for h in raw_highlights.split("\n") if h.strip()]
    elif isinstance(raw_highlights, list):
        highlights = [str(h).strip() for h in raw_highlights if str(h).strip()]
    else:
        highlights = []

    if "itinerary_days" in payload or existing is None:
        itinerary_days = _normalize_itinerary(payload.get("itinerary_days"), days)
    else:
        itinerary_days = existing.itinerary_days or []
        if "days" in payload and len(itinerary_days) != days:
            raise PackagePayloadError(
                f"When changing duration to {days} days, supply {days} itinerary_days entries."
            )

    image_url = str(
        payload.get("image_url", existing.image_url if existing else "")
    ).strip()
    if image_url and not (image_url.startswith("https://") or image_url.startswith("http://")):
        raise PackagePayloadError("Cover image URL must start with http:// or https://.")
    if len(image_url) > 500:
        raise PackagePayloadError("Cover image URL cannot exceed 500 characters.")

    return {
        "title": title,
        "days": days,
        "nights": nights,
        "base_price_per_person": base_price,
        "food_options": food_options,
        "non_veg_surcharge_per_person": non_veg_surcharge,
        "available_months": available_months,
        "inns_summary": inns_summary,
        "highlights": highlights,
        "itinerary_days": itinerary_days,
        "image_url": image_url,
    }


class AgencyDestinationListView(APIView):
    """
    Lists all Admin-approved active destinations (including newly added places
    with 0 plans yet) so agencies can publish packages into any valid region.
    """

    permission_classes = [IsAgency]

    def get(self, request):
        agency = _get_active_agency(request)
        if agency is None:
            return Response(
                {"detail": "Active agency profile required."},
                status=status.HTTP_403_FORBIDDEN,
            )

        destinations = Destination.objects.filter(is_active=True).order_by("name")
        return Response(
            [
                {
                    "id": d.id,
                    "name": d.name,
                    "slug": d.slug,
                    "state": d.state,
                    "best_season": d.best_season,
                    "image_key": d.image_key or "",
                    "image_url": d.image_url or "",
                }
                for d in destinations
            ]
        )


class AgencyPackageListCreateView(APIView):
    """
    GET  /api/agency/packages/ -> Lists all plans (live & paused) owned by request.user.agency.
    POST /api/agency/packages/ -> Publishes a new tour plan for request.user.agency.
    """

    permission_classes = [IsAgency]

    def get(self, request):
        agency = _get_active_agency(request)
        if agency is None:
            return Response(
                {"detail": "Active agency profile required."},
                status=status.HTTP_403_FORBIDDEN,
            )

        pkgs = list(
            TourPackage.objects.filter(agency=agency)
            .select_related("agency", "agency__owner", "destination")
            .order_by("-is_active", "destination__name", "base_price_per_person")
        )
        pkg_ids = [p.id for p in pkgs]
        counts = dict(
            Booking.objects.filter(package_id__in=pkg_ids)
            .values_list("package_id")
            .annotate(total=Count("id"))
        )
        return Response(
            [_serialize_package(p, bookings_count=counts.get(p.id, 0)) for p in pkgs]
        )

    @transaction.atomic
    def post(self, request):
        agency = _get_active_agency(request)
        if agency is None:
            return Response(
                {"detail": "Active agency profile required."},
                status=status.HTTP_403_FORBIDDEN,
            )

        # Lock agency row to serialize concurrent timeline-conflict checks
        agency = Agency.objects.select_for_update(of=("self",)).select_related("owner").get(pk=agency.pk)

        payload = request.data or {}
        dest_id = payload.get("destination_id")
        if not dest_id:
            return Response(
                {"detail": "Select an approved destination for this plan."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        destination = Destination.objects.filter(pk=dest_id, is_active=True).first()
        if destination is None:
            return Response(
                {"detail": "Selected destination is not active or does not exist."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            fields = _validate_package_fields(payload)
        except PackagePayloadError as exc:
            return Response(
                {"detail": exc.message, "code": exc.code, **exc.extra},
                status=status.HTTP_400_BAD_REQUEST,
            )

        is_active = bool(payload.get("is_active", True))
        if is_active:
            conflict = find_timeline_conflict(
                agency_id=agency.id,
                destination_id=destination.id,
                available_months=fields["available_months"],
            )
            if conflict:
                existing_pkg, overlap = conflict
                return Response(
                    {
                        "detail": (
                            f"Timeline overlap in {destination.name}: '{existing_pkg.title}' "
                            f"already operates in {', '.join(overlap)}. Choose non-overlapping months."
                        ),
                        "code": "TIMELINE_CONFLICT",
                        "conflicting_months": overlap,
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

        pkg = TourPackage.objects.create(
            agency=agency,
            destination=destination,
            is_active=is_active,
            **fields,
        )
        return Response(_serialize_package(pkg, bookings_count=0), status=status.HTTP_201_CREATED)


class AgencyPackageDetailView(APIView):
    """
    GET   /api/agency/packages/<pk>/ -> Fetch single plan owned by agency.
    PATCH /api/agency/packages/<pk>/ -> Edit plan (enforces ownership, booking lock, and timeline conflict).
    """

    permission_classes = [IsAgency]

    def get(self, request, pk):
        agency = _get_active_agency(request)
        if agency is None:
            return Response(
                {"detail": "Active agency profile required."},
                status=status.HTTP_403_FORBIDDEN,
            )
        pkg = get_object_or_404(
            TourPackage.objects.select_related("agency", "agency__owner", "destination"),
            pk=pk,
            agency=agency,
        )
        bookings_count = Booking.objects.filter(package_id=pkg.pk).count()
        return Response(_serialize_package(pkg, bookings_count=bookings_count))

    @transaction.atomic
    def patch(self, request, pk):
        agency = _get_active_agency(request)
        if agency is None:
            return Response(
                {"detail": "Active agency profile required."},
                status=status.HTTP_403_FORBIDDEN,
            )

        agency = Agency.objects.select_for_update(of=("self",)).select_related("owner").get(pk=agency.pk)
        pkg = get_object_or_404(
            TourPackage.objects.select_related("agency", "agency__owner", "destination"),
            pk=pk,
            agency=agency,
        )

        payload = request.data or {}
        bookings_count = Booking.objects.filter(package_id=pkg.pk).count()

        # Resolve optional destination change
        target_destination = pkg.destination
        if "destination_id" in payload and payload["destination_id"] is not None:
            try:
                requested_dest_id = int(payload["destination_id"])
            except (TypeError, ValueError):
                return Response(
                    {"detail": "Invalid destination_id."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if requested_dest_id != pkg.destination_id:
                if bookings_count > 0:
                    return Response(
                        {
                            "detail": (
                                "Cannot change destination on a plan that already has bookings. "
                                "Pause this plan and publish a new one instead."
                            ),
                            "code": "DESTINATION_LOCKED_BY_BOOKINGS",
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                target_destination = Destination.objects.filter(
                    pk=requested_dest_id, is_active=True
                ).first()
                if target_destination is None:
                    return Response(
                        {"detail": "Selected destination is not active or does not exist."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

        try:
            fields = _validate_package_fields(payload, existing=pkg)
        except PackagePayloadError as exc:
            return Response(
                {"detail": exc.message, "code": exc.code, **exc.extra},
                status=status.HTTP_400_BAD_REQUEST,
            )

        target_is_active = (
            bool(payload["is_active"]) if "is_active" in payload else pkg.is_active
        )
        if target_is_active:
            if not target_destination.is_active:
                return Response(
                    {"detail": "Cannot publish a plan under an inactive destination."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            conflict = find_timeline_conflict(
                agency_id=agency.id,
                destination_id=target_destination.id,
                available_months=fields["available_months"],
                exclude_package_id=pkg.pk,
            )
            if conflict:
                existing_pkg, overlap = conflict
                return Response(
                    {
                        "detail": (
                            f"Timeline overlap in {target_destination.name}: '{existing_pkg.title}' "
                            f"already operates in {', '.join(overlap)}."
                        ),
                        "code": "TIMELINE_CONFLICT",
                        "conflicting_months": overlap,
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

        pkg.destination = target_destination
        pkg.is_active = target_is_active
        for attr, val in fields.items():
            setattr(pkg, attr, val)
        pkg.save()

        return Response(_serialize_package(pkg, bookings_count=bookings_count))


class AgencyPackageToggleActiveView(APIView):
    """
    PATCH /api/agency/packages/<pk>/toggle/ -> Pauses or resumes an agency's own tour plan.
    """

    permission_classes = [IsAgency]

    @transaction.atomic
    def patch(self, request, pk):
        agency = _get_active_agency(request)
        if agency is None:
            return Response(
                {"detail": "Active agency profile required."},
                status=status.HTTP_403_FORBIDDEN,
            )

        agency = Agency.objects.select_for_update(of=("self",)).select_related("owner").get(pk=agency.pk)
        pkg = get_object_or_404(
            TourPackage.objects.select_related("agency", "agency__owner", "destination"),
            pk=pk,
            agency=agency,
        )

        if not pkg.is_active:
            if not pkg.destination.is_active:
                return Response(
                    {
                        "detail": f"Cannot resume: destination '{pkg.destination.name}' is currently inactive.",
                        "code": "DESTINATION_INACTIVE",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if pkg.days < 5 or pkg.nights != pkg.days - 1:
                return Response(
                    {
                        "detail": (
                            f"Cannot resume: plan duration ({pkg.days}D/{pkg.nights}N) is invalid. "
                            f"Edit the plan to set nights to {pkg.days - 1} first."
                        ),
                        "code": "INVALID_DURATION",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            conflict = find_timeline_conflict(
                agency_id=agency.id,
                destination_id=pkg.destination_id,
                available_months=pkg.available_months or [],
                exclude_package_id=pkg.pk,
            )
            if conflict:
                existing_pkg, overlap = conflict
                return Response(
                    {
                        "detail": (
                            f"Cannot resume: overlaps with '{existing_pkg.title}' in "
                            f"{', '.join(overlap)}."
                        ),
                        "code": "TIMELINE_CONFLICT",
                        "conflicting_months": overlap,
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

        pkg.is_active = not pkg.is_active
        pkg.save(update_fields=["is_active", "updated_at"])
        bookings_count = Booking.objects.filter(package_id=pkg.pk).count()
        return Response(_serialize_package(pkg, bookings_count=bookings_count))


class AgencyImageUploadView(AdminImageUploadView):
    """Reuses Supabase Storage image upload validation for authenticated active agencies."""

    permission_classes = [IsAgency]

    def post(self, request, *args, **kwargs):
        if _get_active_agency(request) is None:
            return Response(
                {"detail": "Active agency profile required."},
                status=status.HTTP_403_FORBIDDEN,
            )
        return super().post(request, *args, **kwargs)
