"""Executable pins for the IRC SQL normalizer and its forward repair migration.

The historical migration ``0012`` is deliberately not edited.  These tests cover
its source-round-trip fingerprint, the frozen replacement in ``0016``, the installed
PostgreSQL function, Python/SQL vectors, ORM/bulk/raw-SQL triggers, the manual-entry
service boundary, and collision authorization on disposable databases.

All control-character probes use psycopg/Django parameter binding.  Migration
exercises use newly created synthetic databases and never the owner's database.
"""
import importlib
import re
from contextlib import contextmanager

from django.db import IntegrityError, connection, connections, transaction
from django.test import TestCase, TransactionTestCase

from daroobank.test_migration_reversibility import migrate, throwaway_database

from .irc_sql_normalization import TABLES_DIGEST, function_sql, tables_digest
from .manual_entry import ManualEntryError, validate_entry_data
from .models import PRESENTATION_EDITABLE_FIELDS, ProductPresentation
from .normalization import normalize_search


PINNED_TABLES_DIGEST = 'df98e0f723f0c9109f4951835d589f9d2c268bc28860e146e4e6cb1c1d213b90'
MIGRATION_0010 = '0010_identitypackage_irc_normalized'
MIGRATION_0012 = 'catalog.migrations.0012_irc_projection_derived'
MIGRATION_0015 = '0015_acknowledgement_evidence_protected'
MIGRATION_0016 = '0016_irc_normalizer_carriage_return'

# C0 controls (including repeated CR and CRLF), Unicode case folding, Persian
# digits/letters, ZWNJ/ZWJ, compatibility characters and whitespace.
VECTORS = [
    'ab cd', 'ab\rcd', 'ab\ncd', 'ab\r\ncd', 'ab\r\rcd', '\r\n',
    'ab\tcd', 'ab\x0bcd', 'ab\x0ccd', 'ab\x1ccd', 'ab\x1dcd',
    'ab\x1ecd', 'ab\x1fcd', 'ab\x85cd', 'ab\u2028cd', 'ab\u2029cd',
    'AB CD', 'Straße', 'ＡＢＣ１２３', 'آمپی\u200cسیلین',
    'آمپی\u200dسیلین', 'آمپی سیلین', 'آمپیسیلین', '۰۱۲۳۴۵۶۷۸۹',
    '٠١٢٣٤٥٦٧٨٩', 'ة', 'ـ', 'e\u0301', 'é',
]

REQUIRED = dict(
    name_fa='نام ساختگی', name_en='', manufacturer='سازنده ساختگی', strength='۵ mg',
    dosage_form='قرص', package_description='جعبه ساختگی', source_name='منبع ساختگی',
    source_url='https://example.test/source', search_text='',
)

FUNCTION_BODY = re.compile(r'AS (\$[A-Za-z_]*\$)(.*?)\1', re.S)


def _body(text):
    match = FUNCTION_BODY.search(text)
    return match.group(2).strip() if match else text.strip()


def _first_difference(left, right):
    for index, (a, b) in enumerate(zip(left, right)):
        if a != b:
            return index, ord(a), ord(b)
    return min(len(left), len(right)), None, None


