"""AI-02: manual catalog entry, duplicates, synonyms, history, CSV aid."""
import io
import threading
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection
from django.test import TestCase, TransactionTestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from .duplicates import find_duplicates
from .manual_entry import (DuplicateAcknowledgementRequired, ManualEntryError, create_presentation,
                           import_rows, update_presentation)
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
