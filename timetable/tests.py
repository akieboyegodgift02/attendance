from datetime import time

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .forms import TimetableEntryForm
from .models import Course, Department, TimetableEntry, Venue


class TimetableConflictValidationTests(TestCase):
    """Verify strict venue scheduling conflict and time range rules at model and form levels."""

    def setUp(self):
        self.dept_csc = Department.objects.create(code="CSC", name="Computer Science")
        self.dept_eng = Department.objects.create(code="ENG", name="Electrical Engineering")

        self.course_301 = Course.objects.create(
            code="CSC 301",
            title="Data Structures & Algorithms",
            department=self.dept_csc,
            level=Course.AcademicLevel.LEVEL_300,
        )
        self.course_305 = Course.objects.create(
            code="CSC 305",
            title="Operating Systems",
            department=self.dept_csc,
            level=Course.AcademicLevel.LEVEL_300,
        )
        self.course_204 = Course.objects.create(
            code="ENG 204",
            title="Circuit Theory",
            department=self.dept_eng,
            level=Course.AcademicLevel.LEVEL_200,
        )

        self.lt1 = Venue.objects.create(name="LT1", capacity=250)
        self.lt2 = Venue.objects.create(name="LT2", capacity=180)

        self.existing_entry = TimetableEntry.objects.create(
            course=self.course_301,
            venue=self.lt1,
            day_of_week=TimetableEntry.DayOfWeek.MONDAY,
            start_time=time(10, 0),
            end_time=time(12, 0),
        )

    def test_exact_time_overlap_rejected_at_model_and_form_level(self):
        """An exact same venue, day, and time range must be rejected with clear conflict details."""
        conflicting = TimetableEntry(
            course=self.course_305,
            venue=self.lt1,
            day_of_week=TimetableEntry.DayOfWeek.MONDAY,
            start_time=time(10, 0),
            end_time=time(12, 0),
        )
        with self.assertRaises(ValidationError) as ctx:
            conflicting.full_clean()

        error_text = " ".join(ctx.exception.messages)
        self.assertIn("CSC 301", error_text)
        self.assertIn("LT1", error_text)

        form = TimetableEntryForm(
            data={
                "course": self.course_305.pk,
                "venue": self.lt1.pk,
                "day_of_week": TimetableEntry.DayOfWeek.MONDAY,
                "start_time": "10:00",
                "end_time": "12:00",
            }
        )
        self.assertFalse(form.is_valid())
        non_field = " ".join(form.non_field_errors())
        self.assertIn("CSC 301", non_field)
        self.assertIn("LT1", non_field)
        # Ensure error message is not duplicated across form.clean() and model.clean()
        self.assertEqual(len(form.non_field_errors()), 1)

    def test_partial_time_overlap_rejected(self):
        """Partial overlaps (leading, trailing, enclosing, or enclosed) must be rejected."""
        overlapping_windows = [
            (time(9, 0), time(10, 30)),   # overlaps start
            (time(11, 30), time(13, 0)),  # overlaps end
            (time(10, 30), time(11, 30)), # strictly inside
            (time(9, 0), time(13, 0)),    # strictly encloses
        ]
        for start, end in overlapping_windows:
            with self.subTest(start=start, end=end):
                candidate = TimetableEntry(
                    course=self.course_204,
                    venue=self.lt1,
                    day_of_week=TimetableEntry.DayOfWeek.MONDAY,
                    start_time=start,
                    end_time=end,
                )
                with self.assertRaises(ValidationError) as ctx:
                    candidate.full_clean()
                self.assertIn("CSC 301", " ".join(ctx.exception.messages))

                form = TimetableEntryForm(
                    data={
                        "course": self.course_204.pk,
                        "venue": self.lt1.pk,
                        "day_of_week": TimetableEntry.DayOfWeek.MONDAY,
                        "start_time": start.strftime("%H:%M"),
                        "end_time": end.strftime("%H:%M"),
                    }
                )
                self.assertFalse(form.is_valid())
                self.assertIn("CSC 301", " ".join(form.non_field_errors()))

    def test_adjacent_back_to_back_classes_allowed(self):
        """Back-to-back sessions (e.g. 08:00-10:00, 10:00-12:00, 12:00-14:00) must be allowed."""
        before_slot = TimetableEntry(
            course=self.course_204,
            venue=self.lt1,
            day_of_week=TimetableEntry.DayOfWeek.MONDAY,
            start_time=time(8, 0),
            end_time=time(10, 0),
        )
        before_slot.full_clean()
        before_slot.save()

        after_form = TimetableEntryForm(
            data={
                "course": self.course_305.pk,
                "venue": self.lt1.pk,
                "day_of_week": TimetableEntry.DayOfWeek.MONDAY,
                "start_time": "12:00",
                "end_time": "14:00",
            }
        )
        self.assertTrue(after_form.is_valid(), after_form.errors)
        saved_after = after_form.save()
        self.assertEqual(saved_after.start_time, time(12, 0))
        self.assertEqual(saved_after.end_time, time(14, 0))

    def test_same_time_different_venue_or_different_day_allowed(self):
        """Same time slot in another venue or on another day must not conflict."""
        other_venue = TimetableEntry(
            course=self.course_305,
            venue=self.lt2,
            day_of_week=TimetableEntry.DayOfWeek.MONDAY,
            start_time=time(10, 0),
            end_time=time(12, 0),
        )
        other_venue.full_clean()

        other_day = TimetableEntry(
            course=self.course_305,
            venue=self.lt1,
            day_of_week=TimetableEntry.DayOfWeek.TUESDAY,
            start_time=time(10, 0),
            end_time=time(12, 0),
        )
        other_day.full_clean()

    def test_updating_existing_class_without_self_conflict(self):
        """Updating an existing TimetableEntry must exclude itself from conflict checks."""
        self.existing_entry.start_time = time(10, 30)
        self.existing_entry.end_time = time(12, 0)
        self.existing_entry.full_clean()
        self.existing_entry.save()

        form = TimetableEntryForm(
            instance=self.existing_entry,
            data={
                "course": self.course_301.pk,
                "venue": self.lt1.pk,
                "day_of_week": TimetableEntry.DayOfWeek.MONDAY,
                "start_time": "10:00",
                "end_time": "11:30",
            },
        )
        self.assertTrue(form.is_valid(), form.errors)
        updated = form.save()
        self.assertEqual(updated.start_time, time(10, 0))
        self.assertEqual(updated.end_time, time(11, 30))

    def test_end_time_must_be_strictly_greater_than_start_time(self):
        """Equal or reversed start/end times must be rejected at model and form levels."""
        for start, end in [(time(14, 0), time(14, 0)), (time(15, 0), time(14, 0))]:
            invalid = TimetableEntry(
                course=self.course_305,
                venue=self.lt2,
                day_of_week=TimetableEntry.DayOfWeek.WEDNESDAY,
                start_time=start,
                end_time=end,
            )
            with self.assertRaises(ValidationError) as ctx:
                invalid.full_clean()
            self.assertIn("end_time", ctx.exception.message_dict)

            form = TimetableEntryForm(
                data={
                    "course": self.course_305.pk,
                    "venue": self.lt2.pk,
                    "day_of_week": TimetableEntry.DayOfWeek.WEDNESDAY,
                    "start_time": start.strftime("%H:%M"),
                    "end_time": end.strftime("%H:%M"),
                }
            )
            self.assertFalse(form.is_valid())
            self.assertIn("end_time", form.errors)