class IrcNormalisationPinTests(TestCase):
    def assert_sql_equal(self, left, right, label):
        if left != right:
            index, a, b = _first_difference(left, right)
            self.fail(f'{label}: first difference at {index}: U+{a:04X} vs U+{b:04X}'
                      if a is not None else f'{label}: lengths {len(left)} != {len(right)}')

    def test_generator_digest_and_historical_fingerprint_are_pinned(self):
        self.assertEqual(TABLES_DIGEST, PINNED_TABLES_DIGEST)
        self.assertEqual(tables_digest(), TABLES_DIGEST)
        historical = importlib.import_module(MIGRATION_0012).NORMALIZE_FUNCTION
        generated = function_sql()
        self.assertEqual(generated.count('\r'), 2)
        self.assertEqual(historical.count('\r'), 0)
        self.assert_sql_equal(historical.strip(), generated.replace('\r', '\n').strip(),
                              '0012 source-round-trip fingerprint')

    def test_replacement_migration_freezes_the_generator_exactly(self):
        replacement = importlib.import_module(
            f'catalog.migrations.{MIGRATION_0016}').NORMALIZE_FUNCTION
        self.assert_sql_equal(replacement, function_sql(), '0016 frozen normalizer')
        self.assertEqual(replacement.count('\r'), 2)
        # The source representation must not contain a literal carriage return.
        source = open(importlib.import_module(
            f'catalog.migrations.{MIGRATION_0016}').__file__, encoding='utf-8').read()
        self.assertNotIn('\r', source)

    def test_installed_function_matches_the_replacement(self):
        replacement = importlib.import_module(
            f'catalog.migrations.{MIGRATION_0016}').NORMALIZE_FUNCTION
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_get_functiondef('catalog_irc_normalize(text)'::regprocedure)")
            installed = cursor.fetchone()[0]
        self.assert_sql_equal(_body(installed), _body(replacement), 'installed normalizer')

    def test_python_and_sql_normalise_control_persian_and_case_vectors_alike(self):
        with connection.cursor() as cursor:
            for vector in VECTORS:
                with self.subTest(vector=repr(vector)):
                    cursor.execute('SELECT catalog_irc_normalize(%s)', [vector])
                    sql_value = cursor.fetchone()[0]
                    self.assertEqual(normalize_search(vector), sql_value,
                                     f'Python/SQL mismatch for {vector!r}')


class IrcProjectionWriterTests(TransactionTestCase):
    def make(self, irc, **extra):
        return ProductPresentation.objects.create(irc=irc, **{**REQUIRED, **extra})

    def test_orm_bulk_and_parameter_bound_raw_sql_cannot_open_a_cr_identity_slot(self):
        self.make('ab cd')
        writers = [
            lambda: self.make('ab\rcd'),
            lambda: ProductPresentation.objects.bulk_create([
                ProductPresentation(irc='ab\rcd', **REQUIRED)]),
        ]
        for writer in writers:
            with self.subTest(writer=writer), self.assertRaises(IntegrityError), transaction.atomic():
                writer()
        raw = self.make('raw-base')
        with self.assertRaises(IntegrityError), transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    'UPDATE catalog_productpresentation SET irc = %s, irc_normalized = %s WHERE id = %s',
                    ['ab\rcd', 'not-the-projection', raw.pk])
        raw.refresh_from_db()
        self.assertEqual((raw.irc, raw.irc_normalized), ('raw-base', 'raw-base'))

    def test_model_projection_and_manual_entry_service_boundary_agree(self):
        product = self.make('ab\rcd')
        product.refresh_from_db()
        self.assertEqual(product.irc_normalized, normalize_search(product.irc))
        self.assertEqual(product.irc_normalized, 'ab cd')
        data = {field: '' for field in PRESENTATION_EDITABLE_FIELDS}
        data.update(REQUIRED)
        data.update({'irc': 'ab\rcd', 'package_quantity': None,
                     'published': False, 'verified_at': None})
        with self.assertRaises(ManualEntryError):
            validate_entry_data(data)


@contextmanager
def synthetic_0010_database():
    """A fresh database before the IRC registry and projection triggers exist."""
    with throwaway_database() as alias:
        migrate(alias, 'catalog', MIGRATION_0010)
        yield alias


@contextmanager
def synthetic_0015_database():
    """A fresh database at 0015, with no owner data and no concurrent suite."""
    with throwaway_database() as alias:
        migrate(alias)
        migrate(alias, 'catalog', MIGRATION_0015)
        yield alias


