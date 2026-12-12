from django.urls import path

from apps.accounts.admin_views import (
    AdminUserResetPasswordView,
    AdminUserRevokeView,
    AdminUserRoleUpdateView,
    AdminUsersListView,
)

urlpatterns = [
    path("users/", AdminUsersListView.as_view(), name="admin-users-list"),
    path("users/<int:user_id>/role/", AdminUserRoleUpdateView.as_view(), name="admin-user-role"),
    path("users/<int:user_id>/revoke/", AdminUserRevokeView.as_view(), name="admin-user-revoke"),
    path(
        "users/<int:user_id>/reset-password/",
        AdminUserResetPasswordView.as_view(),
        name="admin-user-reset-password",
    ),
]