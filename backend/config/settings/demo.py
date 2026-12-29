"""Maonyesho kwa mteja: kama production, ila data ni ya kubuni na malipo ni ya majaribio.

Isitumike kamwe na data ya watu halisi.
"""

import os

_HOST = os.environ.get("RENDER_EXTERNAL_HOSTNAME", "localhost")
os.environ.setdefault("ALLOWED_HOSTS", _HOST)
os.environ.setdefault("CSRF_TRUSTED_ORIGINS", f"https://{_HOST}")

from .production import *  # noqa: E402

INSTALLED_APPS += ["demo"]
ROOT_URLCONF = "demo.urls"
PAYMENT_PROVIDER = "payments.practice.Practice"
SMS_PROVIDER = "notifications.sms.Practice"  # code inaonekana kwenye ukurasa
STAFF_TWO_STEP = False
PRACTICE_DRIVING = True
DEMO_PASSWORD = env("DEMO_PASSWORD", default="")

# Database ya ndani ya Render (host haina nukta) haihitaji TLS. Ya nje, kama Supabase, ni lazima.
if "." not in DATABASES["default"]["HOST"]:
    DATABASES["default"]["OPTIONS"]["sslmode"] = "prefer"