def insert_legacy(alias, irc, normalized):
    """Insert through raw SQL at 0010, before either IRC trigger exists."""
    with connections[alias].cursor() as cursor:
        cursor.execute(
            'INSERT INTO catalog_productpresentation '
            '(irc, irc_normalized, name_fa, name_en, manufacturer, strength, dosage_form, '
            'package_description, search_text, published, source_name, source_url, '
            'active_ingredients, brand_name, generic_name_en, generic_name_fa, package_unit, '
            'registration_holder, route, synonyms_text) '
            "VALUES (%s, %s, 'نام', '', 'سازنده', '۵ mg', 'قرص', 'جعبه', '', false, 's', "
            "'https://e.test/x', '', '', '', '', '', '', '', '') RETURNING id",
            [irc, normalized],
        )
        return cursor.fetchone()[0]


def make_pair(alias):
    first = ProductPresentation.objects.using(alias).create(irc='ab cd', **REQUIRED)
    second = ProductPresentation.objects.using(alias).create(irc='ab\rcd', **REQUIRED)
    return first, second


def set_holder(alias, presentation, *, normalized, token):
    with connections[alias].cursor() as cursor:
        cursor.execute(
            'UPDATE catalog_ircholder SET irc_normalized = %s, ack_token = %s WHERE presentation_id = %s',
            [normalized, token, presentation.pk])


def add_evidence(alias, presentation, *, normalized, token, duplicate_of):
    with connections[alias].cursor() as cursor:
        cursor.execute(
            'INSERT INTO catalog_ircacknowledgement '
            '(presentation_id, irc_normalized, token, actor, txid, duplicate_of, recorded_at) '
            'VALUES (%s, %s, %s, %s, %s, %s, now())',
            [presentation.pk, normalized, token, 'synthetic-test', '', duplicate_of])


def snapshot(alias):
    with connections[alias].cursor() as cursor:
        cursor.execute('SELECT id, irc, irc_normalized FROM catalog_productpresentation ORDER BY id')
        presentations = cursor.fetchall()
        cursor.execute('SELECT presentation_id, irc_normalized, ack_token FROM catalog_ircholder ORDER BY presentation_id')
        holders = cursor.fetchall()
        cursor.execute('SELECT presentation_id, irc_normalized, token, actor, txid, duplicate_of, recorded_at '
                       'FROM catalog_ircacknowledgement ORDER BY id')
        evidence = cursor.fetchall()
        cursor.execute("SELECT pg_get_functiondef('catalog_irc_normalize(text)'::regprocedure)")
        function = cursor.fetchone()[0]
        cursor.execute("SELECT name FROM django_migrations WHERE app = 'catalog' AND name = %s", [MIGRATION_0016])
        recorder = cursor.fetchall()
    return presentations, holders, evidence, function, recorder


def prepare_corrected_group(alias, presentations, anchor, *, evidence_present=None):
    """Prepare an owner-attested corrected identity without using the repair flag.

    The three raw values have distinct projections under the historical SQL function
    but one projection under the corrected function.  Holder updates simulate the
    owner-attested state that the collision check is required to verify; evidence is
    inserted directly because the application's immutable-evidence API cannot create
    a cross-normalizer relationship.
    """
    corrected = 'ab cd'
    with connections[alias].cursor() as cursor:
        for presentation in presentations:
            token = None if presentation.pk == anchor.pk else f'ack:exact-{presentation.pk}'
            cursor.execute(
                'UPDATE catalog_ircholder SET irc_normalized = %s, ack_token = %s WHERE presentation_id = %s',
                [corrected, token, presentation.pk])
        for presentation in presentations:
            if presentation.pk == anchor.pk or (
                    evidence_present is not None and presentation.pk not in evidence_present):
                continue
            cursor.execute(
                'INSERT INTO catalog_ircacknowledgement '
                '(presentation_id, irc_normalized, token, actor, txid, duplicate_of, recorded_at) '
                'VALUES (%s, %s, %s, %s, %s, %s, now())',
                [presentation.pk, corrected, f'ack:exact-{presentation.pk}',
                 'synthetic-owner', '', anchor.pk])


