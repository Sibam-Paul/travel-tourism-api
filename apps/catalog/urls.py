# apps/catalog/urls.py
from django.urls import path

from apps.catalog.agency_views import (
    AgencyDestinationListView,
    AgencyImageUploadView,
    AgencyPackageDetailView,
    AgencyPackageListCreateView,
    AgencyPackageToggleActiveView,
)
from apps.catalog.publish_views import PublicPackageListView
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
    # Agency self-service catalog endpoints
    path("agency/destinations/", AgencyDestinationListView.as_view(), name="agency-destinations"),
    path("agency/packages/", AgencyPackageListCreateView.as_view(), name="agency-my-packages"),
    path("agency/packages/<int:pk>/", AgencyPackageDetailView.as_view(), name="agency-package-detail"),
    path("agency/packages/<int:pk>/toggle/", AgencyPackageToggleActiveView.as_view(), name="agency-package-toggle"),
    path("agency/upload-image/", AgencyImageUploadView.as_view(), name="agency-upload-image"),
]
