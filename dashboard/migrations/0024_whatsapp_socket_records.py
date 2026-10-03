from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [('dashboard', '0023_phone_style_alarm_sounds')]
    operations = [
        migrations.CreateModel(
            name='WhatsAppSocketRecord',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('key_hash', models.CharField(max_length=64)),
                ('encrypted_record', models.TextField()),
                ('session', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,
                                             related_name='records', to='dashboard.whatsappsocketsession')),
            ],
            options={
                'db_table': 'whatsapp_socket_records',
                'constraints': [models.UniqueConstraint(fields=('session', 'key_hash'), name='wa_record_unique')],
            },
        ),
    ]
