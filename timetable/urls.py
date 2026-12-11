from django.urls import path

from . import views

app_name = "timetable"

urlpatterns = [
    # Public weekly timetable
    path("", views.TimetableView.as_view(), name="index"),
    # Authentication
    path("dashboard/login/", views.AdminLoginView.as_view(), name="login"),
    path("dashboard/logout/", views.AdminLogoutView.as_view(), name="logout"),
    # Admin Dashboard Overview & Timetable Entry CRUD
    path("dashboard/", views.DashboardOverviewView.as_view(), name="dashboard"),
    path("dashboard/entries/new/", views.TimetableEntryCreateView.as_view(), name="entry_create"),
    path(
        "dashboard/entries/<int:pk>/edit/",
        views.TimetableEntryUpdateView.as_view(),
        name="entry_edit",
    ),
    path(
        "dashboard/entries/<int:pk>/delete/",
        views.TimetableEntryDeleteView.as_view(),
        name="entry_delete",
    ),
    # Courses CRUD
    path("dashboard/courses/", views.CourseListView.as_view(), name="course_list"),
    path("dashboard/courses/new/", views.CourseCreateView.as_view(), name="course_create"),
    path(
        "dashboard/courses/<int:pk>/edit/",
        views.CourseUpdateView.as_view(),
        name="course_edit",
    ),
    path(
        "dashboard/courses/<int:pk>/delete/",
        views.CourseDeleteView.as_view(),
        name="course_delete",
    ),
    # Venues CRUD
    path("dashboard/venues/", views.VenueListView.as_view(), name="venue_list"),
    path("dashboard/venues/new/", views.VenueCreateView.as_view(), name="venue_create"),
    path(
        "dashboard/venues/<int:pk>/edit/",
        views.VenueUpdateView.as_view(),
        name="venue_edit",
    ),
    path(
        "dashboard/venues/<int:pk>/delete/",
        views.VenueDeleteView.as_view(),
        name="venue_delete",
    ),
    # Departments CRUD
    path(
        "dashboard/departments/",
        views.DepartmentListView.as_view(),
        name="department_list",
    ),
    path(
        "dashboard/departments/new/",
        views.DepartmentCreateView.as_view(),
        name="department_create",
    ),
    path(
        "dashboard/departments/<int:pk>/edit/",
        views.DepartmentUpdateView.as_view(),
        name="department_edit",
    ),
    path(
        "dashboard/departments/<int:pk>/delete/",
        views.DepartmentDeleteView.as_view(),
        name="department_delete",
    ),
]
