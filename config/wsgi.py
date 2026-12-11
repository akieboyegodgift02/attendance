"""WSGI config for the University Class Timetable project."""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.production")

application = get_wsgi_application()

# Vercel @vercel/python looks for `app` or `application`.
app = application
