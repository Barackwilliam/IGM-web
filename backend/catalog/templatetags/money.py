from django import template

register = template.Library()


@register.filter
def tsh(amount):
    return f"TSh {amount:,.0f}"
