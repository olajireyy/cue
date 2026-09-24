from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('dashboard', '0005_ingestion_tracking'),
    ]

    operations = [
        migrations.AddField(
            model_name='meeting',
            name='review_outcome',
            field=models.CharField(blank=True, default='', max_length=12),
        ),
    ]
