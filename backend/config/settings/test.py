from .dev import *

DEBUG = False
SECRET_KEY = "test-only"
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]  # haraka, tests tu
LOGGING["loggers"] = {"django.request": {"level": "CRITICAL"}}  # 403/503 za makusudi
