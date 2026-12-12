from django.urls import path

from apps.accounts.views import (
    ChangeOwnPasswordView,
    DemoAgenciesView,
    LoginView,
    LogoutView,
    MeView,
    RegisterView,
    TrackedTokenRefreshView,
)

urlpatterns = [
    path("register/", RegisterView.as_view(), name="auth-register"),
    path("login/", LoginView.as_view(), name="auth-login"),
    path("refresh/", TrackedTokenRefreshView.as_view(), name="auth-refresh"),
    path("logout/", LogoutView.as_view(), name="auth-logout"),
    path("me/", MeView.as_view(), name="auth-me"),
    path("change-password/", ChangeOwnPasswordView.as_view(), name="auth-change-password"),
    path("demo-agencies/", DemoAgenciesView.as_view(), name="auth-demo-agencies"),
]