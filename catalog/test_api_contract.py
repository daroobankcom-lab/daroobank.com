from datetime import date, datetime, timedelta, timezone

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse

from clinical.models import ClinicalDraft
from clinical.publications import publish_draft
from clinical.services import create_draft, review_draft
from clinical.synthetic_test_support import check_citation, make_statement, qualify_reviewer

from .models import ProductPresentation
from .services import MAX_CURSOR_LENGTH, MAX_RESULTS, MAX_SEARCH_CANDIDATES


class ApiContractTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        author = User.objects.create_user('api-contract-author', password='synthetic-only', is_staff=True)
        reviewer = User.objects.create_user('api-contract-reviewer', password='synthetic-only', is_staff=True)
        publisher = User.objects.create_user('api-contract-publisher', password='synthetic-only', is_staff=True)
        author.user_permissions.add(*Permission.objects.filter(
            content_type__app_label='clinical', codename__in=['view_clinicaldraft', 'add_clinicaldraft']))
        reviewer.user_permissions.add(*Permission.objects.filter(
            content_type__app_label='clinical', codename__in=['view_clinicaldraft', 'review_clinicaldraft']))
        qualify_reviewer(reviewer)
        publisher.user_permissions.add(*Permission.objects.filter(
            content_type__app_label='clinical', codename__in=['view_clinicaldraft', 'publish_clinicaldraft']))
        draft = create_draft(actor=author, data={
            'subject': 'موضوع نمونه ای پی آی', 'audience': 'patient', 'title': 'توضیح بالینی نمونه',
            'statement': 'متن تکمیلی ساختگی برای تطبیق قرارداد ای پی آی',
            'interaction_status': ClinicalDraft.INTERACTION_KNOWN,
            'reference_title': 'مرجع بالینی نمونه', 'reference_url': 'https://example.org/clinical-sample',
            'reference_location': 'بخش ۱', 'reference_author': 'کمیته نمونه', 'reference_version': '۱',
            'reference_published_on': date(2025, 1, 1), 'reference_accessed_on': date(2025, 2, 1),
        })
        from clinical.evidence import evidence_state
        _statement, citation = make_statement(author, draft)
        check_citation(reviewer, citation)
        make_statement(author, draft, section='dosage', population='گروه ساختگی', evidence_status='not_assessed', body='')
        review_draft(actor=reviewer, draft_id=draft.pk, decision='approve',
                     reason='تأیید ساختگی قرارداد ای پی آی', expected_review=0,
                     expected_hash=draft.payload_sha256,
                     expected_evidence_hash=evidence_state(draft)['fingerprint'])
        cls.publication = publish_draft(
            actor=publisher, draft_id=draft.pk,
            expected_draft_hash=draft.payload_sha256,
            expected_evidence_hash=evidence_state(draft)['fingerprint'],
            expected_review_id=draft.reviews.latest('pk').pk,
            scope_notice='این اطلاعات فقط متن ساختگی برای آزمایش قرارداد عمومی است.',
            next_review_due_on=date.today() + timedelta(days=90),
        )
        cls.product = ProductPresentation.objects.create(
            name_fa='نمونه ساختگی', name_en='', manufacturer='شرکت نمونه', strength='۱ میلی گرم',
            dosage_form='قرص', package_description='بسته نمونه', source_name='منبع نمونه',
            source_url='https://example.org/sample', verified_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
            published=True,
        )

    def assert_schema_shape(self, data, schema, spec):
        """Check the subset of OpenAPI schema keywords used for runtime responses."""
        if '$ref' in schema:
            schema = spec['components']['schemas'][schema['$ref'].split('/')[-1]]
        if data is None:
            self.assertTrue(schema.get('nullable', False))
            return
        if schema['type'] == 'object':
            self.assertIsInstance(data, dict)
            self.assertTrue(set(schema.get('required', [])).issubset(data))
            for name, value in data.items():
                if name in schema.get('properties', {}):
                    self.assert_schema_shape(value, schema['properties'][name], spec)
        elif schema['type'] == 'array':
            self.assertIsInstance(data, list)
            if 'maxItems' in schema:
                self.assertLessEqual(len(data), schema['maxItems'])
            for value in data:
                self.assert_schema_shape(value, schema['items'], spec)
        elif schema['type'] == 'string':
            self.assertIsInstance(data, str)
            if 'maxLength' in schema:
                self.assertLessEqual(len(data), schema['maxLength'])
        elif schema['type'] == 'integer':
            self.assertIs(type(data), int)
        elif schema['type'] == 'boolean':
            self.assertIs(type(data), bool)
        else:
            self.fail(f"Unexpected schema type: {schema['type']}")
        if 'enum' in schema:
            self.assertIn(data, schema['enum'])

    def test_document_paths_limits_and_http_methods(self):
        response = self.client.get(reverse('openapi_document'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Cache-Control'], 'no-store')
        self.assertEqual(response['Referrer-Policy'], 'no-referrer')
        self.assertEqual(response['X-Robots-Tag'], 'noindex, follow')
        doc = response.json()
        self.assertEqual(doc['openapi'], '3.0.3')
        self.assertEqual(set(doc['paths']), {
            '/api/v1/search/', '/api/v1/products/{id}/',
            '/api/v1/clinical/', '/api/v1/clinical/{id}/',
            '/api/v1/openapi.json',
        })
        for schema_name in ('SearchPage', 'ClinicalSearchPage'):
            meta = doc['components']['schemas'][schema_name]['properties']['meta']['properties']
            self.assertEqual(meta['limit']['enum'], [MAX_RESULTS])
            self.assertEqual(meta['candidate_scan_limit']['enum'], [MAX_SEARCH_CANDIDATES])
            self.assertEqual(meta['next_cursor']['maxLength'], MAX_CURSOR_LENGTH)
        self.assertEqual(self.client.head(reverse('openapi_document')).status_code, 200)
        self.assertEqual(self.client.post(reverse('openapi_document')).status_code, 405)

    def test_actual_responses_match_documented_shapes(self):
        spec = self.client.get(reverse('openapi_document')).json()
        for path, url, params, status in [
            ('/api/v1/search/', reverse('search_api'), {'q': 'شرکت نمونه'}, 200),
            ('/api/v1/search/', reverse('search_api'), {'q': 'شرکت نمونه', 'cursor': 'bad'}, 400),
            ('/api/v1/search/', reverse('search_api'), {'q': 'نمونه\x00نامعتبر'}, 400),
            ('/api/v1/products/{id}/', reverse('presentation_api', args=[self.product.pk]), {}, 200),
            ('/api/v1/products/{id}/', reverse('presentation_api', args=[99999]), {}, 404),
            ('/api/v1/clinical/', reverse('clinical_search_api'), {'q': 'موضوع نمونه ای پی آی'}, 200),
            ('/api/v1/clinical/', reverse('clinical_search_api'), {'q': 'موضوع نمونه ای پی آی', 'audience': 'invalid'}, 400),
            ('/api/v1/clinical/', reverse('clinical_search_api'), {'q': 'موضوع نمونه ای پی آی', 'cursor': 'bad'}, 400),
            ('/api/v1/clinical/{id}/', reverse('clinical_monograph_api', args=[self.publication.pk]), {}, 200),
            ('/api/v1/clinical/{id}/', reverse('clinical_monograph_api', args=[99999]), {}, 404),
        ]:
            with self.subTest(path=path, status=status, params=params):
                response = self.client.get(url, params)
                self.assertEqual(response.status_code, status)
                schema = spec['paths'][path]['get']['responses'][str(status)]['content']['application/json']['schema']
                self.assert_schema_shape(response.json(), schema, spec)
