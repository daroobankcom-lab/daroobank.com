"""Administrator pages: permissions, evidence display and validation."""
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from catalog.models import ProductPresentation

from .intelligence.models import MonitoredSource, SourceCheck
from .intelligence.runner import run_file_check
from .test_intelligence_support import REASON, IntelligenceFixture, entries, entry, json_file, staff


@override_settings(STAFF_PORTAL_ENABLED=True)
class IntelligencePageTests(IntelligenceFixture, TestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.admin)

    def check(self, records):
        return run_file_check(actor=self.admin, source_id=self.source.pk, file=json_file(records))

    def test_dashboard_shows_findings_health_and_validates_filters(self):
        self.check(entries(10))
        self.check([*entries(9), entry(10, name='<script>alert(1)</script>')])
        response = self.client.get(reverse('staff_intelligence'))
        self.assertContains(response, 'تغییر نام یا برند')
        self.assertContains(response, 'به‌روز')
        self.assertNotContains(response, '<script>alert')
        self.assertContains(response, 'noindex,nofollow')
        filtered = self.client.get(reverse('staff_intelligence'), {'kind': 'baseline', 'source': 'synthetic', 'state': 'all'})
        self.assertEqual([finding.kind for finding in filtered.context['page'].object_list], ['baseline'])
        for bad in ({'kind': 'x'}, {'state': 'x'}, {'source': 'x'}, {'severity': 'x'}):
            self.assertEqual(self.client.get(reverse('staff_intelligence'), bad).status_code, 400)

    def test_register_edit_authorize_upload_and_review_in_the_browser(self):
        data = {'code': 'browser', 'name': 'منبع تازه', 'authority': 'مرجع ساختگی', 'official_url': self.source.official_url,
                'access_method': 'file_json', 'coverage': 'full_snapshot', 'interval_hours': '24', 'enabled': 'on',
                'column_record_id': 'id', 'column_name_fa': 'name', 'column_status': 'state',
                'status_active': 'active\r\nمجاز', 'status_withdrawn': 'لغو', 'reason': REASON}
        response = self.client.post(reverse('staff_intelligence_source_create'), data)
        source = MonitoredSource.objects.get(code='browser')
        self.assertRedirects(response, reverse('staff_intelligence_source', args=[source.pk]))
        self.assertEqual(source.status_map, {'active': 'active', 'مجاز': 'active', 'لغو': 'withdrawn'})
        self.assertEqual(self.client.post(reverse('staff_intelligence_source_create'), data).status_code, 409)
        self.assertContains(self.client.get(reverse('staff_intelligence_source', args=[source.pk])), 'مجوزی ثبت نشده')
        edit = reverse('staff_intelligence_source_edit', args=[source.pk])
        self.assertContains(self.client.get(edit), 'value="name"')
        changed = {**data, 'interval_hours': '48', 'expected_version': '1'}
        self.assertEqual(self.client.post(edit, changed).status_code, 302)
        self.assertEqual(self.client.post(edit, changed).status_code, 409)
        conflicting = {**changed, 'status_withdrawn': 'active', 'expected_version': '2'}
        self.assertEqual(self.client.post(edit, conflicting).status_code, 400)
        page = self.client.get(reverse('staff_intelligence_source_authorize', args=[source.pk]))
        self.assertContains(page, 'name="attestation"')
        payload = {'decision': 'allow', 'claim_id': self.claim.pk, 'starts_on': '2026-01-01', 'expires_on': '2030-01-01',
                   'min_interval_minutes': '60', 'reason': REASON, 'attestation': 'on', 'expected_authorization': '0',
                   'expected_version': '2'}
        self.assertEqual(self.client.post(reverse('staff_intelligence_source_authorize', args=[source.pk]),
                                          payload).status_code, 400)
        self.authorize(source)
        upload = SimpleUploadedFile('list.json', json_file(entries(2)).getvalue())
        response = self.client.post(reverse('staff_intelligence_source_check', args=[source.pk]),
                                    {'file': upload, 'rights_attested': 'on', 'expected_total': '2'})
        check = source.checks.get()
        self.assertEqual(check.declared_total, 2)
        self.assertRedirects(response, reverse('staff_intelligence_check', args=[check.pk]))
        finding = check.findings.get()
        url = reverse('staff_intelligence_finding_review', args=[finding.pk])
        review = {'decision': 'resolve', 'reason': REASON, 'expected_review': '0', 'expected_hash': finding.evidence_sha256}
        self.assertEqual(self.client.post(url, {**review, 'reason': 'کوتاه'}).status_code, 400)
        self.assertEqual(self.client.post(url, review).status_code, 302)
        self.assertEqual(self.client.post(url, review).status_code, 409)
        self.assertContains(self.client.get(reverse('staff_intelligence_finding', args=[finding.pk])), 'دستی رسیدگی شد')

    def test_upload_without_attestation_or_authorization_reads_nothing(self):
        url = reverse('staff_intelligence_source_check', args=[self.source.pk])
        upload = SimpleUploadedFile('list.json', json_file(entries(2)).getvalue())
        self.assertEqual(self.client.post(url, {'file': upload}).status_code, 400)
        upload.seek(0)
        self.assertEqual(self.client.post(url, {'file': upload, 'rights_attested': 'on', 'expected_total': '0'}).status_code,
                         400)
        self.assertFalse(SourceCheck.objects.exists())
        self.authorize(self.source, decision='withdraw')
        self.assertNotContains(self.client.get(reverse('staff_intelligence_source', args=[self.source.pk])), 'type="file"')

    def test_held_check_shows_a_sample_and_takes_a_decision(self):
        self.check(entries(10))
        held = self.check([entry(number, maker='دیگر') for number in range(1, 11)])
        page = reverse('staff_intelligence_check', args=[held.pk])
        self.assertContains(self.client.get(page), 'تغییر هم‌زمان بخش بزرگی')
        decide = reverse('staff_intelligence_check_decide', args=[held.pk])
        self.assertEqual(self.client.post(decide, {'decision': 'x', 'reason': REASON}).status_code, 400)
        self.assertEqual(self.client.post(decide, {'decision': 'release', 'reason': REASON}).status_code, 302)
        self.assertEqual(self.client.post(decide, {'decision': 'release', 'reason': REASON}).status_code, 409)
        self.assertContains(self.client.get(page), 'تغییر سازنده')

    def test_catalog_details_need_the_catalog_permission(self):
        self.check(entries(10))
        ProductPresentation.objects.create(
            name_fa='رکورد دستی محرمانه', manufacturer='سازنده داخلی', strength='10 mg', dosage_form='قرص',
            irc=f'{11:016d}', package_description='30', source_name='ثبت دستی', source_url='https://catalog.example.test/')
        finding = self.check(entries(11)).findings.get()
        self.assertEqual(finding.kind, 'catalog_conflict')
        url = reverse('staff_intelligence_finding', args=[finding.pk])
        response = self.client.get(url)
        self.assertNotContains(response, 'رکورد دستی محرمانه')
        self.assertNotContains(response, 'سازنده داخلی')
        both = staff('catalog-viewer', 'view_sourceintelligence')
        from django.contrib.auth.models import Permission
        both.user_permissions.add(Permission.objects.get(codename='view_productpresentation'))
        self.client.force_login(both)
        self.assertContains(self.client.get(url), 'رکورد دستی محرمانه')

    def test_every_page_and_write_requires_its_permission(self):
        self.check(entries(10))
        held = self.check([entry(number, maker='دیگر') for number in range(1, 11)])
        finding = held.findings.get()
        reads = [reverse('staff_intelligence'), reverse('staff_intelligence_source', args=[self.source.pk]),
                 reverse('staff_intelligence_check', args=[held.pk]), reverse('staff_intelligence_finding', args=[finding.pk])]
        writes = [reverse('staff_intelligence_source_create'), reverse('staff_intelligence_source_edit', args=[self.source.pk]),
                  reverse('staff_intelligence_source_authorize', args=[self.source.pk]),
                  reverse('staff_intelligence_source_check', args=[self.source.pk]),
                  reverse('staff_intelligence_check_decide', args=[held.pk]),
                  reverse('staff_intelligence_finding_review', args=[finding.pk])]
        self.client.force_login(staff('viewer', 'view_sourceintelligence'))
        for url in reads:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertNotContains(response, 'ثبت تصمیم')
        for url in writes:
            self.assertEqual(self.client.post(url).status_code, 403)
        self.client.force_login(staff('unrelated', 'view_sourceclaim'))
        for url in reads:
            self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_login(self.admin)
        for name in ('source', 'source_edit', 'source_authorize', 'check', 'finding'):
            self.assertEqual(self.client.get(reverse(f'staff_intelligence_{name}', args=[99999])).status_code, 404)
