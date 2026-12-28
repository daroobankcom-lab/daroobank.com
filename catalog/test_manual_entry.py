"""AI-02: manual catalog entry, duplicates, synonyms, history, CSV aid."""
import io
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from threading import Event
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import call_command
from django.db import close_old_connections, connection, transaction
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from .duplicates import find_duplicates
from .manual_entry import (DuplicateAcknowledgementRequired, ManualEntryError, create_presentation,
                           import_rows, update_presentation)
from .manual_views import IMPORT_CONFIRM_LOCK, IMPORT_CONFIRM_LOCK_SCOPE
from .models import PresentationRevision, ProductPresentation
from .normalization import normalize_search
from .services import search_products

DATA = {
    'name_fa': 'استامینوفن', 'name_en': 'Acetaminophen', 'generic_name_fa': 'استامینوفن',
    'generic_name_en': 'Paracetamol', 'brand_name': '', 'active_ingredients': 'استامینوفن',
    'manufacturer': 'سازنده فرضی', 'registration_holder': 'دارنده فرضی', 'strength': '500 mg',
    'dosage_form': 'قرص', 'route': 'خوراکی', 'package_description': 'بلیستر ۲۰ عددی',
    'package_quantity': Decimal('20'), 'package_unit': 'عدد', 'irc': '1234567890123',
    'source_name': 'ورود دستی مدیر', 'source_url': 'https://example.org/manual',
    'verified_at': None, 'published': False,
}
REASON = 'ثبت دستی توسط مالک کاتالوگ'


def make_user(name, *perms):
    user = get_user_model().objects.create_user(name, password='test-only', is_staff=True)
    user.user_permissions.add(*Permission.objects.filter(
        content_type__app_label='catalog', codename__in=perms))
    return user


class ManualEntryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = make_user('owner', 'view_productpresentation', 'add_productpresentation',
                              'change_productpresentation')
        cls.viewer = make_user('viewer', 'view_productpresentation')

    def test_create_records_history_and_stays_unpublished(self):
        item = create_presentation(actor=self.owner, data=DATA, synonyms=['پاراستامول'], reason=REASON)
        self.assertFalse(item.published)
        self.assertIsNone(item.verified_at)
        revision = PresentationRevision.objects.get(presentation=item)
        self.assertEqual(revision.action, 'create')
        self.assertEqual(revision.editor, self.owner)
        self.assertEqual(item.synonyms.get().term, 'پاراستامول')
        with self.assertRaises(ValidationError):
            revision.reason = 'x'
            revision.save()

    def test_duplicate_irc_requires_acknowledgement(self):
        create_presentation(actor=self.owner, data=DATA, reason=REASON)
        with self.assertRaises(DuplicateAcknowledgementRequired) as ctx:
            create_presentation(actor=self.owner, data={**DATA, 'name_fa': 'نام دیگر'}, reason=REASON)
        self.assertEqual(ctx.exception.duplicates[0]['kind'], 'irc')
        item = create_presentation(actor=self.owner, data={**DATA, 'name_fa': 'نام دیگر'}, reason=REASON,
                                   acknowledge_duplicates=True)
        revision = PresentationRevision.objects.get(presentation=item, action='create')
        self.assertIn('duplicates_acknowledged', revision.changes)

    def test_identity_duplicate_and_possible_detection(self):
        create_presentation(actor=self.owner, data={**DATA, 'irc': ''}, reason=REASON)
        kinds = {item['kind'] for item in find_duplicates({**DATA, 'irc': ''})}
        self.assertIn('identity', kinds)
        possible = find_duplicates({**DATA, 'irc': '', 'strength': '250 mg'})
        self.assertEqual(possible[0]['kind'], 'possible')

    def test_update_records_only_changed_fields(self):
        item = create_presentation(actor=self.owner, data=DATA, reason=REASON)
        update_presentation(actor=self.owner, presentation=item,
                            data={**DATA, 'strength': '250 mg'}, reason='اصلاح قدرت')
        revision = PresentationRevision.objects.filter(presentation=item, action='update').get()
        self.assertEqual(set(revision.changes), {'strength'})
        with self.assertRaises(ManualEntryError):
            update_presentation(actor=self.owner, presentation=item, data={**DATA, 'strength': '250 mg'},
                                reason='بدون تغییر')

    def test_publish_requires_verified_at(self):
        with self.assertRaises(ManualEntryError):
            create_presentation(actor=self.owner, data={**DATA, 'published': True}, reason=REASON)

    def test_add_only_staff_cannot_assert_verification_or_publish(self):
        add_only = make_user('add-only', 'view_productpresentation', 'add_productpresentation')
        for data in ({**DATA, 'verified_at': timezone.now()},
                     {**DATA, 'verified_at': timezone.now(), 'published': True}):
            with self.subTest(published=data['published']):
                with self.assertRaises(PermissionDenied):
                    create_presentation(actor=add_only, data=data, reason=REASON)
        self.assertEqual(ProductPresentation.objects.count(), 0)
        draft = create_presentation(actor=add_only, data=DATA, reason=REASON)
        self.assertFalse(draft.published)
        self.assertIsNone(draft.verified_at)

    def test_permissions_enforced(self):
        with self.assertRaises(PermissionDenied):
            create_presentation(actor=self.viewer, data=DATA, reason=REASON)

    def test_synonym_is_searchable_publicly_after_verification(self):
        item = create_presentation(actor=self.owner, data=DATA, synonyms=['پاراستامول'], reason=REASON)
        update_presentation(actor=self.owner, presentation=item,
                            data={**DATA, 'verified_at': timezone.now(), 'published': True},
                            reason='راستی‌آزمایی و انتشار')
        self.assertEqual([p.pk for p in search_products('پاراستامول')], [item.pk])
        self.assertEqual([p.pk for p in search_products('استامينوفن')], [item.pk])  # Arabic ي/ك variants

    def test_csv_import_creates_only_unpublished_and_skips_duplicates(self):
        create_presentation(actor=self.owner, data=DATA, reason=REASON)
        rows = [
            {'source_record_id': '1', 'name_fa': DATA['name_fa'], 'name_en': '', 'manufacturer': DATA['manufacturer'],
             'strength': DATA['strength'], 'dosage_form': DATA['dosage_form'],
             'package_description': DATA['package_description'], 'irc': DATA['irc']},
            {'source_record_id': '2', 'name_fa': 'داروی دوم', 'name_en': '', 'manufacturer': 'سازنده فرضی',
             'strength': '10 mg', 'dosage_form': 'کپسول', 'package_description': 'بسته ۱۰ عددی', 'irc': ''},
        ]
        result = import_rows(actor=self.owner, rows=rows, source_name='فایل مدیر',
                             source_url='https://example.org/manual', reason='ورود کمکی')
        self.assertEqual(len(result['created']), 1)
        self.assertEqual(result['skipped'][0]['kind'], 'irc')
        created = ProductPresentation.objects.get(pk=result['created'][0])
        self.assertFalse(created.published)
        self.assertIsNone(created.verified_at)


    def test_csv_retry_is_idempotent_and_never_overwrites(self):
        rows = [
            {'source_record_id': '1', 'name_fa': 'داروی اول', 'name_en': '', 'manufacturer': 'سازنده فرضی',
             'strength': '10 mg', 'dosage_form': 'کپسول', 'package_description': 'بسته ۱۰ عددی', 'irc': '999'},
            {'source_record_id': '2', 'name_fa': 'داروی دوم', 'name_en': '', 'manufacturer': 'سازنده فرضی',
             'strength': '20 mg', 'dosage_form': 'قرص', 'package_description': 'بسته ۲۰ عددی', 'irc': ''},
        ]
        first = import_rows(actor=self.owner, rows=rows, source_name='فایل مدیر',
                            source_url='https://example.org/manual', reason='ورود کمکی')
        self.assertEqual(len(first['created']), 2)
        total = ProductPresentation.objects.count()
        second = import_rows(actor=self.owner, rows=rows, source_name='فایل مدیر',
                             source_url='https://example.org/manual', reason='تلاش مجدد همان فایل')
        self.assertEqual(second['created'], [])
        self.assertEqual(len(second['skipped']), 2)
        self.assertEqual(ProductPresentation.objects.count(), total)

    def test_csv_import_rolls_back_all_rows_on_an_unexpected_write_failure(self):
        rows = [
            {'source_record_id': '1', 'name_fa': 'داروی اول', 'name_en': '', 'manufacturer': 'سازنده فرضی',
             'strength': '10 mg', 'dosage_form': 'کپسول', 'package_description': 'بسته ۱۰ عددی', 'irc': ''},
            {'source_record_id': '2', 'name_fa': 'داروی دوم', 'name_en': '', 'manufacturer': 'سازنده فرضی',
             'strength': '20 mg', 'dosage_form': 'قرص', 'package_description': 'بسته ۲۰ عددی', 'irc': ''},
        ]
        from . import manual_entry
        create = manual_entry.create_presentation
        calls = 0

        def fail_on_second_write(**kwargs):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise RuntimeError('synthetic write failure')
            return create(**kwargs)

        with patch('catalog.manual_entry.create_presentation', side_effect=fail_on_second_write):
            with self.assertRaisesRegex(RuntimeError, 'synthetic write failure'):
                import_rows(actor=self.owner, rows=rows, source_name='فایل مدیر',
                            source_url='https://example.org/manual', reason='ورود گروهی')
        self.assertEqual(ProductPresentation.objects.count(), 0)
        self.assertEqual(PresentationRevision.objects.count(), 0)

    def test_csv_import_reports_a_duplicate_that_lands_during_the_import(self):
        existing = create_presentation(actor=self.owner, data={**DATA, 'irc': '424242'}, reason=REASON)
        rows = [{'source_record_id': '1', 'name_fa': 'داروی تازه', 'name_en': '', 'manufacturer': 'سازنده فرضی',
                 'strength': '10 mg', 'dosage_form': 'کپسول', 'package_description': 'بسته ۱۰ عددی', 'irc': '777'}]
        from . import manual_entry
        real_check = manual_entry.blocking_duplicates
        checks = {'count': 0}

        def raced(values, **kwargs):
            checks['count'] += 1
            if checks['count'] == 2:  # the write-time re-check sees a row that committed meanwhile
                return [{'presentation': existing, 'kind': 'irc', 'fields': ('irc',)}]
            return real_check(values, **kwargs)

        with patch('catalog.manual_entry.blocking_duplicates', side_effect=raced):
            result = import_rows(actor=self.owner, rows=rows, source_name='فایل مدیر',
                                 source_url='https://example.org/manual', reason='ورود کمکی')
        self.assertEqual(result['created'], [])
        self.assertEqual(result['skipped'][0],
                         {'row': 1, 'reason': 'duplicate', 'duplicate_of': existing.pk, 'kind': 'irc'})
        self.assertEqual(ProductPresentation.objects.count(), 1)
        self.assertEqual(PresentationRevision.objects.count(), 1)

    def test_csv_import_ignores_publication_columns_in_the_file(self):
        rows = [{'source_record_id': '1', 'name_fa': 'داروی سوم', 'name_en': '', 'manufacturer': 'سازنده فرضی',
                 'strength': '5 mg', 'dosage_form': 'شربت', 'package_description': 'بطری', 'irc': '',
                 'published': 'true', 'verified_at': '2026-01-01'}]
        result = import_rows(actor=self.owner, rows=rows, source_name='فایل مدیر',
                             source_url='https://example.org/manual', reason='ورود کمکی')
        created = ProductPresentation.objects.get(pk=result['created'][0])
        self.assertFalse(created.published)
        self.assertIsNone(created.verified_at)

    def test_public_search_by_synonym_uses_a_bounded_number_of_queries(self):
        item = create_presentation(actor=self.owner, data=DATA, synonyms=['پاراستامول'], reason=REASON)
        update_presentation(actor=self.owner, presentation=item,
                            data={**DATA, 'verified_at': timezone.now(), 'published': True}, reason='تأیید مالک')
        with CaptureQueriesContext(connection) as captured:
            results = search_products('پاراستامول')
        self.assertIn(item.pk, [row.pk for row in results])
        self.assertLessEqual(len(captured), 2, 'synonym search must not add per-record queries')


    def test_csv_import_skips_a_duplicate_row_inside_the_same_batch(self):
        rows = [
            {'source_record_id': '1', 'name_fa': 'داروی یکسان', 'name_en': '', 'manufacturer': 'سازنده فرضی',
             'strength': '10 mg', 'dosage_form': 'قرص', 'package_description': 'بسته ۱۰ عددی', 'irc': '555001'},
            {'source_record_id': '2', 'name_fa': 'داروی یکسان', 'name_en': '', 'manufacturer': 'سازنده فرضی',
             'strength': '10 mg', 'dosage_form': 'قرص', 'package_description': 'بسته ۱۰ عددی', 'irc': '555001'},
        ]
        result = import_rows(actor=self.owner, rows=rows, source_name='فایل مدیر',
                             source_url='https://example.org/manual', reason='ورود کمکی')
        self.assertEqual(len(result['created']), 1)
        self.assertEqual(len(result['skipped']), 1)
        self.assertEqual(result['skipped'][0]['row'], 2)
        self.assertEqual(result['skipped'][0]['kind'], 'irc')
        self.assertEqual(ProductPresentation.objects.count(), 1)
        self.assertEqual(PresentationRevision.objects.count(), 1)

    def test_create_rejects_overlong_normalized_irc_without_writing(self):
        # A raw IRC within 80 chars can still normalize past the 80-char
        # lookup column (NFKC ligature expansion: 27 x U+FB03 -> 81 chars).
        # The model rejects that derived value; at this boundary it must
        # surface as ManualEntryError, never a bare ValidationError/500,
        # and nothing may be written.
        with self.assertRaises(ManualEntryError):
            create_presentation(actor=self.owner, data={**DATA, 'irc': 'ﬃ' * 27}, reason=REASON)
        self.assertEqual(ProductPresentation.objects.count(), 0)
        self.assertEqual(PresentationRevision.objects.count(), 0)

    def test_update_rejects_overlong_normalized_irc_without_writing(self):
        item = create_presentation(actor=self.owner, data=DATA, reason=REASON)
        with self.assertRaises(ManualEntryError):
            update_presentation(actor=self.owner, presentation=item,
                                data={**DATA, 'irc': 'ﬃ' * 27, 'name_fa': 'نباید ثبت شود'},
                                reason=REASON)
        item.refresh_from_db()
        self.assertEqual((item.irc, item.name_fa), (DATA['irc'], DATA['name_fa']))
        self.assertEqual(PresentationRevision.objects.filter(presentation=item).count(), 1)

    def test_csv_import_skips_overlong_normalized_irc_row(self):
        rows = [
            {'source_record_id': '1', 'name_fa': 'ردیف با کد بلند', 'name_en': '', 'manufacturer': 'سازنده فرضی',
             'strength': '10 mg', 'dosage_form': 'کپسول', 'package_description': 'بسته ۱۰ عددی', 'irc': 'ﬃ' * 27},
            {'source_record_id': '2', 'name_fa': 'داروی معتبر', 'name_en': '', 'manufacturer': 'سازنده فرضی',
             'strength': '20 mg', 'dosage_form': 'قرص', 'package_description': 'بسته ۲۰ عددی', 'irc': ''},
        ]
        result = import_rows(actor=self.owner, rows=rows, source_name='فایل مدیر',
                             source_url='https://example.org/manual', reason='ورود کمکی')
        self.assertEqual(len(result['created']), 1)
        self.assertEqual(len(result['skipped']), 1)
        self.assertEqual(result['skipped'][0]['row'], 1)
        self.assertEqual(ProductPresentation.objects.count(), 1)
        self.assertEqual(PresentationRevision.objects.count(), 1)

    def test_create_rejects_synonym_whose_normalization_exceeds_its_column(self):
        # Same expansion class on the synonym projection: the raw term fits
        # 200 chars, its normalized copy (bulk-created, bypassing model
        # full_clean) does not. Reject at validation; write nothing.
        with self.assertRaises(ManualEntryError):
            create_presentation(actor=self.owner, data=DATA, synonyms=['ﬃ' * 100], reason=REASON)
        self.assertEqual(ProductPresentation.objects.count(), 0)
        self.assertEqual(PresentationRevision.objects.count(), 0)

    def test_update_rejects_overlong_normalized_synonym_without_writing(self):
        item = create_presentation(actor=self.owner, data=DATA, synonyms=['پاراستامول'], reason=REASON)
        with self.assertRaises(ManualEntryError):
            update_presentation(actor=self.owner, presentation=item,
                                data={**DATA, 'strength': '250 mg'}, synonyms=['ﬃ' * 100], reason=REASON)
        item.refresh_from_db()
        self.assertEqual(item.strength, DATA['strength'])
        self.assertEqual(list(item.synonyms.values_list('term', flat=True)), ['پاراستامول'])
        self.assertEqual(PresentationRevision.objects.filter(presentation=item).count(), 1)

    def test_exact_irc_duplicate_is_found_beyond_the_name_candidate_bound(self):
        # 55 earlier records merely contain the target name in their search
        # text. The exact-IRC record behind them must still be reported:
        # name-substring candidates must not crowd the primary identifier
        # out of the bounded candidate scan.
        for index in range(55):
            ProductPresentation.objects.create(
                name_fa=f'استامینوفن ترکیبی {index}', manufacturer=f'سازنده {index}',
                strength='10 mg', dosage_form='قرص', package_description='بسته ۱۰ عددی',
                irc=f'OTHER-{index}', source_name='منبع ساختگی',
                source_url='https://example.org/manual')
        exact = ProductPresentation.objects.create(
            name_fa='استامینوفن', manufacturer='سازنده دقیق', strength='500 mg',
            dosage_form='قرص', package_description='بلیستر ۲۰ عددی', irc='EXACT-IRC-1',
            source_name='منبع ساختگی', source_url='https://example.org/manual')
        found = find_duplicates({**DATA, 'irc': 'EXACT-IRC-1'})
        self.assertIn(exact.pk, [entry['presentation'].pk for entry in found if entry['kind'] == 'irc'])


