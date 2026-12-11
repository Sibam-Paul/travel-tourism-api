# apps/catalog/admin_urls.py
from django.urls import path

from apps.catalog.views import (
    AdminAgencyListCreateView,
    AdminDestinationDetailView,
    AdminDestinationListCreateView,
    AdminImageUploadView,
    AdminPackageDetailView,
    AdminPackageListCreateView,
)

urlpatterns = [
    path("destinations/", AdminDestinationListCreateView.as_view(), name="admin-destinations"),
    path("destinations/<int:pk>/", AdminDestinationDetailView.as_view(), name="admin-destination-detail"),
    path("upload-image/", AdminImageUploadView.as_view(), name="admin-upload-image"),
    path("agencies/", AdminAgencyListCreateView.as_view(), name="admin-agencies"),
    path("packages/", AdminPackageListCreateView.as_view(), name="admin-packages"),
    path("packages/<int:pk>/", AdminPackageDetailView.as_view(), name="admin-package-detail"),
]
