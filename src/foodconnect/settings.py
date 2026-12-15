"""
Django settings for foodconnect project.
"""

import os
from pathlib import Path
import environ

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# Initialize environment variables
env = environ.Env(
    DEBUG=(bool, False),
    ALLOWED_HOSTS=(list, ["localhost", "127.0.0.1"]),
    DATABASE_URL=(str, "sqlite:///db.sqlite3"),
)

# Read .env file from the repository root (one level up from BASE_DIR)
env_file = BASE_DIR.parent / ".env"
if env_file.exists():
    environ.Env.read_env(str(env_file))

# Security keys
SECRET_KEY = env("SECRET_KEY", default="django-insecure-fallback-secret-key-for-local-dev-only")
DEBUG = env("DEBUG")
ALLOWED_HOSTS = env("ALLOWED_HOSTS")

# Application definition
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # FoodConnect modules
    "accounts.apps.AccountsConfig",
    "donations.apps.DonationsConfig",
    "events.apps.EventsConfig",
    "analytics.apps.AnalyticsConfig",
    "core.apps.CoreConfig",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "accounts.middleware.BannedUserMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "foodconnect.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "foodconnect.wsgi.application"

# Database connection using universal DATABASE_URL
DATABASES = {
    "default": env.db("DATABASE_URL")
}

# Ensure SQLite database path is absolute relative to BASE_DIR to support varying execution working directories
if DATABASES["default"]["ENGINE"] == "django.db.backends.sqlite3":
    import os
    db_name = DATABASES["default"]["NAME"]
    if not os.path.isabs(db_name):
        DATABASES["default"]["NAME"] = str(BASE_DIR / db_name)

# Custom User Model
AUTH_USER_MODEL = "accounts.User"

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

# Authentication URL config
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "dashboard"
LOGOUT_REDIRECT_URL = "core:home"

# Internationalization
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

# Static files (CSS, JavaScript, Images)
STATIC_URL = "static/"
STATICFILES_DIRS = [
    BASE_DIR / "static",
]
STATIC_ROOT = BASE_DIR.parent / "staticfiles"

# Media files
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

# Default primary key field type
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

PRODUCTION = env.bool("FOODCONNECT_PRODUCTION", default=False)
if not PRODUCTION and (preview_host := os.getenv("FOODCONNECT_PREVIEW_HOST")):
    ALLOWED_HOSTS = [*ALLOWED_HOSTS, preview_host]
    # Codespaces rewrites the browser Origin to HTTP localhost while forwarding HTTPS.
    preview_port = int(os.environ["FOODCONNECT_PREVIEW_PORT"])
    CSRF_TRUSTED_ORIGINS = [f"https://{preview_host}", f"http://localhost:{preview_port}"]
    LOGGING = {
        "version": 1,
        "disable_existing_loggers": False,
        "handlers": {"console": {"class": "logging.StreamHandler"}},
        "loggers": {"django.security.csrf": {"handlers": ["console"], "level": "WARNING", "propagate": False}},
    }

if PRODUCTION:
    from django.core.exceptions import ImproperlyConfigured

    DEBUG = False
    SECRET_KEY = env.str("SECRET_KEY")
    ALLOWED_HOSTS = env.list("ALLOWED_HOSTS")
    if not SECRET_KEY or "*" in ALLOWED_HOSTS or DATABASES["default"]["ENGINE"] != "django.db.backends.mysql":
        raise ImproperlyConfigured("Production requires a secret, explicit hosts and MySQL")
    DATABASES["default"]["OPTIONS"] = {"ssl": {"ca": env.str("MYSQL_CA")}, "ssl_mode": "VERIFY_IDENTITY"}
    CSRF_TRUSTED_ORIGINS = ["https://" + host for host in ALLOWED_HOSTS]
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 3600
    STORAGES = {
        "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
        "default": {
            "BACKEND": "storages.backends.s3.S3Storage",
            "OPTIONS": {
                "bucket_name": env.str("MEDIA_BUCKET"),
                "endpoint_url": env.str("MEDIA_ENDPOINT"),
                "access_key": env.str("MEDIA_ACCESS_KEY"),
                "secret_key": env.str("MEDIA_SECRET_KEY"),
                "region_name": env.str("MEDIA_REGION"),
                "file_overwrite": False,
                "querystring_auth": True,
                "querystring_expire": 120,
                "signature_version": "s3v4",
            },
        },
    }


# A process-private scratch database, never the configured application database.
import tempfile
DEMO_ENABLED = env.bool("FOODCONNECT_DEMO", default=True)
if DEMO_ENABLED:
    _demo_directory = tempfile.TemporaryDirectory(prefix="foodconnect-")
    DATABASES["simulation"] = {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": str(Path(_demo_directory.name) / "simulation.sqlite3"),
        "OPTIONS": {"transaction_mode": "IMMEDIATE"},
    }
    DATABASE_ROUTERS = ["core.state.StateRouter"]
    MIDDLEWARE.insert(2, "core.simulation.preview")
    MESSAGE_STORAGE = "django.contrib.messages.storage.session.SessionStorage"
