"""AI-01: manual catalog workflow UI, authorization matrix and AI-02 guard checks.

These tests cover the owner-facing behaviour added on the Stage-A catalogue
workflow when AI-02's universal IRC guard (patches 05-11) is integrated:
status filtering, detailed duplicate evidence, old/new identity comparison,
readable revision history, per-row CSV preview, the permission matrix for
anonymous/read-only/add-only/reviewer/second-reviewer/owner actors, CSRF,
object-level access, schema inspection of the known partial unique index, and
the repair CLI's generic handling of guard refusals. All data is fabricated
synthetic data for local review only.
"""
import io
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.db import close_old_connections, connection, transaction
from django.db.models.query import QuerySet
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from daroobank import postgresql_inspection

from .manual_entry import create_presentation, update_presentation
from .models import PresentationRevision, ProductPresentation
from .projection_repair import preview_projection
from .test_manual_entry import DATA, REASON, make_user


def payload(**overrides):
    data = {key: ('' if value is None else str(value)) for key, value in DATA.items()}
    data.update({'reason': REASON, 'synonyms': '', 'package_quantity': '20',
                 'name_fa': 'داروی تازه ساختگی'})
    data.update(overrides)
    return data


@override_settings(STAFF_PORTAL_ENABLED=True, DEBUG=True)
class ManualWorkflowUiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = make_user('ui-owner', 'view_productpresentation', 'add_productpresentation',
                              'change_productpresentation')
        cls.viewer = make_user('ui-viewer', 'view_productpresentation')
        cls.adder = make_user('ui-adder', 'view_productpresentation', 'add_productpresentation')
        cls.reviewer = make_user('ui-reviewer', 'view_productpresentation', 'change_productpresentation')
        cls.second_reviewer = make_user('ui-second-reviewer', 'view_productpresentation',
                                        'change_productpresentation')
        cls.item = create_presentation(actor=cls.owner, data=DATA, reason=REASON)

    # --- Listing filters -------------------------------------------------
    def test_listing_status_filters_and_empty_states(self):
        self.client.force_login(self.owner)
        published = create_presentation(
            actor=self.owner, reason=REASON,
            data={**DATA, 'name_fa': 'داروی منتشر ساختگی', 'irc': 'UI-PUB-001',
                  'verified_at': timezone.now(), 'published': True})
        verified_draft = create_presentation(
            actor=self.owner, reason=REASON,
            data={**DATA, 'name_fa': 'داروی راستی ساختگی', 'irc': 'UI-VER-001',
                  'verified_at': timezone.now(), 'published': False})
        list_url = reverse('staff_catalog_manual_list')
        response = self.client.get(list_url, {'status': 'published'})
        self.assertContains(response, published.name_fa)
        self.assertNotContains(response, self.item.name_fa)
        self.assertNotContains(response, verified_draft.name_fa)
        response = self.client.get(list_url, {'status': 'unverified'})
        self.assertContains(response, self.item.name_fa)
        self.assertNotContains(response, published.name_fa)
        self.assertNotContains(response, verified_draft.name_fa)
        response = self.client.get(list_url, {'status': 'verified'})
        self.assertContains(response, verified_draft.name_fa)
        self.assertContains(response, 'راستی‌آزمایی‌شده، منتشرنشده')
        self.assertNotContains(response, self.item.name_fa)
        # An unknown status value falls back to all rows instead of erroring.
        response = self.client.get(list_url, {'status': 'bogus'})
        self.assertContains(response, self.item.name_fa)
        self.assertContains(response, published.name_fa)
        # A filter with no matches explains itself.
        response = self.client.get(list_url, {'q': 'هیچ دارویی با این نام فرضی نیست', 'status': 'published'})
        self.assertContains(response, 'رکوردی مطابق جست‌وجو یا پالایه یافت نشد.')

    def test_listing_pagination_preserves_search_and_status(self):
        self.client.force_login(self.owner)
        for index in range(21):
            create_presentation(actor=self.owner, reason=REASON,
                                data={**DATA, 'name_fa': f'داروی صفحه ساختگی {index}',
                                      'irc': f'UI-PAGE-{index:02d}'})
        response = self.client.get(reverse('staff_catalog_manual_list'),
                                   {'status': 'unpublished'})
        self.assertContains(response, 'status=unpublished&amp;page=2')

    # --- Duplicate evidence ---------------------------------------------
    def test_duplicate_alert_shows_conflicting_values(self):
        self.client.force_login(self.owner)
        response = self.client.post(reverse('staff_catalog_manual_create'), payload())
        self.assertEqual(response.status_code, 409)
        self.assertContains(response, f'#{self.item.pk}', status_code=409)
        self.assertContains(response, '(کد IRC یکسان)', status_code=409)
        self.assertContains(response, f'کد IRC: {DATA["irc"]}', status_code=409)
        self.assertContains(response, 'تولیدکننده: سازنده فرضی', status_code=409)
        self.assertContains(response, 'قدرت: 500 mg', status_code=409)
        self.assertContains(response, 'بسته: بلیستر ۲۰ عددی', status_code=409)
        self.assertNotContains(response, '(irc)', status_code=409)

    # --- Edit comparison --------------------------------------------------
    def test_edit_form_compares_stored_identity_with_form_values(self):
        other = create_presentation(actor=self.owner, reason=REASON,
                                    data={**DATA, 'name_fa': 'رکورد دیگر ساختگی', 'irc': 'UI-OTHER-001'})
        self.client.force_login(self.owner)
        response = self.client.get(reverse('staff_catalog_manual_edit', kwargs={'pk': self.item.pk}))
        self.assertContains(response, 'مقایسه هویت فعلی با مقادیر فرم')
        self.assertContains(response, DATA['irc'])
        self.assertContains(response, 'بدون تغییر')
        # Moving this record onto the other record's IRC conflicts, shows the
        # old/new identity rows, and writes nothing.
        response = self.client.post(reverse('staff_catalog_manual_edit', kwargs={'pk': self.item.pk}),
                                    payload(irc='UI-OTHER-001'))
        self.assertEqual(response.status_code, 409)
        rows = {row['field']: row for row in response.context['identity_comparison']}
        self.assertTrue(rows['irc']['changed'])
        self.assertEqual(rows['irc']['old'], DATA['irc'])
        self.assertEqual(rows['irc']['new'], 'UI-OTHER-001')
        self.assertContains(response, 'تغییرکرده', status_code=409)
        self.assertEqual(PresentationRevision.objects.filter(presentation=self.item).count(), 1)
        self.assertEqual(other.irc, 'UI-OTHER-001')

    # --- Revision history rendering ---------------------------------------
    def test_detail_revision_history_is_readable_not_raw_json(self):
        self.client.force_login(self.owner)
        response = self.client.post(reverse('staff_catalog_manual_create'),
                                    payload(irc='UI-HIST-001'))
        self.assertEqual(response.status_code, 302)
        created = ProductPresentation.objects.get(irc='UI-HIST-001')
        response = self.client.post(reverse('staff_catalog_manual_edit', kwargs={'pk': created.pk}),
                                    payload(irc='UI-HIST-001', strength='250 mg', reason='اصلاح قدرت فرضی'))
        self.assertEqual(response.status_code, 302)
        detail = self.client.get(reverse('staff_catalog_manual_detail', kwargs={'pk': created.pk}))
        self.assertContains(detail, 'قدرت/غلظت:')
        self.assertContains(detail, '500 mg ← 250 mg')
        self.assertNotContains(detail, "{'strength'")
        self.assertNotContains(detail, "'old':")
        # An acknowledged duplicate records who/what was acknowledged, readably.
        response = self.client.post(reverse('staff_catalog_manual_create'),
                                    payload(irc='UI-HIST-001', name_fa='نام دوم ساختگی',
                                            acknowledge_duplicates='on'))
        self.assertEqual(response.status_code, 302)
        second = ProductPresentation.objects.get(name_fa='نام دوم ساختگی')
        detail = self.client.get(reverse('staff_catalog_manual_detail', kwargs={'pk': second.pk}))
        self.assertContains(detail, 'موارد تکراری تأییدشده:')
        self.assertContains(detail, f'— ← {created.pk}')

    # --- CSV preview and result -------------------------------------------
    def test_csv_preview_is_per_row_and_result_messages_are_persian(self):
        self.client.force_login(self.owner)
        before = ProductPresentation.objects.count()
        csv_data = (
            'source_record_id,name_fa,name_en,manufacturer,strength,dosage_form,package_description,irc\n'
            '1,ردیف آماده ساختگی,,سازنده فرضی,10 mg,قرص,بسته ۱۰ عددی,UI-CSV-READY\n'
            f'2,نام تکراری ساختگی,,سازنده دیگر,20 mg,کپسول,بسته ۲۰ عددی,{DATA["irc"]}\n'
            '3,ردیف آماده ساختگی,,سازنده فرضی,10 mg,قرص,بسته ۱۰ عددی,UI-CSV-READY\n')
        response = self.client.post(reverse('staff_catalog_manual_import'), {
            'source_name': 'فایل ساختگی مدیر', 'source_url': 'https://example.org/manual',
            'reason': 'ورود کمکی فرضی', 'csv_file': io.BytesIO(csv_data.encode('utf-8'))})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'آماده ساخت (منتشرنشده)')
        self.assertContains(response, 'تکراری دقیق؛ ساخته نمی‌شود')
        self.assertContains(response, f'نسبت به رکورد #{self.item.pk}')
        self.assertContains(response, 'نسبت به ردیف قبلی 1')
        self.assertEqual(ProductPresentation.objects.count(), before)
        response = self.client.post(reverse('staff_catalog_manual_import'), {'action': 'confirm'})
        self.assertContains(response, 'ساخته‌شده (منتشرنشده): 1 رکورد')
        self.assertContains(response, 'تکراری دقیق؛ ساخته نشد')
        self.assertNotContains(response, 'ردیف 2: duplicate')
        created = ProductPresentation.objects.get(irc='UI-CSV-READY')
        self.assertFalse(created.published)
        self.assertIsNone(created.verified_at)
        self.assertContains(response, f'#{created.pk}')

    def test_csv_preview_helper_marks_invalid_rows_without_writing(self):
        from .manual_views import _csv_preview_rows
        rows = [{'name_fa': '', 'name_en': '', 'manufacturer': 'سازنده فرضی', 'strength': '10 mg',
                 'dosage_form': 'قرص', 'package_description': 'بسته ۱۰ عددی', 'irc': ''}]
        preview = _csv_preview_rows(rows, source_name='فایل ساختگی',
                                    source_url='https://example.org/manual')
        self.assertEqual(preview[0]['status'], 'invalid')
        self.assertEqual(preview[0]['status_label'], 'نامعتبر؛ ساخته نمی‌شود')
        self.assertIn('نام فارسی', preview[0]['detail'])
        self.assertNotIn('name_fa', preview[0]['detail'])

    # --- Authorization matrix ---------------------------------------------
    def test_anonymous_and_nonstaff_cannot_view_or_write(self):
        list_url = reverse('staff_catalog_manual_list')
        response = self.client.get(list_url)
        self.assertEqual(response.status_code, 302)
        response = self.client.post(reverse('staff_catalog_manual_create'), payload(irc='UI-ANON-001'))
        self.assertEqual(response.status_code, 302)
        self.assertFalse(ProductPresentation.objects.filter(irc='UI-ANON-001').exists())
        nonstaff = get_user_model().objects.create_user('ui-nonstaff', is_staff=False)
        self.client.force_login(nonstaff)
        self.assertEqual(self.client.get(list_url).status_code, 403)
        self.assertEqual(self.client.post(
            reverse('staff_catalog_manual_create'), payload(irc='UI-ANON-002')).status_code, 403)
        self.assertFalse(ProductPresentation.objects.filter(irc='UI-ANON-002').exists())

    def test_read_only_staff_can_view_but_every_write_is_refused(self):
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get(reverse('staff_catalog_manual_list')).status_code, 200)
        self.assertEqual(self.client.get(reverse(
            'staff_catalog_manual_detail', kwargs={'pk': self.item.pk})).status_code, 200)
        self.assertEqual(self.client.get(reverse('staff_catalog_manual_create')).status_code, 403)
        self.assertEqual(self.client.post(reverse(
            'staff_catalog_manual_create'), payload(irc='UI-RO-001')).status_code, 403)
        self.assertEqual(self.client.get(reverse(
            'staff_catalog_manual_edit', kwargs={'pk': self.item.pk})).status_code, 403)
        self.assertEqual(self.client.post(reverse(
            'staff_catalog_manual_edit', kwargs={'pk': self.item.pk}),
            payload(strength='1 mg')).status_code, 403)
        self.assertEqual(self.client.post(reverse('staff_catalog_manual_import'), {
            'source_name': 'x', 'source_url': 'https://example.org/manual', 'reason': 'x',
            'csv_file': io.BytesIO(b'x')}).status_code, 403)
        self.assertFalse(ProductPresentation.objects.filter(irc='UI-RO-001').exists())
        self.item.refresh_from_db()
        self.assertEqual(self.item.strength, DATA['strength'])
        self.assertEqual(PresentationRevision.objects.filter(presentation=self.item).count(), 1)

    def test_add_only_staff_creates_drafts_but_cannot_verify_publish_or_edit(self):
        self.client.force_login(self.adder)
        self.assertEqual(self.client.get(reverse('staff_catalog_manual_create')).status_code, 200)
        response = self.client.post(reverse('staff_catalog_manual_create'), payload(irc='UI-ADD-001'))
        self.assertEqual(response.status_code, 302)
        draft = ProductPresentation.objects.get(irc='UI-ADD-001')
        self.assertFalse(draft.published)
        self.assertIsNone(draft.verified_at)
        # Asserting verification or publication needs CHANGE as well; the
        # add-only role must never silently gain it.
        response = self.client.post(reverse('staff_catalog_manual_create'), payload(
            irc='UI-ADD-002', verified_at='2026-06-01T10:30:00', published='on'))
        self.assertEqual(response.status_code, 403)
        self.assertFalse(ProductPresentation.objects.filter(irc='UI-ADD-002').exists())
        self.assertEqual(self.client.get(reverse(
            'staff_catalog_manual_edit', kwargs={'pk': draft.pk})).status_code, 403)
        self.assertEqual(self.client.post(reverse(
            'staff_catalog_manual_edit', kwargs={'pk': draft.pk}),
            payload(irc='UI-ADD-001', strength='1 mg')).status_code, 403)

    def test_reviewer_and_independent_second_reviewer_verify_add_only_draft(self):
        draft = create_presentation(actor=self.adder, reason=REASON,
                                    data={**DATA, 'name_fa': 'پیش‌نویس ساختگی', 'irc': 'UI-REV-001'})
        # A reviewer without ADD cannot create at all.
        self.client.force_login(self.reviewer)
        self.assertEqual(self.client.get(reverse('staff_catalog_manual_create')).status_code, 403)
        self.assertEqual(self.client.post(reverse(
            'staff_catalog_manual_create'), payload(irc='UI-REV-002')).status_code, 403)
        # The reviewer (VIEW+CHANGE, a different person from the creator) may
        # verify and publish the add-only draft.
        response = self.client.post(reverse('staff_catalog_manual_edit', kwargs={'pk': draft.pk}), payload(
            irc='UI-REV-001', name_fa='پیش‌نویس ساختگی', verified_at='2026-06-01T10:30:00',
            published='on', reason='راستی‌آزمایی بازبین'))
        self.assertEqual(response.status_code, 302)
        draft.refresh_from_db()
        self.assertTrue(draft.published)
        self.assertIsNotNone(draft.verified_at)
        # An independent second reviewer can make a later correction; the
        # original add-only creator still cannot edit.
        self.client.force_login(self.second_reviewer)
        response = self.client.post(reverse('staff_catalog_manual_edit', kwargs={'pk': draft.pk}), payload(
            irc='UI-REV-001', name_fa='پیش‌نویس ساختگی', verified_at='2026-06-01T10:30:00',
            published='on', strength='250 mg', reason='اصلاح قدرت توسط بازبین دوم'))
        self.assertEqual(response.status_code, 302)
        editors = list(PresentationRevision.objects.filter(presentation=draft)
                       .order_by('pk').values_list('editor__username', flat=True))
        self.assertEqual(editors, ['ui-adder', 'ui-reviewer', 'ui-second-reviewer'])

    def test_owner_with_all_permissions_can_publish_at_creation(self):
        self.client.force_login(self.owner)
        response = self.client.post(reverse('staff_catalog_manual_create'), payload(
            irc='UI-OWNER-001', verified_at='2026-06-01T10:30:00', published='on'))
        self.assertEqual(response.status_code, 302)
        item = ProductPresentation.objects.get(irc='UI-OWNER-001')
        self.assertTrue(item.published)
        self.assertIsNotNone(item.verified_at)

    def test_csrf_token_is_required_for_manual_writes(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.owner)
        client.get(reverse('staff_catalog_manual_list'))  # obtain the CSRF cookie
        token = client.cookies['csrftoken'].value
        response = client.post(reverse('staff_catalog_manual_create'), payload(irc='UI-CSRF-001'))
        self.assertEqual(response.status_code, 403)
        self.assertFalse(ProductPresentation.objects.filter(irc='UI-CSRF-001').exists())
        response = client.post(reverse('staff_catalog_manual_create'), payload(irc='UI-CSRF-001'),
                               HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.status_code, 302)
        self.assertTrue(ProductPresentation.objects.filter(irc='UI-CSRF-001').exists())

    def test_object_level_access_and_wrong_methods_are_controlled(self):
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(reverse(
            'staff_catalog_manual_detail', kwargs={'pk': 999999})).status_code, 404)
        self.assertEqual(self.client.get(reverse(
            'staff_catalog_manual_edit', kwargs={'pk': 999999})).status_code, 404)
        self.assertEqual(self.client.post(reverse(
            'staff_catalog_manual_detail', kwargs={'pk': self.item.pk})).status_code, 405)
        self.assertEqual(self.client.get(reverse('staff_catalog_manual_import_cancel')).status_code, 405)
        # A staff user without VIEW cannot read the object at all.
        no_view = make_user('ui-no-view', 'add_productpresentation')
        self.client.force_login(no_view)
        response = self.client.get(reverse('staff_catalog_manual_detail', kwargs={'pk': self.item.pk}))
        self.assertEqual(response.status_code, 403)
        self.assertNotContains(response, DATA['name_fa'], status_code=403)

    def test_csv_cancel_without_confirmation_is_a_persian_400(self):
        # Acceptance audit F1: every user-visible manual-catalogue response
        # is Persian; the cancel endpoint's bare 400 body included.
        self.client.force_login(self.owner)
        response = self.client.post(reverse('staff_catalog_manual_import_cancel'), {})
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, 'برای لغو پیش‌نمایش باید تأیید کنید.', status_code=400)
        self.assertNotContains(response, 'Confirmation required', status_code=400)

    # --- AI-02 guard interaction ------------------------------------------
    def test_schema_inspection_verifies_the_known_partial_unique(self):
        # Final AI-02 (patch 11): the registry's partial unique index is a
        # *named partial* expectation, verified separately from plain unique
        # keys; the evidence/holder tables join the expected census.
        keys = [tuple(key) for key in postgresql_inspection.expected_unique_keys()]
        self.assertIn(('catalog_ircholder', ('presentation_id',), False), keys)
        self.assertIn(('catalog_ircacknowledgement', ('id',), True), keys)
        partial = postgresql_inspection.expected_partial_unique_indexes()
        self.assertIn(('catalog_ircholder', 'catalog_ircholder_single_unacknowledged',
                       ('irc_normalized',)),
                      [tuple(entry) for entry in partial])
        self.assertNotIn(('catalog_ircholder',
                          'catalog_ircholder_single_unacknowledged'),
                         postgresql_inspection.unsupported_unique_constraints())
        self.assertIn('catalog_ircacknowledgement', postgresql_inspection.expected_tables())
        tables = postgresql_inspection.expected_tables()
        report = postgresql_inspection.inspect_schema(
            tables, postgresql_inspection.expected_foreign_keys(),
            postgresql_inspection.expected_unique_keys(),
            partial_unique_indexes=postgresql_inspection.expected_partial_unique_indexes())
        self.assertEqual(report['missing_unique_keys'], 0)
        # Dropping the named partial index is detected, not silently ignored.
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute('DROP INDEX catalog_ircholder_single_unacknowledged')
            report = postgresql_inspection.inspect_schema(
                tables, postgresql_inspection.expected_foreign_keys(),
                postgresql_inspection.expected_unique_keys(),
                partial_unique_indexes=postgresql_inspection.expected_partial_unique_indexes())
            self.assertEqual(report['status'], 'attention')
            transaction.set_rollback(True)

    def test_projection_and_synonym_length_errors_are_field_errors_not_500(self):
        # AI-02 (patch 07): an IRC whose database projection exceeds 80
        # characters is refused by name (catalog_irc_projection_length) and
        # must surface as an IRC field error, never a 500 or a leaked driver
        # message. A synonym exceeding 200 normalized characters surfaces on
        # the synonyms field.
        self.client.force_login(self.owner)
        # Raw length 45 passes the form, but NFKC expansion makes the
        # database projection longer than 80 characters.
        long_irc = '\ufb01' * 45
        before = ProductPresentation.objects.count()
        response = self.client.post(reverse('staff_catalog_manual_create'),
                                    payload(irc=long_irc))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'بیش از ۸۰ نویسه')
        self.assertNotContains(response, 'catalog_irc_projection_length')
        self.assertNotContains(response, 'IntegrityError')
        self.assertEqual(ProductPresentation.objects.count(), before)
        response = self.client.post(reverse('staff_catalog_manual_create'),
                                    payload(irc='UI-LONGSYN-001', synonyms='الف' * 120))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'مترادف')
        self.assertNotContains(response, 'catalog_synonym_normalized_length')
        self.assertFalse(ProductPresentation.objects.filter(irc='UI-LONGSYN-001').exists())

    def test_swap_view_exchanges_irc_with_audit_and_reason(self):
        # AI-02 (patch 09): the two-record swap UI uses the service, records
        # a revision on each record, and restores the unacknowledged state
        # afterwards.
        first = create_presentation(actor=self.owner, reason=REASON,
                                    data={**DATA, 'name_fa': 'رکورد جابه\u200cجایی اول ساختگی',
                                          'irc': 'UI-SWAP-A1'})
        second = create_presentation(actor=self.owner, reason=REASON,
                                     data={**DATA, 'name_fa': 'رکورد جابه\u200cجایی دوم ساختگی',
                                           'irc': 'UI-SWAP-B2'})
        self.client.force_login(self.owner)
        response = self.client.post(reverse('staff_catalog_manual_swap'),
                                    {'first': first.pk, 'second': second.pk,
                                     'reason': 'جابه\u200cجایی ساختگی کدها'})
        self.assertEqual(response.status_code, 302)
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual(first.irc, 'UI-SWAP-B2')
        self.assertEqual(second.irc, 'UI-SWAP-A1')
        self.assertEqual(PresentationRevision.objects.filter(presentation=first).count(), 2)
        self.assertEqual(PresentationRevision.objects.filter(presentation=second).count(), 2)

    def test_swap_requires_change_permission_and_shows_persian_refusals(self):
        first = create_presentation(actor=self.owner, reason=REASON,
                                    data={**DATA, 'name_fa': 'رکورد ممنوع جابه‌جایی اول ساختگی',
                                          'irc': 'UI-SWAPX-A1'})
        second = create_presentation(actor=self.owner, reason=REASON,
                                     data={**DATA, 'name_fa': 'رکورد ممنوع جابه‌جایی دوم ساختگی',
                                           'irc': 'UI-SWAPX-B2'})
        # Add-only and read-only staff cannot even open the swap form.
        for actor in (self.adder, self.viewer):
            self.client.force_login(actor)
            self.assertEqual(self.client.get(reverse('staff_catalog_manual_swap')).status_code, 403)
            self.assertEqual(self.client.post(reverse('staff_catalog_manual_swap'),
                                              {'first': first.pk, 'second': second.pk,
                                               'reason': 'تلاش ساختگی'}).status_code, 403)
        self.client.force_login(self.owner)
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual(first.irc, 'UI-SWAPX-A1')
        self.assertEqual(second.irc, 'UI-SWAPX-B2')
        # The same record twice is a controlled Persian refusal, no write.
        response = self.client.post(reverse('staff_catalog_manual_swap'),
                                    {'first': first.pk, 'second': first.pk, 'reason': 'همان رکورد ساختگی'})
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, 'دو رکورد متفاوت', status_code=400)
        # A missing reason is refused by the service with a Persian form error.
        response = self.client.post(reverse('staff_catalog_manual_swap'),
                                    {'first': first.pk, 'second': second.pk, 'reason': ''})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'دلیل ویرایش')
        first.refresh_from_db()
        self.assertEqual(first.irc, 'UI-SWAPX-A1')

    def test_swap_with_third_holder_is_a_persian_refusal_not_a_500(self):
        # Browser-found edge (final tree): swapping the IRC of an acknowledged
        # duplicate with a clean record is inadmissible because a third
        # record still holds the first code. The database guard refuses the
        # second write; the view must show a Persian refusal on the form,
        # never an IntegrityError page, and write nothing.
        draft = create_presentation(actor=self.owner, reason=REASON,
                                     data={**DATA, 'name_fa': 'دارنده اول کد ساختگی', 'irc': 'UI-SWAP3-X1'})
        dupe = create_presentation(actor=self.owner, reason=REASON,
                                    data={**DATA, 'name_fa': 'دارنده دوم کد ساختگی', 'irc': 'UI-SWAP3-X1'},
                                    acknowledge_duplicates=True)
        clean = create_presentation(actor=self.owner, reason=REASON,
                                     data={**DATA, 'name_fa': 'رکورد پاک کد ساختگی', 'irc': 'UI-SWAP3-Y9'})
        self.client.force_login(self.owner)
        response = self.client.post(reverse('staff_catalog_manual_swap'),
                                    {'first': dupe.pk, 'second': clean.pk,
                                     'reason': 'جابه‌جایی با دارنده سوم ساختگی'})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'جابه‌جایی ممکن نشد')
        self.assertNotContains(response, 'IntegrityError')
        self.assertNotContains(response, 'catalog_ircholder')
        dupe.refresh_from_db()
        clean.refresh_from_db()
        draft.refresh_from_db()
        self.assertEqual(dupe.irc, 'UI-SWAP3-X1')
        self.assertEqual(clean.irc, 'UI-SWAP3-Y9')
        self.assertEqual(draft.irc, 'UI-SWAP3-X1')

    def test_repair_command_genericizes_database_guard_refusals(self):
        product = ProductPresentation.objects.create(
            name_fa='فرآورده ساختگی ترمیم', manufacturer='سازنده فرضی', strength='5 mg',
            dosage_form='قرص', package_description='10 عدد', irc='UI-REPAIR-001',
            source_name='منبع ساختگی', source_url='https://example.org/synthetic')
        ProductPresentation.objects.filter(pk=product.pk).update(irc='UI-REPAIR-002')
        token = preview_projection(presentation_id=product.pk)['token']

        class DriverFailure(Exception):
            def __init__(self, code):
                self.sqlstate = code

        def fail_with_guard_error(query, **kwargs):
            try:
                raise DriverFailure('23505')
            except DriverFailure as exc:
                from django.db import OperationalError
                raise OperationalError('sensitive synthetic guard detail') from exc

        with patch.object(QuerySet, 'update', fail_with_guard_error):
            with self.assertRaises(CommandError) as caught:
                call_command('repair_catalog_projection', presentation_id=product.pk, commit=True,
                             token=token, confirm_synthetic=True)
        self.assertIn('Projection request is unavailable', str(caught.exception))
        self.assertNotIn('sensitive synthetic guard detail', str(caught.exception))
        self.assertNotIn(token, str(caught.exception))
        product.refresh_from_db()
        # Final AI-02: the database derives the projection on update, so the
        # row already carries 'ui-repair-002'; the refused repair wrote nothing.
        self.assertEqual(product.irc_normalized, 'ui-repair-002')


