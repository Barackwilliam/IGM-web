"""Settings zinazotumika kwenye mazingira yote."""

from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env")

DEBUG = False

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.humanize",
    "whitenoise.runserver_nostatic",
    "django.contrib.staticfiles",
    "rest_framework",
    "audit",
    "accounts",
    "sellers",
    "catalog",
    "assistant",
    "delivery",
    "orders",
    "payments",
    "ledger",
    "refunds",
    "payouts",
    "tracking",
    "reports",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.gzip.GZipMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "config.middleware.english_by_default",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "accounts.middleware.staff_two_step",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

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
                "orders.context.cart_count",
                "orders.context.new_shop_orders",
            ],
        },
    },
]

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_USER_MODEL = "accounts.User"
AUTHENTICATION_BACKENDS = ["accounts.backends.PhoneOrEmailBackend"]
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
        "OPTIONS": {"user_attributes": ["phone", "email", "full_name"]},
    },
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en"
LANGUAGES = [("en", "English"), ("sw", "Kiswahili")]
LOCALE_PATHS = [BASE_DIR / "locale"]
FORMAT_MODULE_PATH = ["config.formats"]
TIME_ZONE = "Africa/Dar_es_Salaam"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    # Picha za ushahidi: hazina URL ya wazi, zinatolewa na view inayokagua ruhusa.
    "private": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
        "OPTIONS": {"location": BASE_DIR / "private"},
    },
}

LOGIN_URL = "login"
LOGOUT_REDIRECT_URL = "login"

# OpenStreetMap ni ya kujengea tu; production itumie provider wa kulipia.
MAP_TILES = env("MAP_TILES", default="https://tile.openstreetmap.org/{z}/{x}/{y}.png")
MAP_ATTRIBUTION = env(
    "MAP_ATTRIBUTION",
    default='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
)

# Njia na muda wa kufika. Bila key ni makadirio ya umbali, bila mstari wa njia.
ORS_API_KEY = env("ORS_API_KEY", default="")
ROUTE_PROVIDER = f"tracking.routes.{'OpenRouteService' if ORS_API_KEY else 'Estimate'}"
# True = ukurasa wa mtu wa delivery una kitufe cha safari ya mfano (dev na maonyesho tu).
PRACTICE_DRIVING = False

# API imefungwa kwa default; endpoint ya wazi lazima iseme hivyo yenyewe.
REST_FRAMEWORK = {
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
}

# Header yenye IP halisi ya mteja. Production inapitia proxy, kwa hiyo ina yake.
CLIENT_IP_HEADER = "REMOTE_ADDR"

# Staff na Admin wanahitaji code ya app baada ya password. Inazimwa dev na kwenye maonyesho tu.
STAFF_TWO_STEP = True

# Class ya kampuni ya SMS. Tupu = simu haziwezi kuthibitishwa, kwa hiyo hakuna anayeagiza.
SMS_PROVIDER = ""

# Class ya provider wa malipo. Tupu = malipo hayajafunguliwa.
PAYMENT_PROVIDER = ""

# AI ya muuzaji. Bila key inazimika, na muuzaji anaandika mwenyewe.
GEMINI_API_KEY = env("GEMINI_API_KEY", default="")
GEMINI_MODEL = env("GEMINI_MODEL", default="gemini-3.5-flash-lite")
AI_DAILY_LIMIT_PER_SHOP = 10
AI_MONTHLY_LIMIT = env.int("AI_MONTHLY_LIMIT", default=3000)

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "simple": {"format": "{asctime} {levelname} {name}: {message}", "style": "{"},
    },
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "simple"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}
