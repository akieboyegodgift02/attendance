from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.db.models import Count
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, ListView, TemplateView, UpdateView

from .forms import (
    AdminLoginForm,
    CourseForm,
    DepartmentForm,
    TimetableEntryForm,
    VenueForm,
)
from .models import Course, Department, TimetableEntry, Venue


class TimetableView(TemplateView):
    """Public responsive Monday-to-Friday weekly timetable with instant HTMX filtering."""

    template_name = "timetable/index.html"
    partial_template_name = "timetable/partials/schedule_grid.html"

    def get_template_names(self):
        if self.request.headers.get("HX-Request") == "true":
            return [self.partial_template_name]
        return [self.template_name]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        department = self.request.GET.get("department", "").strip()
        level = self.request.GET.get("level", "").strip()
        query = self.request.GET.get("q", "").strip()

        entries = list(
            TimetableEntry.objects.for_filters(
                department=department or None,
                level=level or None,
                query=query or None,
            ).ordered_weekly()
        )

        by_day = {day_value: [] for day_value, _ in TimetableEntry.DayOfWeek.choices}
        for entry in entries:
            by_day[entry.day_of_week].append(entry)

        days_schedule = [
            {"day": day_label, "value": day_value, "entries": by_day[day_value]}
            for day_value, day_label in TimetableEntry.DayOfWeek.choices
        ]

        selected_dept_obj = None
        if department:
            selected_dept_obj = Department.objects.filter(code__iexact=department).first()
            if selected_dept_obj is None and department.isdigit():
                selected_dept_obj = Department.objects.filter(pk=int(department)).first()

        context.update(
            {
                "entries": entries,
                "days_schedule": days_schedule,
                "departments": Department.objects.order_by("code"),
                "levels": Course.AcademicLevel.choices,
                "selected_department": department,
                "selected_department_obj": selected_dept_obj,
                "selected_level": level,
                "search_query": query,
                "total_entries": len(entries),
                "unique_courses_count": len({e.course_id for e in entries}),
                "unique_venues_count": len({e.venue_id for e in entries}),
                "has_active_filters": bool(department or level or query),
            }
        )
        return context


class AdminLoginView(auth_views.LoginView):
    """Editorial sign-in page for timetable administrators."""

    template_name = "registration/login.html"
    authentication_form = AdminLoginForm
    redirect_authenticated_user = True


class AdminLogoutView(auth_views.LogoutView):
    """Logs out an administrator and redirects to the public timetable."""

    next_page = reverse_lazy("timetable:index")


class StaffRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Require an authenticated staff user for all admin dashboard routes."""

    active_section = "entries"

    def test_func(self):
        return self.request.user.is_active and self.request.user.is_staff

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["active_section"] = self.active_section
        context["dashboard_counts"] = {
            "entries": TimetableEntry.objects.count(),
            "courses": Course.objects.count(),
            "venues": Venue.objects.count(),
            "departments": Department.objects.count(),
        }
        return context


class DashboardMessageMixin:
    """Emit consistent flash messages on create/update/delete actions."""

    success_message = ""

    def form_valid(self, form):
        response = super().form_valid(form)
        if self.success_message:
            messages.success(self.request, self.success_message.format(object=self.object))
        return response


class DashboardOverviewView(StaffRequiredMixin, ListView):
    """Admin dashboard home displaying schedule entries and management controls."""

    model = TimetableEntry
    template_name = "timetable/dashboard/overview.html"
    context_object_name = "entries"
    active_section = "entries"

    def get_queryset(self):
        department = self.request.GET.get("department", "").strip()
        level = self.request.GET.get("level", "").strip()
        day = self.request.GET.get("day", "").strip()
        query = self.request.GET.get("q", "").strip()

        qs = TimetableEntry.objects.for_filters(
            department=department or None,
            level=level or None,
            query=query or None,
        )
        if day:
            qs = qs.filter(day_of_week=day)
        return qs.ordered_weekly()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "departments": Department.objects.order_by("code"),
                "levels": Course.AcademicLevel.choices,
                "days": TimetableEntry.DayOfWeek.choices,
                "selected_department": self.request.GET.get("department", "").strip(),
                "selected_level": self.request.GET.get("level", "").strip(),
                "selected_day": self.request.GET.get("day", "").strip(),
                "search_query": self.request.GET.get("q", "").strip(),
            }
        )
        return context


# --- TimetableEntry CRUD ---


class TimetableEntryCreateView(StaffRequiredMixin, DashboardMessageMixin, CreateView):
    model = TimetableEntry
    form_class = TimetableEntryForm
    template_name = "timetable/dashboard/entry_form.html"
    success_url = reverse_lazy("timetable:dashboard")
    success_message = "Scheduled {object.course.code} on {object.day_of_week}."
    active_section = "entries"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["form_title"] = "Schedule New Class"
        ctx["submit_label"] = "Create Timetable Entry"
        return ctx


class TimetableEntryUpdateView(StaffRequiredMixin, DashboardMessageMixin, UpdateView):
    model = TimetableEntry
    form_class = TimetableEntryForm
    template_name = "timetable/dashboard/entry_form.html"
    success_url = reverse_lazy("timetable:dashboard")
    success_message = "Updated schedule for {object.course.code}."
    active_section = "entries"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["form_title"] = f"Edit Schedule — {self.object.course.code}"
        ctx["submit_label"] = "Save Changes"
        return ctx


class TimetableEntryDeleteView(StaffRequiredMixin, DeleteView):
    model = TimetableEntry
    template_name = "timetable/dashboard/confirm_delete.html"
    success_url = reverse_lazy("timetable:dashboard")
    active_section = "entries"

    def form_valid(self, form):
        label = str(self.object)
        response = super().form_valid(form)
        messages.success(self.request, f"Removed timetable entry: {label}.")
        return response

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["entity_type"] = "Timetable Entry"
        ctx["cancel_url"] = reverse_lazy("timetable:dashboard")
        return ctx


# --- Course CRUD ---


class CourseListView(StaffRequiredMixin, ListView):
    model = Course
    template_name = "timetable/dashboard/course_list.html"
    context_object_name = "courses"
    active_section = "courses"

    def get_queryset(self):
        return (
            Course.objects.select_related("department")
            .annotate(entry_count=Count("timetable_entries"))
            .order_by("code")
        )


class CourseCreateView(StaffRequiredMixin, DashboardMessageMixin, CreateView):
    model = Course
    form_class = CourseForm
    template_name = "timetable/dashboard/course_form.html"
    success_url = reverse_lazy("timetable:course_list")
    success_message = "Created course {object.code}."
    active_section = "courses"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["form_title"] = "New Course"
        ctx["submit_label"] = "Create Course"
        return ctx


class CourseUpdateView(StaffRequiredMixin, DashboardMessageMixin, UpdateView):
    model = Course
    form_class = CourseForm
    template_name = "timetable/dashboard/course_form.html"
    success_url = reverse_lazy("timetable:course_list")
    success_message = "Updated course {object.code}."
    active_section = "courses"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["form_title"] = f"Edit Course — {self.object.code}"
        ctx["submit_label"] = "Save Changes"
        return ctx


class CourseDeleteView(StaffRequiredMixin, DeleteView):
    model = Course
    template_name = "timetable/dashboard/confirm_delete.html"
    success_url = reverse_lazy("timetable:course_list")
    active_section = "courses"

    def form_valid(self, form):
        label = str(self.object)
        response = super().form_valid(form)
        messages.success(self.request, f"Deleted course: {label}.")
        return response

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["entity_type"] = "Course"
        ctx["cancel_url"] = reverse_lazy("timetable:course_list")
        dependent_count = self.object.timetable_entries.count()
        if dependent_count:
            ctx["cascade_warning"] = (
                f"Deleting this course will also remove {dependent_count} scheduled timetable "
                f"{'entry' if dependent_count == 1 else 'entries'}."
            )
        return ctx


# --- Venue CRUD ---


class VenueListView(StaffRequiredMixin, ListView):
    model = Venue
    template_name = "timetable/dashboard/venue_list.html"
    context_object_name = "venues"
    active_section = "venues"

    def get_queryset(self):
        return Venue.objects.annotate(entry_count=Count("timetable_entries")).order_by("name")


class VenueCreateView(StaffRequiredMixin, DashboardMessageMixin, CreateView):
    model = Venue
    form_class = VenueForm
    template_name = "timetable/dashboard/venue_form.html"
    success_url = reverse_lazy("timetable:venue_list")
    success_message = "Created venue {object.name}."
    active_section = "venues"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["form_title"] = "New Venue"
        ctx["submit_label"] = "Create Venue"
        return ctx


class VenueUpdateView(StaffRequiredMixin, DashboardMessageMixin, UpdateView):
    model = Venue
    form_class = VenueForm
    template_name = "timetable/dashboard/venue_form.html"
    success_url = reverse_lazy("timetable:venue_list")
    success_message = "Updated venue {object.name}."
    active_section = "venues"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["form_title"] = f"Edit Venue — {self.object.name}"
        ctx["submit_label"] = "Save Changes"
        return ctx


class VenueDeleteView(StaffRequiredMixin, DeleteView):
    model = Venue
    template_name = "timetable/dashboard/confirm_delete.html"
    success_url = reverse_lazy("timetable:venue_list")
    active_section = "venues"

    def form_valid(self, form):
        label = str(self.object)
        response = super().form_valid(form)
        messages.success(self.request, f"Deleted venue: {label}.")
        return response

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["entity_type"] = "Venue"
        ctx["cancel_url"] = reverse_lazy("timetable:venue_list")
        dependent_count = self.object.timetable_entries.count()
        if dependent_count:
            ctx["cascade_warning"] = (
                f"Deleting this venue will also remove {dependent_count} scheduled timetable "
                f"{'entry' if dependent_count == 1 else 'entries'}."
            )
        return ctx


# --- Department CRUD ---


class DepartmentListView(StaffRequiredMixin, ListView):
    model = Department
    template_name = "timetable/dashboard/department_list.html"
    context_object_name = "departments"
    active_section = "departments"

    def get_queryset(self):
        return Department.objects.annotate(course_count=Count("courses")).order_by("code")


class DepartmentCreateView(StaffRequiredMixin, DashboardMessageMixin, CreateView):
    model = Department
    form_class = DepartmentForm
    template_name = "timetable/dashboard/department_form.html"
    success_url = reverse_lazy("timetable:department_list")
    success_message = "Created department {object.code}."
    active_section = "departments"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["form_title"] = "New Department"
        ctx["submit_label"] = "Create Department"
        return ctx


class DepartmentUpdateView(StaffRequiredMixin, DashboardMessageMixin, UpdateView):
    model = Department
    form_class = DepartmentForm
    template_name = "timetable/dashboard/department_form.html"
    success_url = reverse_lazy("timetable:department_list")
    success_message = "Updated department {object.code}."
    active_section = "departments"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["form_title"] = f"Edit Department — {self.object.code}"
        ctx["submit_label"] = "Save Changes"
        return ctx


class DepartmentDeleteView(StaffRequiredMixin, DeleteView):
    model = Department
    template_name = "timetable/dashboard/confirm_delete.html"
    success_url = reverse_lazy("timetable:department_list")
    active_section = "departments"

    def form_valid(self, form):
        label = str(self.object)
        response = super().form_valid(form)
        messages.success(self.request, f"Deleted department: {label}.")
        return response

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["entity_type"] = "Department"
        ctx["cancel_url"] = reverse_lazy("timetable:department_list")
        course_count = self.object.courses.count()
        if course_count:
            ctx["cascade_warning"] = (
                f"Deleting this department will also remove {course_count} "
                f"{'course' if course_count == 1 else 'courses'} and their scheduled classes."
            )
        return ctx
