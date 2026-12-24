"""Narrow public-read privilege probe on a disposable PostgreSQL cluster."""
from datetime import date, timedelta
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.db import DatabaseError, connection, transaction
from django.test import Client, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from catalog.models import ProductPresentation
from clinical.evidence import evidence_state
from clinical.models import (ClinicalCitationCheck, ClinicalDraft, ClinicalDraftReview, ClinicalPeriodicReview,
                             ClinicalPublication, ClinicalPublicationWithdrawal,
                             ClinicalReferenceAssertion, ClinicalReviewerQualification, ClinicalReviewNotice,
                             ClinicalStatement, ClinicalStatementCitation)
from clinical.publications import publish_draft, record_periodic_review, withdraw_publication
from clinical.services import create_draft, review_draft
from clinical.synthetic_test_support import qualify_reviewer


class PublicReadRoleTests(TransactionTestCase):
    def test_selected_public_reads_work_without_write_or_private_table_access(self):
        with connection.cursor() as cursor:
            cursor.execute('SELECT rolsuper FROM pg_catalog.pg_roles WHERE rolname = current_user')
            if not cursor.fetchone()[0]:
                self.skipTest('Role probe requires a disposable PostgreSQL superuser')
        product = ProductPresentation.objects.create(
            name_fa='محصول ساختگی دسترسی', manufacturer='سازنده فرضی', strength='5 mg',
            dosage_form='قرص', package_description='10 عدد', irc='001', source_name='منبع ساختگی',
            source_url='https://example.org/synthetic', verified_at=timezone.now(), published=True)
        unpublished = ProductPresentation.objects.create(
            name_fa='محصول منتشرنشده ساختگی', manufacturer='سازنده فرضی', strength='5 mg',
            dosage_form='قرص', package_description='10 عدد', source_name='منبع ساختگی',
            source_url='https://example.org/unpublished', published=False)

        User = get_user_model()
        author = User.objects.create_user('ro-author', password='synthetic-only', is_staff=True)
        reviewer = User.objects.create_user('ro-reviewer', password='synthetic-only', is_staff=True)
        publisher = User.objects.create_user('ro-publisher', password='synthetic-only', is_staff=True)
        author.user_permissions.add(*Permission.objects.filter(
            content_type__app_label='clinical', codename__in=['view_clinicaldraft', 'add_clinicaldraft']))
        reviewer.user_permissions.add(*Permission.objects.filter(
            content_type__app_label='clinical', codename__in=['view_clinicaldraft', 'review_clinicaldraft']))
        qualify_reviewer(reviewer)
        publisher.user_permissions.add(*Permission.objects.filter(
            content_type__app_label='clinical', codename__in=['view_clinicaldraft', 'publish_clinicaldraft']))
        draft = create_draft(actor=author, data={
            'subject': 'موضوع بالینی نقش خواندنی', 'audience': 'patient', 'title': 'توضیح بالینی نقش خواندنی',
            'statement': 'متن بالینی ساختگی برای تست ایزوله‌سازی نقش خواندنی',
            'interaction_status': ClinicalDraft.INTERACTION_KNOWN,
            'reference_title': 'مرجع بالینی ساختگی', 'reference_url': 'https://example.org/clinical-role',
            'reference_location': 'بخش ۱', 'reference_author': '', 'reference_version': '',
            'reference_published_on': None, 'reference_accessed_on': None,
        })
        ev_hash = evidence_state(draft)['fingerprint']
        rev = review_draft(actor=reviewer, draft_id=draft.pk, decision='approve', reason='تأیید برای تست نقش',
                           expected_review=0, expected_hash=draft.payload_sha256, expected_evidence_hash=ev_hash)
        publication = publish_draft(
            actor=publisher, draft_id=draft.pk, expected_draft_hash=draft.payload_sha256,
            expected_evidence_hash=ev_hash, expected_review_id=rev.pk,
            scope_notice='این اطلاعات ساختگی برای آزمون نقش فقط‌خواندنی است.',
            next_review_due_on=date.today() + timedelta(days=90),
        )
        # A reaffirmation names the reviewer's qualification, which this role may not read.
        record_periodic_review(
            actor=reviewer, publication_id=publication.pk, expected_publication_hash=publication.publication_sha256,
            expected_periodic_review_id=0, decision='reaffirmed', reason='تأیید تداوم برای تست نقش',
            next_review_due_on=timezone.localdate() + timedelta(days=120))
        withdrawn_draft = create_draft(actor=author, data={
            'subject': 'موضوع جمع‌شده نقش خواندنی', 'audience': 'professional', 'title': 'نسخه جمع‌شده نقش خواندنی',
            'statement': 'این نسخه پس از انتشار جمع‌آوری می‌شود.',
            'interaction_status': ClinicalDraft.INTERACTION_KNOWN,
            'reference_title': 'مرجع دوم', 'reference_url': 'https://example.org/clinical-role-2',
            'reference_location': 'بخش ۲', 'reference_author': '', 'reference_version': '',
            'reference_published_on': None, 'reference_accessed_on': None,
        })
        w_ev = evidence_state(withdrawn_draft)['fingerprint']
        w_rev = review_draft(actor=reviewer, draft_id=withdrawn_draft.pk, decision='approve', reason='تأیید پیش از جمع‌آوری',
                             expected_review=0, expected_hash=withdrawn_draft.payload_sha256, expected_evidence_hash=w_ev)
        withdrawn_pub = publish_draft(
            actor=publisher, draft_id=withdrawn_draft.pk, expected_draft_hash=withdrawn_draft.payload_sha256,
            expected_evidence_hash=w_ev, expected_review_id=w_rev.pk,
            scope_notice='این نسخه بلافاصله جمع‌آوری می‌شود.',
            next_review_due_on=date.today() + timedelta(days=60),
        )
        withdraw_publication(
            actor=publisher, publication_id=withdrawn_pub.pk, reason='جمع‌آوری ساختگی تست نقش',
            expected_publication_hash=withdrawn_pub.publication_sha256,
        )

        role = connection.ops.quote_name('daroobank_public_' + uuid4().hex)
        public_tables = [
            connection.ops.quote_name(model._meta.db_table)
            for model in (ProductPresentation, ClinicalPublication,
                          ClinicalPublicationWithdrawal, ClinicalPeriodicReview)
        ]
        private_tables = [
            connection.ops.quote_name(t)
            for t in ('auth_user', ClinicalDraft._meta.db_table,
                      ClinicalDraftReview._meta.db_table, ClinicalReferenceAssertion._meta.db_table,
                      ClinicalReviewerQualification._meta.db_table, ClinicalStatement._meta.db_table,
                      ClinicalStatementCitation._meta.db_table, ClinicalCitationCheck._meta.db_table,
                      ClinicalReviewNotice._meta.db_table)
        ]
        database = connection.ops.quote_name(connection.settings_dict['NAME'])
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(f'CREATE ROLE {role} NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS')
                cursor.execute('REVOKE CREATE ON SCHEMA public FROM PUBLIC')
                cursor.execute(f'REVOKE TEMPORARY ON DATABASE {database} FROM PUBLIC')
                cursor.execute(f"REVOKE ALL ON TABLE {', '.join(public_tables + private_tables)} FROM PUBLIC")
                cursor.execute(f'GRANT USAGE ON SCHEMA public TO {role}')
                cursor.execute(f"GRANT SELECT ON TABLE {', '.join(public_tables)} TO {role}")
                cursor.execute(f'SET LOCAL ROLE {role}')
            client = Client()
            search = client.get(reverse('search_api'), {'q': 'محصول ساختگی دسترسی'})
            self.assertEqual(search.status_code, 200)
            self.assertEqual([row['id'] for row in search.json()['data']], [product.pk])
            detail = client.get(reverse('presentation_api', args=[product.pk]))
            self.assertEqual(detail.status_code, 200)
            self.assertEqual(detail.json()['data']['id'], product.pk)
            clin_search = client.get(reverse('clinical_search_api'), {'q': 'موضوع بالینی نقش خواندنی'})
            self.assertEqual(clin_search.status_code, 200)
            self.assertEqual([row['id'] for row in clin_search.json()['data']], [publication.pk])
            clin_detail = client.get(reverse('clinical_monograph_api', args=[publication.pk]))
            self.assertEqual(clin_detail.status_code, 200)
            self.assertEqual(clin_detail.json()['data']['id'], publication.pk)
            for url, query, text in (
                (reverse('search'), {'q': 'محصول ساختگی دسترسی'}, 'محصول ساختگی دسترسی'),
                (reverse('search'), {'q': 'موضوع بالینی نقش خواندنی'}, 'توضیح بالینی نقش خواندنی'),
                (reverse('presentation_detail', args=[product.pk]), {}, 'محصول ساختگی دسترسی'),
                (reverse('clinical_monograph_detail', args=[publication.pk]), {}, 'توضیح بالینی نقش خواندنی'),
            ):
                page = client.get(url, query)
                self.assertContains(page, text, status_code=200)
            self.assertEqual(client.get(reverse('presentation_api', args=[unpublished.pk])).status_code, 404)
            self.assertEqual(client.get(reverse('clinical_monograph_api', args=[withdrawn_pub.pk])).status_code, 404)
            self.assertEqual(client.get(reverse('clinical_monograph_detail', args=[withdrawn_pub.pk])).status_code, 404)
            # The HTTP filter is not a database row-security policy: this role
            # can still read an unpublished row directly using table-wide SELECT.
            with connection.cursor() as cursor:
                cursor.execute(f'SELECT name_fa FROM {public_tables[0]} WHERE id = %s', [unpublished.pk])
                self.assertEqual(cursor.fetchone(), ('محصول منتشرنشده ساختگی',))
            forbidden = [
                (f'UPDATE {public_tables[0]} SET name_fa = %s WHERE id = %s', ['تغییر ساختگی', product.pk]),
                (f'UPDATE {public_tables[1]} SET title = %s WHERE id = %s', ['تغییر بالینی', publication.pk]),
                *((f'SELECT count(*) FROM {table}', []) for table in private_tables),
                ('CREATE TABLE synthetic_public_role_probe (id integer)', []),
                ('CREATE TEMP TABLE synthetic_public_role_temp_probe (id integer)', []),
            ]
            for sql, params in forbidden:
                with self.subTest(operation=sql):
                    with self.assertRaises(DatabaseError) as error, transaction.atomic():
                        with connection.cursor() as cursor:
                            cursor.execute(sql, params)
                    self.assertEqual(getattr(error.exception.__cause__, 'sqlstate', None), '42501')
            transaction.set_rollback(True)  # Roll back role, grants and schema privilege changes.
        product.refresh_from_db()
        self.assertEqual(product.name_fa, 'محصول ساختگی دسترسی')
        publication.refresh_from_db()
        self.assertEqual(publication.title, 'توضیح بالینی نقش خواندنی')
