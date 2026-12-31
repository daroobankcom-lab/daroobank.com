"""Executable pins for the statement-level evidence guard (migration ``0017``).

Row triggers never fire for ``TRUNCATE``: until ``0017`` a single
``TRUNCATE catalog_ircacknowledgement`` (or ``TRUNCATE catalog_productpresentation
... CASCADE``) erased the append-only evidence while acknowledged holders kept
their tokens.  ``0017`` adds a statement-level ``BEFORE TRUNCATE`` guard that
refuses to truncate a non-empty evidence table unless the caller sets
``daroobank.irc_evidence_reset`` to ``allow``; the project's isolated test backend
sets that setting inside its flush transaction so test teardown keeps working.
"""
from django.core.management import call_command
from django.db import IntegrityError, connection, connections, transaction
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase

from daroobank.test_migration_reversibility import migrate, throwaway_database

from .models import ProductPresentation

MIGRATION_0016 = '0016_irc_normalizer_carriage_return'
MIGRATION_0017 = '0017_irc_evidence_truncate_guard'
REQUIRED = dict(
    name_fa='نام ساختگی', name_en='', manufacturer='سازنده ساختگی', strength='۵ mg',
    dosage_form='قرص', package_description='جعبه ساختگی', source_name='منبع ساختگی',
    source_url='https://example.test/source', search_text='',
)
SQLSTATE = '23514'
CONSTRAINT = 'catalog_ircacknowledgement_immutable'
TRIGGER = 'catalog_ircacknowledgement_immutable_truncate'
FUNCTION = 'catalog_ircacknowledgement_no_truncate'


def _execute(sql, params=None):
    with connection.cursor() as cursor:
        cursor.execute(sql, params)


def _counts():
    with connection.cursor() as cursor:
        cursor.execute('SELECT (SELECT count(*) FROM catalog_productpresentation),'
                       ' (SELECT count(*) FROM catalog_ircholder),'
                       ' (SELECT count(*) FROM catalog_ircacknowledgement)')
        return cursor.fetchone()


class EvidenceTruncateGuardTests(TransactionTestCase):
    """Behaviour against the schema the migrations actually installed."""

    def allocate(self):
        with connection.cursor() as cursor:
            cursor.execute("SELECT set_config('daroobank.irc_ack', 'ack:guard', true)")

    def clear(self):
        with connection.cursor() as cursor:
            cursor.execute("SELECT set_config('daroobank.irc_ack', '', true)")

    def acknowledgement(self):
        # The acknowledgement setting is transaction-local: anchor, setting and
        # duplicate must share one transaction, exactly as the service layer does.
        with transaction.atomic():
            anchor = ProductPresentation.objects.create(irc='guard anchor', **REQUIRED)
            self.allocate()
            duplicate = ProductPresentation.objects.create(irc='guard  anchor', **REQUIRED)
            self.clear()
        self.assertEqual(_counts()[2], 1)
        return anchor, duplicate

    def assert_guard_refusal(self, statement):
        with self.assertRaises(IntegrityError) as caught:
            _execute(statement)
        cause = caught.exception.__cause__
        self.assertEqual(getattr(cause, 'sqlstate', None), SQLSTATE, statement)
        self.assertEqual(cause.diag.constraint_name, CONSTRAINT, statement)

    def test_the_statement_guard_is_installed_once(self):
        with connection.cursor() as cursor:
            cursor.execute('SELECT pg_get_triggerdef(oid) FROM pg_trigger WHERE tgname = %s',
                           [TRIGGER])
            rows = cursor.fetchall()
            cursor.execute('SELECT count(*) FROM pg_proc WHERE proname = %s', [FUNCTION])
            functions = cursor.fetchone()[0]
        self.assertEqual(len(rows), 1)
        self.assertIn('BEFORE TRUNCATE', rows[0][0])
        self.assertIn('FOR EACH STATEMENT', rows[0][0])
        self.assertEqual(functions, 1)

    def test_truncate_with_evidence_is_refused_and_changes_nothing(self):
        self.acknowledgement()
        before = _counts()
        for statement in ('TRUNCATE catalog_ircacknowledgement',
                          'TRUNCATE catalog_ircacknowledgement CASCADE',
                          'TRUNCATE catalog_ircholder, catalog_ircacknowledgement'):
            with self.subTest(statement=statement):
                self.assert_guard_refusal(statement)
                self.assertEqual(_counts(), before)

    def test_truncate_cascade_from_presentation_is_refused(self):
        self.acknowledgement()
        before = _counts()
        self.assert_guard_refusal('TRUNCATE catalog_productpresentation CASCADE')
        self.assertEqual(_counts(), before)
        self.assertEqual(before, (2, 2, 1))

    def test_empty_evidence_table_can_be_truncated(self):
        ProductPresentation.objects.create(irc='no evidence here', **REQUIRED)
        _execute('TRUNCATE catalog_ircacknowledgement')
        self.assertEqual(_counts()[2], 0)

    def test_reset_setting_allows_a_deliberate_truncate(self):
        self.acknowledgement()
        with transaction.atomic():
            _execute("SELECT set_config('daroobank.irc_evidence_reset', 'allow', true)")
            _execute('TRUNCATE catalog_ircacknowledgement')
        self.assertEqual(_counts()[2], 0)

    def test_row_triggers_still_refuse_update_and_delete(self):
        self.acknowledgement()
        for statement in ("UPDATE catalog_ircacknowledgement SET token = 'tampered'",
                          'UPDATE catalog_ircacknowledgement SET duplicate_of = NULL',
                          'DELETE FROM catalog_ircacknowledgement'):
            with self.subTest(statement=statement):
                self.assert_guard_refusal(statement)
        self.assertEqual(_counts()[2], 1)

    def test_ordinary_writes_still_work_after_a_refused_truncate(self):
        anchor, _duplicate = self.acknowledgement()
        self.assert_guard_refusal('TRUNCATE catalog_ircacknowledgement')
        fresh = ProductPresentation.objects.create(irc='ordinary write', **REQUIRED)
        with transaction.atomic():
            self.allocate()
            ProductPresentation.objects.create(irc='ordinary  write', **REQUIRED)
            self.clear()
        with connection.cursor() as cursor:
            cursor.execute('SELECT irc_normalized, ack_token FROM catalog_ircholder'
                           ' WHERE presentation_id = %s', [fresh.pk])
            self.assertEqual(cursor.fetchone(), ('ordinary write', None))
            cursor.execute('SELECT count(*) FROM catalog_ircacknowledgement')
            self.assertEqual(cursor.fetchone()[0], 2)
        anchor.irc = 'guard anchor renamed'
        anchor.save()
        self.assertEqual(_counts()[2], 2)

    def test_flush_command_is_allowed_by_the_isolated_backend(self):
        self.acknowledgement()
        call_command('flush', verbosity=0, interactive=False, allow_cascade=True)
        self.assertEqual(_counts(), (0, 0, 0))


