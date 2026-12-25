"""Django settings. App-specific options live in config.py."""
import os
from urllib.parse import unquote, urlsplit

from .config import settings as app_settings
from .security import logging_config

DEBUG = os.getenv("DJANGO_DEBUG", "0") == "1"
SECRET_KEY = app_settings.secret_key
if len(SECRET_KEY) < 32 and not DEBUG:
    # a short or missing key makes login tokens forgeable: refuse to start rather than run insecurely
    raise RuntimeError("JOBAGENT_SECRET_KEY must be set to a random string of at least 32 characters "
                       "(python -c \"import secrets; print(secrets.token_urlsafe(48))\")")
SECRET_KEY = SECRET_KEY or "dev-only-insecure-key-" + "x" * 32
LOGGING = logging_config(DEBUG)
ALLOWED_HOSTS = ["127.0.0.1", "localhost", "testserver", ".devtunnels.ms",
                 *filter(None, os.getenv("DOMAIN", "").split(",")),
                 *filter(None, os.getenv("DJANGO_ALLOWED_HOSTS", "").split(","))]

if os.getenv("JOBAGENT_LAN") == "1":  # phone/APK access over your Wi-Fi (see README)
    ALLOWED_HOSTS.append("*")

INSTALLED_APPS = ["django.contrib.contenttypes", "django.contrib.auth", "jobagent"]
# The API signs in with bearer tokens and sets no cookies, so there is no CSRF surface.
MIDDLEWARE = ["jobagent.security.hardening_middleware",
              "django.middleware.security.SecurityMiddleware", "django.middleware.common.CommonMiddleware"]
# Request size limits: JSON bodies up to 2 MB; resume uploads are capped separately at 5 MB.
DATA_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 6 * 1024 * 1024
DATA_UPLOAD_MAX_NUMBER_FIELDS = 200
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https") if os.getenv("JOBAGENT_TRUST_PROXY") == "1" else None
SECURE_REFERRER_POLICY = "no-referrer"
X_FRAME_OPTIONS = "DENY"
ROOT_URLCONF = "jobagent.urls"
AUTH_USER_MODEL = "jobagent.User"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
PASSWORD_HASHERS = ["django.contrib.auth.hashers.PBKDF2PasswordHasher",
                    "jobagent.hashers.LegacyPBKDF2Hasher"]  # accounts imported from the SQLite version
AUTH_PASSWORD_VALIDATORS = []  # strength rules live in jobagent.security.password_problem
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


DATABASES = {"default": {**_database(), "CONN_MAX_AGE": int(os.getenv("DB_CONN_MAX_AGE", "60")),
                         "CONN_HEALTH_CHECKS": True}}