class ConcurrentManualWriteTests(TransactionTestCase):
    def test_concurrent_updates_serialize_and_keep_the_full_history(self):
        owner = make_user('concurrent-owner', 'view_productpresentation', 'add_productpresentation',
                          'change_productpresentation')
        item = create_presentation(actor=owner, data=DATA, reason=REASON)
        errors = []

        def edit(field, value, reason):
            try:
                update_presentation(actor=owner, presentation=item,
                                    data={**DATA, field: value}, reason=reason)
            except Exception as exc:  # collected and asserted below
                errors.append(exc)
            finally:
                connection.close()

        threads = [threading.Thread(target=edit, args=('strength', '250 mg', 'ویرایش قدرت')),
                   threading.Thread(target=edit, args=('brand_name', 'برند همزمان', 'ویرایش برند'))]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(errors, [])
        revisions = PresentationRevision.objects.filter(presentation=item).order_by('pk')
        self.assertEqual([row.action for row in revisions], ['create', 'update', 'update'])
        self.assertEqual({row.reason for row in revisions[1:]}, {'ویرایش قدرت', 'ویرایش برند'})

    def test_confirm_lock_serializes_parallel_confirmations_of_one_session(self):
        owner = make_user('concurrent-confirm-owner', 'view_productpresentation', 'add_productpresentation',
                          'change_productpresentation')
        rows = [{'source_record_id': '1', 'name_fa': 'داروی هم‌زمان', 'name_en': '',
                 'manufacturer': 'سازنده فرضی', 'strength': '10 mg', 'dosage_form': 'قرص',
                 'package_description': 'بسته ۱۰ عددی', 'irc': '666123'}]
        key = 'concurrent-confirm-session'
        errors = []
        outcomes = {}
        acquired = threading.Event()
        release = threading.Event()

        def first_confirmation():
            try:
                with transaction.atomic():
                    with connection.cursor() as cursor:
                        cursor.execute(IMPORT_CONFIRM_LOCK, [IMPORT_CONFIRM_LOCK_SCOPE + key])
                    outcomes['first'] = import_rows(actor=owner, rows=rows, source_name='فایل مدیر',
                                                    source_url='https://example.org/manual', reason='ورود گروهی')
                    acquired.set()
                    release.wait(30)
            except Exception as exc:  # collected and asserted below
                errors.append(exc)
                acquired.set()
            finally:
                connection.close()

        def waiting_confirmation():
            try:
                with transaction.atomic():
                    with connection.cursor() as cursor:
                        cursor.execute(IMPORT_CONFIRM_LOCK, [IMPORT_CONFIRM_LOCK_SCOPE + key])
                    outcomes['second'] = import_rows(actor=owner, rows=rows, source_name='فایل مدیر',
                                                     source_url='https://example.org/manual', reason='ورود گروهی')
            except Exception as exc:  # collected and asserted below
                errors.append(exc)
            finally:
                connection.close()

        first = threading.Thread(target=first_confirmation)
        second = threading.Thread(target=waiting_confirmation)
        first.start()
        self.assertTrue(acquired.wait(30), 'the first confirmation never acquired the session lock')
        second.start()
        waited = False
        for _ in range(200):  # the parallel confirm must be parked on the lock
            with connection.cursor() as cursor:
                cursor.execute('SELECT count(*) FROM pg_locks WHERE locktype = %s AND granted = false',
                               ['advisory'])
                if cursor.fetchone()[0] >= 1:
                    waited = True
                    break
            threading.Event().wait(0.05)
        self.assertTrue(waited, 'a parallel confirmation did not wait for the session lock')
        release.set()
        first.join(30)
        second.join(30)
        self.assertEqual(errors, [])
        self.assertEqual(outcomes['first']['created'].__len__(), 1)
        self.assertEqual(outcomes['second']['created'], [])
        self.assertEqual(outcomes['second']['skipped'][0]['kind'], 'irc')
        self.assertEqual(ProductPresentation.objects.count(), 1)
        self.assertEqual(PresentationRevision.objects.count(), 1)


