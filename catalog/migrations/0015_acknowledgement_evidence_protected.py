"""The acknowledgement evidence outlives the attempt to delete its subject (S-2).

`0011` declared the evidence foreign key as ``CASCADE``, which reads naturally — the
row and its evidence were written in one transaction — but has one consequence nobody
wants: deleting the presentation would delete the decision that admitted it. Migration
`0014` already refuses a direct ``DELETE`` on the evidence table; this migration makes
the ORM collector refuse the same operation one layer earlier, with ``ProtectedError``
instead of an ``IntegrityError`` raised from inside a cascade.

The database definition does not change: Django maps both ``CASCADE`` and ``PROTECT`` to
the project's ``NO ACTION DEFERRABLE INITIALLY DEFERRED`` convention, which is why the
schema inspection reports the same constraint before and after. The only difference is
who refuses, and what the caller is told.

The claim table keeps ``CASCADE``: a claim cannot outlive the row it claims, and a
presentation that was never acknowledged must remain deletable.
"""
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [('catalog', '0014_irc_legacy_projection_backfill')]

    operations = [
        migrations.AlterField(
            model_name='ircacknowledgement',
            name='presentation',
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,
                                    related_name='irc_acknowledgements',
                                    to='catalog.productpresentation'),
        ),
    ]
