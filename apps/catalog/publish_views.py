# apps/catalog/publish_views.py
import secrets
from decimal import Decimal, InvalidOperation

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils.text import slugify
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdminRole, IsAgency
from apps.catalog.models import Agency, Destination, TourPackage
from apps.catalog.validators import find_timeline_conflict
from apps.payments.service import (
    PaymentServiceError,
    serialize_agency_payment_profile,
    validate_upi_id,
)

User = get_user_model()


def _generate_temp_password(length: int = 14) -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789!@#$%"
    return "".join(secrets.choice(alphabet) for _ in range(length))


def _unique_slug(model_cls, text: str) -> str:
    base = slugify(text) or "item"
    candidate = base
    n = 2
    while model_cls.objects.filter(slug=candidate).exists():
        candidate = f"{base}-{n}"
        n += 1
    return candidate


def _active_packages_qs():
    return (
        TourPackage.objects.filter(
            is_active=True,
            agency__is_active=True,
            destination__is_active=True,
        )
        .filter(Q(agency__owner__isnull=True) | Q(agency__owner__is_active=True))
        .select_related("agency", "agency__owner", "destination")
    )


def _serialize_destination(
    dest: Destination,
    *,
    agency_count: int = 0,
    package_count: int = 0,
    min_price=None,
) -> dict:
    return {
        "id": dest.id,
        "name": dest.name,
        "slug": dest.slug,
        "state": dest.state,
        "tagline": dest.tagline,
        "description": dest.description,
        "best_season": dest.best_season,
        "image_key": dest.image_key or "",
        "image_url": dest.image_url or "",
        "is_active": dest.is_active,
        "agency_count": agency_count,
        "package_count": package_count,
        "min_price": str(min_price) if min_price is not None else None,
    }


def _serialize_agency(
    ag: Agency,
    *,
    packages_count: int = 0,
    destination_name: str | None = None,
) -> dict:
    owner = ag.owner
    resolved_dest = destination_name or (ag.destination.name if ag.destination_id else None)
    return {
        "id": ag.id,
        "name": ag.name,
        "slug": ag.slug,
        "contact_email": owner.email if owner else ag.contact_email,
        "phone": ag.phone,
        "years_operating": ag.years_operating,
        "rating": str(ag.rating),
        "is_active": ag.is_active and (owner.is_active if owner else True),
        "destination_name": resolved_dest,
        "packages_count": packages_count,
        **serialize_agency_payment_profile(ag),
    }


def _serialize_package(pkg: TourPackage, *, bookings_count: int | None = None) -> dict:
    dest = pkg.destination
    ag = pkg.agency
    pkg_img = (pkg.image_url or "").strip()
    dest_img = (dest.image_url or "").strip() if dest else ""
    data = {
        "id": pkg.id,
        "title": pkg.title,
        "days": pkg.days,
        "nights": pkg.nights,
        "base_price_per_person": str(pkg.base_price_per_person),
        "food_options": pkg.food_options,
        "non_veg_surcharge_per_person": str(pkg.non_veg_surcharge_per_person),
        "available_months": pkg.available_months or [],
        "inns_summary": pkg.inns_summary or "",
        "highlights": pkg.highlights or [],
        "itinerary_days": pkg.itinerary_days or [],
        "image_url": pkg_img,
        "effective_image_url": pkg_img or dest_img,
        "is_active": pkg.is_active,
        "destination_id": dest.id,
        "destination_name": dest.name,
        "destination_slug": dest.slug,
        "destination_state": dest.state,
        "destination_image_key": dest.image_key or "",
        "agency": {
            "id": ag.id,
            "name": ag.name,
            "slug": ag.slug,
            "contact_email": ag.owner.email if ag.owner_id else ag.contact_email,
            "phone": ag.phone,
            "years_operating": ag.years_operating,
            "rating": str(ag.rating),
            "destination_name": dest.name,
        },
    }
    if bookings_count is not None:
        data["bookings_count"] = bookings_count
    return data


