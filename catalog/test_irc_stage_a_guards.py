"""Stage-A-D guards: derivation, repair boundaries, bounds and the trust boundary.

Every test here states which *layer* answers the question, because that is the whole
point of the Stage-A-D work: the database derives the IRC projection and holds the
duplicate invariant, the service translates refusals into the owner's workflow, and
the model keeps the field-level bound. Where a layer cannot answer — a superuser who
turns the trigger off, a ``TRUNCATE`` that removes the history along with the rows —
the test says so instead of pretending otherwise.
"""
import importlib

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import IntegrityError, close_old_connections, connection, transaction
from django.test import TestCase, TransactionTestCase

from .irc_guard import (acknowledging_duplicates, clearing_acknowledgement, is_duplicate_violation,
                        is_projection_length_violation, is_synonym_length_violation)
from .manual_entry import ManualEntryError
from .models import (IdentityPackageDraft, IdentityPackageRevision, IrcAcknowledgement, IrcHolder,
                     PresentationSynonym, ProductPresentation)
from .normalization import normalize_search

REQUIRED = dict(name_fa='نام', name_en='', manufacturer='سازنده', strength='۵ mg', dosage_form='قرص',
                package_description='جعبه', source_name='منبع', source_url='https://example.test/source',
                search_text='')


def make_presentation(irc='', **overrides):
    values = dict(REQUIRED, irc=irc, **overrides)
    return ProductPresentation.objects.create(**values)


def raw_insert(irc, normalized=''):
    with connection.cursor() as cursor:
        cursor.execute(
            'INSERT INTO catalog_productpresentation (irc, irc_normalized, name_fa, name_en, manufacturer, '
            'strength, dosage_form, package_description, search_text, published, source_name, source_url, '
            'active_ingredients, brand_name, generic_name_en, generic_name_fa, package_unit, '
            'registration_holder, route, synonyms_text) '
            "VALUES (%s, %s, 'نام', '', 'سازنده', '۵ mg', 'قرص', 'جعبه', '', false, 's', "
            "'https://e.test/x', '', '', '', '', '', '', '', '') RETURNING id", [irc, normalized])
        return cursor.fetchone()[0]


def stored(pk):
    with connection.cursor() as cursor:
        cursor.execute('SELECT irc, irc_normalized FROM catalog_productpresentation WHERE id = %s', [pk])
        return cursor.fetchone()


def holders():
    return dict(IrcHolder.objects.values_list('irc_normalized', 'presentation_id'))


def create_product_chain(user):
    """The formulation + product drafts a package needs (raw SQL, no service layer)."""
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO catalog_formulationdraft (source_name, source_url, payload_sha256, created_at, "
                "name, dosage_form, route, recorded_by_id) "
                "VALUES ('s', 'https://e.test/f', repeat('4', 64), now(), 'ف', 'قرص', 'خوراکی', %s) "
                'RETURNING id', [user.pk])
            formulation_id = cursor.fetchone()[0]
            cursor.execute(
                "INSERT INTO catalog_identityproductdraft (source_name, source_url, payload_sha256, created_at, "
                "formulation_sha256, name, brand, manufacturer, formulation_id, recorded_by_id) "
                "VALUES ('s', 'https://e.test/p', repeat('3', 64), now(), repeat('6', 64), 'نام', 'برند', "
                "'سازنده', %s, %s) RETURNING id", [formulation_id, user.pk])
            return cursor.fetchone()[0]


def is_superuser():
    with connection.cursor() as cursor:
        cursor.execute('SELECT rolsuper FROM pg_roles WHERE rolname = current_user')
        return bool(cursor.fetchone()[0])


