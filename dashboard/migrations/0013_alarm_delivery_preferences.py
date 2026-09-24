from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('dashboard', '0012_message_review_details'),
    ]

    operations = [
        migrations.AddField(model_name='userpreference', name='alarm_sound', field=models.CharField(default='cue', max_length=12)),
        migrations.AddField(model_name='userpreference', name='snooze_minutes', field=models.PositiveSmallIntegerField(default=5)),
        migrations.AddField(model_name='userpreference', name='repeat_chime', field=models.BooleanField(default=True)),
        migrations.AddField(model_name='userpreference', name='immersive_alarm', field=models.BooleanField(default=True)),
    ]
