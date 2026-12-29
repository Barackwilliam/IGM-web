"""Production na staging. Variable ikikosekana mfumo unakataa kuwaka."""

from django.core.exceptions import ImproperlyConfigured

from config.buckets import bucket_storages

from .base import *


def required(name):
    value = env(name, default="")
    if not value:
        raise ImproperlyConfigured(f"Environment variable {name} inahitajika.")
    return value


def required_list(name):
    return [item.strip() for item in required(name).split(",") if item.strip()]


SECRET_KEY = required("SECRET_KEY")
ALLOWED_HOSTS = required_list("ALLOWED_HOSTS")
CSRF_TRUSTED_ORIGINS = required_list("CSRF_TRUSTED_ORIGINS")

DATABASES = {"default": env.db_url_config(required("DATABASE_URL"))}
if DATABASES["default"]["ENGINE"] != "django.db.backends.postgresql":
    raise ImproperlyConfigured("Production inatumia PostgreSQL pekee.")
DATABASES["default"]["CONN_MAX_AGE"] = 60
DATABASES["default"]["CONN_HEALTH_CHECKS"] = True
DATABASES["default"].setdefault("OPTIONS", {}).setdefault("sslmode", "require")

STORAGES["staticfiles"] = {
    "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
}

# Tupu = disk ya server, ambayo Render inaifuta kila deploy.
if env("S3_ENDPOINT", default=""):
    STORAGES |= bucket_storages(
        endpoint=required("S3_ENDPOINT"),
        region=required("S3_REGION"),
        access_key=required("S3_ACCESS_KEY_ID"),
        secret_key=required("S3_SECRET_ACCESS_KEY"),
    )

# Render inamalizia TLS kwenye proxy yake na kuweka header hii.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
# Render iko nyuma ya Cloudflare, ambayo inaandika header hii upya. X-Forwarded-For haiaminiki:
# mteja anaweza kuijaza mwenyewe.
CLIENT_IP_HEADER = "HTTP_CF_CONNECTING_IP"
SECURE_SSL_REDIRECT = True
SECURE_REDIRECT_EXEMPT = [r"^healthz$"]
SECURE_HSTS_SECONDS = 60 * 60 * 24 * 30
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

# Subdomains na preload haviwashwi hadi domain ya IGM ithibitishwe kuwa HTTPS kote.
SILENCED_SYSTEM_CHECKS = ["security.W005", "security.W021"]
