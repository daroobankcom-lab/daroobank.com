# AI-05 Stage-A repair: forward restores anomaly reasons from the archive
# (0004) left by an earlier rollback; backward snapshots the current values
# into the archive BEFORE the column is dropped, so a rollback/reapply round
# trip preserves the recorded anomaly history instead of resetting it to [].
# The archive table itself is untouched by this migration's reversal.

from django.db import migrations, models


def restore_anomaly_reasons(apps, schema_editor):
    PriceObservation = apps.get_model('pricing', 'PriceObservation')
    Archive = apps.get_model('pricing', 'PriceObservationAnomalyReasonsSnapshot')
    archived = dict(Archive.objects.values_list('observation_id', 'reasons'))
    for observation in PriceObservation.objects.all().iterator():
        reasons = archived.get(observation.pk)
        if reasons is not None and reasons != observation.anomaly_reasons:
            observation.anomaly_reasons = reasons
            observation.save(update_fields=['anomaly_reasons'])


def snapshot_anomaly_reasons(apps, schema_editor):
    PriceObservation = apps.get_model('pricing', 'PriceObservation')
    Archive = apps.get_model('pricing', 'PriceObservationAnomalyReasonsSnapshot')
    for observation in PriceObservation.objects.all().iterator():
        Archive.objects.update_or_create(
            observation_id=observation.pk,
            defaults={'reasons': observation.anomaly_reasons or []},
        )


class Migration(migrations.Migration):

    dependencies = [
        ('pricing', '0004_price_observation_anomaly_reasons_archive'),
    ]

    operations = [
        migrations.AddField(
            model_name='priceobservation',
            name='anomaly_reasons',
            field=models.JSONField(blank=True, default=list),
        ),
        migrations.RunPython(restore_anomaly_reasons, snapshot_anomaly_reasons),
    ]
