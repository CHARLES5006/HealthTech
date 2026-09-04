from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('blog', '0001_initial')]
    operations = [migrations.CreateModel(
        name='Subscriber',
        fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('email', models.EmailField(max_length=254, unique=True)),
            ('is_active', models.BooleanField(default=True)),
            ('created_at', models.DateTimeField(auto_now_add=True)),
        ],
    )]