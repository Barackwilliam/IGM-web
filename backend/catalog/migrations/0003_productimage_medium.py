from django.db import migrations, models

from catalog.images import prepare_image


def make_medium_photos(apps, schema_editor):
    ProductImage = apps.get_model("catalog", "ProductImage")
    for photo in ProductImage.objects.filter(medium="").iterator():
        medium = prepare_image(photo.image.file)[1]
        photo.medium.save(medium.name, medium)


class Migration(migrations.Migration):
    dependencies = [("catalog", "0002_product_images")]

    operations = [
        migrations.AddField(
            model_name="productimage",
            name="medium",
            field=models.ImageField(
                default="", upload_to="products/medium/", verbose_name="medium photo"
            ),
            preserve_default=False,
        ),
        migrations.RunPython(make_medium_photos, migrations.RunPython.noop),
    ]
