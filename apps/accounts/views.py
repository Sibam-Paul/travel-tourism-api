from django.conf import settings
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.serializers import (
    ChangeOwnPasswordSerializer,
    LoginSerializer,
    RegisterSerializer,
    UserSerializer,
)
from apps.accounts.tokens import TrackedTokenRefreshSerializer, build_tokens_for_user
from apps.catalog.models import Agency

AGENCY_USER_FIELD = "user" if any(f.name == "user" for f in Agency._meta.fields) else "owner"


class RegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()

        now = timezone.now()
        user.last_login = now
        user.last_seen_at = now
        user.save(update_fields=["last_login", "last_seen_at"])

        tokens = build_tokens_for_user(user)
        return Response(
            {**tokens, "user": UserSerializer(user).data},
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]

        now = timezone.now()
        user.last_login = now
        user.last_seen_at = now
        user.save(update_fields=["last_login", "last_seen_at"])

        tokens = build_tokens_for_user(user)
        return Response({**tokens, "user": UserSerializer(user).data})


class TrackedTokenRefreshView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = TrackedTokenRefreshSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(serializer.validated_data)


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        request.user.revoke_sessions(suspend=False)
        return Response({"detail": "Signed out and session revoked."})


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user).data)


class ChangeOwnPasswordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangeOwnPasswordSerializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)

        user = request.user
        now = timezone.now()
        user.set_password(serializer.validated_data["new_password"])
        user.token_version += 1
        user.last_seen_at = now
        user.save(update_fields=["password", "token_version", "last_seen_at"])

        # Return fresh tokens so current device stays logged in while all other sessions are revoked
        tokens = build_tokens_for_user(user)
        return Response(
            {
                "detail": "Password updated successfully. All other sessions have been signed out.",
                **tokens,
            }
        )


class DemoAgenciesView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        if not getattr(settings, "ENABLE_DEMO_ACCOUNTS", True):
            return Response([])

        agencies = (
            Agency.objects.filter(is_active=True)
            .select_related("destination", AGENCY_USER_FIELD)
            .order_by("destination__name", "name")
        )
        data = []
        for ag in agencies:
            owner = getattr(ag, AGENCY_USER_FIELD, None)
            if owner and not owner.is_active:
                continue
            data.append(
                {
                    "id": ag.id,
                    "name": ag.name,
                    "email": owner.email if owner else ag.contact_email,
                    "destination_name": ag.destination.name,
                    "destination_slug": ag.destination.slug,
                }
            )
        return Response(data)