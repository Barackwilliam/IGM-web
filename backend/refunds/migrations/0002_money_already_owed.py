from django.db import migrations


def ask_for_refunds(apps, schema_editor):
    """Pesa iliyokuwa inasubiri kurudishwa kabla ya refund kuwepo."""
    Refund = apps.get_model("refunds", "Refund")
    Entry = apps.get_model("ledger", "Entry")
    owed = Entry.objects.filter(reason__in=["cancelled", "unexpected"])
    for entry in owed.select_related("shop_order__order__customer", "payment"):
        part, payment = entry.shop_order, entry.payment
        paid = part.order.payments.filter(status="paid").first() if part else payment
        Refund.objects.create(
            kind=entry.reason,
            shop_order=part,
            payment=payment,
            amount=entry.amount,
            phone=paid.phone if paid else part.order.customer.phone,
        )


class Migration(migrations.Migration):
    dependencies = [("refunds", "0001_initial"), ("ledger", "0002_refund_reasons")]

    operations = [migrations.RunPython(ask_for_refunds, migrations.RunPython.noop)]
