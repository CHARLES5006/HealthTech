from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('payments', '0001_initial')]
    operations = [
        migrations.AddConstraint(
            model_name='payment',
            constraint=models.CheckConstraint(
                condition=(
                    models.Q(appointment__isnull=False, order__isnull=True)
                    | models.Q(appointment__isnull=True, order__isnull=False)
                ),
                name='payment_has_exactly_one_target',
            ),
        ),
    ]