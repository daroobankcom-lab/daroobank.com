"""Refuse statement-level deletion of the append-only acknowledgement evidence.

Migration ``0014`` blocks row ``UPDATE`` and ``DELETE`` on
``catalog_ircacknowledgement`` with row triggers.  PostgreSQL fires no row
trigger for ``TRUNCATE``: a single ``TRUNCATE catalog_ircacknowledgement`` (or
``TRUNCATE catalog_productpresentation ... CASCADE``, which reaches the table
through its foreign key) erased every acknowledgement while acknowledged
holders kept their tokens, silently orphaning the evidence.

This migration adds the statement-level guard PostgreSQL does fire for
``TRUNCATE``.  Two deliberate properties:

* An **empty** evidence table is truncatable.  Test teardown and a fresh reset
  of a database that holds no evidence are ordinary operations, and refusing
  them would break ``TransactionTestCase`` teardown and ``manage.py flush``
  without protecting a single row.
* A table that holds rows can be truncated only by a caller that sets the
  transaction/session setting ``daroobank.irc_evidence_reset`` to ``allow``
  first.  That is the same explicit-GUC protocol the IRC guard already uses for
  acknowledgements and repairs: destruction of evidence has to be *asked for*,
  never inferred.  The project's isolated test backend sets it around
  ``sql_flush`` so test teardown keeps working; nothing in the application sets
  it.

The guard cannot stop the cluster's most privileged role: ``ALTER TABLE ...
DISABLE TRIGGER``, ``SET session_replication_role = replica``, dropping the
trigger or the table, or truncating as a role while the trigger is disabled all
bypass it.  It also cannot stop a table owner from dropping the table.  What it does provide is that
the *ordinary* destructive statements -- the ones a person or a script actually
types -- fail loudly and atomically instead of deleting the audit trail.
"""
from django.db import migrations

GUARD_FUNCTION = """
CREATE OR REPLACE FUNCTION catalog_ircacknowledgement_no_truncate() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF coalesce(current_setting('daroobank.irc_evidence_reset', true), '') <> 'allow'
       AND EXISTS (SELECT 1 FROM catalog_ircacknowledgement) THEN
        RAISE EXCEPTION 'catalog_ircacknowledgement holds append-only acknowledgement evidence and cannot be truncated'
            USING ERRCODE = '23514',
                  CONSTRAINT = 'catalog_ircacknowledgement_immutable',
                  HINT = 'Evidence rows can never be removed; set daroobank.irc_evidence_reset to allow only in a deliberate reset.';
    END IF;
    RETURN NULL;
END
$$;
"""

GUARD_TRIGGER = """
CREATE TRIGGER catalog_ircacknowledgement_immutable_truncate
    BEFORE TRUNCATE ON catalog_ircacknowledgement
    FOR EACH STATEMENT EXECUTE FUNCTION catalog_ircacknowledgement_no_truncate();
"""

REVERSE = """
DROP TRIGGER IF EXISTS catalog_ircacknowledgement_immutable_truncate ON catalog_ircacknowledgement;
DROP FUNCTION IF EXISTS catalog_ircacknowledgement_no_truncate();
"""


class Migration(migrations.Migration):
    atomic = True
    dependencies = [('catalog', '0016_irc_normalizer_carriage_return')]

    operations = [
        migrations.RunSQL(sql=GUARD_FUNCTION, reverse_sql=migrations.RunSQL.noop),
        migrations.RunSQL(sql=GUARD_TRIGGER, reverse_sql=REVERSE),
    ]
