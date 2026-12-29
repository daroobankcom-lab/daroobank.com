"""IRC identity registry: acknowledgement-preserving universal duplicate guard.

Three objects, one invariant:

* ``catalog_ircholder`` — one row per presentation that claims an IRC identity,
  with a partial unique index on ``irc_normalized`` where ``ack_token IS NULL``.
  At most **one** presentation may hold an IRC without an acknowledgement token;
  any number of acknowledged duplicates may sit beside it.
* ``catalog_ircacknowledgement`` — append-only evidence written by the same
  trigger, in the same transaction, whenever a duplicate is admitted.
* a trigger on ``catalog_productpresentation`` that maintains both, for inserts
  and for updates of ``irc_normalized``, whatever the writer is (ORM, bulk,
  raw SQL, management command).

The invariant is enforced by a real unique index, so it holds under concurrency
without any application lock: two sessions racing to insert the same IRC both
write a row into the holder table, and PostgreSQL makes one of them fail.
"""
from django.db import migrations, models
import django.db.models.deletion

GUARD_FUNCTION = """
CREATE OR REPLACE FUNCTION catalog_ircholder_sync() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    v_token text;
    v_other bigint;
BEGIN
    IF TG_OP = 'UPDATE' THEN
        IF NEW.irc_normalized IS NOT DISTINCT FROM OLD.irc_normalized THEN
            RETURN NEW;
        END IF;
        DELETE FROM catalog_ircholder WHERE presentation_id = NEW.id;
    END IF;
    IF NEW.irc_normalized IS NULL OR NEW.irc_normalized = '' THEN
        -- A blank IRC is not an identity: the product treats it as "unknown".
        RETURN NEW;
    END IF;
    v_token := NULLIF(current_setting('daroobank.irc_ack', true), '');
    SELECT h.presentation_id INTO v_other
      FROM catalog_ircholder h
     WHERE h.irc_normalized = NEW.irc_normalized
       AND h.presentation_id <> NEW.id
     ORDER BY h.presentation_id
     LIMIT 1;
    IF v_other IS NOT NULL AND v_token IS NULL THEN
        RAISE EXCEPTION 'IRC identity % is already held by presentation %; an acknowledgement is required',
            NEW.irc_normalized, v_other
            USING ERRCODE = '23505',
                  CONSTRAINT = 'catalog_ircholder_single_unacknowledged',
                  DETAIL = json_build_object('irc_normalized', NEW.irc_normalized,
                                             'presentation_id', v_other)::text;
    END IF;
    INSERT INTO catalog_ircholder (irc_normalized, presentation_id, ack_token, created_at)
    VALUES (NEW.irc_normalized, NEW.id, CASE WHEN v_other IS NOT NULL THEN v_token END, now());
    IF v_other IS NOT NULL THEN
        INSERT INTO catalog_ircacknowledgement
            (presentation_id, irc_normalized, token, actor, txid, duplicate_of, recorded_at)
        VALUES (NEW.id, NEW.irc_normalized, v_token, session_user,
                pg_current_xact_id()::text, v_other, now());
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER catalog_ircholder_sync_insert
    AFTER INSERT ON catalog_productpresentation
    FOR EACH ROW EXECUTE FUNCTION catalog_ircholder_sync();

CREATE TRIGGER catalog_ircholder_sync_update
    AFTER UPDATE OF irc_normalized ON catalog_productpresentation
    FOR EACH ROW EXECUTE FUNCTION catalog_ircholder_sync();

CREATE OR REPLACE FUNCTION catalog_irc_projection_required() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    -- A raw IRC that contains a letter or a digit must have a normalized
    -- projection: normalization never deletes those, so an empty projection
    -- means the writer bypassed the model's save() and would make the record
    -- invisible to duplicate detection and to search. The character ranges are
    -- spelled out instead of using [[:alpha:]]/[[:digit:]] because POSIX
    -- classes follow the database locale: under a C locale [[:digit:]] is
    -- ASCII-only (a Persian-digit IRC slipped the guard), while under a
    -- UTF-8 locale such as en_US.utf8 it matches every Unicode digit. An
    -- integrity guard must mean the same thing on every server.
    IF NEW.irc ~ '[0-9A-Za-zÀ-ÿ٠-٩۰-۹०-९０-９Ａ-Ｚａ-ｚء-يٱ-ۓ]' AND coalesce(NEW.irc_normalized, '') = '' THEN
        RAISE EXCEPTION 'IRC % carries no normalized projection', NEW.irc
            USING ERRCODE = '23514',
                  CONSTRAINT = 'catalog_irc_projection_required';
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER catalog_irc_projection_required_insert
    BEFORE INSERT ON catalog_productpresentation
    FOR EACH ROW EXECUTE FUNCTION catalog_irc_projection_required();

CREATE TRIGGER catalog_irc_projection_required_update
    BEFORE UPDATE OF irc, irc_normalized ON catalog_productpresentation
    FOR EACH ROW EXECUTE FUNCTION catalog_irc_projection_required();

CREATE OR REPLACE FUNCTION catalog_ircacknowledgement_no_update() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'acknowledgement evidence cannot be modified';
END $$;

CREATE TRIGGER catalog_ircacknowledgement_immutable
    BEFORE UPDATE ON catalog_ircacknowledgement
    FOR EACH ROW EXECUTE FUNCTION catalog_ircacknowledgement_no_update();
"""

