# apps/accounts/views.py
from django.conf import settings
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView

from apps.accounts.serializers import (
    LoginSerializer,
    TouristRegisterSerializer,
    UserSerializer,
)
from apps.accounts.throttles import AnonAuthThrottle
from apps.catalog.models import Agency


class RegisterView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [AnonAuthThrottle]

    def post(self, request):
        serializer = TouristRegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        refresh = RefreshToken.for_user(user)
        return Response(
            {
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "user": UserSerializer(user).data,
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [AnonAuthThrottle]

    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        return Response(serializer.validated_data, status=status.HTTP_200_OK)


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user).data)


class DemoAgenciesView(APIView):
    """Returns non-sensitive agency directory for the Login screen's Quick-Pick demo selector."""

    permission_classes = [AllowAny]

    def get(self, request):
        if not settings.ENABLE_DEMO_ACCOUNTS:
            return Response([])

        agencies = (
            Agency.objects.filter(is_active=True, owner__isnull=False)
            .select_related("destination", "owner")
            .order_by("destination__name", "name")
        )
        data = [
            {
                "id": a.id,
                "name": a.name,
                "email": a.owner.email,
                "destination_name": a.destination.name,
                "destination_slug": a.destination.slug,
            }
            for a in agencies
        ]
        return Response(data)