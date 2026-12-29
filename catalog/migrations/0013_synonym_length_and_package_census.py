"""N-3 and W14/W15: enforce the synonym bound and make package duplicates visible.

**N-3 — the normalized synonym bound.** ``term_normalized`` is ``varchar(200)`` and
NFKC expands (12 x U+FDFA is 12 characters in, 216 out). The service validated it;
a direct model save, a ``bulk_create`` or raw SQL did not. The ``BEFORE`` trigger below
derives ``term_normalized`` with the same SQL normalizer the IRC projection uses, so a
writer cannot store a stale or invented value, and raises a *named* constraint error
(``catalog_synonym_normalized_length``) instead of letting the column overflow produce a
bare ``DataError``. ``PresentationSynonym.clean()`` raises the same rule as a
``ValidationError`` before any SQL is sent.

**W14/W15 — package identity.** ``catalog_identitypackagedraft`` is a *private assertion*
of a package identity, and a package revision deliberately repeats its parent's IRC. A
uniqueness rule there would invalidate legitimate revision history, so there is none.
What was missing is *visibility*: nothing could answer "how many drafts assert this IRC,
and which of them are linked as a revision of another draft?" The census view below is
read-only, is not a constraint, and is what the service and the management command report
from. The projection trigger from ``0012`` already keeps the drafts' ``irc_normalized``
honest, so the census cannot be blinded by a blank projection.
"""
from django.db import migrations

SYNONYM_GUARD = r"""
CREATE OR REPLACE FUNCTION catalog_synonym_projection_sync() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    v_normalized text;
BEGIN
    v_normalized := catalog_irc_normalize(NEW.term);
    IF v_normalized IS NULL THEN
        -- Undecidable input: keep the writer's value but never let it be stale for
        -- the inputs the database can decide.
        IF coalesce(NEW.term_normalized, '') = '' THEN
            RAISE EXCEPTION 'synonym % carries no normalized projection', NEW.term
                USING ERRCODE = '23514',
                      CONSTRAINT = 'catalog_synonym_projection_required';
        END IF;
    ELSE
        -- The length must be refused *before* the assignment: the column is
        -- varchar(200), so assigning first would raise a bare DataError.
        IF length(v_normalized) > 200 THEN
            RAISE EXCEPTION 'synonym normalizes to % characters, more than the 200 the column holds',
                length(v_normalized)
                USING ERRCODE = '23514',
                      CONSTRAINT = 'catalog_synonym_normalized_length';
        END IF;
        NEW.term_normalized := v_normalized;
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER catalog_synonym_projection_sync_insert
    BEFORE INSERT ON catalog_presentationsynonym
    FOR EACH ROW EXECUTE FUNCTION catalog_synonym_projection_sync();

CREATE TRIGGER catalog_synonym_projection_sync_update
    BEFORE UPDATE OF term, term_normalized ON catalog_presentationsynonym
    FOR EACH ROW EXECUTE FUNCTION catalog_synonym_projection_sync();
"""

SYNONYM_GUARD_REVERSE = r"""
DROP TRIGGER IF EXISTS catalog_synonym_projection_sync_update ON catalog_presentationsynonym;
DROP TRIGGER IF EXISTS catalog_synonym_projection_sync_insert ON catalog_presentationsynonym;
DROP FUNCTION IF EXISTS catalog_synonym_projection_sync();
"""

PACKAGE_CENSUS = r"""
CREATE OR REPLACE VIEW catalog_identitypackage_irc_census AS
SELECT d.irc_normalized,
       count(DISTINCT d.id)                AS draft_count,
       count(DISTINCT d.recorded_by_id)    AS asserting_editors,
       count(DISTINCT r.id)                AS revision_links,
       min(d.id)                           AS lowest_draft_id,
       max(d.created_at)                   AS last_asserted_at
  FROM catalog_identitypackagedraft d
  LEFT JOIN catalog_identitypackagerevision r ON r.child_id = d.id
 WHERE d.irc_normalized <> ''
 GROUP BY d.irc_normalized;
"""

PACKAGE_CENSUS_REVERSE = "DROP VIEW IF EXISTS catalog_identitypackage_irc_census;"


class Migration(migrations.Migration):
    dependencies = [('catalog', '0012_irc_projection_derived')]

    operations = [
        migrations.RunSQL(sql=SYNONYM_GUARD, reverse_sql=SYNONYM_GUARD_REVERSE),
        migrations.RunSQL(sql=PACKAGE_CENSUS, reverse_sql=PACKAGE_CENSUS_REVERSE),
    ]
