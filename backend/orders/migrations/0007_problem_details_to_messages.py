from django.db import migrations


def copy_details(apps, schema_editor):
    ShopOrder = apps.get_model("orders", "ShopOrder")
    ProblemMessage = apps.get_model("orders", "ProblemMessage")
    for part in ShopOrder.objects.exclude(problem_details="").select_related("order"):
        reported = part.history.filter(to_status="problem").first()
        ProblemMessage.objects.create(
            shop_order=part,
            author_id=part.order.customer_id,
            text=part.problem_details,
            created_at=reported.created_at if reported else part.status_since,
        )


class Migration(migrations.Migration):
    dependencies = [("orders", "0006_problems")]

    operations = [migrations.RunPython(copy_details, migrations.RunPython.noop)]
