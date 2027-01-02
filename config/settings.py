import os
import sys
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
TEMPLATES_DIR = BASE_DIR / "templates"
# On Vercel the css/js/img files live in public/ (served directly by Vercel's CDN).
STATIC_DIR = BASE_DIR / "public" if (BASE_DIR / "public").is_dir() else BASE_DIR / "static"
ON_VERCEL = bool(os.getenv("VERCEL"))

load_dotenv(BASE_DIR / ".env")


def _env_bool(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


def _env_list(name: str, default: str = "") -> list:
    return [item.strip() for item in os.getenv(name, default).split(",") if item.strip()]


# APP_ENV=local (SQLite, DEBUG on) or APP_ENV=production (Supabase PostgreSQL, hardened).
APP_ENV = os.getenv("APP_ENV", "local").strip().lower()
if APP_ENV not in ("local", "production"):
    raise ImproperlyConfigured("APP_ENV must be 'local' or 'production'.")
IS_PRODUCTION = APP_ENV == "production"

# Render always sets RENDER=true. Refuse to start there with local settings, so the app can
# never silently run on a throw-away SQLite file in production.
if os.getenv("RENDER") and not IS_PRODUCTION:
    raise ImproperlyConfigured("Running on Render requires APP_ENV=production.")

DEBUG = False if IS_PRODUCTION else _env_bool("DEBUG", True)

SECRET_KEY = os.getenv("SECRET_KEY", "").strip()
if not SECRET_KEY:
    if IS_PRODUCTION:
        raise ImproperlyConfigured("SECRET_KEY environment variable is required in production.")
    SECRET_KEY = "local-development-only-secret-key"

_render_host = os.getenv("RENDER_EXTERNAL_HOSTNAME", "").strip()
ALLOWED_HOSTS = _env_list("ALLOWED_HOSTS", "" if IS_PRODUCTION else "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = _env_list(
    "CSRF_TRUSTED_ORIGINS", "" if IS_PRODUCTION else "http://127.0.0.1:8000,http://localhost:8000"
)
for _host in (_render_host, os.getenv("VERCEL_URL", "").strip(), os.getenv("VERCEL_PROJECT_PRODUCTION_URL", "").strip(),
              os.getenv("VERCEL_BRANCH_URL", "").strip()):
    if _host:
        ALLOWED_HOSTS.append(_host)
        CSRF_TRUSTED_ORIGINS.append(f"https://{_host}")
if IS_PRODUCTION and not ALLOWED_HOSTS:
    raise ImproperlyConfigured("ALLOWED_HOSTS is required in production (Render and Vercel host names are added automatically).")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third-party
    "rest_framework",
    "django_filters",
    "drf_spectacular",
    "apps.core",
    "apps.accounts",
    "apps.students",
    "apps.skills",
    "apps.assessments",
    "apps.roadmap",
    "apps.companies",
    "apps.placements",
    "apps.interviews",
    "apps.readiness",
    "apps.privacy",
    "apps.training",
    "apps.community",
    "apps.projects",
]

AUTH_USER_MODEL = "accounts.User"

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "apps.core.middleware.PrivateResponseMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [TEMPLATES_DIR],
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

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

def _database_from_url(url: str) -> dict:
    parsed = urlparse(url)
    if parsed.scheme == "sqlite":
        name = unquote(parsed.path[1:]) if parsed.path.startswith("/") else unquote(parsed.path)
        path = Path(name) if Path(name).is_absolute() else BASE_DIR / (name or "db.sqlite3")
        return {"ENGINE": "django.db.backends.sqlite3", "NAME": str(path), "OPTIONS": {"timeout": 20}}
    if parsed.scheme in ("postgres", "postgresql"):
        query = {k: v[-1] for k, v in parse_qs(parsed.query).items()}
        port = parsed.port or 5432
        config = {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": unquote(parsed.path.lstrip("/")) or "postgres",
            "USER": unquote(parsed.username or ""),
            "PASSWORD": unquote(parsed.password or ""),
            "HOST": parsed.hostname or "",
            "PORT": str(port),
            "CONN_MAX_AGE": 60,
            "CONN_HEALTH_CHECKS": True,
            "OPTIONS": {"sslmode": query.get("sslmode", "require")},
        }
        if port == 6543:  # Supabase transaction pooler: no persistent connections or server-side cursors
            config["CONN_MAX_AGE"] = 0
            config["DISABLE_SERVER_SIDE_CURSORS"] = True
        if not config["HOST"] or not config["USER"]:
            raise ImproperlyConfigured("DATABASE_URL must contain a user and host.")
        return config
    raise ImproperlyConfigured("DATABASE_URL must start with sqlite:/// or postgresql://")