class ProjectionDerivationTests(TestCase):
    """N-1: the projection follows the IRC on every write path, not only ``save()``."""

    def test_raw_insert_derives_a_blank_projection(self):
        pk = raw_insert('RAW-1', '')
        self.assertEqual(stored(pk)[1], 'raw-1')
        self.assertEqual(holders()['raw-1'], pk)

    def test_raw_insert_overrules_a_stale_projection(self):
        pk = raw_insert('RAW-2', 'not-the-projection')
        self.assertEqual(stored(pk)[1], 'raw-2')

    def test_bulk_create_overrules_a_stale_projection(self):
        ProductPresentation.objects.bulk_create([ProductPresentation(irc='BULK-3', irc_normalized='stale',
                                                                     **REQUIRED)])
        self.assertEqual(stored(ProductPresentation.objects.get(irc='BULK-3').pk)[1], 'bulk-3')

    def test_update_of_irc_alone_reprojects_and_moves_the_registry(self):
        presentation = make_presentation('REG-1')
        ProductPresentation.objects.filter(pk=presentation.pk).update(irc='REG-2')
        self.assertEqual(stored(presentation.pk)[1], 'reg-2')
        self.assertEqual(holders(), {'reg-2': presentation.pk})

    def test_undecidable_input_fails_closed(self):
        # The private-use sentinel range is what the SQL normalizer refuses to guess.
        with self.assertRaises(IntegrityError):
            raw_insert('PUA\ue100code', '')

    def test_projection_that_cannot_fit_is_refused_by_name(self):
        with self.assertRaises(IntegrityError) as caught, transaction.atomic():
            raw_insert('ﬃ' * 40, '')
        self.assertTrue(is_projection_length_violation(caught.exception))

    def test_package_draft_projection_is_derived_too(self):
        user = User.objects.create_user('package-writer', password='x')
        product_id = create_product_chain(user)
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO catalog_identitypackagedraft (source_name, source_url, payload_sha256, "
                    "created_at, product_sha256, description, quantity, quantity_unit, irc, irc_normalized, "
                    "recorded_by_id, product_id) VALUES ('s', 'https://e.test/pkg', repeat('1', 64), now(), "
                    "repeat('2', 64), 'بسته', 1, 'جعبه', 'PKG-7', 'stale', %s, %s) RETURNING id",
                    [user.pk, product_id])
                package_id = cursor.fetchone()[0]
        self.assertEqual(IdentityPackageDraft.objects.get(pk=package_id).irc_normalized, 'pkg-7')


class SynonymBoundTests(TestCase):
    """N-3: the 200-character bound holds for the normalized value, at both layers."""

    def test_boundary_and_expansion(self):
        presentation = make_presentation('SYN-1')
        cases = [('a' * 200, True), ('a' * 201, False), ('\ufdfa' * 11, True), ('\ufdfa' * 12, False),
                 ('\ufb01' * 100, True), ('\ufb01' * 101, False)]
        for term, allowed in cases:
            with self.subTest(term=term[:4], length=len(normalize_search(term))):
                synonym = PresentationSynonym(presentation=presentation, term=term)
                if allowed:
                    synonym.full_clean()
                    synonym.save()
                    self.assertEqual(synonym.term_normalized, normalize_search(term))
                else:
                    with self.assertRaises(ValidationError):
                        synonym.full_clean()
                    with self.assertRaises(ValidationError):
                        synonym.save()

    def test_database_refuses_the_expansion_even_for_bulk_and_raw_writes(self):
        presentation = make_presentation('SYN-2')
        with self.assertRaises(IntegrityError) as caught, transaction.atomic():
            PresentationSynonym.objects.bulk_create([PresentationSynonym(
                presentation=presentation, term='\ufdfa' * 12, term_normalized='')])
        self.assertTrue(is_synonym_length_violation(caught.exception))
        with self.assertRaises(IntegrityError) as caught, transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute('INSERT INTO catalog_presentationsynonym (presentation_id, term, term_normalized) '
                               'VALUES (%s, %s, %s)', [presentation.pk, '\ufb01' * 101, ''])
        self.assertTrue(is_synonym_length_violation(caught.exception))

    def test_manual_entry_reports_a_field_error_for_bulk_written_synonyms(self):
        from . import manual_entry
        presentation = make_presentation('SYN-3')
        with self.assertRaises(ManualEntryError):
            manual_entry._replace_synonyms(presentation, ['\ufdfa' * 12])


