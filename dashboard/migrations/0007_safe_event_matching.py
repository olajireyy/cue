from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [('dashboard', '0006_meeting_review_outcome')]

    operations = [
        migrations.AddField(
            model_name='meeting', name='match_status',
            field=models.CharField(blank=True, default='unique', max_length=24),
        ),
        migrations.AddField(
            model_name='meeting', name='match_confidence',
            field=models.FloatField(default=0.0),
        ),
        migrations.AddField(
            model_name='meeting', name='source_count',
            field=models.PositiveIntegerField(default=1),
        ),
        migrations.AddField(
            model_name='meeting', name='related_meeting',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                                    related_name='matching_candidates', to='dashboard.meeting'),
        ),
        migrations.CreateModel(
            name='MeetingEvidence',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('decision', models.CharField(default='created', max_length=24)),
                ('extracted_title', models.CharField(max_length=500)),
                ('extracted_starts_at', models.TextField()),
                ('extracted_location', models.CharField(blank=True, default='', max_length=300)),
                ('confidence', models.FloatField(default=0.0)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('meeting', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,
                                              related_name='evidence', to='dashboard.meeting')),
                ('message', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,
                                              related_name='meeting_evidence', to='dashboard.message')),
            ],
            options={'db_table': 'meeting_evidence'},
        ),
        migrations.AddConstraint(
            model_name='meetingevidence',
            constraint=models.UniqueConstraint(fields=('meeting', 'message'),
                                                name='unique_meeting_message_evidence'),
        ),
    ]
