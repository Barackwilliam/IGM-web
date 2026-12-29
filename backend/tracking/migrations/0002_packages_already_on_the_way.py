from django.db import migrations

from tracking.models import new_token


def add_trips(apps, schema_editor):
    ShopOrder = apps.get_model("orders", "ShopOrder")
    Trip = apps.get_model("tracking", "Trip")
    for part in ShopOrder.objects.filter(status="on_the_way", trip=None):
        Trip.objects.create(shop_order=part, token=new_token())


class Migration(migrations.Migration):
    dependencies = [("tracking", "0001_initial")]

    operations = [migrations.RunPython(add_trips, migrations.RunPython.noop)]
