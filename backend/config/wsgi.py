import os

from django.core.wsgi import get_wsgi_application

# Production ndiyo default hapa: kusahau variable kusiwashe DEBUG kwenye server.
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.production")

application = get_wsgi_application()