class IrcCollisionMigrationTests(TransactionTestCase):
    def test_unauthorized_collision_aborts_with_ids_and_rolls_back_everything(self):
        with synthetic_0015_database() as alias:
            first, second = make_pair(alias)
            before = snapshot(alias)
            with self.assertRaises(IntegrityError) as caught:
                migrate(alias, 'catalog', MIGRATION_0016)
            message = str(caught.exception)
            self.assertIn(f'{first.pk}/{second.pk}', message)
            cause = caught.exception.__cause__
            self.assertEqual(getattr(getattr(cause, 'diag', None), 'constraint_name', None),
                             'catalog_irc_projection_collision')
            self.assertEqual(snapshot(alias), before)

        # A control-only IRC can normalize to an empty projection.  Repair must not
        # delete an acknowledged holder and strand its immutable evidence.
        with synthetic_0015_database() as alias:
            presentation = ProductPresentation.objects.using(alias).create(irc='\r', **REQUIRED)
            set_holder(alias, presentation, normalized='\r', token='ack:old')
            add_evidence(alias, presentation, normalized='\r', token='ack:old',
                         duplicate_of=presentation.pk)
            before = snapshot(alias)
            with self.assertRaises(IntegrityError) as caught:
                migrate(alias, 'catalog', MIGRATION_0016)
            self.assertIn('forward repair cannot preserve acknowledgement', str(caught.exception))
            self.assertEqual(snapshot(alias), before)

    def test_non_null_holder_token_alone_is_not_authorization(self):
        with synthetic_0015_database() as alias:
            first, second = make_pair(alias)
            set_holder(alias, second, normalized='ab cd', token='ack:token-only')
            before = snapshot(alias)
            with self.assertRaises(IntegrityError) as caught:
                migrate(alias, 'catalog', MIGRATION_0016)
            self.assertIn(f'{first.pk}/{second.pk}', str(caught.exception))
            self.assertEqual(snapshot(alias), before)

    def test_unrelated_old_acknowledgement_does_not_authorize_the_merge(self):
        with synthetic_0015_database() as alias:
            first, second = make_pair(alias)
            set_holder(alias, second, normalized='ab cd', token='ack:old')
            add_evidence(alias, second, normalized='ab cd', token='ack:old', duplicate_of=999999)
            before = snapshot(alias)
            with self.assertRaises(IntegrityError) as caught:
                migrate(alias, 'catalog', MIGRATION_0016)
            self.assertIn(f'{first.pk}/{second.pk}', str(caught.exception))
            self.assertEqual(snapshot(alias), before)

    def test_legacy_migration_evidence_without_a_duplicate_relationship_is_not_authorization(self):
        with synthetic_0015_database() as alias:
            first, second = make_pair(alias)
            set_holder(alias, second, normalized='ab cd', token='migration:legacy-projection-backfill')
            add_evidence(alias, second, normalized='ab cd',
                         token='migration:legacy-projection-backfill', duplicate_of=None)
            before = snapshot(alias)
            with self.assertRaises(IntegrityError) as caught:
                migrate(alias, 'catalog', MIGRATION_0016)
            self.assertIn(f'{first.pk}/{second.pk}', str(caught.exception))
            self.assertEqual(snapshot(alias), before)

    def test_migration_generated_exact_evidence_is_not_owner_authorization(self):
        for token in ('migration:legacy-projection-backfill', 'migration:pre-existing-duplicate'):
            with self.subTest(token=token), synthetic_0015_database() as alias:
                first, second = make_pair(alias)
                set_holder(alias, second, normalized='ab cd', token=token)
                add_evidence(alias, second, normalized='ab cd', token=token, duplicate_of=first.pk)
                before = snapshot(alias)
                with self.assertRaises(IntegrityError) as caught:
                    migrate(alias, 'catalog', MIGRATION_0016)
                self.assertIn(f'{first.pk}/{second.pk}', str(caught.exception))
                self.assertEqual(snapshot(alias), before)

    def test_real_0011_null_duplicate_of_evidence_is_not_authorization(self):
        with synthetic_0010_database() as alias:
            first = insert_legacy(alias, 'ab cd', 'ab cd')
            second = insert_legacy(alias, 'ab\rcd', 'ab cd')
            migrate(alias, 'catalog', MIGRATION_0015)
            with connections[alias].cursor() as cursor:
                cursor.execute('SELECT token, duplicate_of FROM catalog_ircacknowledgement WHERE presentation_id = %s',
                               [second])
                self.assertEqual(cursor.fetchone(), ('migration:pre-existing-duplicate', None))
            before = snapshot(alias)
            with self.assertRaises(IntegrityError) as caught:
                migrate(alias, 'catalog', MIGRATION_0016)
            self.assertIn(f'{first}/{second}', str(caught.exception))
            self.assertEqual(snapshot(alias), before)

    def test_real_0014_automatic_duplicate_evidence_is_not_authorization(self):
        with synthetic_0010_database() as alias:
            first = insert_legacy(alias, 'ab \rcd', '')
            second = insert_legacy(alias, 'ab  \rcd', '')
            migrate(alias, 'catalog', MIGRATION_0015)
            with connections[alias].cursor() as cursor:
                cursor.execute('SELECT token, duplicate_of FROM catalog_ircacknowledgement WHERE presentation_id = %s',
                               [second])
                self.assertEqual(cursor.fetchone(), ('migration:legacy-projection-backfill', first))
            before = snapshot(alias)
            with self.assertRaises(IntegrityError) as caught:
                migrate(alias, 'catalog', MIGRATION_0016)
            self.assertIn(f'{first}/{second}', str(caught.exception))
            self.assertEqual(snapshot(alias), before)

    def test_exact_duplicate_relationship_repairs_through_triggers_without_new_evidence(self):
        with synthetic_0015_database() as alias:
            first, second = make_pair(alias)
            set_holder(alias, second, normalized='ab cd', token='ack:exact')
            add_evidence(alias, second, normalized='ab cd', token='ack:exact', duplicate_of=first.pk)
            evidence_before = snapshot(alias)[2]
            migrate(alias, 'catalog', MIGRATION_0016)
            with connections[alias].cursor() as cursor:
                cursor.execute('SELECT irc, irc_normalized FROM catalog_productpresentation WHERE id = %s', [second.pk])
                self.assertEqual(cursor.fetchone(), ('ab\rcd', 'ab cd'))
                cursor.execute('SELECT irc_normalized, ack_token FROM catalog_ircholder WHERE presentation_id = %s', [second.pk])
                self.assertEqual(cursor.fetchone(), ('ab cd', 'ack:exact'))
                cursor.execute('SELECT presentation_id, irc_normalized, token, actor, txid, duplicate_of, recorded_at '
                               'FROM catalog_ircacknowledgement ORDER BY id')
                self.assertEqual(cursor.fetchall(), evidence_before)
                cursor.execute("SELECT name FROM django_migrations WHERE app = 'catalog' AND name = %s", [MIGRATION_0016])
                self.assertEqual(cursor.fetchall(), [(MIGRATION_0016,)])

    def test_anchor_first_repair_reuses_all_exact_evidence_without_creating_rows(self):
        with synthetic_0015_database() as alias:
            # CR is the only character the historical frozen function leaves in a
            # different projection.  Different numbers of existing spaces keep the
            # three old identities distinct while all three correct to ``ab cd``.
            presentations = [
                ProductPresentation.objects.using(alias).create(irc=irc, **REQUIRED)
                for irc in ('ab\rcd', 'ab \rcd', 'ab\r\rcd')
            ]
            anchor = presentations[0]
            prepare_corrected_group(alias, presentations, anchor)
            evidence_before = snapshot(alias)[2]
            migrate(alias, 'catalog', MIGRATION_0016)
            with connections[alias].cursor() as cursor:
                cursor.execute('SELECT id, irc_normalized FROM catalog_productpresentation ORDER BY id')
                self.assertEqual(cursor.fetchall(), [(p.pk, 'ab cd') for p in presentations])
                cursor.execute('SELECT presentation_id, irc_normalized, ack_token FROM catalog_ircholder ORDER BY presentation_id')
                holders = cursor.fetchall()
                self.assertEqual([row[0] for row in holders], [p.pk for p in presentations])
                self.assertTrue(all(row[1] == 'ab cd' for row in holders))
                self.assertIsNone(holders[0][2])
                self.assertTrue(all(row[2] for row in holders[1:]))
                cursor.execute('SELECT presentation_id, irc_normalized, token, actor, txid, duplicate_of, recorded_at '
                               'FROM catalog_ircacknowledgement ORDER BY id')
                self.assertEqual(cursor.fetchall(), evidence_before)

    def test_a_missing_non_anchor_relationship_aborts_even_when_anchor_pairs_are_valid(self):
        with synthetic_0015_database() as alias:
            presentations = [
                ProductPresentation.objects.using(alias).create(irc=irc, **REQUIRED)
                for irc in ('ab\rcd', 'ab \rcd', 'ab\r\rcd')
            ]
            anchor = presentations[0]
            prepare_corrected_group(
                alias, presentations, anchor,
                evidence_present={presentations[1].pk},
            )
            before = snapshot(alias)
            with self.assertRaises(IntegrityError) as caught:
                migrate(alias, 'catalog', MIGRATION_0016)
            self.assertIn(f'{presentations[0].pk}/{presentations[2].pk}', str(caught.exception))
            self.assertEqual(snapshot(alias), before)

    def test_populated_reverse_restores_an_unacknowledged_projection(self):
        with synthetic_0015_database() as alias:
            presentation = ProductPresentation.objects.using(alias).create(irc='ab\rcd', **REQUIRED)
            migrate(alias, 'catalog', MIGRATION_0016)
            migrate(alias, 'catalog', MIGRATION_0015)
            with connections[alias].cursor() as cursor:
                cursor.execute('SELECT irc, irc_normalized FROM catalog_productpresentation WHERE id = %s',
                               [presentation.pk])
                self.assertEqual(cursor.fetchone(), ('ab\rcd', 'ab\rcd'))
                cursor.execute('SELECT irc_normalized, ack_token FROM catalog_ircholder WHERE presentation_id = %s',
                               [presentation.pk])
                self.assertEqual(cursor.fetchone(), ('ab\rcd', None))
                cursor.execute('SELECT count(*) FROM catalog_ircacknowledgement')
                self.assertEqual(cursor.fetchone()[0], 0)

    def test_blank_unacknowledged_projection_round_trips_through_reverse(self):
        with synthetic_0015_database() as alias:
            presentation = ProductPresentation.objects.using(alias).create(irc='\r', **REQUIRED)
            migrate(alias, 'catalog', MIGRATION_0016)
            with connections[alias].cursor() as cursor:
                cursor.execute('SELECT irc, irc_normalized FROM catalog_productpresentation WHERE id = %s',
                               [presentation.pk])
                self.assertEqual(cursor.fetchone(), ('\r', ''))
                cursor.execute('SELECT count(*) FROM catalog_ircholder')
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute('SELECT count(*) FROM catalog_ircacknowledgement')
                self.assertEqual(cursor.fetchone()[0], 0)

            migrate(alias, 'catalog', MIGRATION_0015)
            with connections[alias].cursor() as cursor:
                cursor.execute('SELECT irc, irc_normalized FROM catalog_productpresentation WHERE id = %s',
                               [presentation.pk])
                self.assertEqual(cursor.fetchone(), ('\r', '\r'))
                cursor.execute('SELECT irc_normalized, ack_token FROM catalog_ircholder WHERE presentation_id = %s',
                               [presentation.pk])
                self.assertEqual(cursor.fetchone(), ('\r', None))
                cursor.execute('SELECT count(*) FROM catalog_ircacknowledgement')
                self.assertEqual(cursor.fetchone()[0], 0)

    def test_populated_forward_reverse_forward_round_trip(self):
        with synthetic_0015_database() as alias:
            presentation = ProductPresentation.objects.using(alias).create(irc='ab\rcd', **REQUIRED)
            migrate(alias, 'catalog', MIGRATION_0016)
            migrate(alias, 'catalog', MIGRATION_0015)
            migrate(alias, 'catalog', MIGRATION_0016)
            with connections[alias].cursor() as cursor:
                cursor.execute('SELECT irc, irc_normalized FROM catalog_productpresentation WHERE id = %s',
                               [presentation.pk])
                self.assertEqual(cursor.fetchone(), ('ab\rcd', 'ab cd'))
                cursor.execute('SELECT irc_normalized, ack_token FROM catalog_ircholder WHERE presentation_id = %s',
                               [presentation.pk])
                self.assertEqual(cursor.fetchone(), ('ab cd', None))
                cursor.execute('SELECT count(*) FROM catalog_ircacknowledgement')
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT name FROM django_migrations WHERE app = 'catalog' AND name = %s", [MIGRATION_0016])
                self.assertEqual(cursor.fetchall(), [(MIGRATION_0016,)])

    def test_reverse_refuses_to_discard_an_acknowledged_holder_and_rolls_back(self):
        with synthetic_0015_database() as alias:
            presentations = [
                ProductPresentation.objects.using(alias).create(irc=irc, **REQUIRED)
                for irc in ('ab\rcd', 'ab \rcd', 'ab\r\rcd')
            ]
            prepare_corrected_group(alias, presentations, presentations[0])
            migrate(alias, 'catalog', MIGRATION_0016)
            before = snapshot(alias)
            with self.assertRaises(IntegrityError) as caught:
                migrate(alias, 'catalog', MIGRATION_0015)
            self.assertIn('reverse repair cannot preserve acknowledgement', str(caught.exception))
            self.assertEqual(snapshot(alias), before)

    def test_reverse_refuses_orphaned_evidence_when_holder_is_missing(self):
        with synthetic_0015_database() as alias:
            presentation = ProductPresentation.objects.using(alias).create(irc='ab\rcd', **REQUIRED)
            migrate(alias, 'catalog', MIGRATION_0016)
            set_holder(alias, presentation, normalized='ab cd', token='ack:orphan')
            add_evidence(alias, presentation, normalized='ab cd', token='ack:orphan', duplicate_of=None)
            with connections[alias].cursor() as cursor:
                # Simulate the exceptional state directly: immutable evidence is
                # protected, but a raw holder delete can leave it orphaned.
                cursor.execute('DELETE FROM catalog_ircholder WHERE presentation_id = %s', [presentation.pk])
            before = snapshot(alias)
            with self.assertRaises(IntegrityError) as caught:
                migrate(alias, 'catalog', MIGRATION_0015)
            self.assertIn('orphaned acknowledgement evidence', str(caught.exception))
            self.assertEqual(getattr(getattr(caught.exception.__cause__, 'diag', None), 'constraint_name', None),
                             'catalog_irc_projection_collision')
            self.assertEqual(snapshot(alias), before)

    def test_empty_database_reverse_restores_the_historical_function(self):
        with synthetic_0015_database() as alias:
            migrate(alias, 'catalog', MIGRATION_0016)
            migrate(alias, 'catalog', MIGRATION_0015)
            with connections[alias].cursor() as cursor:
                cursor.execute("SELECT pg_get_functiondef('catalog_irc_normalize(text)'::regprocedure)")
                installed = cursor.fetchone()[0]
                cursor.execute("SELECT name FROM django_migrations WHERE app = 'catalog' AND name = %s", [MIGRATION_0016])
                self.assertEqual(cursor.fetchall(), [])
            historical = importlib.import_module(MIGRATION_0012).NORMALIZE_FUNCTION
            self.assertEqual(_body(installed), _body(historical))
