# config/urls.py
from django.contrib import admin
from django.urls import path

from config.views import health_check

urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("api/health/", health_check, name="health-check"),
]