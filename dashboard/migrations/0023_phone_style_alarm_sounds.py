from django.db import migrations, models


def select_new_default(apps, schema_editor):
    UserPreference = apps.get_model('dashboard', 'UserPreference')
    UserPreference.objects.filter(alarm_sound='cue').update(alarm_sound='morning')


def restore_old_default(apps, schema_editor):
    UserPreference = apps.get_model('dashboard', 'UserPreference')
    UserPreference.objects.filter(alarm_sound__in=['morning', 'crystal']).update(alarm_sound='cue')


class Migration(migrations.Migration):
    dependencies = [('dashboard', '0022_account_onboarding')]

    operations = [
        migrations.RemoveConstraint(model_name='userpreference', name='pref_alarm_sound_valid'),
        migrations.AlterField(
            model_name='userpreference',
            name='alarm_sound',
            field=models.CharField(default='morning', max_length=12),
        ),
        migrations.AddConstraint(
            model_name='userpreference',
            constraint=models.CheckConstraint(
                condition=models.Q(alarm_sound__in=['morning', 'crystal', 'cue', 'soft', 'urgent']),
                name='pref_alarm_sound_valid',
            ),
        ),
        migrations.RunPython(select_new_default, restore_old_default),
    ]
