# apps/accounts/permissions.py
from rest_framework.permissions import BasePermission

from apps.accounts.models import User


class IsTourist(BasePermission):
    message = "Only Tourist accounts can access this endpoint."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == User.Role.TOURIST
        )


class IsAgency(BasePermission):
    message = "Only Agency accounts can access this endpoint."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == User.Role.AGENCY
            and hasattr(request.user, "agency")
            and request.user.agency is not None
        )


class IsAdminRole(BasePermission):
    message = "Only Platform Admin accounts can access this endpoint."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == User.Role.ADMIN
        )