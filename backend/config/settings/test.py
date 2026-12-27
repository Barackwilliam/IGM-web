from .dev import *

DEBUG = False
SECRET_KEY = "test-only"
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]  # haraka, tests tu
GEMINI_API_KEY = ""  # tests zisiite AI halisi
LOGGING["loggers"] = {"django.request": {"level": "CRITICAL"}}  # 403/503 za makusudi
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
