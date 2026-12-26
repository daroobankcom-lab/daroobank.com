"""AI-01 extended candidate: IRC identity locking regressions.

These tests prove the service-layer protocol on the candidate tree:
concurrent writers of the *same* normalized IRC serialize (one row, the
loser gets the documented DuplicateAcknowledgementRequired), writers of
*different* identities do not block each other, owner-acknowledged
duplicates remain creatable (sequentially, under the lock), a lock timeout
surfaces as ManualEntryError, and projection repair refuses to create an
unacknowledged duplicate. They do not claim model/bulk/raw-write coverage:
those paths bypass the service lock by design (see catalog/write_locks.py).
"""
import threading
from threading import Barrier, BrokenBarrierError, Event
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.db import connection, connections, transaction
from django.test import TestCase, TransactionTestCase, override_settings

from . import manual_entry, projection_repair
from .duplicates import blocking_duplicates
from .manual_entry import (DuplicateAcknowledgementRequired, ManualEntryError,
                           create_presentation, import_rows, update_presentation, validate_synonyms)
from .models import PresentationRevision, ProductPresentation
from .normalization import normalize_search
from .write_locks import identity_lock_key

DATA = {
    'name_fa': 'استامینوفن', 'name_en': 'Acetaminophen', 'generic_name_fa': 'استامینوفن',
    'generic_name_en': 'Paracetamol', 'brand_name': '', 'active_ingredients': 'استامینوفن',
    'manufacturer': 'سازنده فرضی', 'registration_holder': 'دارنده فرضی', 'strength': '500 mg',
    'dosage_form': 'قرص', 'route': 'خوراکی', 'package_description': 'بلیستر ۲۰ عددی',
    'package_quantity': None, 'package_unit': 'عدد', 'irc': '1234567890123',
    'source_name': 'ورود دستی مدیر', 'source_url': 'https://example.org/manual',
    'verified_at': None, 'published': False,
}
REASON = 'ثبت آزمایشی قفل هویت'


def make_user(name, *perms):
    user = get_user_model().objects.create_user(name, password='test-only', is_staff=True)
    user.user_permissions.add(*Permission.objects.filter(
        content_type__app_label='catalog', codename__in=perms))
    return user


OWNER_PERMS = ('view_productpresentation', 'add_productpresentation', 'change_productpresentation')