class TimetableFilteringViewTests(TestCase):
    """Verify public weekly timetable rendering and filtering by department and level."""

    def setUp(self):
        self.dept_csc = Department.objects.create(code="CSC", name="Computer Science")
        self.dept_mth = Department.objects.create(code="MTH", name="Mathematics")

        self.csc_100 = Course.objects.create(
            code="CSC 101",
            title="Intro to Computing",
            department=self.dept_csc,
            level=Course.AcademicLevel.LEVEL_100,
        )
        self.csc_300 = Course.objects.create(
            code="CSC 301",
            title="Algorithms",
            department=self.dept_csc,
            level=Course.AcademicLevel.LEVEL_300,
        )
        self.mth_300 = Course.objects.create(
            code="MTH 304",
            title="Numerical Analysis",
            department=self.dept_mth,
            level=Course.AcademicLevel.LEVEL_300,
        )

        self.venue = Venue.objects.create(name="Faculty Auditorium", capacity=500)

        TimetableEntry.objects.create(
            course=self.csc_100,
            venue=self.venue,
            day_of_week=TimetableEntry.DayOfWeek.MONDAY,
            start_time=time(8, 0),
            end_time=time(10, 0),
        )
        TimetableEntry.objects.create(
            course=self.csc_300,
            venue=self.venue,
            day_of_week=TimetableEntry.DayOfWeek.TUESDAY,
            start_time=time(10, 0),
            end_time=time(12, 0),
        )
        TimetableEntry.objects.create(
            course=self.mth_300,
            venue=self.venue,
            day_of_week=TimetableEntry.DayOfWeek.WEDNESDAY,
            start_time=time(12, 0),
            end_time=time(14, 0),
        )

    def test_filter_by_department(self):
        response = self.client.get(reverse("timetable:index"), {"department": "CSC"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "CSC 101")
        self.assertContains(response, "CSC 301")
        self.assertNotContains(response, "MTH 304")

    def test_filter_by_level(self):
        response = self.client.get(reverse("timetable:index"), {"level": "300"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "CSC 301")
        self.assertContains(response, "MTH 304")
        self.assertNotContains(response, "CSC 101")

    def test_filter_by_department_and_level_with_htmx(self):
        response = self.client.get(
            reverse("timetable:index"),
            {"department": "CSC", "level": "300"},
            HTTP_HX_REQUEST="true",
        )
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "timetable/partials/schedule_grid.html")
        self.assertContains(response, "CSC 301")
        self.assertNotContains(response, "CSC 101")
        self.assertNotContains(response, "MTH 304")


class AdminDashboardCrudAndSeedTests(TestCase):
    """Verify authenticated Admin Dashboard access, CRUD operations, and seed command."""

    def setUp(self):
        User = get_user_model()
        self.staff_user = User.objects.create_user(
            username="admin_tester",
            password="password123",
            is_staff=True,
            is_superuser=True,
        )
        self.regular_user = User.objects.create_user(
            username="student_user",
            password="password123",
            is_staff=False,
        )
        self.dept = Department.objects.create(code="PHY", name="Physics")
        self.course = Course.objects.create(
            code="PHY 101",
            title="Mechanics",
            department=self.dept,
            level=Course.AcademicLevel.LEVEL_100,
        )
        self.venue = Venue.objects.create(name="Science LT", capacity=120)

    def test_dashboard_requires_staff_authentication(self):
        dashboard_url = reverse("timetable:dashboard")
        anon_resp = self.client.get(dashboard_url)
        self.assertEqual(anon_resp.status_code, 302)
        self.assertIn(reverse("timetable:login"), anon_resp.url)

        self.client.force_login(self.regular_user)
        non_staff_resp = self.client.get(dashboard_url)
        self.assertEqual(non_staff_resp.status_code, 403)

        self.client.force_login(self.staff_user)
        staff_resp = self.client.get(dashboard_url)
        self.assertEqual(staff_resp.status_code, 200)

    def test_admin_crud_lifecycle_and_conflict_error_display(self):
        self.client.force_login(self.staff_user)

        # Create TimetableEntry via dashboard
        create_resp = self.client.post(
            reverse("timetable:entry_create"),
            {
                "course": self.course.pk,
                "venue": self.venue.pk,
                "day_of_week": TimetableEntry.DayOfWeek.THURSDAY,
                "start_time": "09:00",
                "end_time": "11:00",
            },
            follow=True,
        )
        self.assertEqual(create_resp.status_code, 200)
        entry = TimetableEntry.objects.get(course=self.course)

        # Attempt conflicting entry via dashboard
        conflict_resp = self.client.post(
            reverse("timetable:entry_create"),
            {
                "course": self.course.pk,
                "venue": self.venue.pk,
                "day_of_week": TimetableEntry.DayOfWeek.THURSDAY,
                "start_time": "10:00",
                "end_time": "12:00",
            },
        )
        self.assertEqual(conflict_resp.status_code, 200)
        self.assertContains(conflict_resp, "Venue scheduling conflict")
        self.assertContains(conflict_resp, "PHY 101")

        # Edit existing entry without self-conflict
        edit_resp = self.client.post(
            reverse("timetable:entry_edit", args=[entry.pk]),
            {
                "course": self.course.pk,
                "venue": self.venue.pk,
                "day_of_week": TimetableEntry.DayOfWeek.THURSDAY,
                "start_time": "09:30",
                "end_time": "11:00",
            },
            follow=True,
        )
        self.assertEqual(edit_resp.status_code, 200)
        entry.refresh_from_db()
        self.assertEqual(entry.start_time, time(9, 30))

        # Delete entry
        del_resp = self.client.post(
            reverse("timetable:entry_delete", args=[entry.pk]),
            follow=True,
        )
        self.assertEqual(del_resp.status_code, 200)
        self.assertFalse(TimetableEntry.objects.filter(pk=entry.pk).exists())

    def test_seed_timetable_command_is_idempotent(self):
        call_command("seed_timetable")
        first_count = TimetableEntry.objects.count()
        self.assertGreater(first_count, 0)

        User = get_user_model()
        admin = User.objects.get(username="admin")
        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.check_password("admin123"))

        # Re-run should not duplicate entries
        call_command("seed_timetable")
        self.assertEqual(TimetableEntry.objects.count(), first_count)
