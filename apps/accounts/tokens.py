from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

User = get_user_model()


def build_tokens_for_user(user) -> dict[str, str]:
    refresh = RefreshToken.for_user(user)
    refresh["tv"] = int(user.token_version)
    refresh["role"] = user.role

    access = refresh.access_token
    access["tv"] = int(user.token_version)
    access["role"] = user.role

    return {
        "refresh": str(refresh),
        "access": str(access),
    }


class TrackedTokenRefreshSerializer(serializers.Serializer):
    refresh = serializers.CharField()

    def validate(self, attrs):
        raw_refresh = attrs["refresh"]
        try:
            refresh = RefreshToken(raw_refresh)
        except TokenError as exc:
            raise AuthenticationFailed("Invalid or expired refresh token.") from exc

        user_id = refresh.get("user_id")
        token_version = refresh.get("tv")

        try:
            user = User.objects.get(pk=user_id)
        except User.DoesNotExist as exc:
            raise AuthenticationFailed("User account no longer exists.") from exc

        if not user.is_active:
            raise AuthenticationFailed("This account has been suspended.")

        if token_version is None or int(token_version) != int(user.token_version):
            raise AuthenticationFailed("Session has been revoked. Please sign in again.")

        now = timezone.now()
        User.objects.filter(pk=user.pk).update(last_seen_at=now)

        access = refresh.access_token
        access["tv"] = int(user.token_version)
        access["role"] = user.role

        return {"access": str(access)}