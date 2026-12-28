from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("orders", "0007_problem_details_to_messages")]

    operations = [migrations.RemoveField(model_name="shoporder", name="problem_details")]
