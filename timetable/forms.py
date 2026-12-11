from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.core.exceptions import ValidationError

from .models import Course, Department, TimetableEntry, Venue


class EditorialFormMixin:
    """Apply consistent minimalist Material-inspired styling to form widgets."""

    INPUT_CLASS = (
        "w-full rounded-xl border border-zinc-300 bg-white px-3.5 py-2.5 text-sm "
        "text-[#1F1F1F] placeholder:text-[#5F6368] focus:border-[#1F1F1F] focus:outline-none "
        "focus:shadow-[0_0_0_3px_rgba(31,31,31,0.08)] transition-all"
    )
    SELECT_CLASS = (
        "w-full rounded-xl border border-zinc-300 bg-white px-3.5 py-2.5 text-sm "
        "text-[#1F1F1F] focus:border-[#1F1F1F] focus:outline-none "
        "focus:shadow-[0_0_0_3px_rgba(31,31,31,0.08)] transition-all"
    )

    def _apply_editorial_classes(self):
        for field in self.fields.values():
            widget = field.widget
            existing = widget.attrs.get("class", "")
            base_cls = (
                self.SELECT_CLASS
                if isinstance(widget, (forms.Select, forms.SelectMultiple))
                else self.INPUT_CLASS
            )
            widget.attrs["class"] = f"{base_cls} {existing}".strip()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_editorial_classes()


class DepartmentForm(EditorialFormMixin, forms.ModelForm):
    class Meta:
        model = Department
        fields = ["code", "name"]
        widgets = {
            "code": forms.TextInput(attrs={"placeholder": "e.g. CSC"}),
            "name": forms.TextInput(attrs={"placeholder": "e.g. Computer Science"}),
        }


class CourseForm(EditorialFormMixin, forms.ModelForm):
    class Meta:
        model = Course
        fields = ["code", "title", "department", "level"]
        widgets = {
            "code": forms.TextInput(attrs={"placeholder": "e.g. CSC 301"}),
            "title": forms.TextInput(attrs={"placeholder": "e.g. Data Structures & Algorithms"}),
        }


class VenueForm(EditorialFormMixin, forms.ModelForm):
    class Meta:
        model = Venue
        fields = ["name", "capacity"]
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "e.g. LT1 or Faculty Auditorium"}),
            "capacity": forms.NumberInput(attrs={"min": 1, "placeholder": "e.g. 200"}),
        }


class TimetableEntryForm(EditorialFormMixin, forms.ModelForm):
    class Meta:
        model = TimetableEntry
        fields = ["course", "venue", "day_of_week", "start_time", "end_time"]
        widgets = {
            "start_time": forms.TimeInput(
                attrs={"type": "time", "step": "60"},
                format="%H:%M",
            ),
            "end_time": forms.TimeInput(
                attrs={"type": "time", "step": "60"},
                format="%H:%M",
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["course"].queryset = Course.objects.select_related("department").order_by("code")
        self.fields["venue"].queryset = Venue.objects.order_by("name")
        self.fields["start_time"].input_formats = ["%H:%M", "%H:%M:%S"]
        self.fields["end_time"].input_formats = ["%H:%M", "%H:%M:%S"]

    def clean(self):
        cleaned_data = super().clean()
        venue = cleaned_data.get("venue")
        day_of_week = cleaned_data.get("day_of_week")
        start_time = cleaned_data.get("start_time")
        end_time = cleaned_data.get("end_time")

        if start_time is not None and end_time is not None:
            if end_time <= start_time:
                self.add_error("end_time", "End time must be strictly after start time.")
                return cleaned_data

        if venue and day_of_week and start_time is not None and end_time is not None:
            conflicts = TimetableEntry.find_venue_conflicts(
                venue=venue,
                day_of_week=day_of_week,
                start_time=start_time,
                end_time=end_time,
                exclude_pk=self.instance.pk,
            )
            if conflicts.exists():
                raise ValidationError(
                    TimetableEntry.format_conflict_message(venue, day_of_week, conflicts)
                )

        return cleaned_data

    def _post_clean(self):
        super()._post_clean()
        # Deduplicate error messages if both form.clean() and model.clean() raised the same error.
        if self._errors:
            for field, error_list in self._errors.items():
                seen = []
                for err in error_list:
                    if err not in seen:
                        seen.append(err)
                error_list[:] = seen


class AdminLoginForm(EditorialFormMixin, AuthenticationForm):
    username = forms.CharField(
        widget=forms.TextInput(attrs={"placeholder": "admin", "autofocus": True})
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={"placeholder": "••••••••"})
    )

