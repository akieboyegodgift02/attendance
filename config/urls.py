"""Root URL configuration for the University Class Timetable project."""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("timetable.urls")),
]