class PublicPackageListView(APIView):
    """Searchable/filterable directory of all active agency tour plans."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        search = request.query_params.get("search", "").strip()
        destination_slug = request.query_params.get("destination", "").strip()
        food = request.query_params.get("food", "").strip().upper()
        month = request.query_params.get("month", "").strip()

        qs = _active_packages_qs()

        if destination_slug:
            qs = qs.filter(destination__slug__iexact=destination_slug)
        if food in ("VEG", "NON_VEG", "BOTH"):
            qs = qs.filter(food_options=food)
        if month:
            qs = qs.filter(available_months__icontains=f'"{month}"')
        if search:
            qs = qs.filter(
                Q(title__icontains=search)
                | Q(destination__name__icontains=search)
                | Q(destination__state__icontains=search)
                | Q(agency__name__icontains=search)
                | Q(inns_summary__icontains=search)
            )

        qs = qs.order_by("base_price_per_person", "days")
        return Response([_serialize_package(p) for p in qs])


class AgencyMyPackagesView(APIView):
    """All tour plans (active or paused) operated by the currently logged-in agency."""

    permission_classes = [IsAgency]

    def get(self, request):
        try:
            agency = request.user.agency
        except Agency.DoesNotExist:
            return Response([])

        pkgs = (
            TourPackage.objects.filter(agency=agency)
            .select_related("agency", "agency__owner", "destination")
            .order_by("-is_active", "destination__name", "base_price_per_person")
        )
        return Response([_serialize_package(p) for p in pkgs])


class AdminCatalogSummaryView(APIView):
    """Single lightweight fetch for Admin /admin/catalog."""

    permission_classes = [IsAdminRole]

    def get(self, request):
        all_pkgs = list(
            TourPackage.objects.select_related("agency", "agency__owner", "destination").order_by(
                "-is_active", "destination__name", "base_price_per_person"
            )
        )

        dest_stats: dict[int, dict] = {}
        agency_pkg_counts: dict[int, int] = {}
        agency_dest_names: dict[int, set[str]] = {}

        for pkg in all_pkgs:
            agency_pkg_counts[pkg.agency_id] = agency_pkg_counts.get(pkg.agency_id, 0) + 1
            if pkg.is_active and pkg.destination_id:
                agency_dest_names.setdefault(pkg.agency_id, set()).add(pkg.destination.name)
            owner_ok = pkg.agency.owner.is_active if pkg.agency.owner_id else True
            if pkg.is_active and pkg.agency.is_active and owner_ok:
                b = dest_stats.setdefault(
                    pkg.destination_id,
                    {"agency_ids": set(), "package_count": 0, "min_price": None},
                )
                b["agency_ids"].add(pkg.agency_id)
                b["package_count"] += 1
                price = Decimal(str(pkg.base_price_per_person))
                if b["min_price"] is None or price < b["min_price"]:
                    b["min_price"] = price

        destinations = [
            _serialize_destination(
                d,
                agency_count=len(dest_stats.get(d.id, {}).get("agency_ids", set())),
                package_count=dest_stats.get(d.id, {}).get("package_count", 0),
                min_price=dest_stats.get(d.id, {}).get("min_price"),
            )
            for d in Destination.objects.all().order_by("-is_active", "name")
        ]

        agencies = [
            _serialize_agency(
                ag,
                packages_count=agency_pkg_counts.get(ag.id, 0),
                destination_name=", ".join(sorted(agency_dest_names.get(ag.id, set()))) or None,
            )
            for ag in Agency.objects.select_related("destination", "owner").order_by(
                "-is_active", "name"
            )
        ]

        return Response(
            {
                "destinations": destinations,
                "agencies": agencies,
                "packages": [_serialize_package(p) for p in all_pkgs],
            }
        )


class AdminCatalogPublishView(APIView):
    """
    Atomic single-page listing composer:
    1. Reuse existing Destination OR create a new canonical Destination (duplicate-safe).
    2. Reuse existing Agency OR register a new Agency user + profile (auto-generates temp password if omitted).
    3. Create a distinct TourPackage linked to both (enforcing days >= 5 and nights == days - 1).
    """

    permission_classes = [IsAdminRole]

    @transaction.atomic
    def post(self, request):
        payload = request.data or {}
        dest_data = payload.get("destination") or {}
        agency_data = payload.get("agency") or {}
        pkg_data = payload.get("package") or {}

        # --- 1. Resolve or create canonical Destination ---
        if dest_data.get("id"):
            destination = get_object_or_404(Destination, pk=dest_data["id"])
        else:
            name = (dest_data.get("name") or "").strip()
            state = (dest_data.get("state") or "").strip()
            if not name or not state:
                return Response(
                    {"detail": "Destination name and state are required when creating a new place."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            existing_dest = Destination.objects.filter(
                Q(slug=slugify(name)) | Q(name__iexact=name)
            ).first()
            if existing_dest:
                return Response(
                    {
                        "detail": (
                            f"'{existing_dest.name}' already exists. Switch to Existing Destination "
                            f"and select it to attach another agency's plan."
                        ),
                        "existing_destination_id": existing_dest.id,
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            destination = Destination.objects.create(
                name=name,
                slug=_unique_slug(Destination, name),
                state=state,
                tagline=(dest_data.get("tagline") or f"Explore {name}, {state}").strip(),
                description=(dest_data.get("description") or "").strip(),
                best_season=(dest_data.get("best_season") or "October – March").strip(),
                image_key=(dest_data.get("image_key") or slugify(name)).strip(),
                image_url=(dest_data.get("image_url") or "").strip(),
                is_active=True,
            )

        # --- 2. Resolve or register Agency ---
        generated_credentials = None
        if agency_data.get("id"):
            agency = get_object_or_404(Agency.objects.select_related("owner"), pk=agency_data["id"])
        else:
            ag_name = (agency_data.get("name") or "").strip()
            ag_email = (agency_data.get("contact_email") or "").strip().lower()
            ag_phone = (agency_data.get("phone") or "").strip()
            raw_password = (agency_data.get("password") or "").strip() or _generate_temp_password()

            if not ag_name or not ag_email:
                return Response(
                    {"detail": "Agency name and login email are required when registering a new agency."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if len(raw_password) < 8:
                return Response(
                    {"detail": "Agency password must be at least 8 characters."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if Agency.objects.filter(Q(name__iexact=ag_name) | Q(slug=slugify(ag_name))).exists():
                return Response(
                    {"detail": f"An agency named '{ag_name}' already exists. Select it under Existing Agency."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if User.objects.filter(email__iexact=ag_email).exists():
                return Response(
                    {"detail": f"Email '{ag_email}' is already registered. Select that existing agency instead."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            try:
                years_op = max(1, int(agency_data.get("years_operating") or 1))
            except (TypeError, ValueError):
                years_op = 1

            pref_provider = str(
                agency_data.get("preferred_payment_provider") or Agency.PaymentProvider.DIRECT_UPI_GPAY
            ).strip().upper()
            if pref_provider not in Agency.PaymentProvider.values:
                transaction.set_rollback(True)
                return Response(
                    {"detail": "Payment provider must be DIRECT_UPI_GPAY or RAZORPAY."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            try:
                ag_upi_id = validate_upi_id(str(agency_data.get("upi_id") or ""))
            except PaymentServiceError as exc:
                transaction.set_rollback(True)
                return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)

            ag_gpay_phone = (agency_data.get("gpay_phone") or ag_phone or "").strip()[:25]
            ag_upi_display_name = (agency_data.get("upi_display_name") or ag_name).strip()[:150]
            ag_rzp_account = (agency_data.get("razorpay_account_id") or "").strip()[:64]
            ag_rzp_key = (agency_data.get("razorpay_key_id") or "").strip()[:64]

            agency_user = User.objects.create_user(
                email=ag_email,
                password=raw_password,
                full_name=ag_name,
                phone=ag_phone,
                role=User.Role.AGENCY,
                is_active=True,
            )

            agency = Agency.objects.create(
                destination=destination,
                owner=agency_user,
                name=ag_name,
                slug=_unique_slug(Agency, ag_name),
                contact_email=ag_email,
                phone=ag_phone or "+91 00000 00000",
                years_operating=years_op,
                preferred_payment_provider=pref_provider,
                gpay_phone=ag_gpay_phone,
                upi_id=ag_upi_id,
                upi_display_name=ag_upi_display_name,
                razorpay_account_id=ag_rzp_account,
                razorpay_key_id=ag_rzp_key,
                is_active=True,
            )
            generated_credentials = {
                "email": ag_email,
                "temporary_password": raw_password,
            }

        # --- 3. Validate & create TourPackage ---
        title = (pkg_data.get("title") or "").strip()
        if not title:
            return Response({"detail": "Package title is required."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            days = int(pkg_data.get("days") or 0)
            nights = int(pkg_data.get("nights") or (days - 1))
            base_price = Decimal(str(pkg_data.get("base_price_per_person") or "0"))
            non_veg_surcharge = Decimal(str(pkg_data.get("non_veg_surcharge_per_person") or "0"))
        except (TypeError, ValueError, InvalidOperation):
            return Response(
                {"detail": "Days, nights, and INR prices must be valid numbers."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if days < 5:
            return Response(
                {"detail": "Tour packages must be at least 5 days (4 nights)."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if nights != days - 1:
            return Response(
                {"detail": f"For a {days}-day trip, nights must be {days - 1}."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if base_price <= 0:
            return Response(
                {"detail": "Base price per person must be greater than 0."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        food_options = (pkg_data.get("food_options") or "BOTH").strip().upper()
        if food_options not in ("VEG", "NON_VEG", "BOTH"):
            return Response(
                {"detail": "Food option must be VEG, NON_VEG, or BOTH."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        available_months = [
            str(m).strip() for m in (pkg_data.get("available_months") or []) if str(m).strip()
        ]
        if not available_months:
            return Response(
                {"detail": "Select at least one available departure month."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        conflict = find_timeline_conflict(
            agency_id=agency.id,
            destination_id=destination.id,
            available_months=available_months,
        )
        if conflict:
            existing_pkg, overlap = conflict
            return Response(
                {
                    "detail": (
                        f"{agency.name} already runs '{existing_pkg.title}' in {destination.name} "
                        f"during {', '.join(overlap)}. Choose non-overlapping months for a second "
                        f"plan in the same destination."
                    ),
                    "conflicting_months": overlap,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        inns_summary = (pkg_data.get("inns_summary") or "").strip()
        if not inns_summary:
            return Response(
                {"detail": "Stays / Inns summary is required so tourists can compare accommodations."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        highlights = [
            str(h).strip() for h in (pkg_data.get("highlights") or []) if str(h).strip()
        ]
        raw_days = pkg_data.get("itinerary_days") or []
        itinerary_days = []
        for idx, row in enumerate(raw_days, start=1):
            places = row.get("places_visited") or []
            if isinstance(places, str):
                places = [p.strip() for p in places.split(",") if p.strip()]
            itinerary_days.append(
                {
                    "day": idx,
                    "title": (row.get("title") or f"Day {idx}").strip(),
                    "places_visited": places,
                    "inn_name": (row.get("inn_name") or "").strip(),
                    "meals": (row.get("meals") or "").strip(),
                }
            )

        package = TourPackage.objects.create(
            agency=agency,
            destination=destination,
            title=title,
            days=days,
            nights=nights,
            base_price_per_person=base_price,
            food_options=food_options,
            non_veg_surcharge_per_person=(
                non_veg_surcharge if food_options != "VEG" else Decimal("0")
            ),
            available_months=available_months,
            inns_summary=inns_summary,
            highlights=highlights,
            itinerary_days=itinerary_days,
            image_url=(pkg_data.get("image_url") or "").strip(),
            is_active=True,
        )

        return Response(
            {
                "detail": f"Published '{package.title}' under {destination.name} ({agency.name}).",
                "destination": _serialize_destination(destination, agency_count=1, package_count=1, min_price=base_price),
                "agency": _serialize_agency(agency, packages_count=1),
                "package": _serialize_package(package),
                "generated_credentials": generated_credentials,
            },
            status=status.HTTP_201_CREATED,
        )


class AdminTogglePackageActiveView(APIView):
    permission_classes = [IsAdminRole]

    def patch(self, request, pk):
        pkg = get_object_or_404(TourPackage, pk=pk)
        if not pkg.is_active:
            conflict = find_timeline_conflict(
                agency_id=pkg.agency_id,
                destination_id=pkg.destination_id,
                available_months=pkg.available_months or [],
                exclude_package_id=pkg.pk,
            )
            if conflict:
                existing_pkg, overlap = conflict
                return Response(
                    {
                        "detail": (
                            f"Cannot reactivate: overlaps with '{existing_pkg.title}' in "
                            f"{', '.join(overlap)}."
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
        pkg.is_active = not pkg.is_active
        pkg.save(update_fields=["is_active", "updated_at"])
        return Response({"id": pkg.id, "is_active": pkg.is_active})


class AdminToggleDestinationActiveView(APIView):
    permission_classes = [IsAdminRole]

    def patch(self, request, pk):
        dest = get_object_or_404(Destination, pk=pk)
        dest.is_active = not dest.is_active
        dest.save(update_fields=["is_active", "updated_at"])
        return Response({"id": dest.id, "is_active": dest.is_active})