class AcknowledgementSemanticsTests(TestCase):
    """The registry invariant, the clearing rule and the evidence trail."""

    def test_unacknowledged_duplicate_is_refused_and_acknowledged_one_is_recorded(self):
        first = make_presentation('DUP-1')
        with self.assertRaises(IntegrityError) as caught, transaction.atomic():
            make_presentation('DUP-1')
        self.assertTrue(is_duplicate_violation(caught.exception))
        actor = User.objects.create_user('owner', password='x')
        with acknowledging_duplicates(actor=actor, reason='legitimate duplicate package',
                                      irc_normalized='dup-1', duplicate_pks=[first.pk]):
            second = make_presentation('DUP-1')
        claims = {holder.presentation_id: holder.ack_token for holder in IrcHolder.objects.all()}
        self.assertIsNone(claims[first.pk])
        self.assertTrue(claims[second.pk].startswith('ack:'))
        evidence = IrcAcknowledgement.objects.get(presentation=second)
        self.assertEqual(evidence.irc_normalized, 'dup-1')
        self.assertEqual(evidence.token, claims[second.pk])
        self.assertEqual(evidence.duplicate_of, first.pk)
        # ``actor`` in the evidence row is the *database* session user, not the
        # application account: the trigger cannot see ``User``. That is the gap the
        # protocol documents, and the token is what carries the application actor.
        self.assertNotEqual(evidence.actor, str(actor.pk))

    def test_clearing_the_setting_stops_authorising_later_rows(self):
        make_presentation('DUP-2')
        actor = User.objects.create_user('owner2', password='x')
        with clearing_acknowledgement():
            with self.assertRaises(IntegrityError), transaction.atomic():
                make_presentation('DUP-2')
        with acknowledging_duplicates(actor=actor, reason='r', irc_normalized='dup-2', duplicate_pks=[]):
            make_presentation('DUP-2')
        with clearing_acknowledgement():
            with self.assertRaises(IntegrityError), transaction.atomic():
                make_presentation('DUP-2')

    def test_a_rolled_back_acknowledgement_leaves_no_evidence(self):
        make_presentation('DUP-3')
        actor = User.objects.create_user('owner3', password='x')
        try:
            with transaction.atomic():
                with acknowledging_duplicates(actor=actor, reason='r', irc_normalized='dup-3', duplicate_pks=[]):
                    make_presentation('DUP-3')
                raise RuntimeError('owner changed their mind')
        except RuntimeError:
            pass
        self.assertEqual(IrcAcknowledgement.objects.count(), 0)
        self.assertEqual(IrcHolder.objects.count(), 1)

    def test_evidence_is_append_only(self):
        make_presentation('DUP-4')
        actor = User.objects.create_user('owner4', password='x')
        with acknowledging_duplicates(actor=actor, reason='r', irc_normalized='dup-4', duplicate_pks=[]):
            second = make_presentation('DUP-4')
        with self.assertRaises(IntegrityError), transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute('UPDATE catalog_ircacknowledgement SET actor = %s WHERE presentation_id = %s',
                               ['tampered', second.pk])
        with self.assertRaises(IntegrityError), transaction.atomic():
            IrcAcknowledgement.objects.filter(presentation=second).delete()

    def test_a_hand_written_setting_is_a_documented_bypass(self):
        # Anyone who can run SQL in the session can write the transaction-local
        # setting. The database records the write and its session user, so the
        # bypass is *visible*, but it is not prevented — the trust boundary is the
        # role that may write to this database at all.
        make_presentation('DUP-5')
        with connection.cursor() as cursor:
            cursor.execute("SELECT set_config('daroobank.irc_ack', 'hand-written', true)")
        raw_insert('DUP-5', '')
        self.assertEqual(IrcAcknowledgement.objects.filter(irc_normalized='dup-5').count(), 1)
        self.assertEqual(IrcAcknowledgement.objects.get(irc_normalized='dup-5').token, 'hand-written')


