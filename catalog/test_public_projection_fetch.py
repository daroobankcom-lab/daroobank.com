"""Public reads need current display fields, not stored projection payloads."""
from datetime import date, datetime, timedelta, timezone

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from clinical.evidence import evidence_state
from clinical.models import ClinicalDraft, ClinicalPublication
from clinical.publications import get_active_publication_for_public, publish_draft
from clinical.services import create_draft, review_draft
from clinical.synthetic_test_support import qualify_reviewer
from clinical.views import serialize_monograph

from .models import ProductPresentation
from .services import (get_public_presentation, search_clinical_publications, search_product_page,
                       serialize_presentation)


class PublicProjectionFetchTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.product = ProductPresentation.objects.create(
            name_fa='نمونه ساختگی', name_en='Synthetic marker', manufacturer='سازنده فرضی',
            strength='5 mg', dosage_form='قرص', package_description='10 عدد', irc='123',
            source_name='منبع فرضی', source_url='https://example.org/synthetic',
            verified_at=datetime(2026, 1, 1, tzinfo=timezone.utc), published=True,
        )
        # Simulate a projection corrupted by a bypassed write. It must remain
        # eligible for the SQL candidate query without being returned to Python.
        ProductPresentation.objects.filter(pk=cls.product.pk).update(
            search_text='synthetic marker ' + 'x' * 1_000_000,
            irc_normalized='private-canary',
        )

        User = get_user_model()
        author = User.objects.create_user('proj-author', password='synthetic-only', is_staff=True)
        reviewer = User.objects.create_user('proj-reviewer', password='synthetic-only', is_staff=True)
        publisher = User.objects.create_user('proj-publisher', password='synthetic-only', is_staff=True)
        author.user_permissions.add(*Permission.objects.filter(
            content_type__app_label='clinical', codename__in=['view_clinicaldraft', 'add_clinicaldraft']))
        reviewer.user_permissions.add(*Permission.objects.filter(
            content_type__app_label='clinical', codename__in=['view_clinicaldraft', 'review_clinicaldraft']))
        qualify_reviewer(reviewer)
        publisher.user_permissions.add(*Permission.objects.filter(
            content_type__app_label='clinical', codename__in=['view_clinicaldraft', 'publish_clinicaldraft']))
        draft = create_draft(actor=author, data={
            'subject': 'موضوع نشانگر بالینی', 'audience': 'patient', 'title': 'توضیح بالینی ساختگی',
            'statement': 'متن بالینی ساختگی برای آزمون عدم واکشی پروجکشن',
            'interaction_status': ClinicalDraft.INTERACTION_KNOWN,
            'reference_title': 'مرجع بالینی ساختگی', 'reference_url': 'https://example.org/clinical-proj',
            'reference_location': 'بخش ۱', 'reference_author': '', 'reference_version': '',
            'reference_published_on': None, 'reference_accessed_on': None,
        })
        ev_hash = evidence_state(draft)['fingerprint']
        rev = review_draft(actor=reviewer, draft_id=draft.pk, decision='approve', reason='تأیید تست پروجکشن',
                           expected_review=0, expected_hash=draft.payload_sha256, expected_evidence_hash=ev_hash)
        cls.publication = publish_draft(
            actor=publisher, draft_id=draft.pk, expected_draft_hash=draft.payload_sha256,
            expected_evidence_hash=ev_hash, expected_review_id=rev.pk,
            scope_notice='این داده فقط برای آزمون پروجکشن عمومی ساخته شده است.',
            next_review_due_on=date.today() + timedelta(days=90),
        )
        # Second publication whose search_text projection is overwritten beyond MAX_SEARCH_TEXT_LENGTH:
        # bounded SQL inspection must reject it without transferring the oversized column to Python.
        tampered_draft = create_draft(actor=author, data={
            'subject': 'موضوع دستکاری پروجکشن', 'audience': 'professional', 'title': 'توضیح دستکاری پروجکشن',
            'statement': 'متن ساختگی برای تست دستکاری پروجکشن',
            'interaction_status': ClinicalDraft.INTERACTION_KNOWN,
            'reference_title': 'مرجع دوم', 'reference_url': 'https://example.org/clinical-proj-2',
            'reference_location': 'بخش ۲', 'reference_author': '', 'reference_version': '',
            'reference_published_on': None, 'reference_accessed_on': None,
        })
        t_ev = evidence_state(tampered_draft)['fingerprint']
        t_rev = review_draft(actor=reviewer, draft_id=tampered_draft.pk, decision='approve', reason='تأیید تست دوم',
                             expected_review=0, expected_hash=tampered_draft.payload_sha256, expected_evidence_hash=t_ev)
        cls.tampered_publication = publish_draft(
            actor=publisher, draft_id=tampered_draft.pk, expected_draft_hash=tampered_draft.payload_sha256,
            expected_evidence_hash=t_ev, expected_review_id=t_rev.pk,
            scope_notice='این داده برای بررسی رد پروجکشن طولانی ساخته شده است.',
            next_review_due_on=date.today() + timedelta(days=90),
        )
        ClinicalPublication.objects.filter(pk=cls.tampered_publication.pk).update(
            search_text=cls.tampered_publication.search_text + ' ' + 'x' * 1_000_000,
        )

    def assert_no_projection_columns_in_select(self, queries):
        product_selects = [q['sql'].split(' FROM ', 1)[0].lower() for q in queries
                           if q['sql'].lstrip().upper().startswith('SELECT') and 'catalog_productpresentation' in q['sql']]
        for select in product_selects:
            self.assertNotIn('"search_text"', select)
            self.assertNotIn('"irc_normalized"', select)
        clinical_selects = [q['sql'].split(' FROM ', 1)[0].lower() for q in queries
                            if q['sql'].lstrip().upper().startswith('SELECT') and 'clinical_clinicalpublication' in q['sql']]
        for select in clinical_selects:
            cleaned = (select
                       .replace('length(coalesce("clinical_clinicalpublication"."search_text", \'\'))', '')
                       .replace('substring(coalesce("clinical_clinicalpublication"."statement", \'\'), 1, 4001)', '')
                       .replace('length(coalesce("clinical_clinicalpublication"."statement", \'\'))', ''))
            self.assertNotIn('"search_text"', cleaned)
            self.assertNotIn('"statement"', cleaned)
        self.assertTrue(product_selects or clinical_selects)

    def test_services_return_same_display_fields_without_loading_projections(self):
        with CaptureQueriesContext(connection) as queries:
            results, cursor = search_product_page('synthetic marker')
            product = get_public_presentation(self.product.pk)
            search_data = [serialize_presentation(row) for row in results]
            detail_data = serialize_presentation(product)
            clin_results, clin_cursor = search_clinical_publications('موضوع نشانگر بالینی')
            clin_detail, clin_state = get_active_publication_for_public(self.publication.pk)
            clin_search_data = [serialize_monograph(row) for row in clin_results]
            clin_detail_data = serialize_monograph(clin_detail, review_state=clin_state)
        self.assertEqual(len(queries), 6)  # 2 product + 2 clinical pub queries + 2 periodic-review queries
        self.assert_no_projection_columns_in_select(queries)
        self.assertEqual([row.pk for row in results], [self.product.pk])
        self.assertIsNone(cursor)
        self.assertEqual(search_data, [detail_data])
        self.assertEqual(product.get_deferred_fields(), {'search_text', 'irc_normalized'})
        self.assertEqual(results[0].get_deferred_fields(), {'search_text', 'irc_normalized'})
        self.assertEqual([row.pk for row in clin_results], [self.publication.pk])
        self.assertIsNone(clin_cursor)
        self.assertEqual(clin_search_data, [clin_detail_data])
        self.assertEqual(clin_detail.get_deferred_fields(), {'search_text'})
        self.assertEqual(clin_results[0].get_deferred_fields(), {'search_text'})

    def test_oversized_clinical_projection_fails_closed_without_loading_blob(self):
        with CaptureQueriesContext(connection) as queries:
            clin_results, _ = search_clinical_publications('موضوع دستکاری پروجکشن')
            clin_detail, clin_state = get_active_publication_for_public(self.tampered_publication.pk)
        self.assert_no_projection_columns_in_select(queries)
        self.assertEqual(clin_results, [])
        self.assertIsNone(clin_detail)
        self.assertIsNone(clin_state)
        self.assertEqual(self.client.get(reverse('clinical_monograph_api', args=[self.tampered_publication.pk])).status_code, 404)

    def test_selected_html_and_json_do_not_trigger_projection_fetch(self):
        for url, params, expected_queries, marker in [
            (reverse('search'), {'q': 'synthetic marker'}, 2, 'نمونه ساختگی'),
            (reverse('search_api'), {'q': 'synthetic marker'}, 1, 'نمونه ساختگی'),
            (reverse('presentation_detail', args=[self.product.pk]), {}, 1, 'نمونه ساختگی'),
            (reverse('presentation_api', args=[self.product.pk]), {}, 1, 'نمونه ساختگی'),
            (reverse('clinical_search_api'), {'q': 'موضوع نشانگر بالینی'}, 2, 'توضیح بالینی ساختگی'),
            (reverse('clinical_monograph_detail', args=[self.publication.pk]), {}, 2, 'توضیح بالینی ساختگی'),
            (reverse('clinical_monograph_api', args=[self.publication.pk]), {}, 2, 'توضیح بالینی ساختگی'),
        ]:
            for method in (self.client.get, self.client.head):
                with self.subTest(url=url, method=method.__name__), CaptureQueriesContext(connection) as queries:
                    response = method(url, params)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(len(queries), expected_queries)
                self.assert_no_projection_columns_in_select(queries)
                self.assertNotIn(b'private-canary', response.content)
                if method == self.client.get:
                    if url.startswith('/api/'):
                        body = response.json()['data']
                        entry = body[0] if isinstance(body, list) else body
                        self.assertEqual(entry.get('name_fa') or entry.get('title'), marker)
                    else:
                        self.assertContains(response, marker)