class NormalizationTests(TestCase):
    def test_persian_arabic_variants(self):
        self.assertEqual(normalize_search('استامينوفن'), normalize_search('استامینوفن'))
        self.assertEqual(normalize_search('داروهــا'), normalize_search('داروها'))  # tatweel
        self.assertEqual(normalize_search('مدرسة'), normalize_search('مدرسه'))  # teh marbuta
        self.assertEqual(normalize_search('۵۰۰'), '500')


@override_settings(STAFF_PORTAL_ENABLED=True)
class ManualViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = make_user('web-owner', 'view_productpresentation', 'add_productpresentation',
                              'change_productpresentation')
        cls.viewer = make_user('web-viewer', 'view_productpresentation')

    def test_create_view_flow_and_duplicate_warning(self):
        self.client.force_login(self.owner)
        payload = {key: ('' if value is None else str(value)) for key, value in DATA.items()}
        payload.update({'reason': REASON, 'synonyms': 'پاراستامول', 'package_quantity': '20'})
        response = self.client.post(reverse('staff_catalog_manual_create'), payload)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(ProductPresentation.objects.count(), 1)
        response = self.client.post(reverse('staff_catalog_manual_create'), payload)
        self.assertEqual(response.status_code, 409)
        self.assertContains(response, 'رکورد مشابه دقیق', status_code=409)

    def test_viewer_cannot_create(self):
        self.client.force_login(self.viewer)
        response = self.client.get(reverse('staff_catalog_manual_create'))
        self.assertEqual(response.status_code, 403)

    def test_csv_two_step_import(self):
        self.client.force_login(self.owner)
        csv_data = ('source_record_id,name_fa,name_en,manufacturer,strength,dosage_form,package_description,irc\n'
                    '1,داروی آزمایشی,,سازنده فرضی,10 mg,قرص,بسته ۱۰ عددی,\n')
        response = self.client.post(reverse('staff_catalog_manual_import'), {
            'source_name': 'فایل مدیر', 'source_url': 'https://example.org/manual', 'reason': 'ورود کمکی',
            'csv_file': io.BytesIO(csv_data.encode('utf-8'))})
        self.assertContains(response, 'آماده است')
        self.assertEqual(ProductPresentation.objects.count(), 0)
        response = self.client.post(reverse('staff_catalog_manual_import'), {'action': 'confirm'})
        self.assertContains(response, 'ساخته‌شده')
        item = ProductPresentation.objects.get()
        self.assertFalse(item.published)

    def test_edit_form_round_trips_verified_at_through_datetime_local(self):
        self.client.force_login(self.owner)
        payload = {key: ('' if value is None else str(value)) for key, value in DATA.items()}
        payload.update({'reason': REASON, 'synonyms': '', 'package_quantity': '20',
                        'verified_at': '2026-06-01T10:30'})
        response = self.client.post(reverse('staff_catalog_manual_create'), payload)
        self.assertEqual(response.status_code, 302)
        item = ProductPresentation.objects.get()
        self.assertIsNotNone(item.verified_at)
        edit = self.client.get(reverse('staff_catalog_manual_edit', kwargs={'pk': item.pk}))
        # The rendered value must be one a datetime-local input accepts; the
        # browser would discard Django's default space-separated rendering and
        # submit an empty date, silently clearing the verification timestamp.
        self.assertContains(edit, 'value="2026-06-01T10:30:00"')
        payload.update({'strength': '250 mg', 'verified_at': '2026-06-01T10:30:00'})
        response = self.client.post(reverse('staff_catalog_manual_edit', kwargs={'pk': item.pk}), payload)
        self.assertEqual(response.status_code, 302)
        revision = PresentationRevision.objects.get(presentation=item, action='update')
        # The verification date round-tripped unchanged: only strength changed.
        self.assertEqual(set(revision.changes), {'strength'})

    def test_invalid_form_input_returns_a_controlled_response(self):
        # Invalid input must re-render the form with errors (HTTP 200), never a
        # 500, and must not write any record or revision.
        self.client.force_login(self.owner)
        payload = {key: ('' if value is None else str(value)) for key, value in DATA.items()}
        payload.update({'reason': REASON, 'synonyms': '', 'package_quantity': '20',
                        'name_fa': ''})
        response = self.client.post(reverse('staff_catalog_manual_create'), payload)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['form'].errors)
        self.assertEqual(ProductPresentation.objects.count(), 0)
        self.assertEqual(PresentationRevision.objects.count(), 0)

    def test_overlong_normalized_irc_post_is_a_controlled_form_error(self):
        # The raw IRC passes the form's 80-char check but its normalized
        # form does not fit the lookup column: the create view must answer
        # with a controlled Persian form error (HTTP 200), never a 500,
        # and must not write any record or revision.
        self.client.force_login(self.owner)
        payload = {key: ('' if value is None else str(value)) for key, value in DATA.items()}
        payload.update({'reason': REASON, 'synonyms': '', 'package_quantity': '20', 'irc': 'ﬃ' * 27})
        response = self.client.post(reverse('staff_catalog_manual_create'), payload)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'کد IRC پس از نرمال‌سازی بیش از ۸۰ نویسه می‌شود', status_code=200)
        self.assertEqual(ProductPresentation.objects.count(), 0)
        self.assertEqual(PresentationRevision.objects.count(), 0)

    def test_csv_import_skips_invalid_rows_without_failing_the_batch(self):
        # A semantically invalid row is reported in `skipped`; the valid row in
        # the same batch is still created and the batch never raises.
        rows = [
            {'source_record_id': '1', 'name_fa': '', 'name_en': '', 'manufacturer': 'سازنده فرضی',
             'strength': '10 mg', 'dosage_form': 'کپسول', 'package_description': 'بسته ۱۰ عددی',
             'irc': '777'},
            {'source_record_id': '2', 'name_fa': 'داروی معتبر', 'name_en': '', 'manufacturer': 'سازنده فرضی',
             'strength': '20 mg', 'dosage_form': 'قرص', 'package_description': 'بسته ۲۰ عددی',
             'irc': ''},
        ]
        result = import_rows(actor=self.owner, rows=rows, source_name='فایل مدیر',
                             source_url='https://example.org/manual', reason='ورود کمکی')
        self.assertEqual(len(result['created']), 1)
        self.assertEqual(len(result['skipped']), 1)
        self.assertEqual(result['skipped'][0]['row'], 1)
        self.assertIn('name_fa', result['skipped'][0]['reason'])
        self.assertEqual(ProductPresentation.objects.count(), 1)
        self.assertFalse(ProductPresentation.objects.get().published)

    def test_create_with_overlong_normalized_irc_is_a_manual_entry_error(self):
        # The model rejects a normalized IRC over 80 chars; at this boundary
        # that surfaces as ManualEntryError (a form error), never a bare
        # ValidationError, and nothing is written.
        with self.assertRaises(ManualEntryError):
            create_presentation(actor=self.owner, data={**DATA, 'irc': 'ﬃ' * 27}, reason=REASON)
        self.assertEqual(ProductPresentation.objects.count(), 0)

    def test_update_with_overlong_normalized_irc_rolls_back(self):
        item = create_presentation(actor=self.owner, data=DATA, reason=REASON)
        with self.assertRaises(ManualEntryError):
            update_presentation(actor=self.owner, presentation=item,
                                data={**DATA, 'irc': 'ﬃ' * 27, 'name_fa': 'نباید ثبت شود'},
                                reason=REASON)
        item.refresh_from_db()
        self.assertEqual((item.irc, item.name_fa), (DATA['irc'], DATA['name_fa']))

    def test_csv_import_skips_overlong_normalized_irc_row(self):
        rows = [
            {'name_fa': 'ردیف با کد بلند', 'name_en': '', 'manufacturer': 'سازنده فرضی',
             'strength': '10 mg', 'dosage_form': 'کپسول', 'package_description': 'بسته ۱۰ عددی',
             'irc': 'ﬃ' * 27},
            {'name_fa': 'داروی معتبر', 'name_en': '', 'manufacturer': 'سازنده فرضی',
             'strength': '20 mg', 'dosage_form': 'قرص', 'package_description': 'بسته ۲۰ عددی',
             'irc': ''},
        ]
        result = import_rows(actor=self.owner, rows=rows, source_name='فایل مدیر',
                             source_url='https://example.org/manual', reason='ورود کمکی')
        self.assertEqual(len(result['created']), 1)
        self.assertEqual(len(result['skipped']), 1)
        self.assertEqual(result['skipped'][0]['row'], 1)
        self.assertEqual(ProductPresentation.objects.count(), 1)

    def test_form_validation_errors_are_persian_and_controlled(self):
        # Invalid submissions must re-render with Persian field errors (HTTP
        # 200), never an accidental 500 and never Django's English defaults.
        self.client.force_login(self.owner)
        payload = {key: ('' if value is None else str(value)) for key, value in DATA.items()}
        payload.update({'reason': REASON, 'synonyms': '', 'package_quantity': 'not-a-number',
                        'source_url': 'not a url', 'name_fa': ''})
        response = self.client.post(reverse('staff_catalog_manual_create'), payload)
        self.assertEqual(response.status_code, 200)
        form = response.context['form']
        self.assertIn('این فیلد الزامی است.', form.errors['name_fa'])
        self.assertIn('یک عدد معتبر وارد کنید.', form.errors['package_quantity'])
        self.assertIn('نشانی واردشده معتبر نیست؛ نشانی باید HTTPS معتبر باشد.', form.errors['source_url'])
        content = response.content.decode()
        for english in ('This field is required', 'Enter a number', 'Enter a valid URL'):
            self.assertNotIn(english, content)
        self.assertEqual(ProductPresentation.objects.count(), 0)
        self.assertEqual(PresentationRevision.objects.count(), 0)

    def test_csv_preview_then_confirm_reports_a_record_created_after_preview(self):
        # Duplicate behaviour between preview and confirmation: the row is
        # re-checked at import time and reported, never merged or overwritten.
        self.client.force_login(self.owner)
        csv_data = ('source_record_id,name_fa,name_en,manufacturer,strength,dosage_form,package_description,irc\n'
                    '1,داروی پیش‌نمایش,,سازنده فرضی,10 mg,قرص,بسته ۱۰ عددی,777777\n')
        response = self.client.post(reverse('staff_catalog_manual_import'), {
            'source_name': 'فایل مدیر', 'source_url': 'https://example.org/manual', 'reason': 'ورود کمکی',
            'csv_file': io.BytesIO(csv_data.encode('utf-8'))})
        self.assertContains(response, 'آماده است')
        self.assertEqual(ProductPresentation.objects.count(), 0)
        competing = create_presentation(actor=self.owner, data={**DATA, 'irc': '777777'}, reason=REASON)
        response = self.client.post(reverse('staff_catalog_manual_import'), {'action': 'confirm'})
        self.assertContains(response, 'ساخته‌شده (منتشرنشده): 0 رکورد')
        self.assertContains(response, 'ردیف 1')
        self.assertContains(response, f'مشابه رکورد #{competing.pk}')
        self.assertEqual(ProductPresentation.objects.count(), 1)
        self.assertNotIn('manual_csv_preview', self.client.session)

    def test_csv_import_view_rejects_empty_malformed_and_oversized_files(self):
        self.client.force_login(self.owner)
        header = ('source_record_id,name_fa,name_en,manufacturer,strength,dosage_form,'
                  'package_description,irc\n').encode('utf-8')
        cases = [
            ('empty', b'', 'پروندهٔ ارسال\u200cشده خالیست.'),
            ('header-only', header, 'فایل بدون ردیف داده است.'),
            ('wrong-headers', b'name_fa,irc\nx,y\n', 'ستون‌های فایل باید'),
            ('not-utf8', b'\xff\xfe\xfa\x00', 'کدگذاری UTF-8'),
            ('ragged-extra-cell', header + b'1,a,b,c,d,e,f,g,extra\n', 'تعداد ستون‌های ردیف 2 معتبر نیست'),
            ('missing-cell', header + b'1,a,b,c,d,e,f\n', 'تعداد ستون‌های ردیف 2 معتبر نیست'),
            ('oversized', b'x' * (1024 * 1024 + 1), 'حجم فایل نباید بیشتر از یک مگابایت باشد.'),
        ]
        for name, blob, expected in cases:
            with self.subTest(name=name):
                response = self.client.post(reverse('staff_catalog_manual_import'), {
                    'source_name': 'فایل مدیر', 'source_url': 'https://example.org/manual',
                    'reason': 'ورود کمکی', 'csv_file': io.BytesIO(blob)})
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, expected, status_code=200)
                self.assertEqual(ProductPresentation.objects.count(), 0)
                self.assertNotIn('manual_csv_preview', self.client.session)

    def test_second_confirmation_without_a_preview_is_controlled(self):
        self.client.force_login(self.owner)
        csv_data = ('source_record_id,name_fa,name_en,manufacturer,strength,dosage_form,package_description,irc\n'
                    '1,داروی تک‌مورد,,سازنده فرضی,10 mg,قرص,بسته ۱۰ عددی,888444\n')
        response = self.client.post(reverse('staff_catalog_manual_import'), {
            'source_name': 'فایل مدیر', 'source_url': 'https://example.org/manual', 'reason': 'ورود کمکی',
            'csv_file': io.BytesIO(csv_data.encode('utf-8'))})
        self.assertContains(response, 'آماده است')
        response = self.client.post(reverse('staff_catalog_manual_import'), {'action': 'confirm'})
        self.assertContains(response, 'ساخته‌شده (منتشرنشده): 1 رکورد')
        self.assertEqual(ProductPresentation.objects.count(), 1)
        # A repeated confirm has no preview left: the request re-renders the
        # upload form with controlled field errors instead of importing twice.
        response = self.client.post(reverse('staff_catalog_manual_import'), {'action': 'confirm'})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'این فیلد الزامی است.', status_code=200)
        self.assertEqual(ProductPresentation.objects.count(), 1)

    def test_verified_at_round_trips_in_tehran_wall_clock(self):
        # settings.TIME_ZONE pins the local zone; deriving it keeps this test
        # about the wall-clock round-trip rather than naming a place itself.
        local_tz = timezone.get_current_timezone()
        moment = datetime(2026, 6, 1, 10, 30, tzinfo=local_tz)
        self.client.force_login(self.owner)
        payload = {key: ('' if value is None else str(value)) for key, value in DATA.items()}
        payload.update({'reason': REASON, 'synonyms': '', 'package_quantity': '20',
                        'verified_at': '2026-06-01T10:30:00'})
        response = self.client.post(reverse('staff_catalog_manual_create'), payload)
        self.assertEqual(response.status_code, 302)
        item = ProductPresentation.objects.get()
        # The submitted Tehran wall clock is stored as the matching instant.
        self.assertEqual(item.verified_at, moment)
        edit = self.client.get(reverse('staff_catalog_manual_edit', kwargs={'pk': item.pk}))
        self.assertContains(edit, 'value="2026-06-01T10:30:00"')
        payload.update({'strength': '250 mg', 'verified_at': '2026-06-01T10:30:00'})
        response = self.client.post(reverse('staff_catalog_manual_edit', kwargs={'pk': item.pk}), payload)
        self.assertEqual(response.status_code, 302)
        revision = PresentationRevision.objects.get(presentation=item, action='update')
        # Only strength changed: the verification instant round-tripped exactly.
        self.assertEqual(set(revision.changes), {'strength'})
        self.assertEqual(ProductPresentation.objects.get().verified_at, moment)

    def test_review_staff_provisioning_comes_from_the_environment(self):
        # The local review workflow provisions its account with Django's own
        # createsuperuser --noinput reading DJANGO_SUPERUSER_* from the
        # environment: no staff credential is hard-coded anywhere in the tree.
        env = {'DJANGO_SUPERUSER_USERNAME': 'review-operator',
               'DJANGO_SUPERUSER_PASSWORD': 'env-only-review-secret-9f2c',
               'DJANGO_SUPERUSER_EMAIL': ''}
        with patch.dict(os.environ, env, clear=False):
            call_command('createsuperuser', '--noinput', verbosity=0)
        operator = get_user_model().objects.get(username='review-operator')
        self.assertTrue(operator.is_superuser)
        self.assertTrue(operator.check_password(env['DJANGO_SUPERUSER_PASSWORD']))
        self.client.force_login(operator)
        response = self.client.get(reverse('staff_catalog_manual_list'))
        self.assertEqual(response.status_code, 200)

    def test_manual_pages_are_rtl_persian_with_controlled_datetime_errors(self):
        # Owner-facing pages must render right-to-left with Persian labels, and
        # an invalid datetime must come back as a controlled Persian form error
        # (HTTP 200, no row), never a 500 page.
        self.client.force_login(self.owner)
        create_page = self.client.get(reverse('staff_catalog_manual_create'))
        self.assertEqual(create_page.status_code, 200)
        self.assertContains(create_page, '<html lang="fa" dir="rtl">')
        self.assertContains(create_page, 'تاریخ راستی‌آزمایی')
        import_page = self.client.get(reverse('staff_catalog_manual_import'))
        self.assertEqual(import_page.status_code, 200)
        self.assertContains(import_page, '<html lang="fa" dir="rtl">')
        payload = {key: ('' if value is None else str(value)) for key, value in DATA.items()}
        payload.update({'reason': REASON, 'synonyms': '', 'package_quantity': '20',
                        'verified_at': 'not-a-date'})
        response = self.client.post(reverse('staff_catalog_manual_create'), payload)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'تاریخ/زمان واردشده معتبر نیست.')
        self.assertEqual(ProductPresentation.objects.count(), 0)
        self.assertEqual(PresentationRevision.objects.count(), 0)

    def test_missing_verified_at_stays_empty_and_midnight_round_trips(self):
        # The optional verification date must not invent a timestamp when left
        # empty, and a Tehran wall-clock midnight must survive the datetime-local
        # round trip instead of drifting or being dropped by the browser.
        self.client.force_login(self.owner)
        payload = {key: ('' if value is None else str(value)) for key, value in DATA.items()}
        payload.update({'reason': REASON, 'synonyms': '', 'package_quantity': '20',
                        'verified_at': ''})
        response = self.client.post(reverse('staff_catalog_manual_create'), payload)
        self.assertEqual(response.status_code, 302)
        item = ProductPresentation.objects.get()
        self.assertIsNone(item.verified_at)
        payload.update({'verified_at': '2026-06-01T00:00'})
        response = self.client.post(reverse('staff_catalog_manual_edit', kwargs={'pk': item.pk}),
                                    payload)
        self.assertEqual(response.status_code, 302)
        edit = self.client.get(reverse('staff_catalog_manual_edit', kwargs={'pk': item.pk}))
        self.assertContains(edit, 'value="2026-06-01T00:00:00"')

    def test_second_session_importing_the_same_irc_reports_a_duplicate(self):
        # Two independent staff sessions: the second session's confirmation must
        # report the IRC as an exact duplicate and leave the first row untouched.
        self.client.force_login(self.owner)
        first_csv = ('source_record_id,name_fa,name_en,manufacturer,strength,dosage_form,'
                     'package_description,irc\n'
                     '1,داروی آزمایشی,,سازنده فرضی,10 mg,قرص,بسته ۱۰ عددی,9999000000001\n')
        response = self.client.post(reverse('staff_catalog_manual_import'), {
            'source_name': 'فایل اول', 'source_url': 'https://example.org/manual',
            'reason': 'ورود کمکی', 'csv_file': io.BytesIO(first_csv.encode('utf-8'))})
        self.assertEqual(response.status_code, 200)
        response = self.client.post(reverse('staff_catalog_manual_import'), {'action': 'confirm'})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'ساخته‌شده (منتشرنشده): 1 رکورد')
        other_session = Client()
        other_session.force_login(self.owner)
        second_csv = ('source_record_id,name_fa,name_en,manufacturer,strength,dosage_form,'
                      'package_description,irc\n'
                      '2,نام متفاوت دیگر,,سازنده دیگر,20 mg,کپسول,بسته ۱۰ عددی,9999000000001\n')
        response = other_session.post(reverse('staff_catalog_manual_import'), {
            'source_name': 'فایل دوم', 'source_url': 'https://example.org/manual',
            'reason': 'ورود کمکی', 'csv_file': io.BytesIO(second_csv.encode('utf-8'))})
        self.assertEqual(response.status_code, 200)
        response = other_session.post(reverse('staff_catalog_manual_import'), {'action': 'confirm'})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'ساخته‌شده (منتشرنشده): 0 رکورد')
        self.assertContains(response, 'ردشده: 1 ردیف')
        self.assertContains(response, 'مشابه رکورد #')
        # The duplicate was reported, never overwritten: the first row kept its
        # own name and stays unpublished and unverified.
        item = ProductPresentation.objects.get()
        self.assertEqual(item.name_fa, 'داروی آزمایشی')
        self.assertFalse(item.published)
        self.assertIsNone(item.verified_at)

    def test_detail_history_renders_persian_action_labels(self):
        # The owner reads the history in Persian: action labels must not leak
        # the model's English choice strings into the detail page.
        self.client.force_login(self.owner)
        payload = {key: ('' if value is None else str(value)) for key, value in DATA.items()}
        payload.update({'reason': REASON, 'synonyms': '', 'package_quantity': '20'})
        response = self.client.post(reverse('staff_catalog_manual_create'), payload)
        self.assertEqual(response.status_code, 302)
        item = ProductPresentation.objects.get()
        payload.update({'strength': '250 mg', 'reason': 'اصلاح قدرت'})
        response = self.client.post(reverse('staff_catalog_manual_edit', kwargs={'pk': item.pk}),
                                    payload)
        self.assertEqual(response.status_code, 302)
        detail = self.client.get(reverse('staff_catalog_manual_detail', kwargs={'pk': item.pk}))
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, 'ایجاد — ')
        self.assertContains(detail, 'ویرایش — ')
        self.assertNotContains(detail, 'Create —')
        self.assertNotContains(detail, 'Update —')

    def test_revision_rows_are_immutable_once_written(self):
        # Revision history is append-only: an update adds a row, never rewrites
        # the create row, and the model refuses a direct save on an old revision.
        owner = make_user('immutable-history-owner', 'view_productpresentation',
                          'add_productpresentation', 'change_productpresentation')
        item = create_presentation(actor=owner, data=DATA, reason=REASON)
        first = PresentationRevision.objects.get(presentation=item, action='create')
        before = (first.pk, first.action, dict(first.changes), first.reason,
                  first.editor_id, first.created_at)
        update_presentation(actor=owner, presentation=item,
                            data={**DATA, 'strength': '250 mg'}, reason='ویرایش قدرت')
        first.refresh_from_db()
        after = (first.pk, first.action, dict(first.changes), first.reason,
                 first.editor_id, first.created_at)
        self.assertEqual(before, after)
        first.reason = 'بازنویسی تاریخچه'
        with self.assertRaises(ValidationError):
            first.save()
        self.assertEqual(PresentationRevision.objects.filter(presentation=item).count(), 2)