class CopyAndBulkBypassTests(TestCase):
    """``COPY`` is a writer like any other: the trigger fires for it."""

    def test_copy_of_a_duplicate_is_refused(self):
        make_presentation('CP-1')
        failure = None
        try:
            with transaction.atomic():
                with connection.cursor() as cursor:
                    with cursor.copy(
                            'COPY catalog_productpresentation (irc, irc_normalized, name_fa, name_en, '
                            'manufacturer, strength, dosage_form, package_description, search_text, published, '
                            'source_name, source_url, active_ingredients, brand_name, generic_name_en, '
                            'generic_name_fa, package_unit, registration_holder, route, synonyms_text) '
                            'FROM STDIN') as copy:
                        copy.write_row(('CP-1', '', 'نام', '', 'سازنده', '۵ mg', 'قرص', 'جعبه', '', False,
                                        's', 'https://e.test/copy', '', '', '', '', '', '', '', ''))
        except Exception as exc:                      # noqa: BLE001 - the driver's own class
            # ``cursor.copy`` raises the driver error directly, outside Django's
            # ``wrap_database_errors``; re-wrap it so the shared recogniser applies.
            failure = IntegrityError(str(exc))
            failure.__cause__ = exc.__cause__ or exc
        self.assertIsNotNone(failure)
        self.assertTrue(is_duplicate_violation(failure))
        self.assertEqual(ProductPresentation.objects.filter(irc='CP-1').count(), 1)

    def test_copy_derives_the_projection(self):
        with connection.cursor() as cursor:
            with cursor.copy(
                    'COPY catalog_productpresentation (irc, irc_normalized, name_fa, name_en, manufacturer, '
                    'strength, dosage_form, package_description, search_text, published, source_name, '
                    'source_url, active_ingredients, brand_name, generic_name_en, generic_name_fa, '
                    'package_unit, registration_holder, route, synonyms_text) FROM STDIN') as copy:
                copy.write_row(('CP-2', 'ignored', 'نام', '', 'سازنده', '۵ mg', 'قرص', 'جعبه', '', False,
                                's', 'https://e.test/copy2', '', '', '', '', '', '', '', ''))
        self.assertEqual(ProductPresentation.objects.get(irc='CP-2').irc_normalized, 'cp-2')


class SuperuserBoundaryTests(TestCase):
    """What a table owner or superuser can still do — measured, not denied."""

    def setUp(self):
        if not is_superuser():
            self.skipTest('the residual-trust-boundary probes need a superuser session')

    def test_replica_role_admits_an_unacknowledged_duplicate(self):
        make_presentation('SU-1')
        with connection.cursor() as cursor:
            cursor.execute("SELECT set_config('session_replication_role', 'replica', true)")
        try:
            pk = raw_insert('SU-1', '')
        finally:
            with connection.cursor() as cursor:
                cursor.execute("SELECT set_config('session_replication_role', 'origin', true)")
        # ``session_replication_role = replica`` turns *every* trigger off, so this
        # single setting defeats both the guard and the derivation: the row is stored
        # with its blank projection, claims nothing and records no evidence. That is
        # the residual boundary, stated as a measurement rather than a promise.
        self.assertEqual(stored(pk), ('SU-1', ''))
        self.assertEqual(IrcHolder.objects.filter(presentation_id=pk).count(), 0)
        self.assertEqual(IrcAcknowledgement.objects.count(), 0)

    def test_truncate_inside_a_transaction_is_refused_while_triggers_are_pending(self):
        # A row inserted in this transaction has an AFTER-trigger event still queued,
        # so PostgreSQL refuses the TRUNCATE outright. The committed case is measured
        # separately in ``TruncateBoundaryTests``, which needs its own connection
        # state and therefore a ``TransactionTestCase``.
        make_presentation('SU-2')
        with self.assertRaises(Exception) as caught, transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute('TRUNCATE catalog_productpresentation CASCADE')
        self.assertIn('pending trigger events', str(caught.exception))


