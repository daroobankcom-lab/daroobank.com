"""N-2: bring rows that predate the guards onto the derived projection.

``0011`` registered every row whose *stored* projection was non-empty, and ``0012``
derives the projection from the IRC on every write. Neither touches a row that was
written before them, so on a real database the legacy rows keep whatever projection
they had — blank if they were imported by a bulk loader, stale if the IRC was edited
by raw SQL. Those rows are invisible to duplicate detection (a blank projection is
"unknown identity", so the registry never claimed it) and the repair tool's write is
the only thing that would have fixed them, one row at a time, from a management
command. That is the hole this migration closes.

The backfill is deliberately written as a *single* set-based statement so that the
registry trigger from ``0012`` sees every changed row and rebuilds the claims itself:

* ``catalog_irc_normalize`` decides the projection, so the value written is the same
  one a fresh write would derive (the SQL twin is pinned by ``TABLES_DIGEST``).
* Rows the database cannot decide (the private-use sentinel range) are left exactly as
  the writer stored them: the database does not invent an identity.
* The transaction-local acknowledgement is set for the duration of the backfill, so a
  group of legacy rows that share an IRC cannot abort the migration. The token is
  recorded in ``catalog_ircacknowledgement`` for every row that becomes a duplicate,
  which is what the owner reviews — the migration never deletes one of the two rows,
  and never silently picks a winner beyond "the first row the trigger sees keeps the
  unacknowledged claim".
* ``catalog_ircacknowledgement`` gains the same no-DELETE trigger it already had for
  UPDATE: "append-only" has to mean append-only for the mechanism to be worth anything
  within the trust boundary documented in the architecture note.

Re-running is a no-op: the ``IS DISTINCT FROM`` predicate matches nothing the second
time. The reverse is a no-op too — a data repair has no inverse, and pretending it does
would delete evidence.
"""
from django.db import migrations

BACKFILL = r"""
SELECT set_config('daroobank.irc_ack', 'migration:legacy-projection-backfill', true);

-- Only projections that fit the column are written. PostgreSQL coerces the target
-- column *before* a BEFORE-row trigger runs, so an over-long derived value would
-- abort the migration with a truncation error instead of the trigger's named one;
-- such a row keeps the projection its writer stored (0002 stored '' for exactly this
-- case) and the quality inspector reports it as an oversized/irc_projection row.
UPDATE catalog_productpresentation AS p
   SET irc_normalized = derived.value
  FROM (SELECT id, catalog_irc_normalize(irc) AS value FROM catalog_productpresentation) AS derived
 WHERE derived.id = p.id
   AND derived.value IS NOT NULL
   AND length(derived.value) <= 80
   AND p.irc_normalized IS DISTINCT FROM derived.value;

SELECT set_config('daroobank.irc_ack', '', true);
"""

EVIDENCE_DELETE_GUARD = r"""
-- 0011 refused UPDATE with a bare ``RAISE EXCEPTION`` (SQLSTATE P0001). A caller
-- cannot tell that apart from an unrelated plpgsql error, and Django cannot map it to
-- ``IntegrityError``. Re-state the same refusal as a named check violation, next to
-- the new DELETE guard, without touching the verified 0011 patch text.
CREATE OR REPLACE FUNCTION catalog_ircacknowledgement_no_update() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'acknowledgement evidence cannot be modified'
        USING ERRCODE = '23514',
              CONSTRAINT = 'catalog_ircacknowledgement_immutable';
END $$;

CREATE OR REPLACE FUNCTION catalog_ircacknowledgement_no_delete() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    -- Append-only evidence: a row that could be deleted could not be cited later.
    -- This does not stop the cluster's owner from disabling the trigger or
    -- truncating the table; that residual boundary is documented, not claimed away.
    RAISE EXCEPTION 'acknowledgement evidence cannot be deleted'
        USING ERRCODE = '23514',
              CONSTRAINT = 'catalog_ircacknowledgement_immutable';
END $$;

CREATE TRIGGER catalog_ircacknowledgement_immutable_delete
    BEFORE DELETE ON catalog_ircacknowledgement
    FOR EACH ROW EXECUTE FUNCTION catalog_ircacknowledgement_no_delete();
"""

EVIDENCE_DELETE_GUARD_REVERSE = r"""
DROP TRIGGER IF EXISTS catalog_ircacknowledgement_immutable_delete ON catalog_ircacknowledgement;
DROP FUNCTION IF EXISTS catalog_ircacknowledgement_no_delete();
-- 0011's trigger still depends on this function: restore its original body rather
-- than dropping it, or reversing 0014 would fail on the dependency.
CREATE OR REPLACE FUNCTION catalog_ircacknowledgement_no_update() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'acknowledgement evidence cannot be modified';
END $$;
"""


class Migration(migrations.Migration):
    dependencies = [('catalog', '0013_synonym_length_and_package_census')]

    operations = [
        migrations.RunSQL(sql=BACKFILL, reverse_sql=migrations.RunSQL.noop),
        migrations.RunSQL(sql=EVIDENCE_DELETE_GUARD, reverse_sql=EVIDENCE_DELETE_GUARD_REVERSE),
    ]
