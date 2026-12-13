# apps/catalog/serializers.py
from decimal import Decimal

from django.db import transaction
from django.utils.text import slugify
from rest_framework import serializers

from apps.accounts.models import User
from apps.catalog.models import Agency, Destination, TourPackage
from apps.catalog.validators import find_timeline_conflict

VALID_MONTHS = {
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
}


class DestinationListSerializer(serializers.ModelSerializer):
    agency_count = serializers.IntegerField(read_only=True, default=0)
    package_count = serializers.IntegerField(read_only=True, default=0)
    min_price = serializers.DecimalField(
        max_digits=10, decimal_places=2, read_only=True, allow_null=True
    )

    class Meta:
        model = Destination
        fields = [
            "id",
            "name",
            "slug",
            "state",
            "tagline",
            "description",
            "best_season",
            "image_key",
            "image_url",
            "is_active",
            "agency_count",
            "package_count",
            "min_price",
            "created_at",
        ]


class AgencySummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Agency
        fields = ["id", "name", "slug", "rating", "contact_email", "phone", "years_operating"]


class TourPackageListSerializer(serializers.ModelSerializer):
    agency = AgencySummarySerializer(read_only=True)
    destination_name = serializers.CharField(source="destination.name", read_only=True)
    destination_slug = serializers.CharField(source="destination.slug", read_only=True)
    destination_state = serializers.CharField(source="destination.state", read_only=True)
    effective_image_url = serializers.SerializerMethodField()

    class Meta:
        model = TourPackage
        fields = [
            "id",
            "title",
            "days",
            "nights",
            "base_price_per_person",
            "food_options",
            "non_veg_surcharge_per_person",
            "available_months",
            "inns_summary",
            "highlights",
            "image_url",
            "effective_image_url",
            "agency",
            "destination_name",
            "destination_slug",
            "destination_state",
            "is_active",
        ]

    def get_effective_image_url(self, obj):
        return (obj.image_url or "").strip() or (obj.destination.image_url or "").strip()


class TourPackageDetailSerializer(TourPackageListSerializer):
    destination = DestinationListSerializer(read_only=True)

    class Meta(TourPackageListSerializer.Meta):
        fields = TourPackageListSerializer.Meta.fields + ["itinerary_days", "destination"]


# --- Admin CMS Serializers ---


class AdminDestinationSerializer(serializers.ModelSerializer):
    agency_count = serializers.IntegerField(read_only=True, default=0)
    package_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Destination
        fields = [
            "id",
            "name",
            "slug",
            "state",
            "tagline",
            "description",
            "best_season",
            "image_key",
            "image_url",
            "is_active",
            "agency_count",
            "package_count",
            "created_at",
        ]
        read_only_fields = ["id", "slug", "created_at"]

    def validate_image_url(self, value):
        if value and not value.startswith("https://"):
            raise serializers.ValidationError("Image URL must start with https://")
        return value

    def create(self, validated_data):
        base_slug = slugify(validated_data["name"])
        slug = base_slug
        counter = 2
        while Destination.objects.filter(slug=slug).exists():
            slug = f"{base_slug}-{counter}"
            counter += 1
        validated_data["slug"] = slug
        return super().create(validated_data)


class AdminAgencyCreateSerializer(serializers.Serializer):
    destination_id = serializers.PrimaryKeyRelatedField(
        queryset=Destination.objects.all(),
        source="destination",
        required=False,
        allow_null=True,
    )
    name = serializers.CharField(max_length=150)
    contact_email = serializers.EmailField()
    phone = serializers.CharField(max_length=25)
    years_operating = serializers.IntegerField(min_value=1, max_value=100, default=5)
    rating = serializers.DecimalField(
        max_digits=3,
        decimal_places=1,
        min_value=Decimal("1.0"),
        max_value=Decimal("5.0"),
        default=Decimal("4.5"),
    )
    password = serializers.CharField(write_only=True, min_length=8)

    def validate_name(self, value):
        if Agency.objects.filter(name__iexact=value.strip()).exists():
            raise serializers.ValidationError("An agency with this name already exists.")
        return value.strip()

    def validate_contact_email(self, value):
        email = value.strip().lower()
        if User.objects.filter(email=email).exists():
            raise serializers.ValidationError("A user account with this email already exists.")
        return email

    @transaction.atomic
    def create(self, validated_data):
        password = validated_data.pop("password")
        email = validated_data["contact_email"]
        name = validated_data["name"]

        user = User.objects.create_user(
            email=email,
            password=password,
            full_name=f"{name} Desk",
            phone=validated_data["phone"],
            role=User.Role.AGENCY,
        )

        base_slug = slugify(name)
        slug = base_slug
        counter = 2
        while Agency.objects.filter(slug=slug).exists():
            slug = f"{base_slug}-{counter}"
            counter += 1

        return Agency.objects.create(
            slug=slug,
            owner=user,
            **validated_data,
        )