@override_settings(STAFF_PORTAL_ENABLED=True, DEBUG=True,
                   AUTHENTICATION_BACKENDS=['django.contrib.auth.backends.ModelBackend'],
                   SESSION_ENGINE='django.contrib.sessions.backends.db')
class ManualSwapInflightTests(TransactionTestCase):
    """Parked-write boundary for the swap route (not global revocation)."""

    def setUp(self):
        self.owner = make_user('ui-swap-inflight-owner', 'view_productpresentation',
                               'add_productpresentation', 'change_productpresentation')
        self.first = create_presentation(
            actor=self.owner, reason=REASON,
            data={**DATA, 'name_fa': 'رکورد درون‌پروازی جابه‌جایی اول ساختگی', 'irc': 'UI-INF-A1'})
        self.second = create_presentation(
            actor=self.owner, reason=REASON,
            data={**DATA, 'name_fa': 'رکورد درون‌پروازی جابه‌جایی دوم ساختگی', 'irc': 'UI-INF-B2'})

    def invalidate_and_reactivate(self, account):
        def change():
            current = get_user_model().objects.get(pk=account.pk)
            current.is_active = False
            current.set_unusable_password()
            current.save(update_fields=['is_active', 'password'])
            get_user_model().objects.filter(pk=account.pk).update(is_active=True)
        return change

    def test_swap_route_denied_after_password_invalidation(self):
        # The swap POST parks at the service entry (after the view's own
        # checks, before swap_irc's session recheck). Invalidating and
        # reactivating the account there must deny the resumed write: the
        # session hash no longer matches, so neither IRC moves and no
        # revision is written for the attempted exchange.
        from .intake import require_staff as real_require_staff

        client = Client(enforce_csrf_checks=True)
        client.force_login(self.owner)
        client.get(reverse('staff_catalog_manual_list'))
        token = client.cookies['csrftoken'].value
        ready, resume = Event(), Event()

        def paused(*args, **kwargs):
            ready.set()
            if not resume.wait(10):
                raise TimeoutError('Synthetic in-flight swap did not resume')
            return real_require_staff(*args, **kwargs)

        def post_swap():
            close_old_connections()
            try:
                return client.post(reverse('staff_catalog_manual_swap'),
                                   {'first': self.first.pk, 'second': self.second.pk,
                                    'reason': 'جابه‌جایی درون‌پروازی ساختگی'},
                                   HTTP_X_CSRFTOKEN=token)
            finally:
                close_old_connections()

        with patch('catalog.manual_entry.require_staff', side_effect=paused):
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(post_swap)
                try:
                    self.assertTrue(ready.wait(10), 'Synthetic swap did not reach its service entry')
                    self.invalidate_and_reactivate(self.owner)()
                    self.first.refresh_from_db()
                    self.second.refresh_from_db()
                    self.assertEqual(self.first.irc, 'UI-INF-A1')
                    self.assertEqual(self.second.irc, 'UI-INF-B2')
                finally:
                    resume.set()
                response = future.result(timeout=20)
        self.assertIn(response.status_code, (302, 403))
        self.first.refresh_from_db()
        self.second.refresh_from_db()
        self.assertEqual(self.first.irc, 'UI-INF-A1')
        self.assertEqual(self.second.irc, 'UI-INF-B2')
        self.assertEqual(PresentationRevision.objects.filter(presentation=self.first).count(), 1)
        self.assertEqual(PresentationRevision.objects.filter(presentation=self.second).count(), 1)
