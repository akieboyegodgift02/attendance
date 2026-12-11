from django.contrib import admin

from .forms import TimetableEntryForm
from .models import Course, Department, TimetableEntry, Venue


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("code", "name")
    search_fields = ("code", "name")
    ordering = ("code",)


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("code", "title", "department", "level")
    list_filter = ("department", "level")
    search_fields = ("code", "title", "department__code", "department__name")
    ordering = ("code",)


@admin.register(Venue)
class VenueAdmin(admin.ModelAdmin):
    list_display = ("name", "capacity")
    search_fields = ("name",)
    ordering = ("name",)


@admin.register(TimetableEntry)
class TimetableEntryAdmin(admin.ModelAdmin):
    form = TimetableEntryForm
    list_display = (
        "course",
        "day_of_week",
        "start_time",
        "end_time",
        "venue",
    )
    list_filter = ("day_of_week", "venue", "course__department", "course__level")
    search_fields = (
        "course__code",
        "course__title",
        "venue__name",
        "course__department__code",
    )
    ordering = ("day_of_week", "start_time", "course__code")
