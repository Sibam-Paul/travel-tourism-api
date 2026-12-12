from datetime import timedelta

from django.utils import timezone
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication


class SessionTrackedJWTAuthentication(JWTAuthentication):
    """
    Extends SimpleJWT to:
    1. Enforce immediate server-side revocation via user.token_version ('tv' claim).
    2. Track user presence (last_seen_at) throttled to 1 DB write per 60 seconds.
    """

    def get_user(self, validated_token):
        user = super().get_user(validated_token)

        if not user.is_active:
            raise AuthenticationFailed(
                "This account has been suspended by an administrator.",
                code="account_suspended",
            )

        token_version = validated_token.get("tv")
        if token_version is None or int(token_version) != int(user.token_version):
            raise AuthenticationFailed(
                "Your session has expired or been revoked. Please sign in again.",
                code="session_revoked",
            )

        now = timezone.now()
        if user.last_seen_at is None or (now - user.last_seen_at) > timedelta(seconds=60):
            type(user).objects.filter(pk=user.pk).update(last_seen_at=now)
            user.last_seen_at = now

        return user