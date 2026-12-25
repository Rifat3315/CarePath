"""
Django settings for the AI-Assisted Health Portal.

All secrets and environment-specific values come from environment variables
(see .env.example). Defaults are safe for local development.
"""
from pathlib import Path
import os
from urllib.parse import urlparse, unquote

try:
    from dotenv import load_dotenv
except ImportError:  # python-dotenv is optional
    load_dotenv = None

BASE_DIR = Path(__file__).resolve().parent.parent

if load_dotenv:
    load_dotenv(BASE_DIR / ".env")


def env(key, default=None):
    return os.environ.get(key, default)


def env_bool(key, default=False):
    return str(env(key, str(default))).lower() in {"1", "true", "yes", "on"}


SECRET_KEY = env("SECRET_KEY", "dev-insecure-change-me")
DEBUG = env_bool("DEBUG", True)
ALLOWED_HOSTS = [h.strip() for h in env("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h.strip()]
CSRF_TRUSTED_ORIGINS = [o.strip() for o in env("CSRF_TRUSTED_ORIGINS", "").split(",") if o.strip()]

# Render sets this automatically
RENDER_HOST = env("RENDER_EXTERNAL_HOSTNAME")
if RENDER_HOST:
    ALLOWED_HOSTS.append(RENDER_HOST)
    CSRF_TRUSTED_ORIGINS.append(f"https://{RENDER_HOST}")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    # project apps
    "core",
    "accounts",
    "health",
    "catalog",
    "orders",
    "hospitals",
    "recommender",
    "chatbot",
    "dashboard",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",  # picks English or Bangla from the language cookie
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

try:  # whitenoise is only needed in production; skip if missing locally
    import whitenoise  # noqa: F401
except ImportError:
    MIDDLEWARE.remove("whitenoise.middleware.WhiteNoiseMiddleware")

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.site",
                "orders.context_processors.cart",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"


# ---------------------------------------------------------------------------
# Database
#   DB_ENGINE=mysql  -> local MySQL (XAMPP / MySQL Community)
#   DATABASE_URL=mysql://user:pass@host:port/db  -> hosted MySQL (e.g. Aiven)
#   otherwise        -> SQLite (zero setup, good for a quick demo)
# ---------------------------------------------------------------------------
def _mysql_options():
    opts = {"charset": "utf8mb4", "init_command": "SET sql_mode='STRICT_TRANS_TABLES'"}
    ca = env("DB_SSL_CA")
    if ca:
        opts["ssl"] = {"ca": ca}
    elif env_bool("DB_SSL_REQUIRED", False):
        opts["ssl_mode"] = "REQUIRED"
    return opts


DATABASE_URL = env("DATABASE_URL")
if DATABASE_URL:
    u = urlparse(DATABASE_URL)
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.mysql",
            "NAME": u.path.lstrip("/"),
            "USER": unquote(u.username or ""),
            "PASSWORD": unquote(u.password or ""),
            "HOST": u.hostname or "localhost",
            "PORT": str(u.port or 3306),
            "OPTIONS": _mysql_options(),
        }
    }
elif env("DB_ENGINE", "sqlite") == "mysql":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.mysql",
            "NAME": env("DB_NAME", "health_portal"),
            "USER": env("DB_USER", "root"),
            "PASSWORD": env("DB_PASSWORD", ""),
            "HOST": env("DB_HOST", "127.0.0.1"),
            "PORT": env("DB_PORT", "3306"),
            "OPTIONS": _mysql_options(),
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "core:home"
LOGOUT_REDIRECT_URL = "core:home"

LANGUAGE_CODE = "en"
# The two site languages. The navbar switch sets a cookie; LocaleMiddleware reads it on every request.
# Our own text is translated with core/i18n.py (one English -> Bangla dictionary).
LANGUAGES = [("en", "English"), ("bn", "বাংলা")]
TIME_ZONE = "Asia/Dhaka"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"
        if not DEBUG and "whitenoise.middleware.WhiteNoiseMiddleware" in MIDDLEWARE
        else "django.contrib.staticfiles.storage.StaticFilesStorage"
    },
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------------------
# Email (console in development; Gmail SMTP with an app password in production)
# ---------------------------------------------------------------------------
if env("EMAIL_HOST_USER"):
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_HOST = env("EMAIL_HOST", "smtp.gmail.com")
    EMAIL_PORT = int(env("EMAIL_PORT", "587"))
    EMAIL_USE_TLS = True
    EMAIL_HOST_USER = env("EMAIL_HOST_USER")
    EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", "")
else:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", "AI Health Portal <no-reply@healthportal.local>")

# ---------------------------------------------------------------------------
# Payment: aamarPay sandbox. The public test store works out of the box (no account needed).
# Set AAMARPAY_ENABLED=False to use the built-in demo payment instead (works without internet).
# ---------------------------------------------------------------------------
AAMARPAY = {
    "ENABLED": env_bool("AAMARPAY_ENABLED", False),  # optional second gateway; SSLCommerz is the main one
    "STORE_ID": env("AAMARPAY_STORE_ID", "aamarpaytest"),
    "SIGNATURE_KEY": env("AAMARPAY_SIGNATURE_KEY", "dbb74894e82415a2f7ff0ec3a97e4183"),
    "SANDBOX": env_bool("AAMARPAY_SANDBOX", True),
}

# ---------------------------------------------------------------------------
# Payment: bKash Tokenized Checkout sandbox (optional). The option appears when all four keys are set.
# ---------------------------------------------------------------------------
BKASH = {
    "APP_KEY": env("BKASH_APP_KEY", ""),
    "APP_SECRET": env("BKASH_APP_SECRET", ""),
    "USERNAME": env("BKASH_USERNAME", ""),
    "PASSWORD": env("BKASH_PASSWORD", ""),
    "SANDBOX": env_bool("BKASH_SANDBOX", True),
}

# ---------------------------------------------------------------------------
# Payment: SSLCommerz sandbox (optional) (free test store). Leave blank to hide the option.
# ---------------------------------------------------------------------------
SSLCOMMERZ = {
    "ENABLED": env_bool("SSLCOMMERZ_ENABLED", True),
    # SSLCommerz's public sandbox store; put your own sandbox store id/password in .env to use that instead
    "STORE_ID": env("SSLCOMMERZ_STORE_ID", "") or "testbox",
    "STORE_PASSWORD": env("SSLCOMMERZ_STORE_PASSWORD", "") or "qwerty",
    "SANDBOX": env_bool("SSLCOMMERZ_SANDBOX", True),
}

# ---------------------------------------------------------------------------
# AI assistant: free LLM providers. With no key the assistant still works in
# "offline" mode (answers built from retrieved portal content).
# ---------------------------------------------------------------------------
LLM = {
    "PROVIDER": env("LLM_PROVIDER", "gemini"),  # gemini | groq | none
    "GEMINI_API_KEY": env("GEMINI_API_KEY", ""),
    "GEMINI_MODEL": env("GEMINI_MODEL", "gemini-flash-latest"),
    "GROQ_API_KEY": env("GROQ_API_KEY", ""),
    "GROQ_MODEL": env("GROQ_MODEL", "llama-3.3-70b-versatile"),
    "TIMEOUT": int(env("LLM_TIMEOUT", "20")),
}

ML_MODEL_DIR = BASE_DIR / "ml_models"
REPORTS_DIR = BASE_DIR / "reports"

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", True)
    SECURE_HSTS_SECONDS = int(env("SECURE_HSTS_SECONDS", "3600"))

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO" if not DEBUG else "WARNING"},
}
