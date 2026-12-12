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