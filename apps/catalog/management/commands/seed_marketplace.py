# apps/catalog/management/commands/seed_marketplace.py
import os
import uuid
from datetime import date
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils.text import slugify

from apps.accounts.models import User
from apps.bookings.models import Booking
from apps.bookings.pricing import calculate_booking_price
from apps.catalog.models import Agency, Destination, TourPackage
from apps.catalog.seed_data import DESTINATIONS_SEED, PACKAGE_TIERS, build_itinerary


class Command(BaseCommand):
    help = "Idempotently seed Admin, 10 destinations, 50 regional agencies, packages, and sample bookings."

    @transaction.atomic
    def handle(self, *args, **options):
        admin_email = os.getenv("ADMIN_EMAIL", "admin@bharatyatra.in").lower()
        admin_password = os.getenv("ADMIN_PASSWORD", "Admin@ChangeMe2026!")
        agency_password = os.getenv("DEMO_AGENCY_PASSWORD", "Agency@Demo2026!")
        tourist_email = os.getenv("DEMO_TOURIST_EMAIL", "tourist@bharatyatra.in").lower()
        tourist_password = os.getenv("DEMO_TOURIST_PASSWORD", "Tourist@Demo2026!")

        # 1. Seed Platform Admin
        admin_user, created = User.objects.update_or_create(
            email=admin_email,
            defaults={
                "full_name": "Platform Admin",
                "phone": "+91-98000-00001",
                "role": User.Role.ADMIN,
                "is_staff": True,
                "is_superuser": True,
            },
        )
        if created or not admin_user.has_usable_password():
            admin_user.set_password(admin_password)
            admin_user.save(update_fields=["password"])

        # 2. Seed Demo Tourist
        tourist_user, created = User.objects.update_or_create(
            email=tourist_email,
            defaults={
                "full_name": "Aarav Sharma",
                "phone": "+91-98300-44556",
                "role": User.Role.TOURIST,
            },
        )
        if created or not tourist_user.has_usable_password():
            tourist_user.set_password(tourist_password)
            tourist_user.save(update_fields=["password"])

        dest_count = 0
        agency_count = 0
        package_count = 0
        sample_packages = {}

        # 3. Seed 10 Destinations × 5 Agencies × 5 Packages
        for d_data in DESTINATIONS_SEED:
            destination, _ = Destination.objects.update_or_create(
                slug=d_data["slug"],
                defaults={
                    "name": d_data["name"],
                    "state": d_data["state"],
                    "tagline": d_data["tagline"],
                    "description": f"Discover {d_data['name']} in {d_data['state']} with curated multi-day itineraries from five verified regional travel agencies.",
                    "best_season": d_data["best_season"],
                    "image_key": d_data["slug"],
                    "is_active": True,
                },
            )
            dest_count += 1

            for idx, (agency_name, agency_email, agency_phone) in enumerate(d_data["agencies"]):
                tier_suffix, days, nights, multiplier, food_opt, nv_extra, rating, years, months = (
                    PACKAGE_TIERS[idx]
                )

                agency_user, user_created = User.objects.update_or_create(
                    email=agency_email.lower(),
                    defaults={
                        "full_name": f"{agency_name} Desk",
                        "phone": agency_phone,
                        "role": User.Role.AGENCY,
                    },
                )
                if user_created or not agency_user.has_usable_password():
                    agency_user.set_password(agency_password)
                    agency_user.save(update_fields=["password"])

                agency, _ = Agency.objects.update_or_create(
                    slug=slugify(agency_name),
                    defaults={
                        "destination": destination,
                        "owner": agency_user,
                        "name": agency_name,
                        "rating": Decimal(str(rating)),
                        "contact_email": agency_email.lower(),
                        "phone": agency_phone,
                        "years_operating": years,
                        "is_active": True,
                    },
                )
                agency_count += 1

                # Round to nearest ₹500 for clean marketplace pricing
                raw_price = int(round((d_data["base_signature_price"] * multiplier) / 500.0) * 500)
                pkg_title = f"{d_data['name']} {tier_suffix}"

                package, _ = TourPackage.objects.update_or_create(
                    agency=agency,
                    destination=destination,
                    title=pkg_title,
                    defaults={
                        "days": days,
                        "nights": nights,
                        "base_price_per_person": Decimal(raw_price),
                        "food_options": food_opt,
                        "non_veg_surcharge_per_person": Decimal(nv_extra),
                        "available_months": months,
                        "inns_summary": " • ".join(d_data["inns"]),
                        "highlights": d_data["spots"][:4],
                        "itinerary_days": build_itinerary(d_data["spots"], d_data["inns"], days, food_opt),
                        "is_active": True,
                    },
                )
                package_count += 1

                # Keep references for deterministic sample bookings
                if d_data["slug"] == "kashmir" and idx == 2:
                    sample_packages["kashmir_sig"] = package
                elif d_data["slug"] == "goa" and idx == 1:
                    sample_packages["goa_classic"] = package

        # 4. Seed 2 deterministic sample bookings so Agency & Tourist dashboards show live data immediately
        samples = [
            ("kashmir_sig", date(2026, 12, 20), 2, "NON_VEG", "Window seats for Gulmarg transfer please."),
            ("goa_classic", date(2026, 12, 26), 3, "VEG", "Early check-in if possible."),
        ]
        for key, start_dt, travelers, food_choice, note in samples:
            pkg = sample_packages.get(key)
            if not pkg:
                continue
            idem_key = uuid.uuid5(uuid.NAMESPACE_DNS, f"seed-booking-{key}")
            breakdown = calculate_booking_price(
                pkg.base_price_per_person,
                travelers,
                food_choice,
                pkg.non_veg_surcharge_per_person,
            )
            Booking.objects.get_or_create(
                tourist=tourist_user,
                idempotency_key=idem_key,
                defaults={
                    "package": pkg,
                    "agency": pkg.agency,
                    "start_date": start_dt,
                    "travel_month": start_dt.strftime("%B"),
                    "num_travelers": travelers,
                    "selected_food": food_choice,
                    "special_requests": note,
                    "package_title_snapshot": pkg.title,
                    "destination_name_snapshot": pkg.destination.name,
                    "agency_name_snapshot": pkg.agency.name,
                    "days_snapshot": pkg.days,
                    "nights_snapshot": pkg.nights,
                    "base_price_snapshot": breakdown.base_price_per_person,
                    "food_surcharge_snapshot": breakdown.food_surcharge_per_person,
                    "subtotal_amount": breakdown.subtotal_amount,
                    "tax_amount": breakdown.tax_amount,
                    "total_amount": breakdown.total_amount,
                    "status": Booking.Status.CONFIRMED,
                },
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seed complete: {dest_count} destinations, {agency_count} agencies, {package_count} packages."
            )
        )