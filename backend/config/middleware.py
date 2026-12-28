def english_by_default(get_response):
    """Lugha ni Kiingereza hadi mtu achague mwenyewe; lugha ya simu yake haifuatwi."""

    def middleware(request):
        request.META.pop("HTTP_ACCEPT_LANGUAGE", None)
        return get_response(request)

    return middleware
