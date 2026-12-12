from django.contrib.auth import authenticate, get_user_model
from rest_framework import serializers

User = get_user_model()


def get_linked_agency(user):
    """Safely fetch an agency profile regardless of reverse OneToOne related_name."""
    for attr in ("agency", "agency_profile"):
        try:
            agency = getattr(user, attr, None)
            if agency is not None:
                return agency
        except Exception:
            continue
    return None


class UserSerializer(serializers.ModelSerializer):
    agency = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "full_name",
            "phone",
            "role",
            "is_active",
            "agency",
        ]

    def get_agency(self, obj):
        agency = get_linked_agency(obj)
        if not agency:
            return None
        destination_label = ", ".join(
            sorted(
                set(
                    agency.packages.filter(is_active=True).values_list(
                        "destination__name", flat=True
                    )
                )
            )
        ) or (agency.destination.name if getattr(agency, "destination_id", None) else None)
        return {
            "id": agency.id,
            "name": agency.name,
            "slug": agency.slug,
            "rating": str(agency.rating) if getattr(agency, "rating", None) is not None else None,
            "contact_email": agency.contact_email,
            "phone": agency.phone,
            "years_operating": getattr(agency, "years_operating", None),
            "destination_name": destination_label,
        }


class RegisterSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    phone = serializers.CharField(max_length=25)
    password = serializers.CharField(min_length=8, write_only=True)

    def validate_email(self, value):
        normalized = value.strip().lower()
        if User.objects.filter(email__iexact=normalized).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return normalized

    def create(self, validated_data):
        return User.objects.create_user(
            email=validated_data["email"],
            password=validated_data["password"],
            full_name=validated_data["full_name"].strip(),
            phone=validated_data["phone"].strip(),
            role=User.Role.TOURIST,
        )


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        email = attrs["email"].strip().lower()
        password = attrs["password"]

        existing = User.objects.filter(email__iexact=email).first()
        if existing and not existing.is_active:
            raise serializers.ValidationError(
                {"detail": "This account has been suspended by an administrator."}
            )

        user = authenticate(username=email, password=password)
        if not user:
            raise serializers.ValidationError({"detail": "Invalid email or password."})

        attrs["user"] = user
        return attrs


class ChangeOwnPasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(min_length=8, write_only=True)

    def validate_current_password(self, value):
        user = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")
        return value

    def validate(self, attrs):
        if attrs["current_password"] == attrs["new_password"]:
            raise serializers.ValidationError(
                {"new_password": "New password must be different from your current password."}
            )
        return attrs


class AdminRoleUpdateSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=User.Role.choices)


class AdminRevokeActionSerializer(serializers.Serializer):
    mode = serializers.ChoiceField(choices=["FORCE_LOGOUT", "SUSPEND", "RESTORE"])
    sync_agency = serializers.BooleanField(default=True, required=False)


class AdminResetPasswordSerializer(serializers.Serializer):
    new_password = serializers.CharField(min_length=8, write_only=True)