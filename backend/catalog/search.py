"""Kumsaidia mteja anapotafuta: mapendekezo anapoandika, na maneno yaliyokosewa."""

from difflib import get_close_matches

from django.core.cache import cache
from django.db.models import Q

from sellers.models import Shop

from .models import Category, Product

PRODUCTS = 5
OTHERS = 3
NAMES_KNOWN = 5000
TEN_MINUTES = 60 * 10


def suggestions(text):
    selling = Product.objects.visible()
    used = selling.values("category")
    categories = Category.objects.filter(
        Q(pk__in=used) | Q(children__in=used) | Q(children__children__in=used)
    )
    return {
        "products": selling.search(text).best_match_first(text)[:PRODUCTS],
        "categories": categories.filter(
            Q(name_en__icontains=text) | Q(name_sw__icontains=text)
        ).distinct()[:OTHERS],
        "shops": Shop.objects.filter(products__in=selling, name__icontains=text).distinct()[
            :OTHERS
        ],
    }


def corrected(text):
    """Maandishi yenye maneno yaliyopo sokoni: "kitennge" inakuwa "kitenge"."""
    known = _known_words()
    words = [
        word if word in known else next(iter(get_close_matches(word, known, 1, 0.75)), word)
        for word in text.lower().split()[:6]
    ]
    return " ".join(words)


def _known_words():
    """Zinakaa kwenye cache, kwa sababu kusoma majina yote kila mara kungechelewesha."""
    words = cache.get("search-words")
    if words is None:
        products = Product.objects.visible().order_by("-id")
        names = [
            *products.values_list("name", flat=True)[:NAMES_KNOWN],
            *products.order_by().values_list("shop__name", flat=True).distinct()[:NAMES_KNOWN],
        ]
        for pair in Category.objects.values_list("name_en", "name_sw"):
            names += pair
        words = sorted({word for name in names for word in name.lower().split() if len(word) > 2})
        cache.set("search-words", words, TEN_MINUTES)
    return words