_database_url = os.getenv("DATABASE_URL", "").strip()
if IS_PRODUCTION:
    if not _database_url.startswith(("postgres://", "postgresql://")):
        raise ImproperlyConfigured(
            "Production requires DATABASE_URL set to your Supabase PostgreSQL connection string "
            "(postgresql://...). SQLite is not used in production."
        )
elif not _database_url:
    _database_url = "sqlite:///db.sqlite3"

DATABASES = {"default": _database_from_url(_database_url)}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Kolkata"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATICFILES_DIRS = [STATIC_DIR]
STATIC_ROOT = BASE_DIR / "staticfiles"
try:
    STATIC_ROOT.mkdir(exist_ok=True)
except OSError:  # read-only file system (Vercel)
    pass
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}

# Resumes are private files and are never served from a public URL.
# Serverless file systems are read-only except /tmp, which is temporary. Resume TEXT is stored in the database.
MEDIA_ROOT = Path("/tmp/media") if ON_VERCEL else BASE_DIR / "media"
RESUMES_ROOT = MEDIA_ROOT / "resumes"
try:
    RESUMES_ROOT.mkdir(parents=True, exist_ok=True)
except OSError:
    pass

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Rate limits must be shared between serverless instances, so they are counted in the database there.
if _env_bool("USE_DB_CACHE", ON_VERCEL):
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.db.DatabaseCache", "LOCATION": "pp_cache"}}

SESSION_COOKIE_AGE = 60 * 60 * 8
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = IS_PRODUCTION
CSRF_COOKIE_HTTPONLY = False  # the frontend reads csrftoken to send X-CSRFToken
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = IS_PRODUCTION

SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
X_FRAME_OPTIONS = "DENY"
if IS_PRODUCTION:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")  # Render terminates TLS
    SECURE_SSL_REDIRECT = _env_bool("SECURE_SSL_REDIRECT", True)
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = False
    SECURE_REDIRECT_EXEMPT = [r"^healthz$"]

EMAIL_BACKEND = os.getenv("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = os.getenv("EMAIL_HOST", "")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = _env_bool("EMAIL_USE_TLS", True)
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "PlacePilot <no-reply@placepilot.local>")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"plain": {"format": "%(asctime)s %(levelname)s %(name)s: %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "stream": sys.stdout, "formatter": "plain"}},
    "root": {"handlers": ["console"], "level": os.getenv("LOG_LEVEL", "INFO" if IS_PRODUCTION else "WARNING")},
    "loggers": {"django.request": {"handlers": ["console"], "level": "ERROR", "propagate": False}},
}

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
    ],
    "DEFAULT_PAGINATION_CLASS": "apps.core.pagination.StandardPagination",
    "PAGE_SIZE": 20,
    "EXCEPTION_HANDLER": "apps.core.exceptions.api_exception_handler",
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "user": "600/hour",
        "ai": "30/hour",
        "login": "10/minute",
    },
}

SPECTACULAR_SETTINGS = {
    "TITLE": "PlacePilot API",
    "DESCRIPTION": "AI-Powered Training & Placement Support System REST API (v1)",
    "VERSION": "2.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
}

AI_PROVIDER = os.getenv("AI_PROVIDER", "gemini").strip().lower()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"
AI_TIMEOUT = max(5, min(120, int(os.getenv("AI_TIMEOUT", "30"))))
AI_MAX_RETRIES = max(0, min(5, int(os.getenv("AI_MAX_RETRIES", "2"))))
AI_DEMO_FALLBACK = os.getenv("AI_DEMO_FALLBACK", "True").strip().lower() not in ("0", "false", "no")

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "").strip()
GITHUB_API_TIMEOUT = max(3, min(60, int(os.getenv("GITHUB_API_TIMEOUT", "15"))))
GITHUB_CACHE_TTL_HOURS = max(1, min(168, int(os.getenv("GITHUB_CACHE_TTL_HOURS", "6"))))
GITHUB_MAX_FILES = max(1, min(30, int(os.getenv("GITHUB_MAX_FILES", "15"))))
GITHUB_MAX_FILE_BYTES = max(1000, min(500000, int(os.getenv("GITHUB_MAX_FILE_BYTES", "100000"))))

MAX_RESUME_MB = max(1, min(20, int(os.getenv("MAX_RESUME_MB", "5"))))
MAX_RESUME_BYTES = MAX_RESUME_MB * 1024 * 1024
MAX_RESUME_PAGES = max(1, min(10, int(os.getenv("MAX_RESUME_PAGES", "3"))))
DATA_UPLOAD_MAX_MEMORY_SIZE = MAX_RESUME_BYTES + 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = MAX_RESUME_BYTES + 1024 * 1024

DEMO_ACCOUNT_PASSWORD = os.getenv("DEMO_ACCOUNT_PASSWORD", "").strip()
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@placepilot.edu").strip()
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "").strip()
