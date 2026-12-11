from datetime import time

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from timetable.models import Course, Department, TimetableEntry, Venue


class Command(BaseCommand):
    help = "Seed realistic departments, courses, venues, non-conflicting schedules, and default admin user."

    @transaction.atomic
    def handle(self, *args, **options):
        User = get_user_model()
        admin_user, user_created = User.objects.get_or_create(
            username="admin",
            defaults={
                "email": "admin@university.edu",
                "is_staff": True,
                "is_superuser": True,
            },
        )
        if user_created or not admin_user.check_password("admin123"):
            admin_user.set_password("admin123")
            admin_user.is_staff = True
            admin_user.is_superuser = True
            admin_user.save()

        self.stdout.write(
            self.style.SUCCESS(
                f"Admin user ready: admin / admin123 ({'created' if user_created else 'verified'})"
            )
        )

        departments_data = [
            ("CSC", "Computer Science"),
            ("ENG", "Electrical & Electronics Engineering"),
            ("MTH", "Mathematics"),
            ("PHY", "Physics"),
        ]
        departments = {}
        for code, name in departments_data:
            dept, _ = Department.objects.update_or_create(
                code=code,
                defaults={"name": name},
            )
            departments[code] = dept

        venues_data = [
            ("LT1", 250),
            ("LT2", 180),
            ("Faculty Auditorium", 500),
            ("CS Lab A", 60),
            ("Seminar Room 204", 45),
        ]
        venues = {}
        for name, capacity in venues_data:
            venue, _ = Venue.objects.update_or_create(
                name=name,
                defaults={"capacity": capacity},
            )
            venues[name] = venue

        courses_data = [
            ("CSC 101", "Introduction to Computing", "CSC", Course.AcademicLevel.LEVEL_100),
            ("CSC 201", "Computer Programming II", "CSC", Course.AcademicLevel.LEVEL_200),
            ("CSC 301", "Data Structures & Algorithms", "CSC", Course.AcademicLevel.LEVEL_300),
            ("CSC 305", "Operating Systems", "CSC", Course.AcademicLevel.LEVEL_300),
            ("CSC 401", "Software Engineering", "CSC", Course.AcademicLevel.LEVEL_400),
            ("CSC 405", "Database Management Systems", "CSC", Course.AcademicLevel.LEVEL_400),
            ("ENG 102", "Engineering Mechanics", "ENG", Course.AcademicLevel.LEVEL_100),
            ("ENG 204", "Circuit Theory & Electronics", "ENG", Course.AcademicLevel.LEVEL_200),
            ("ENG 301", "Signals & Systems", "ENG", Course.AcademicLevel.LEVEL_300),
            ("ENG 501", "Control Systems Design", "ENG", Course.AcademicLevel.LEVEL_500),
            ("MTH 101", "Elementary Calculus & Algebra", "MTH", Course.AcademicLevel.LEVEL_100),
            ("MTH 202", "Linear Algebra II", "MTH", Course.AcademicLevel.LEVEL_200),
            ("MTH 304", "Numerical Analysis", "MTH", Course.AcademicLevel.LEVEL_300),
            ("PHY 101", "General Physics I (Mechanics)", "PHY", Course.AcademicLevel.LEVEL_100),
            ("PHY 203", "Electromagnetism", "PHY", Course.AcademicLevel.LEVEL_200),
        ]
        courses = {}
        for code, title, dept_code, level in courses_data:
            course, _ = Course.objects.update_or_create(
                code=code,
                defaults={
                    "title": title,
                    "department": departments[dept_code],
                    "level": level,
                },
            )
            courses[code] = course

        # Carefully planned non-conflicting weekly schedule (including back-to-back slots)
        schedule_data = [
            # Monday
            ("CSC 101", "Faculty Auditorium", TimetableEntry.DayOfWeek.MONDAY, time(8, 0), time(10, 0)),
            ("MTH 101", "Faculty Auditorium", TimetableEntry.DayOfWeek.MONDAY, time(10, 0), time(12, 0)),
            ("CSC 301", "LT1", TimetableEntry.DayOfWeek.MONDAY, time(9, 0), time(11, 0)),
            ("ENG 204", "LT2", TimetableEntry.DayOfWeek.MONDAY, time(11, 0), time(13, 0)),
            ("CSC 401", "Seminar Room 204", TimetableEntry.DayOfWeek.MONDAY, time(14, 0), time(16, 0)),
            # Tuesday
            ("PHY 101", "Faculty Auditorium", TimetableEntry.DayOfWeek.TUESDAY, time(8, 0), time(10, 0)),
            ("CSC 201", "CS Lab A", TimetableEntry.DayOfWeek.TUESDAY, time(10, 0), time(12, 0)),
            ("ENG 301", "LT1", TimetableEntry.DayOfWeek.TUESDAY, time(10, 0), time(12, 0)),
            ("CSC 305", "LT1", TimetableEntry.DayOfWeek.TUESDAY, time(12, 0), time(14, 0)),
            ("MTH 202", "LT2", TimetableEntry.DayOfWeek.TUESDAY, time(14, 0), time(16, 0)),
            # Wednesday
            ("ENG 102", "LT1", TimetableEntry.DayOfWeek.WEDNESDAY, time(8, 0), time(10, 0)),
            ("CSC 405", "CS Lab A", TimetableEntry.DayOfWeek.WEDNESDAY, time(10, 0), time(12, 0)),
            ("MTH 304", "LT2", TimetableEntry.DayOfWeek.WEDNESDAY, time(11, 0), time(13, 0)),
            ("CSC 301", "LT1", TimetableEntry.DayOfWeek.WEDNESDAY, time(13, 0), time(15, 0)),
            ("ENG 501", "Seminar Room 204", TimetableEntry.DayOfWeek.WEDNESDAY, time(15, 0), time(17, 0)),
            # Thursday
            ("MTH 101", "Faculty Auditorium", TimetableEntry.DayOfWeek.THURSDAY, time(8, 0), time(10, 0)),
            ("CSC 201", "LT1", TimetableEntry.DayOfWeek.THURSDAY, time(10, 0), time(12, 0)),
            ("PHY 203", "LT2", TimetableEntry.DayOfWeek.THURSDAY, time(10, 0), time(12, 0)),
            ("CSC 305", "CS Lab A", TimetableEntry.DayOfWeek.THURSDAY, time(13, 0), time(15, 0)),
            ("CSC 401", "LT1", TimetableEntry.DayOfWeek.THURSDAY, time(14, 0), time(16, 0)),
            # Friday
            ("CSC 101", "LT1", TimetableEntry.DayOfWeek.FRIDAY, time(8, 0), time(10, 0)),
            ("ENG 204", "LT2", TimetableEntry.DayOfWeek.FRIDAY, time(9, 0), time(11, 0)),
            ("CSC 405", "Seminar Room 204", TimetableEntry.DayOfWeek.FRIDAY, time(11, 0), time(13, 0)),
            ("ENG 501", "LT1", TimetableEntry.DayOfWeek.FRIDAY, time(14, 0), time(16, 0)),
        ]

        created_count = 0
        for course_code, venue_name, day, start, end in schedule_data:
            course = courses[course_code]
            venue = venues[venue_name]
            exists = TimetableEntry.objects.filter(
                course=course,
                venue=venue,
                day_of_week=day,
                start_time=start,
                end_time=end,
            ).exists()
            if not exists:
                entry = TimetableEntry(
                    course=course,
                    venue=venue,
                    day_of_week=day,
                    start_time=start,
                    end_time=end,
                )
                entry.full_clean()
                entry.save()
                created_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {len(departments)} departments, {len(venues)} venues, "
                f"{len(courses)} courses, and {created_count} new timetable entries "
                f"({TimetableEntry.objects.count()} total entries)."
            )
        )
