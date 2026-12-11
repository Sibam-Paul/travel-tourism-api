# apps/catalog/urls.py
from django.urls import path

from apps.catalog.views import (
    DestinationListView,
    DestinationPackagesView,
    PackageDetailView,
)

urlpatterns = [
    path("destinations/", DestinationListView.as_view(), name="destination-list"),
    path("destinations/<slug:slug>/packages/", DestinationPackagesView.as_view(), name="destination-packages"),
    path("packages/<int:pk>/", PackageDetailView.as_view(), name="package-detail"),
]