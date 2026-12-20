"""Django settings. App-specific options live in config.py."""
import os
from urllib.parse import unquote, urlsplit

from .config import settings as app_settings

SECRET_KEY = app_settings.secret_key
DEBUG = os.getenv("DJANGO_DEBUG", "0") == "1"
ALLOWED_HOSTS = ["127.0.0.1", "localhost", "testserver", ".devtunnels.ms",
                 *filter(None, os.getenv("DOMAIN", "").split(",")),
                 *filter(None, os.getenv("DJANGO_ALLOWED_HOSTS", "").split(","))]

INSTALLED_APPS = ["django.contrib.contenttypes", "django.contrib.auth", "jobagent"]
# The API signs in with bearer tokens and sets no cookies, so there is no CSRF surface.
MIDDLEWARE = ["django.middleware.security.SecurityMiddleware", "django.middleware.common.CommonMiddleware"]
ROOT_URLCONF = "jobagent.urls"
AUTH_USER_MODEL = "jobagent.User"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
PASSWORD_HASHERS = ["django.contrib.auth.hashers.PBKDF2PasswordHasher",
                    "jobagent.hashers.LegacyPBKDF2Hasher"]  # accounts imported from the SQLite version
USE_TZ = True
TIME_ZONE = "UTC"
APPEND_SLASH = False


def _database() -> dict:
    url = os.getenv("DATABASE_URL")
    if url:
        u = urlsplit(url)
        name, user, password = u.path.lstrip("/"), unquote(u.username or ""), unquote(u.password or "")
        host, port = u.hostname or "127.0.0.1", u.port or 5432
    else:
        name, user = os.getenv("POSTGRES_DB", "jobpilot"), os.getenv("POSTGRES_USER", "jobpilot")
        password = os.getenv("POSTGRES_PASSWORD", "")
        host, port = os.getenv("POSTGRES_HOST", "127.0.0.1"), os.getenv("POSTGRES_PORT", "5433")
    return {"ENGINE": "django.db.backends.postgresql", "NAME": name, "USER": user, "PASSWORD": password,
            "HOST": host, "PORT": port, "OPTIONS": {"connect_timeout": 10}}


DATABASES = {"default": _database()}
