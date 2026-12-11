from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Case, IntegerField, Q, Value, When


class Department(models.Model):
    """Academic department offering courses."""

    name = models.CharField(max_length=120, unique=True)
    code = models.CharField(max_length=16, unique=True)

    class Meta:
        ordering = ["code"]

    def clean(self):
        super().clean()
        if self.code:
            self.code = self.code.strip().upper()
        if self.name:
            self.name = self.name.strip()

    def save(self, *args, **kwargs):
        if self.code:
            self.code = self.code.strip().upper()
        if self.name:
            self.name = self.name.strip()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.code} — {self.name}"


class Course(models.Model):
    """University course belonging to a department and academic level."""

    class AcademicLevel(models.IntegerChoices):
        LEVEL_100 = 100, "100L"
        LEVEL_200 = 200, "200L"
        LEVEL_300 = 300, "300L"
        LEVEL_400 = 400, "400L"
        LEVEL_500 = 500, "500L"

    code = models.CharField(max_length=20, unique=True)
    title = models.CharField(max_length=200)
    department = models.ForeignKey(
        Department,
        on_delete=models.CASCADE,
        related_name="courses",
    )
    level = models.IntegerField(
        choices=AcademicLevel.choices,
        default=AcademicLevel.LEVEL_100,
    )

    class Meta:
        ordering = ["code"]

    def clean(self):
        super().clean()
        if self.code:
            self.code = " ".join(self.code.strip().upper().split())
        if self.title:
            self.title = self.title.strip()

    def save(self, *args, **kwargs):
        if self.code:
            self.code = " ".join(self.code.strip().upper().split())
        if self.title:
            self.title = self.title.strip()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.code} — {self.title}"


class Venue(models.Model):
    """Lecture hall, laboratory, or auditorium."""

    name = models.CharField(max_length=100, unique=True)
    capacity = models.PositiveIntegerField(validators=[MinValueValidator(1)])

    class Meta:
        ordering = ["name"]

    def clean(self):
        super().clean()
        if self.name:
            self.name = self.name.strip()

    def save(self, *args, **kwargs):
        if self.name:
            self.name = self.name.strip()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} (Cap: {self.capacity})"


class TimetableEntryQuerySet(models.QuerySet):
    """Custom queryset helpers for ordering and filtering timetable entries."""

    def ordered_weekly(self):
        day_order = Case(
            When(day_of_week="Monday", then=Value(1)),
            When(day_of_week="Tuesday", then=Value(2)),
            When(day_of_week="Wednesday", then=Value(3)),
            When(day_of_week="Thursday", then=Value(4)),
            When(day_of_week="Friday", then=Value(5)),
            default=Value(99),
            output_field=IntegerField(),
        )
        return self.annotate(_day_order=day_order).order_by(
            "_day_order", "start_time", "end_time", "course__code"
        )

    def for_filters(self, department=None, level=None, query=None):
        qs = self.select_related("course", "course__department", "venue")
        if department:
            dept_val = str(department).strip()
            if dept_val.isdigit():
                qs = qs.filter(course__department_id=int(dept_val))
            else:
                qs = qs.filter(course__department__code__iexact=dept_val)
        if level:
            try:
                qs = qs.filter(course__level=int(level))
            except (TypeError, ValueError):
                pass
        if query:
            q = str(query).strip()
            if q:
                qs = qs.filter(
                    Q(course__code__icontains=q)
                    | Q(course__title__icontains=q)
                    | Q(venue__name__icontains=q)
                    | Q(course__department__code__icontains=q)
                )
        return qs


class TimetableEntry(models.Model):
    """Scheduled class session linking a course, venue, weekday, and time range."""

    class DayOfWeek(models.TextChoices):
        MONDAY = "Monday", "Monday"
        TUESDAY = "Tuesday", "Tuesday"
        WEDNESDAY = "Wednesday", "Wednesday"
        THURSDAY = "Thursday", "Thursday"
        FRIDAY = "Friday", "Friday"

    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="timetable_entries",
    )
    venue = models.ForeignKey(
        Venue,
        on_delete=models.CASCADE,
        related_name="timetable_entries",
    )
    day_of_week = models.CharField(
        max_length=16,
        choices=DayOfWeek.choices,
    )
    start_time = models.TimeField()
    end_time = models.TimeField()

    objects = TimetableEntryQuerySet.as_manager()

    class Meta:
        verbose_name = "Timetable Entry"
        verbose_name_plural = "Timetable Entries"
        ordering = ["day_of_week", "start_time", "course__code"]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_time__gt=models.F("start_time")),
                name="timetable_entry_end_after_start",
            ),
        ]

    @classmethod
    def find_venue_conflicts(
        cls, *, venue, day_of_week, start_time, end_time, exclude_pk=None
    ):
        """
        Return existing entries in the same venue on the same day whose intervals overlap:
        existing.start_time < new.end_time AND existing.end_time > new.start_time.
        Adjacent classes (e.g., 10:00-11:00 and 11:00-12:00) do not satisfy strict inequality
        and are therefore permitted.
        """
        conflicts = cls.objects.select_related("course", "venue").filter(
            venue=venue,
            day_of_week=day_of_week,
            start_time__lt=end_time,
            end_time__gt=start_time,
        )
        if exclude_pk is not None:
            conflicts = conflicts.exclude(pk=exclude_pk)
        return conflicts.order_by("start_time")

    @staticmethod
    def format_conflict_message(venue, day_of_week, conflicts):
        """Build a clear, human-readable error identifying conflicting course(s)."""
        conflict_descriptions = [
            f"{c.course.code} ({c.course.title}, {c.start_time:%H:%M}–{c.end_time:%H:%M})"
            for c in conflicts
        ]
        joined = "; ".join(conflict_descriptions)
        return (
            f"Venue scheduling conflict: {venue.name} is already assigned on "
            f"{day_of_week} during this time to {joined}."
        )

    def clean(self):
        super().clean()

        if self.start_time is not None and self.end_time is not None:
            if self.end_time <= self.start_time:
                raise ValidationError(
                    {"end_time": "End time must be strictly after start time."}
                )

        if (
            self.venue_id
            and self.day_of_week
            and self.start_time is not None
            and self.end_time is not None
            and self.end_time > self.start_time
        ):
            conflicts = self.find_venue_conflicts(
                venue=self.venue,
                day_of_week=self.day_of_week,
                start_time=self.start_time,
                end_time=self.end_time,
                exclude_pk=self.pk,
            )
            if conflicts.exists():
                raise ValidationError(
                    self.format_conflict_message(self.venue, self.day_of_week, conflicts)
                )

    def __str__(self):
        return (
            f"{self.course.code} | {self.day_of_week} "
            f"{self.start_time:%H:%M}–{self.end_time:%H:%M} @ {self.venue.name}"
        )