def run_pair(first, second):
    """Run two callables in independent threads/connections; return outcomes."""
    outcomes = {}

    def wrap(tag, fn):
        try:
            outcomes[tag] = ('ok', fn())
        except BaseException as exc:  # noqa: BLE001 - test evidence, classified below
            outcomes[tag] = ('error', exc)
        finally:
            connections.close_all()

    threads = [threading.Thread(target=wrap, args=(tag, fn))
               for tag, fn in (('a', first), ('b', second))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    assert not any(thread.is_alive() for thread in threads), 'worker thread hung'
    return outcomes


class DeterministicRaceTests(TransactionTestCase):
    """Barrier inside the duplicate check: on an unlocked tree both writers
    pass the check empty-handed and both commit (the pre-fix behaviour)."""

    def raced_check(self, barrier):
        real = manual_entry.blocking_duplicates

        def wrapper(values, **kwargs):
            found = real(values, **kwargs)
            try:
                barrier.wait(timeout=3)
            except BrokenBarrierError:
                pass  # peer is serialized on the identity lock; proceed alone
            return found

        return wrapper

    def test_concurrent_creates_same_irc_serialize_to_one_row(self):
        owner = make_user('race-owner', *OWNER_PERMS)
        barrier = Barrier(2)
        with patch('catalog.manual_entry.blocking_duplicates',
                   side_effect=self.raced_check(barrier)):
            outcomes = run_pair(
                lambda: create_presentation(actor=owner, data=DATA, reason=REASON),
                lambda: create_presentation(actor=owner, data=DATA, reason=REASON))
        oks = [v for v in outcomes.values() if v[0] == 'ok']
        errs = [v[1] for v in outcomes.values() if v[0] == 'error']
        self.assertEqual(len(oks), 1)
        self.assertEqual(len(errs), 1)
        self.assertIsInstance(errs[0], DuplicateAcknowledgementRequired)
        self.assertEqual(ProductPresentation.objects.count(), 1)
        self.assertEqual(PresentationRevision.objects.count(), 1)

    def test_concurrent_creates_different_ircs_both_succeed(self):
        owner = make_user('race-diff-owner', *OWNER_PERMS)
        barrier = Barrier(2)
        with patch('catalog.manual_entry.blocking_duplicates',
                   side_effect=self.raced_check(barrier)):
            outcomes = run_pair(
                lambda: create_presentation(actor=owner, data={**DATA, 'irc': 'DIFF-IRC-A'}, reason=REASON),
                # Different IRC *and* different sellable tuple: no shared lock
                # key, so both must pass the barrier check and succeed.
                lambda: create_presentation(actor=owner, data={**DATA, 'irc': 'DIFF-IRC-B', 'name_fa': 'داروی متفاوت', 'manufacturer': 'سازنده متفاوت'}, reason=REASON))
        self.assertEqual([v[0] for v in outcomes.values()], ['ok', 'ok'])
        self.assertEqual(ProductPresentation.objects.count(), 2)

    def test_concurrent_acknowledged_creates_still_both_record(self):
        owner = make_user('race-ack-owner', *OWNER_PERMS)
        barrier = Barrier(2)
        with patch('catalog.manual_entry.blocking_duplicates',
                   side_effect=self.raced_check(barrier)):
            outcomes = run_pair(
                lambda: create_presentation(actor=owner, data=DATA, reason=REASON,
                                            acknowledge_duplicates=True),
                lambda: create_presentation(actor=owner, data=DATA, reason=REASON,
                                            acknowledge_duplicates=True))
        self.assertEqual([v[0] for v in outcomes.values()], ['ok', 'ok'])
        self.assertEqual(ProductPresentation.objects.count(), 2)
        self.assertEqual(PresentationRevision.objects.count(), 2)
        acked = PresentationRevision.objects.filter(action='create')
        self.assertTrue(any('duplicates_acknowledged' in rev.changes for rev in acked),
                        'the second writer must record its acknowledgement')

    def test_concurrent_update_and_create_same_irc_serialize_to_one_row(self):
        owner = make_user('race-upd-owner', *OWNER_PERMS)
        existing = create_presentation(actor=owner, data={**DATA, 'irc': ''}, reason=REASON)
        barrier = Barrier(2)
        with patch('catalog.manual_entry.blocking_duplicates',
                   side_effect=self.raced_check(barrier)):
            outcomes = run_pair(
                lambda: update_presentation(actor=owner, presentation=existing,
                                            data={**DATA, 'irc': 'MOVE-IRC-1'}, reason=REASON),
                lambda: create_presentation(actor=owner, data={**DATA, 'irc': 'MOVE-IRC-1'},
                                            reason=REASON))
        oks = [v for v in outcomes.values() if v[0] == 'ok']
        errs = [v[1] for v in outcomes.values() if v[0] == 'error']
        self.assertEqual(len(oks), 1)
        self.assertEqual(len(errs), 1)
        self.assertIsInstance(errs[0], DuplicateAcknowledgementRequired)
        self.assertEqual(ProductPresentation.objects.filter(irc_normalized='move-irc-1').count(), 1)

    def test_concurrent_import_and_create_same_irc_yield_one_row(self):
        owner = make_user('race-imp-owner', *OWNER_PERMS)
        rows = [{'source_record_id': '1', 'name_fa': DATA['name_fa'], 'name_en': '',
                 'manufacturer': DATA['manufacturer'], 'strength': DATA['strength'],
                 'dosage_form': DATA['dosage_form'],
                 'package_description': DATA['package_description'], 'irc': 'IMPORT-RACE-1'}]
        start = Barrier(2)

        def do_import():
            start.wait(timeout=10)
            return import_rows(actor=owner, rows=rows, source_name='فایل مدیر',
                               source_url='https://example.org/manual', reason=REASON)

        def do_create():
            start.wait(timeout=10)
            return create_presentation(actor=owner, data={**DATA, 'irc': 'IMPORT-RACE-1'},
                                       reason=REASON)

        outcomes = run_pair(do_import, do_create)
        self.assertEqual(
            ProductPresentation.objects.filter(irc_normalized='import-race-1').count(), 1)
        import_outcome = outcomes['a']
        if import_outcome[0] == 'ok':
            result = import_outcome[1]
            self.assertEqual(len(result['created']) + len(result['skipped']), 1)
        else:
            self.assertIsInstance(import_outcome[1], DuplicateAcknowledgementRequired)

    def test_lock_timeout_surfaces_as_manual_entry_error(self):
        owner = make_user('race-timeout-owner', *OWNER_PERMS)
        held = Event()
        release = Event()

        def hold_lock():
            # The lock is transaction-scoped: it must be taken inside an
            # explicit transaction or autocommit releases it immediately.
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute('SELECT pg_advisory_xact_lock(hashtext(%s))',
                                   ['daroobank.irc_normalized:' + normalize_search(DATA['irc'])])
                    held.set()
                    release.wait(timeout=15)
            connections.close_all()

        holder = threading.Thread(target=hold_lock)
        holder.start()
        self.assertTrue(held.wait(timeout=10))

        def waiter():
            with connection.cursor() as cursor:
                cursor.execute("SET lock_timeout = '300ms'")
            return create_presentation(actor=owner, data=DATA, reason=REASON)

        try:
            outcomes = run_pair(waiter, lambda: None)
        finally:
            release.set()
            holder.join(timeout=10)
        kind, value = outcomes['a']
        self.assertEqual(kind, 'error')
        self.assertIsInstance(value, ManualEntryError)
        self.assertNotIsInstance(value, DuplicateAcknowledgementRequired)
        self.assertEqual(ProductPresentation.objects.count(), 0)

    def _raced_blank_pair(self, first_data, second_data):
        owner = make_user('race-blank-owner', *OWNER_PERMS)
        barrier = Barrier(2)
        with patch('catalog.manual_entry.blocking_duplicates',
                   side_effect=self.raced_check(barrier)):
            return run_pair(
                lambda: create_presentation(actor=owner, data=first_data, reason=REASON),
                lambda: create_presentation(actor=owner, data=second_data, reason=REASON))

    @staticmethod
    def _outcome_names(outcomes):
        names = []
        for kind, value in outcomes.values():
            names.append('ok' if kind == 'ok' else type(value).__name__)
        return sorted(names)

    def test_concurrent_blank_irc_identical_creates_serialize_to_one_row(self):
        # Blank IRCs have no IRC key; the tuple-identity key must serialize.
        outcomes = self._raced_blank_pair({**DATA, 'irc': ''}, {**DATA, 'irc': ''})
        self.assertEqual(self._outcome_names(outcomes),
                         ['DuplicateAcknowledgementRequired', 'ok'])
        self.assertEqual(ProductPresentation.objects.filter(irc_normalized='').count(), 1)

    def test_concurrent_blank_irc_different_tuple_both_succeed(self):
        outcomes = self._raced_blank_pair({**DATA, 'irc': '', 'name_fa': 'داروی الف'},
                                          {**DATA, 'irc': '', 'name_fa': 'داروی ب'})
        self.assertEqual(self._outcome_names(outcomes), ['ok', 'ok'])
        self.assertEqual(ProductPresentation.objects.filter(irc_normalized='').count(), 2)

    def test_concurrent_blank_and_nonblank_same_tuple_serialize(self):
        # Same tuple identity: blank vs nonblank creates must still serialize.
        outcomes = self._raced_blank_pair({**DATA, 'irc': ''}, {**DATA})
        self.assertEqual(ProductPresentation.objects.count(), 1)
        self.assertIn('DuplicateAcknowledgementRequired', self._outcome_names(outcomes))

    def test_blank_create_waits_on_tuple_lock(self):
        # Holding only the tuple-identity key makes a blank-IRC create time
        # out as ManualEntryError (lock acquisition precedes the dup check).
        owner = make_user('race-tuple-owner', *OWNER_PERMS)
        held, release = Event(), Event()

        def hold_tuple_key():
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute('SELECT pg_advisory_xact_lock(hashtext(%s))',
                                   [identity_lock_key({**DATA, 'irc': ''})])
                    held.set()
                    release.wait(timeout=15)
            connections.close_all()

        holder = threading.Thread(target=hold_tuple_key)
        holder.start()
        try:
            self.assertTrue(held.wait(timeout=10))

            def waiter():
                with connection.cursor() as cursor:
                    cursor.execute("SET lock_timeout = '300ms'")
                return create_presentation(actor=owner, data={**DATA, 'irc': ''}, reason=REASON)

            outcomes = run_pair(waiter, lambda: None)
        finally:
            release.set()
            holder.join(timeout=15)
            with connection.cursor() as cursor:
                cursor.execute("SET lock_timeout = '0ms'")
        kind, value = outcomes['a']
        self.assertEqual(kind, 'error')
        self.assertIsInstance(value, ManualEntryError)
        self.assertNotIsInstance(value, DuplicateAcknowledgementRequired)
        self.assertEqual(ProductPresentation.objects.count(), 0)

    def test_update_locks_old_tuple_identity_too(self):
        # A peer holding the row's *current* tuple key blocks an update that
        # changes the tuple, even though the new tuple key differs.
        owner = make_user('race-oldtuple-owner', *OWNER_PERMS)
        row = create_presentation(actor=owner, data={**DATA, 'irc': ''}, reason=REASON)
        held, release = Event(), Event()

        def hold_old_key():
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute('SELECT pg_advisory_xact_lock(hashtext(%s))',
                                   [identity_lock_key({**DATA, 'irc': ''})])
                    held.set()
                    release.wait(timeout=15)
            connections.close_all()

        holder = threading.Thread(target=hold_old_key)
        holder.start()
        try:
            self.assertTrue(held.wait(timeout=10))

            def waiter():
                with connection.cursor() as cursor:
                    cursor.execute("SET lock_timeout = '300ms'")
                return update_presentation(
                    actor=owner, presentation=row,
                    data={**DATA, 'irc': '', 'name_fa': 'نام تازه'}, reason=REASON)

            outcomes = run_pair(waiter, lambda: None)
        finally:
            release.set()
            holder.join(timeout=15)
            with connection.cursor() as cursor:
                cursor.execute("SET lock_timeout = '0ms'")
        kind, value = outcomes['a']
        self.assertEqual(kind, 'error')
        self.assertIsInstance(value, ManualEntryError)
        self.assertNotIsInstance(value, DuplicateAcknowledgementRequired)
        row.refresh_from_db()
        self.assertEqual(row.name_fa, DATA['name_fa'])


class ExactIrcBoundAndSynonymTests(TestCase):
    def test_exact_irc_evidence_survives_beyond_the_candidate_bound(self):
        owner = make_user('bound-owner', *OWNER_PERMS)
        for index in range(55):
            ProductPresentation.objects.create(
                name_fa=f'استامینوفن ترکیبی {index}', manufacturer=f'سازنده {index}',
                strength='10 mg', dosage_form='قرص', package_description='بسته ۱۰ عددی',
                irc=f'OTHER-{index}', source_name='منبع ساختگی',
                source_url='https://example.org/manual')
        exact = ProductPresentation.objects.create(
            name_fa='استامینوفن', manufacturer='سازنده دقیق', strength='500 mg',
            dosage_form='قرص', package_description='بلیستر ۲۰ عددی', irc='EXACT-IRC-9',
            source_name='منبع ساختگی', source_url='https://example.org/manual')
        blocking = blocking_duplicates({**DATA, 'irc': 'EXACT-IRC-9',
                                        'manufacturer': 'سازنده دقیق'})
        self.assertIn(exact.pk, [item['presentation'].pk for item in blocking])
        self.assertTrue(all(item['kind'] == 'irc' for item in blocking))

    def test_more_than_bound_exact_matches_still_report_irc_evidence(self):
        for index in range(55):
            ProductPresentation.objects.create(
                name_fa=f'داروی تکراری {index}', manufacturer='سازنده فرضی',
                strength='10 mg', dosage_form='قرص', package_description='بسته ۱۰ عددی',
                irc='MANY-EXACT-9', source_name='منبع ساختگی',
                source_url='https://example.org/manual')
        blocking = blocking_duplicates({**DATA, 'name_fa': 'نام جدید', 'irc': 'MANY-EXACT-9'})
        self.assertEqual(len(blocking), 50)
        self.assertTrue(all(item['kind'] == 'irc' for item in blocking))

    def test_synonym_normalization_expansions_are_rejected_before_write(self):
        # U+FB03 expands to 'ffi' (3 chars) under NFKC: raw 67 chars fit the
        # 200-char term field, normalized 201 chars do not fit term_normalized.
        for term, accepted in (('\ufb03' * 100, False), ('\ufb03' * 67, False),
                               ('\ufb03' * 66, True), ('\ufb00' * 80, True)):
            with self.subTest(normalized_len=len(normalize_search(term)), accepted=accepted):
                if accepted:
                    self.assertEqual(validate_synonyms([term]), [term])
                else:
                    with self.assertRaises(ManualEntryError):
                        validate_synonyms([term])


@override_settings(DEBUG=True, SECRET_KEY='synthetic-repair-guard-key')
class ProjectionRepairDuplicateGuardTests(TestCase):
    def test_repair_refuses_to_create_a_duplicate_identity(self):
        claimed = ProductPresentation.objects.create(
            name_fa='نام نخست', manufacturer='سازنده فرضی', strength='5 mg',
            dosage_form='قرص', package_description='بسته ۱۰ عددی', irc='REPAIR-IRC-1',
            source_name='منبع ساختگی', source_url='https://example.org/synthetic')
        stale = ProductPresentation.objects.create(
            name_fa='نام دوم', manufacturer='سازنده دیگر', strength='5 mg',
            dosage_form='قرص', package_description='بسته ۱۰ عددی', irc='REPAIR-IRC-1',
            source_name='منبع ساختگی', source_url='https://example.org/synthetic')
        # Simulate the stale projection repair exists for (queryset update
        # bypasses model save, exactly like a legacy/bulk-written row).
        ProductPresentation.objects.filter(pk=stale.pk).update(irc_normalized='')
        plan = projection_repair.preview_projection(presentation_id=stale.pk)
        self.assertEqual(plan['status'], 'needs_repair')
        with self.assertRaises(projection_repair.ProjectionRepairError):
            projection_repair.apply_projection(
                presentation_id=stale.pk, token=plan['token'], synthetic_confirmed=True)
        stale.refresh_from_db()
        self.assertEqual(stale.irc_normalized, '')
        claimed.refresh_from_db()
        self.assertEqual(claimed.irc_normalized, 'repair-irc-1')
