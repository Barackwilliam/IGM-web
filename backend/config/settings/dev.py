from .base import *

DEBUG = True
SECRET_KEY = env("SECRET_KEY", default="") or "dev-only-not-for-production"  # noqa: S105
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]", "10.0.2.2"]  # 10.0.2.2 = Android emulator
DATABASES = {
    "default": env.db_url_config(
        env("DATABASE_URL", default="") or f"sqlite:///{BASE_DIR / 'db.sqlite3'}"
    )
}
PAYMENT_PROVIDER = "payments.practice.Practice"  # hakuna pesa halisi
SMS_PROVIDER = "notifications.sms.Practice"  # code inaonekana kwenye ukurasa
STAFF_TWO_STEP = False
PRACTICE_DRIVING = True
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
