# apps/bookings/urls.py
from django.urls import path

from apps.bookings.views import (
    AdminOverviewView,
    AgencyBookingStatusView,
    AgencyDashboardView,
    PackagePricePreviewView,
    TouristBookingCancelView,
    TouristBookingListCreateView,
)

urlpatterns = [
    path("packages/<int:pk>/calculate-price/", PackagePricePreviewView.as_view(), name="package-price-preview"),
    path("bookings/", TouristBookingListCreateView.as_view(), name="tourist-bookings"),
    path("bookings/<int:pk>/cancel/", TouristBookingCancelView.as_view(), name="tourist-booking-cancel"),
    path("agency/dashboard/", AgencyDashboardView.as_view(), name="agency-dashboard"),
    path("agency/bookings/<int:pk>/status/", AgencyBookingStatusView.as_view(), name="agency-booking-status"),
    path("admin/overview/", AdminOverviewView.as_view(), name="admin-overview"),
]