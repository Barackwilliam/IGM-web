"""Gunicorn inasoma faili hili yenyewe ikiwashwa ndani ya backend/."""

import os

preload_app = True
workers = int(os.environ.get("WEB_CONCURRENCY", 2))
threads = 4


def when_ready(server):
    """Pakia code na templates kabla ya mteja wa kwanza, asisubiri yeye."""
    from django.template.loader import get_template
    from django.urls import get_resolver

    get_resolver().check()
    for name in ("sellers/home.html", "catalog/list.html", "catalog/product.html"):
        get_template(name)