class AdminTourPackageSerializer(serializers.ModelSerializer):
    agency_name = serializers.CharField(source="agency.name", read_only=True)
    destination_name = serializers.CharField(source="destination.name", read_only=True)
    destination = serializers.PrimaryKeyRelatedField(
        queryset=Destination.objects.all(), required=False
    )

    class Meta:
        model = TourPackage
        fields = [
            "id",
            "agency",
            "agency_name",
            "destination",
            "destination_name",
            "title",
            "days",
            "nights",
            "base_price_per_person",
            "food_options",
            "non_veg_surcharge_per_person",
            "available_months",
            "inns_summary",
            "highlights",
            "itinerary_days",
            "image_url",
            "is_active",
        ]

    def validate_days(self, value):
        if value < 5:
            raise serializers.ValidationError("Tour packages must be at least 5 days long.")
        return value

    def validate_image_url(self, value):
        if value and not value.startswith("https://"):
            raise serializers.ValidationError("Image URL must start with https://")
        return value

    def validate_available_months(self, value):
        if not isinstance(value, list) or not value:
            raise serializers.ValidationError("Select at least one available travel month.")
        invalid = [m for m in value if m not in VALID_MONTHS]
        if invalid:
            raise serializers.ValidationError(f"Invalid month(s): {', '.join(invalid)}")
        return value

    def validate_itinerary_days(self, value):
        if not isinstance(value, list) or not value:
            raise serializers.ValidationError("Provide at least one day in the itinerary.")
        for idx, item in enumerate(value, start=1):
            if not isinstance(item, dict) or not item.get("title") or not item.get("inn_name"):
                raise serializers.ValidationError(
                    f"Itinerary item #{idx} must include 'title' and 'inn_name'."
                )
        return value

    def validate(self, attrs):
        days = attrs.get("days", getattr(self.instance, "days", None))
        nights = attrs.get("nights", getattr(self.instance, "nights", None))
        if days is not None and nights is not None and nights != days - 1:
            raise serializers.ValidationError(
                {"nights": f"For a {days}-day trip, nights must be {days - 1}."}
            )

        agency = attrs.get("agency", getattr(self.instance, "agency", None))
        destination = attrs.get(
            "destination",
            getattr(self.instance, "destination", None)
            or (agency.destination if agency else None),
        )
        months = attrs.get("available_months", getattr(self.instance, "available_months", []))
        is_active = attrs.get("is_active", getattr(self.instance, "is_active", True))

        if is_active and agency and destination and months:
            conflict = find_timeline_conflict(
                agency_id=agency.id,
                destination_id=destination.id,
                available_months=months,
                exclude_package_id=self.instance.pk if self.instance else None,
            )
            if conflict:
                existing_pkg, overlap = conflict
                raise serializers.ValidationError(
                    {
                        "available_months": (
                            f"{agency.name} already runs '{existing_pkg.title}' in "
                            f"{destination.name} during {', '.join(overlap)}."
                        )
                    }
                )
        return attrs

    def create(self, validated_data):
        if not validated_data.get("destination"):
            agency_dest = validated_data["agency"].destination
            if not agency_dest:
                raise serializers.ValidationError(
                    {"destination": "Destination is required for multi-destination agencies."}
                )
            validated_data["destination"] = agency_dest
        return super().create(validated_data)