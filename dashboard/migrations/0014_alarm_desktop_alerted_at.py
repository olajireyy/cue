from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('dashboard', '0013_alarm_delivery_preferences'),
    ]

    operations = [
        migrations.AddField(model_name='alarm', name='desktop_alerted_at', field=models.DateTimeField(blank=True, null=True)),
    ]
