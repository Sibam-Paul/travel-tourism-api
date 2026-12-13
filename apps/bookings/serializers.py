# apps/bookings/serializers.py
import uuid
from datetime import date

from rest_framework import serializers

from apps.bookings.models import Booking
from apps.bookings.pricing import calculate_booking_price
from apps.catalog.models import TourPackage
from apps.payments.service import compute_booking_payment_summary, serialize_payment


class PricePreviewSerializer(serializers.Serializer):
    num_travelers = serializers.IntegerField(min_value=1, max_value=12)
    selected_food = serializers.ChoiceField(choices=Booking.FoodChoice.choices)


class BookingCreateSerializer(serializers.Serializer):
    package_id = serializers.IntegerField()
    start_date = serializers.DateField()
    num_travelers = serializers.IntegerField(min_value=1, max_value=12)
    selected_food = serializers.ChoiceField(choices=Booking.FoodChoice.choices)
    special_requests = serializers.CharField(required=False, allow_blank=True, default="")
    idempotency_key = serializers.UUIDField(required=False)

    def validate(self, attrs):
        try:
            package = TourPackage.objects.select_related("agency", "destination").get(
                pk=attrs["package_id"],
                is_active=True,
                agency__is_active=True,
                destination__is_active=True,
            )
        except TourPackage.DoesNotExist as exc:
            raise serializers.ValidationError({"package_id": "Selected tour package is unavailable."}) from exc

        start_dt = attrs["start_date"]
        if start_dt < date.today():
            raise serializers.ValidationError({"start_date": "Start date cannot be in the past."})

        travel_month = start_dt.strftime("%B")
        if travel_month not in package.available_months:
            raise serializers.ValidationError(
                {
                    "start_date": f"This package does not operate in {travel_month}. "
                    f"Available months: {', '.join(package.available_months)}."
                }
            )

        selected_food = attrs["selected_food"]
        if package.food_options == TourPackage.FoodOption.VEG and selected_food != "VEG":
            raise serializers.ValidationError(
                {"selected_food": "This agency only offers Pure Veg meals for this package."}
            )
        if package.food_options == TourPackage.FoodOption.NON_VEG and selected_food != "NON_VEG":
            raise serializers.ValidationError(
                {"selected_food": "This agency only offers Non-Veg meals for this package."}
            )

        attrs["package"] = package
        attrs["travel_month"] = travel_month
        return attrs

    def create(self, validated_data):
        tourist = self.context["request"].user
        package = validated_data["package"]
        idem_key = validated_data.get("idempotency_key") or uuid.uuid4()

        # Idempotent retry guard: return existing booking if double-submitted
        existing = Booking.objects.filter(tourist=tourist, idempotency_key=idem_key).first()
        if existing:
            return existing

        breakdown = calculate_booking_price(
            base_price_per_person=package.base_price_per_person,
            num_travelers=validated_data["num_travelers"],
            selected_food=validated_data["selected_food"],
            non_veg_surcharge_per_person=package.non_veg_surcharge_per_person,
        )

        return Booking.objects.create(
            tourist=tourist,
            package=package,
            agency=package.agency,
            idempotency_key=idem_key,
            start_date=validated_data["start_date"],
            travel_month=validated_data["travel_month"],
            num_travelers=validated_data["num_travelers"],
            selected_food=validated_data["selected_food"],
            special_requests=validated_data.get("special_requests", "").strip(),
            package_title_snapshot=package.title,
            destination_name_snapshot=package.destination.name,
            agency_name_snapshot=package.agency.name,
            days_snapshot=package.days,
            nights_snapshot=package.nights,
            base_price_snapshot=breakdown.base_price_per_person,
            food_surcharge_snapshot=breakdown.food_surcharge_per_person,
            subtotal_amount=breakdown.subtotal_amount,
            tax_amount=breakdown.tax_amount,
            total_amount=breakdown.total_amount,
            status=Booking.Status.PENDING_PAYMENT,
        )


LIFECYCLE_READ_FIELDS = (
    "trip_phase",
    "end_date",
    "checkin_opens_on",
    "days_until_departure",
    "current_trip_day",
    "is_departure_due",
    "can_start_trip",
    "can_complete_trip",
    "is_early_completion",
    "can_cancel",
    "trip_started_at",
    "trip_completed_at",
    "trip_status_note",
    "status_updated_at",
)


