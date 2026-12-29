import secrets

from django.db import models

from config.places import latitude_field, longitude_field, whole_pin


def new_token():
    return secrets.token_urlsafe(24)


class Trip(models.Model):
    """Mzigo ulio njiani. Inahifadhi mahali pa mwisho tu, na inafutwa mzigo ukifika.

    Mwenye link yenye `token` anaweza kutuma mahali alipo na kuona anwani ya mteja, kwa hiyo
    haiko kwenye admin wala kwenye audit log.
    """

    shop_order = models.OneToOneField(
        "orders.ShopOrder", on_delete=models.CASCADE, related_name="trip"
    )
    token = models.CharField(max_length=40, unique=True, default=new_token)

    # Tupu = mtu wa delivery hajaanza, au amesimamisha.
    latitude = latitude_field()
    longitude = longitude_field()
    seen_at = models.DateTimeField(null=True)

    # Njia ya mwisho tuliyopewa. Pointi ni [latitude, longitude]; tupu = ni makadirio tu.
    route = models.JSONField(default=list)
    route_seconds = models.PositiveIntegerField(null=True)
    route_metres = models.PositiveIntegerField(null=True)
    routed_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [whole_pin("trip_place_complete")]

    def __str__(self):
        return str(self.shop_order)

    @property
    def place(self):
        return None if self.latitude is None else (self.latitude, self.longitude)