@override_settings(STAFF_PORTAL_ENABLED=True,
                   AUTHENTICATION_BACKENDS=['django.contrib.auth.backends.ModelBackend'],
                   SESSION_ENGINE='django.contrib.sessions.backends.db')
class StaffPermissionRevocationTests(TransactionTestCase):
    """Permission removal between view admission and the service recheck."""

    def setUp(self):
        self.owner = make_user('revocation-owner', 'view_productpresentation',
                               'add_productpresentation', 'change_productpresentation')

    def test_import_confirm_rechecks_permission_after_waiting_and_writes_nothing(self):
        # Park a confirm at the service recheck (after the view's admission and
        # advisory lock), revoke the add permission while it waits, then resume:
        # the recheck must deny with 403 and the batch must write nothing.
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.owner)
        client.get(reverse('staff_catalog_manual_list'))  # obtain the CSRF cookie
        token = client.cookies['csrftoken'].value
        session = client.session
        session['manual_csv_preview'] = {
            'rows': [{'source_record_id': '1', 'name_fa': 'داروی آزمایشی', 'name_en': '',
                      'manufacturer': 'سازنده فرضی', 'strength': '10 mg', 'dosage_form': 'قرص',
                      'package_description': 'بسته ۱۰ عددی', 'irc': ''}],
            'source_name': 'فایل مدیر', 'source_url': 'https://example.org/manual',
            'reason': 'ورود کمکی'}
        session.save()
        ready, resume = Event(), Event()
        from catalog import manual_entry as manual_entry_module
        real_require_staff = manual_entry_module.require_staff

        def paused(*args, **kwargs):
            ready.set()
            if not resume.wait(10):
                raise TimeoutError('Synthetic permission-revocation confirm did not resume')
            return real_require_staff(*args, **kwargs)

        def post_confirm():
            close_old_connections()
            try:
                return client.post(reverse('staff_catalog_manual_import'), {'action': 'confirm'},
                                   HTTP_X_CSRFTOKEN=token)
            finally:
                close_old_connections()

        with patch('catalog.manual_entry.require_staff', side_effect=paused):
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(post_confirm)
                self.assertTrue(ready.wait(10), 'Confirm did not reach its service recheck')
                self.owner.user_permissions.remove(*Permission.objects.filter(
                    content_type__app_label='catalog',
                    codename__in=['add_productpresentation']))
                resume.set()
                response = future.result(timeout=20)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(ProductPresentation.objects.count(), 0)
        self.assertEqual(PresentationRevision.objects.count(), 0)
