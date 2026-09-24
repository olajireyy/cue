from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [('dashboard', '0015_alarm_native_sent_at_nativepushdevice')]

    operations = [
        migrations.CreateModel(
            name='MeetingNotification',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('kind', models.CharField(choices=[('detected', 'Detected'), ('alarm_set', 'Alarm set')], max_length=20)),
                ('web_sent_at', models.DateTimeField(blank=True, null=True)),
                ('native_sent_at', models.DateTimeField(blank=True, null=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('meeting', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='discovery_notification', to='dashboard.meeting')),
            ],
            options={'db_table': 'meeting_notifications', 'ordering': ['created_at']},
        ),
    ]
