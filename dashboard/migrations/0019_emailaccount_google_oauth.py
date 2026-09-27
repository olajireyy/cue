from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('dashboard', '0018_preferencekeyword')]

    operations = [
        migrations.AlterField(
            model_name='emailaccount', name='password',
            field=models.TextField(blank=True, default=''),
        ),
        migrations.AddField(
            model_name='emailaccount', name='auth_type',
            field=models.CharField(choices=[('imap', 'IMAP'), ('google', 'Google OAuth')], default='imap', max_length=16),
        ),
        migrations.AddField(
            model_name='emailaccount', name='oauth_access_token',
            field=models.TextField(blank=True, default=''),
        ),
        migrations.AddField(
            model_name='emailaccount', name='oauth_refresh_token',
            field=models.TextField(blank=True, default=''),
        ),
        migrations.AddField(
            model_name='emailaccount', name='oauth_expires_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