class TouristBookingSerializer(serializers.ModelSerializer):
    agency_email = serializers.EmailField(source="agency.contact_email", read_only=True)
    agency_phone = serializers.CharField(source="agency.phone", read_only=True)
    destination_slug = serializers.CharField(source="package.destination.slug", read_only=True)
    inns_summary = serializers.CharField(source="package.inns_summary", read_only=True)
    itinerary_days = serializers.JSONField(source="package.itinerary_days", read_only=True)
    trip_phase = serializers.CharField(read_only=True)
    end_date = serializers.DateField(read_only=True)
    checkin_opens_on = serializers.DateField(read_only=True)
    days_until_departure = serializers.IntegerField(read_only=True)
    current_trip_day = serializers.IntegerField(read_only=True, allow_null=True)
    is_departure_due = serializers.BooleanField(read_only=True)
    can_start_trip = serializers.BooleanField(read_only=True)
    can_complete_trip = serializers.BooleanField(read_only=True)
    is_early_completion = serializers.BooleanField(read_only=True)
    can_cancel = serializers.BooleanField(read_only=True)
    payment_summary = serializers.SerializerMethodField()
    payments = serializers.SerializerMethodField()

    def get_payment_summary(self, obj):
        return compute_booking_payment_summary(obj)

    def get_payments(self, obj):
        return [serialize_payment(p) for p in obj.payments.all()]

    class Meta:
        model = Booking
        fields = [
            "id",
            "booking_ref",
            "package_id",
            "package_title_snapshot",
            "destination_name_snapshot",
            "destination_slug",
            "agency_name_snapshot",
            "agency_email",
            "agency_phone",
            "days_snapshot",
            "nights_snapshot",
            "start_date",
            "travel_month",
            "num_travelers",
            "selected_food",
            "base_price_snapshot",
            "food_surcharge_snapshot",
            "subtotal_amount",
            "tax_amount",
            "total_amount",
            "special_requests",
            "inns_summary",
            "itinerary_days",
            "status",
            "created_at",
            *LIFECYCLE_READ_FIELDS,
            "payment_summary",
            "payments",
        ]


class AgencyBookingSerializer(serializers.ModelSerializer):
    tourist_name = serializers.CharField(source="tourist.full_name", read_only=True)
    tourist_email = serializers.EmailField(source="tourist.email", read_only=True)
    tourist_phone = serializers.CharField(source="tourist.phone", read_only=True)
    trip_phase = serializers.CharField(read_only=True)
    end_date = serializers.DateField(read_only=True)
    checkin_opens_on = serializers.DateField(read_only=True)
    days_until_departure = serializers.IntegerField(read_only=True)
    current_trip_day = serializers.IntegerField(read_only=True, allow_null=True)
    is_departure_due = serializers.BooleanField(read_only=True)
    can_start_trip = serializers.BooleanField(read_only=True)
    can_complete_trip = serializers.BooleanField(read_only=True)
    is_early_completion = serializers.BooleanField(read_only=True)
    can_cancel = serializers.BooleanField(read_only=True)
    payment_summary = serializers.SerializerMethodField()
    payments = serializers.SerializerMethodField()

    def get_payment_summary(self, obj):
        return compute_booking_payment_summary(obj)

    def get_payments(self, obj):
        return [serialize_payment(p) for p in obj.payments.all()]

    class Meta:
        model = Booking
        fields = [
            "id",
            "booking_ref",
            "tourist_name",
            "tourist_email",
            "tourist_phone",
            "package_title_snapshot",
            "days_snapshot",
            "nights_snapshot",
            "start_date",
            "travel_month",
            "num_travelers",
            "selected_food",
            "base_price_snapshot",
            "food_surcharge_snapshot",
            "subtotal_amount",
            "tax_amount",
            "total_amount",
            "special_requests",
            "status",
            "created_at",
            *LIFECYCLE_READ_FIELDS,
            "payment_summary",
            "payments",
        ]


class AdminBookingSerializer(AgencyBookingSerializer):
    destination_name = serializers.CharField(source="destination_name_snapshot", read_only=True)
    agency_name = serializers.CharField(source="agency_name_snapshot", read_only=True)

    class Meta(AgencyBookingSerializer.Meta):
        fields = AgencyBookingSerializer.Meta.fields + ["destination_name", "agency_name"]