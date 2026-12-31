# AI-05 Stage-A repair (supersedes the original single-step 0004): the archive
# table is created in its own migration so that rolling pricing back past the
# anomaly-reasons column (0005) never destroys the preserved values.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('pricing', '0003_priceobservation_priceobservationdecision_and_more'),
    ]

    operations = [
        migrations.CreateModel(
            name='PriceObservationAnomalyReasonsSnapshot',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('reasons', models.JSONField(default=list)),
                ('observation', models.OneToOneField(on_delete=models.PROTECT, related_name='anomaly_reasons_snapshot', to='pricing.priceobservation')),
            ],
        ),
    ]