class LegacyBackfillTests(TestCase):
    """N-2: rows written before the guards are brought onto the derived projection."""

    def setUp(self):
        if not is_superuser():
            self.skipTest('legacy rows are simulated by writing with the triggers disabled')

    def legacy_rows(self):
        with connection.cursor() as cursor:
            cursor.execute("SELECT set_config('session_replication_role', 'replica', true)")
        try:
            first = raw_insert('LEG-1', '')
            second = raw_insert('LEG-1', '')
            third = raw_insert('LEG-2', 'stale-value')
        finally:
            with connection.cursor() as cursor:
                cursor.execute("SELECT set_config('session_replication_role', 'origin', true)")
        self.assertEqual(IrcHolder.objects.count(), 0)
        return first, second, third

    def test_backfill_derives_projects_and_acknowledges_the_legacy_pair(self):
        # The SQL is taken from the migration operation itself, so the test cannot
        # drift away from what a deployed database would run.
        migration = importlib.import_module(
            'catalog.migrations.0014_irc_legacy_projection_backfill').Migration
        backfill_sql = migration.operations[0].sql
        first, second, third = self.legacy_rows()
        with connection.cursor() as cursor:
            cursor.execute(backfill_sql)
        self.assertEqual(stored(first)[1], 'leg-1')
        self.assertEqual(stored(second)[1], 'leg-1')
        self.assertEqual(stored(third)[1], 'leg-2')
        claims = {holder.presentation_id: holder.ack_token for holder in IrcHolder.objects.all()}
        self.assertIsNone(claims[first])
        self.assertEqual(claims[second], 'migration:legacy-projection-backfill')
        evidence = IrcAcknowledgement.objects.get(presentation=second)
        self.assertEqual(evidence.duplicate_of, first)
        # Re-running is a no-op: no second evidence row, no new claim.
        with connection.cursor() as cursor:
            cursor.execute(backfill_sql)
        self.assertEqual(IrcAcknowledgement.objects.count(), 1)
        self.assertEqual(IrcHolder.objects.count(), 3)


class TruncateBoundaryTests(TransactionTestCase):
    """The committed-state TRUNCATE probe, which needs a real commit to be meaningful."""

    def setUp(self):
        if not is_superuser():
            self.skipTest('TRUNCATE requires the table owner')

    def test_truncate_after_commit_removes_rows_and_their_claims(self):
        presentation = make_presentation('SU-3')
        self.assertEqual(IrcHolder.objects.count(), 1)
        with connection.cursor() as cursor:
            cursor.execute('TRUNCATE catalog_productpresentation CASCADE')
        self.assertEqual(ProductPresentation.objects.count(), 0)
        # Nothing *false* survives: the claim cannot outlive the row it describes.
        # What a table owner can destroy is the history itself, and no in-database
        # mechanism in this design stops that; the boundary is documented in
        # AI02_STAGEA_ACK_PROTOCOL.md rather than hidden behind a claim.
        self.assertEqual(IrcHolder.objects.count(), 0)
        self.assertEqual(IrcAcknowledgement.objects.count(), 0)
        self.assertNotEqual(presentation.pk, 0)


class SwapTests(TestCase):
    """N-4: an acknowledged exchange, with the invariant restored afterwards."""

    def setUp(self):
        from django.contrib.auth.models import Permission
        self.owner = User.objects.create_user('swapper', password='test-only', is_staff=True)
        self.owner.user_permissions.add(*Permission.objects.filter(
            content_type__app_label='catalog',
            codename__in=('view_productpresentation', 'add_productpresentation',
                          'change_productpresentation')))
        self.left = make_presentation('AAA-1')
        self.right = make_presentation('BBB-2')

    def swap(self, reason='اصلاح کدهای جابه‌جا شده'):
        from .manual_entry import swap_irc
        return swap_irc(actor=self.owner, first=self.left, second=self.right, reason=reason)

    def test_swap_exchanges_codes_projections_and_search_text(self):
        self.swap()
        self.left.refresh_from_db()
        self.right.refresh_from_db()
        self.assertEqual((self.left.irc, self.left.irc_normalized), ('BBB-2', 'bbb-2'))
        self.assertEqual((self.right.irc, self.right.irc_normalized), ('AAA-1', 'aaa-1'))
        self.assertIn('bbb-2', self.left.search_text)
        self.assertIn('aaa-1', self.right.search_text)
        # The claims moved with the codes and none of them stayed acknowledged.
        self.assertEqual(holders(), {'bbb-2': self.left.pk, 'aaa-1': self.right.pk})
        self.assertEqual([claim.ack_token for claim in IrcHolder.objects.all()], [None, None])
        evidence = IrcAcknowledgement.objects.get()
        # The token is a digest, not the reason: the reason lives in the revision row
        # written in the same transaction, and the evidence is correlated to it by the
        # presentation, the duplicate it names and the transaction id.
        self.assertTrue(evidence.token.startswith('ack:'))
        # ``duplicate_of`` names the row that held the target identity when the first
        # half of the exchange ran — here the right-hand row.
        self.assertEqual(evidence.duplicate_of, self.right.pk)
        self.assertTrue(evidence.txid)
        from .models import PresentationRevision
        self.assertTrue(all(revision.reason.startswith('اصلاح')
                            for revision in PresentationRevision.objects.all()))

    def test_both_rows_gain_a_revision_naming_the_exchange(self):
        from .models import PresentationRevision
        self.swap()
        revisions = PresentationRevision.objects.order_by('pk')
        self.assertEqual([revision.presentation_id for revision in revisions],
                         [self.left.pk, self.right.pk])
        for revision in revisions:
            self.assertEqual(revision.action, PresentationRevision.UPDATE)
            self.assertEqual(list(revision.changes), ['irc'])
            self.assertEqual(revision.editor_id, self.owner.pk)

    def test_the_invariant_is_restored_for_the_next_writer(self):
        self.swap()
        for irc in ('AAA-1', 'BBB-2'):
            with self.subTest(irc=irc):
                with self.assertRaises(IntegrityError) as caught, transaction.atomic():
                    make_presentation(irc)
                self.assertTrue(is_duplicate_violation(caught.exception))

    def test_refusals_are_app_level_and_leave_nothing_behind(self):
        before = list(ProductPresentation.objects.order_by('pk').values_list('pk', 'irc'))
        with self.assertRaises(ManualEntryError):
            self.swap(reason='  ')
        with self.assertRaises(ManualEntryError):
            from .manual_entry import swap_irc
            swap_irc(actor=self.owner, first=self.left, second=self.left, reason='same row')
        self.assertEqual(list(ProductPresentation.objects.order_by('pk').values_list('pk', 'irc')), before)
        from .models import PresentationRevision
        self.assertEqual(PresentationRevision.objects.count(), 0)


