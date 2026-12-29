"""AI-01: manual catalog workflow UI, authorization matrix and AI-02 guard checks.

These tests cover the owner-facing behaviour added on the Stage-A catalogue
workflow when AI-02's database-level IRC guard (patch 05) is integrated:
status filtering, detailed duplicate evidence, old/new identity comparison,
readable revision history, per-row CSV preview, the permission matrix for
anonymous/read-only/add-only/reviewer/second-reviewer/owner actors, CSRF,
object-level access, schema inspection of the known partial unique index, and
the repair CLI's generic handling of guard refusals. All data is fabricated
synthetic data for local review only.
"""
import io
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.db import connection, transaction
from django.db.models.query import QuerySet
from django.test import Client, TestCase, override_settings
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

    # --- AI-02 guard interaction ------------------------------------------
    def test_schema_inspection_verifies_the_known_partial_unique(self):
        keys = postgresql_inspection.expected_unique_keys()
        self.assertIn(('catalog_ircholder', ('irc_normalized',), False, '(ack_token IS NULL)'), keys)
        self.assertNotIn(('catalog_ircholder',
                          'catalog_ircholder_single_unacknowledged'),
                         postgresql_inspection.unsupported_unique_constraints())
        report = postgresql_inspection.inspect_schema(
            postgresql_inspection.expected_tables(), unique_keys=keys)
        self.assertEqual(report['missing_unique_keys'], 0)
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute('DROP INDEX catalog_ircholder_single_unacknowledged')
            report = postgresql_inspection.inspect_schema(
                postgresql_inspection.expected_tables(), unique_keys=keys)
            self.assertEqual(report['missing_unique_keys'], 1)
            self.assertEqual(report['status'], 'attention')
            transaction.set_rollback(True)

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
        self.assertEqual(product.irc_normalized, 'ui-repair-001')
