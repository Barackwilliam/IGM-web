from django import template

from catalog.models import ProductImage

register = template.Library()


@register.filter
def photo_url(name):
    """URL ya thumbnail iliyoletwa na query kama jina la file tu."""
    return ProductImage._meta.get_field("thumbnail").storage.url(name)