class PackageRevisionIrcTests(TestCase):
    """W14/W15: a package revision may repeat its parent's IRC, and must not be blocked."""

    def setUp(self):
        self.writer = User.objects.create_user('identity-writer', password='x')
        self.product_id = create_product_chain(self.writer)

    def make_package(self, irc, quantity=1):
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO catalog_identitypackagedraft (source_name, source_url, payload_sha256, "
                    "created_at, product_sha256, description, quantity, quantity_unit, irc, irc_normalized, "
                    "recorded_by_id, product_id) VALUES ('s', 'https://e.test/pkg', repeat('1', 64), now(), "
                    "repeat('2', 64), 'بسته', %s, 'جعبه', %s, '', %s, %s) RETURNING id",
                    [quantity, irc, self.writer.pk, self.product_id])
                return IdentityPackageDraft.objects.get(pk=cursor.fetchone()[0])

    def link_revision(self, parent, child, reason='اصلاح بسته'):
        return IdentityPackageRevision.objects.create(
            parent=parent, child=child, recorded_by=self.writer, change_reason=reason,
            parent_graph_sha256='a' * 64, child_graph_sha256='b' * 64, payload_sha256='c' * 64)

    def test_revision_repeats_the_parent_irc_without_a_uniqueness_refusal(self):
        parent = self.make_package('PKG-77')
        child = self.make_package('PKG-77', quantity=2)
        self.link_revision(parent, child)
        self.assertEqual((parent.irc_normalized, child.irc_normalized), ('pkg-77', 'pkg-77'))
        # No uniqueness rule may invalidate revision history: both drafts are claims
        # by the same writer about the same package identity.
        self.assertEqual(IdentityPackageDraft.objects.filter(irc_normalized='pkg-77').count(), 2)

    def test_census_view_reports_the_duplicate_without_constraining_it(self):
        parent = self.make_package('PKG-88')
        child = self.make_package('PKG-88', quantity=3)
        self.link_revision(parent, child)
        with connection.cursor() as cursor:
            cursor.execute('SELECT draft_count, asserting_editors, revision_links '
                           'FROM catalog_identitypackage_irc_census WHERE irc_normalized = %s', ['pkg-88'])
            self.assertEqual(cursor.fetchone(), (2, 1, 1))

    def test_bulk_written_package_projection_is_derived_and_corrected(self):
        package = self.make_package('PKG-99')
        IdentityPackageDraft.objects.filter(pk=package.pk).update(irc='PKG-100')
        package.refresh_from_db()
        self.assertEqual(package.irc_normalized, 'pkg-100')