class EvidenceTruncateMigrationTests(TransactionTestCase):
    """The migration in both directions, on disposable databases."""

    def _trigger_count(self, alias, name=TRIGGER):
        with connections[alias].cursor() as cursor:
            cursor.execute('SELECT count(*) FROM pg_trigger WHERE tgname = %s', [name])
            return cursor.fetchone()[0]

    def test_reverse_drops_the_guard_and_forward_restores_it(self):
        with throwaway_database() as alias:
            migrate(alias, 'catalog', MIGRATION_0017)
            self.assertEqual(self._trigger_count(alias), 1)
            migrate(alias, 'catalog', MIGRATION_0016)
            self.assertEqual(self._trigger_count(alias), 0)
            with connections[alias].cursor() as cursor:
                cursor.execute('SELECT count(*) FROM pg_proc WHERE proname = %s', [FUNCTION])
                self.assertEqual(cursor.fetchone()[0], 0)
            migrate(alias, 'catalog', MIGRATION_0017)
            self.assertEqual(self._trigger_count(alias), 1)

    def test_reapplying_the_migration_is_a_no_op(self):
        with throwaway_database() as alias:
            migrate(alias, 'catalog', MIGRATION_0017)
            MigrationExecutor(connections[alias]).migrate([('catalog', MIGRATION_0017)])
            self.assertEqual(self._trigger_count(alias), 1)

    def test_fresh_database_guard_refuses_evidence_truncation(self):
        columns = ('name_fa,name_en,manufacturer,strength,dosage_form,package_description,'
                   'source_name,source_url,published,search_text,irc_normalized,active_ingredients,'
                   'brand_name,generic_name_en,generic_name_fa,package_unit,registration_holder,'
                   'route,synonyms_text,irc')
        with throwaway_database() as alias:
            migrate(alias, 'catalog', MIGRATION_0017)
            with connections[alias].cursor() as cursor:
                cursor.execute('TRUNCATE catalog_ircacknowledgement')  # empty: allowed
                cursor.execute(f'INSERT INTO catalog_productpresentation ({columns}) VALUES '
                               "('x','','m','1 mg','t','p','s','https://e.test/f',false,'','','','','','',"
                               "'box','','','','fresh identity') RETURNING id")
                presentation_id = cursor.fetchone()[0]
                cursor.execute("""INSERT INTO catalog_ircacknowledgement
                    (presentation_id, irc_normalized, token, actor, txid, duplicate_of, recorded_at)
                    VALUES (%s, 'fresh identity', 'ack:fresh', 'audit', 'tx-fresh', NULL, now())""",
                               [presentation_id])
            for statement in ('TRUNCATE catalog_ircacknowledgement',
                              'TRUNCATE catalog_productpresentation CASCADE'):
                with self.subTest(statement=statement):
                    with self.assertRaises(IntegrityError) as caught:
                        with connections[alias].cursor() as cursor:
                            cursor.execute(statement)
                    cause = caught.exception.__cause__
                    self.assertEqual(getattr(cause, 'sqlstate', None), SQLSTATE)
                    self.assertEqual(cause.diag.constraint_name, CONSTRAINT)
            with connections[alias].cursor() as cursor:
                cursor.execute('SELECT count(*) FROM catalog_ircacknowledgement')
                self.assertEqual(cursor.fetchone()[0], 1)