GUARD_REVERSE = """
DROP TRIGGER IF EXISTS catalog_irc_projection_required_update ON catalog_productpresentation;
DROP TRIGGER IF EXISTS catalog_irc_projection_required_insert ON catalog_productpresentation;
DROP FUNCTION IF EXISTS catalog_irc_projection_required();
DROP TRIGGER IF EXISTS catalog_ircacknowledgement_immutable ON catalog_ircacknowledgement;
DROP TRIGGER IF EXISTS catalog_ircholder_sync_update ON catalog_productpresentation;
DROP TRIGGER IF EXISTS catalog_ircholder_sync_insert ON catalog_productpresentation;
DROP FUNCTION IF EXISTS catalog_ircacknowledgement_no_update();
DROP FUNCTION IF EXISTS catalog_ircholder_sync();
"""

BACKFILL = """
INSERT INTO catalog_ircholder (irc_normalized, presentation_id, ack_token, created_at)
SELECT irc_normalized, id,
       CASE WHEN rn = 1 THEN NULL ELSE 'migration:pre-existing-duplicate' END,
       now()
  FROM (SELECT irc_normalized, id,
               row_number() OVER (PARTITION BY irc_normalized ORDER BY id) AS rn
          FROM catalog_productpresentation
         WHERE irc_normalized <> '') ranked;

INSERT INTO catalog_ircacknowledgement
    (presentation_id, irc_normalized, token, actor, txid, duplicate_of, recorded_at)
SELECT id, irc_normalized, 'migration:pre-existing-duplicate', 'migration', '', NULL, now()
  FROM (SELECT irc_normalized, id,
               row_number() OVER (PARTITION BY irc_normalized ORDER BY id) AS rn
          FROM catalog_productpresentation
         WHERE irc_normalized <> '') ranked
 WHERE rn > 1;
"""


class Migration(migrations.Migration):

    dependencies = [
        ('catalog', '0010_identitypackage_irc_normalized'),
    ]

    operations = [
        migrations.CreateModel(
            name='IrcAcknowledgement',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('irc_normalized', models.CharField(max_length=80)),
                ('token', models.CharField(max_length=200)),
                ('actor', models.CharField(max_length=100)),
                ('txid', models.CharField(max_length=32)),
                ('duplicate_of', models.BigIntegerField(blank=True, null=True)),
                ('recorded_at', models.DateTimeField(auto_now_add=True)),
                ('presentation', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='irc_acknowledgements', to='catalog.productpresentation')),
            ],
            options={
                'db_table': 'catalog_ircacknowledgement',
                'ordering': ['-pk'],
            },
        ),
        migrations.CreateModel(
            name='IrcHolder',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('irc_normalized', models.CharField(max_length=80)),
                ('ack_token', models.CharField(blank=True, max_length=200, null=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('presentation', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='irc_claim', to='catalog.productpresentation')),
            ],
            options={
                'db_table': 'catalog_ircholder',
                'constraints': [models.UniqueConstraint(condition=models.Q(('ack_token__isnull', True)), fields=('irc_normalized',), name='catalog_ircholder_single_unacknowledged')],
            },
        ),
        migrations.RunSQL(sql=BACKFILL, reverse_sql=migrations.RunSQL.noop),
        migrations.RunSQL(sql=GUARD_FUNCTION, reverse_sql=GUARD_REVERSE),
    ]
