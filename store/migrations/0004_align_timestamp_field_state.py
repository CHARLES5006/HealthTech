from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('store', '0003_medicationitem_created_at_medicationitem_image_2_and_more')]
    operations = [
        migrations.AlterField(
            model_name='medicationitem',
            name='created_at',
            field=models.DateTimeField(auto_now_add=True, blank=True, null=True),
        ),
        migrations.AlterField(
            model_name='storeorder',
            name='created_at',
            field=models.DateTimeField(auto_now_add=True, blank=True, null=True),
        ),
    ]