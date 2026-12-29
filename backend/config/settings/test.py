from .dev import *

DEBUG = False
SECRET_KEY = "test-only"
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]  # haraka, tests tu
ROUTE_PROVIDER = "tracking.routes.Estimate"
GEMINI_API_KEY = ""  # tests zisiite AI halisi
LOGGING["loggers"] = {"django.request": {"level": "CRITICAL"}}  # 403/503 za makusudi
STORAGES["default"] = STORAGES["private"] = {
    "BACKEND": "django.core.files.storage.InMemoryStorage",
}
