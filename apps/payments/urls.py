# apps/payments/urls.py
from django.urls import path

from apps.payments.views import (
    AgencyPaymentListView,
    AgencyPaymentRejectView,
    AgencyPaymentSettingsView,
    AgencyPaymentVerifyView,
    BookingReceiptView,
    PaymentProofUploadView,
    TouristPaymentSubmitView,
)

urlpatterns = [
    path(
        "bookings/<int:pk>/payments/submit/",
        TouristPaymentSubmitView.as_view(),
        name="tourist-payment-submit",
    ),
    path(
        "bookings/<int:pk>/receipt/",
        BookingReceiptView.as_view(),
        name="booking-receipt",
    ),
    path(
        "payments/upload-proof/",
        PaymentProofUploadView.as_view(),
        name="payment-upload-proof",
    ),
    path(
        "agency/payment-settings/",
        AgencyPaymentSettingsView.as_view(),
        name="agency-payment-settings",
    ),
    path(
        "agency/payments/",
        AgencyPaymentListView.as_view(),
        name="agency-payments-list",
    ),
    path(
        "agency/payments/<int:pk>/verify/",
        AgencyPaymentVerifyView.as_view(),
        name="agency-payment-verify",
    ),
    path(
        "agency/payments/<int:pk>/reject/",
        AgencyPaymentRejectView.as_view(),
        name="agency-payment-reject",
    ),
]
