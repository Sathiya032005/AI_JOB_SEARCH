"""ASGI entry point. Run with uvicorn: browser automation needs one long-lived event loop."""
import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "jobagent.settings")
application = get_asgi_application()
