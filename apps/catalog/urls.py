# apps/catalog/urls.py
from django.urls import path

from apps.catalog.publish_views import (
    AgencyMyPackagesView,
    PublicPackageListView,
)
from apps.catalog.views import (
    DestinationListView,
    DestinationPackagesView,
    PackageDetailView,
)

urlpatterns = [
    path("destinations/", DestinationListView.as_view(), name="destination-list"),
    path("destinations/<slug:slug>/packages/", DestinationPackagesView.as_view(), name="destination-packages"),
    path("packages/", PublicPackageListView.as_view(), name="package-list"),
    path("packages/<int:pk>/", PackageDetailView.as_view(), name="package-detail"),
    path("agency/packages/", AgencyMyPackagesView.as_view(), name="agency-my-packages"),
]