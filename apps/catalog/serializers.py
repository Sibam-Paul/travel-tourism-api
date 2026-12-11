# apps/catalog/serializers.py
from django.db import transaction
from django.utils.text import slugify
from rest_framework import serializers

from apps.accounts.models import User
from apps.catalog.models import Agency, Destination, TourPackage

VALID_MONTHS = {
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
}


class DestinationListSerializer(serializers.ModelSerializer):
    agency_count = serializers.IntegerField(read_only=True, default=0)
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
            "min_price",
        ]


class AgencySummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Agency
        fields = ["id", "name", "slug", "rating", "contact_email", "phone", "years_operating"]


class TourPackageListSerializer(serializers.ModelSerializer):
    agency = AgencySummarySerializer(read_only=True)
    destination_name = serializers.CharField(source="destination.name", read_only=True)
    destination_slug = serializers.CharField(source="destination.slug", read_only=True)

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
            "agency",
            "destination_name",
            "destination_slug",
            "is_active",
        ]


class TourPackageDetailSerializer(TourPackageListSerializer):
    destination = DestinationListSerializer(read_only=True)

    class Meta(TourPackageListSerializer.Meta):
        fields = TourPackageListSerializer.Meta.fields + ["itinerary_days", "destination"]


# --- Admin CMS Serializers ---


class AdminDestinationSerializer(serializers.ModelSerializer):
    agency_count = serializers.IntegerField(read_only=True, default=0)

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
        queryset=Destination.objects.all(), source="destination"
    )
    name = serializers.CharField(max_length=150)
    contact_email = serializers.EmailField()
    phone = serializers.CharField(max_length=25)
    years_operating = serializers.IntegerField(min_value=1, max_value=100, default=5)
    rating = serializers.DecimalField(max_digits=3, decimal_places=1, min_value=1, max_value=5, default=4.5)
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
            "is_active",
        ]
        read_only_fields = ["destination"]

    def validate_days(self, value):
        if value < 5:
            raise serializers.ValidationError("Tour packages must be at least 5 days long.")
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

    def create(self, validated_data):
        validated_data["destination"] = validated_data["agency"].destination
        return super().create(validated_data)