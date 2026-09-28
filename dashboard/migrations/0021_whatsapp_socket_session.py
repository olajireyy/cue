from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [('dashboard', '0020_whatsappsessionbackup')]
    operations = [migrations.CreateModel(
        name='WhatsAppSocketSession',
        fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('encrypted_state', models.TextField()),
            ('updated_at', models.DateTimeField(auto_now=True)),
            ('user', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE,
                                         related_name='whatsapp_socket_session', to=settings.AUTH_USER_MODEL)),
        ],
        options={'db_table': 'whatsapp_socket_sessions'},
    )]
