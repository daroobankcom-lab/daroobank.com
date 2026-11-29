"""Selected in-flight clinical write boundaries; not global revocation."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from threading import Event
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.db import close_old_connections
from django.test import Client, TransactionTestCase, override_settings
from django.urls import reverse

from clinical.evidence import evidence_state, validate_reference
from clinical.models import (ClinicalDraft, ClinicalPeriodicReview, ClinicalPublication,
                             ClinicalPublicationWithdrawal, ClinicalReferenceAssertion)
from clinical.publications import (publish_draft, validate_periodic_review_inputs,
                                   validate_publication_inputs, validate_withdrawal_reason)
from clinical.services import create_draft, review_draft, validate_data

DRAFT = {'subject': 'موضوع فرضی', 'audience': 'patient', 'title': 'عنوان ساختگی',
         'statement': 'گزاره ساختگی صرفاً برای آزمون', 'reference_title': 'ارجاع فرضی',
         'reference_url': 'https://example.org/reference', 'reference_location': 'بخش فرضی',
         'reference_author': '', 'reference_version': '', 'reference_published_on': '',
         'reference_accessed_on': '', 'synthetic_ack': 'on'}
REFERENCE = {'reference_title': 'ارجاع ساختگی', 'reference_url': 'https://example.org/extra',
             'reference_location': 'بخش ساختگی', 'reference_author': '', 'reference_version': '',
             'reference_published_on': '', 'reference_accessed_on': '', 'relation': 'supports',
             'synthetic_ack': 'on'}


@override_settings(STAFF_PORTAL_ENABLED=True,
                   AUTHENTICATION_BACKENDS=['django.contrib.auth.backends.ModelBackend'],
                   SESSION_ENGINE='django.contrib.sessions.backends.db')
class StaffInflightClinicalWriteTests(TransactionTestCase):
    def setUp(self):
        User = get_user_model()
        self.writer = User.objects.create_user('synthetic-inflight-clinical-writer', password='synthetic-only',
                                               is_staff=True)
        self.writer.user_permissions.add(*Permission.objects.filter(content_type__app_label='clinical'))
        self.reviewer = User.objects.create_user('synthetic-inflight-clinical-reviewer', password='synthetic-only',
                                                 is_staff=True)
        self.reviewer.user_permissions.add(*Permission.objects.filter(
            content_type__app_label='clinical', codename__in=['view_clinicaldraft', 'review_clinicaldraft']))
        self.publisher = User.objects.create_user('synthetic-inflight-clinical-publisher', password='synthetic-only',
                                                  is_staff=True)
        self.publisher.user_permissions.add(*Permission.objects.filter(
            content_type__app_label='clinical', codename__in=['view_clinicaldraft', 'publish_clinicaldraft']))
        self.client = Client(enforce_csrf_checks=True)
        self.client.force_login(self.writer)
        self.assertEqual(self.client.get(reverse('staff_clinical_create')).status_code, 200)

    def token(self):
        return self.client.cookies['csrftoken'].value

    def _paused_post(self, path, payload, target, original, change_account, model, *, client=None):
        active_client = client or self.client
        ready, resume = Event(), Event()

        def paused(*args, **kwargs):
            # The view's own permission checks have already passed.
            ready.set()
            if not resume.wait(10):
                raise TimeoutError('Synthetic in-flight clinical write did not resume')
            return original(*args, **kwargs)

        def post_write():
            close_old_connections()
            try:
                return active_client.post(path, payload, HTTP_X_CSRFTOKEN=active_client.cookies['csrftoken'].value)
            finally:
                close_old_connections()

        with patch(target, side_effect=paused):
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(post_write)
                try:
                    self.assertTrue(ready.wait(10), 'Synthetic clinical write did not reach validation')
                    change_account()
                    self.assertFalse(model.objects.exists())
                finally:
                    resume.set()
                return future.result(timeout=20)

    def _invalidate_user(self, account):
        current = get_user_model().objects.get(pk=account.pk)
        current.is_active = False
        current.set_unusable_password()
        current.save(update_fields=['is_active', 'password'])
        get_user_model().objects.filter(pk=account.pk).update(is_active=True)

    def _disable_then_reactivate_user(self, account):
        current = get_user_model().objects.get(pk=account.pk)
        current.is_active = False
        current.save(update_fields=['is_active'])
        get_user_model().objects.filter(pk=account.pk).update(is_active=True)

    def invalidate_and_reactivate(self):
        self._invalidate_user(self.writer)

    def disable_then_reactivate(self):
        self._disable_then_reactivate_user(self.writer)

    def _create_approved_draft(self):
        draft = create_draft(actor=self.writer, data={
            'subject': 'موضوع انتشار هم‌زمان', 'audience': 'patient', 'title': 'عنوان انتشار هم‌زمان',
            'statement': 'متن بالینی ساختگی برای آزمون نوشتن هم‌زمان',
            'interaction_status': ClinicalDraft.INTERACTION_KNOWN,
            'reference_title': 'مرجع هم‌زمان', 'reference_url': 'https://example.org/inflight',
            'reference_location': 'بخش ۱', 'reference_author': '', 'reference_version': '',
            'reference_published_on': None, 'reference_accessed_on': None,
        })
        ev_hash = evidence_state(draft)['fingerprint']
        rev = review_draft(actor=self.reviewer, draft_id=draft.pk, decision='approve',
                           reason='تأیید برای آزمون هم‌زمان', expected_review=0,
                           expected_hash=draft.payload_sha256, expected_evidence_hash=ev_hash)
        return draft, ev_hash, rev

    def _login_client(self, account, get_url):
        client = Client(enforce_csrf_checks=True)
        client.force_login(account)
        self.assertEqual(client.get(get_url).status_code, 200)
        return client

    def test_password_invalidation_before_draft_guard_denies_inflight_create(self):
        path = reverse('staff_clinical_create')
        self.assertEqual(self.client.post(path, dict(DRAFT)).status_code, 403)  # CSRF negative control
        self.assertFalse(ClinicalDraft.objects.exists())
        response = self._paused_post(path, dict(DRAFT), 'clinical.services.validate_data', validate_data,
                                     self.invalidate_and_reactivate, ClinicalDraft)
        self.assertEqual(response.status_code, 403)
        self.assertFalse(ClinicalDraft.objects.exists())
        fresh = self.client.post(path, dict(DRAFT), HTTP_X_CSRFTOKEN=self.token())
        self.assertEqual(fresh.status_code, 302)
        self.assertTrue(fresh['Location'].startswith(reverse('staff_login') + '?'))
        self.assertFalse(ClinicalDraft.objects.exists())

    def test_flag_only_reactivation_before_draft_guard_can_still_allow_inflight_create(self):
        response = self._paused_post(reverse('staff_clinical_create'), dict(DRAFT), 'clinical.services.validate_data',
                                     validate_data, self.disable_then_reactivate, ClinicalDraft)
        draft = ClinicalDraft.objects.get()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response['Location'], reverse('staff_clinical_detail', args=[draft.pk]))
        self.assertEqual(draft.author_id, self.writer.pk)

    def reference_payload(self, draft):
        return {**REFERENCE, 'expected_draft_hash': draft.payload_sha256,
                'expected_evidence_hash': evidence_state(draft)['fingerprint']}

    def test_password_invalidation_before_reference_guard_denies_inflight_create(self):
        self.assertEqual(self.client.post(reverse('staff_clinical_create'), dict(DRAFT),
                                          HTTP_X_CSRFTOKEN=self.token()).status_code, 302)
        draft = ClinicalDraft.objects.get()
        path = reverse('staff_clinical_reference_create', args=[draft.pk])
        payload = self.reference_payload(draft)
        self.assertEqual(self.client.post(path, {k: v for k, v in payload.items() if k != 'synthetic_ack'}).status_code,
                         403)  # CSRF negative control
        self.assertFalse(ClinicalReferenceAssertion.objects.exists())
        response = self._paused_post(path, payload, 'clinical.evidence.validate_reference', validate_reference,
                                     self.invalidate_and_reactivate, ClinicalReferenceAssertion)
        self.assertEqual(response.status_code, 403)
        self.assertFalse(ClinicalReferenceAssertion.objects.exists())
        fresh = self.client.post(path, payload, HTTP_X_CSRFTOKEN=self.token())
        self.assertEqual(fresh.status_code, 302)
        self.assertTrue(fresh['Location'].startswith(reverse('staff_login') + '?'))
        self.assertFalse(ClinicalReferenceAssertion.objects.exists())

    def test_flag_only_reactivation_before_reference_guard_can_still_allow_inflight_create(self):
        self.assertEqual(self.client.post(reverse('staff_clinical_create'), dict(DRAFT),
                                          HTTP_X_CSRFTOKEN=self.token()).status_code, 302)
        draft = ClinicalDraft.objects.get()
        path = reverse('staff_clinical_reference_create', args=[draft.pk])
        response = self._paused_post(path, self.reference_payload(draft), 'clinical.evidence.validate_reference',
                                     validate_reference, self.disable_then_reactivate, ClinicalReferenceAssertion)
        assertion = ClinicalReferenceAssertion.objects.get()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response['Location'], reverse('staff_clinical_detail', args=[draft.pk]))
        self.assertEqual(assertion.recorded_by_id, self.writer.pk)

    def test_password_invalidation_before_publish_guard_denies_inflight_publish(self):
        draft, ev_hash, rev = self._create_approved_draft()
        pub_client = self._login_client(self.publisher, reverse('staff_clinical_detail', args=[draft.pk]))
        path = reverse('staff_clinical_publish', args=[draft.pk])
        payload = {
            'expected_draft_hash': draft.payload_sha256,
            'expected_evidence_hash': ev_hash,
            'expected_review_id': rev.pk,
            'expected_supersedes_id': 0,
            'scope_notice': 'این یادآوری ساختگی برای آزمون انتشار در حین پرواز است.',
            'next_review_due_on': (date.today() + timedelta(days=90)).isoformat(),
            'synthetic_ack': 'on',
        }
        self.assertEqual(pub_client.post(path, payload).status_code, 403)
        response = self._paused_post(
            path, payload, 'clinical.publications.validate_publication_inputs', validate_publication_inputs,
            lambda: self._invalidate_user(self.publisher), ClinicalPublication, client=pub_client,
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(ClinicalPublication.objects.exists())
        fresh = pub_client.post(path, payload, HTTP_X_CSRFTOKEN=pub_client.cookies['csrftoken'].value)
        self.assertEqual(fresh.status_code, 302)
        self.assertTrue(fresh['Location'].startswith(reverse('staff_login') + '?'))

    def test_flag_only_reactivation_before_publish_guard_allows_inflight_staff_clinical_publish(self):
        draft, ev_hash, rev = self._create_approved_draft()
        pub_client = self._login_client(self.publisher, reverse('staff_clinical_detail', args=[draft.pk]))
        path = reverse('staff_clinical_publish', args=[draft.pk])
        payload = {
            'expected_draft_hash': draft.payload_sha256,
            'expected_evidence_hash': ev_hash,
            'expected_review_id': rev.pk,
            'expected_supersedes_id': 0,
            'scope_notice': 'این یادآوری ساختگی برای آزمون انتشار در حین پرواز است.',
            'next_review_due_on': (date.today() + timedelta(days=90)).isoformat(),
            'synthetic_ack': 'on',
        }
        response = self._paused_post(
            path, payload, 'clinical.publications.validate_publication_inputs', validate_publication_inputs,
            lambda: self._disable_then_reactivate_user(self.publisher), ClinicalPublication, client=pub_client,
        )
        pub = ClinicalPublication.objects.get()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response['Location'], reverse('staff_clinical_publication_detail', args=[pub.pk]))

    def test_password_invalidation_before_rereview_guard_denies_inflight_rereview(self):
        draft, ev_hash, rev = self._create_approved_draft()
        pub = publish_draft(
            actor=self.publisher, draft_id=draft.pk, expected_draft_hash=draft.payload_sha256,
            expected_evidence_hash=ev_hash, expected_review_id=rev.pk,
            scope_notice='این نسخه ساختگی برای آزمون بازنگری دوره‌ای است.',
            next_review_due_on=date.today() + timedelta(days=60),
        )
        rev_client = self._login_client(self.reviewer, reverse('staff_clinical_publication_detail', args=[pub.pk]))
        path = reverse('staff_clinical_publication_rereview', args=[pub.pk])
        payload = {
            'expected_publication_hash': pub.publication_sha256,
            'expected_periodic_review_id': 0,
            'decision': 'reaffirmed',
            'next_review_due_on': (date.today() + timedelta(days=120)).isoformat(),
            'reason': 'تداوم اعتبار در بازنگری دوره‌ای آزمایشی تایید شد.',
        }
        self.assertEqual(rev_client.post(path, payload).status_code, 403)
        response = self._paused_post(
            path, payload, 'clinical.publications.validate_periodic_review_inputs', validate_periodic_review_inputs,
            lambda: self._invalidate_user(self.reviewer), ClinicalPeriodicReview, client=rev_client,
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(ClinicalPeriodicReview.objects.exists())
        fresh = rev_client.post(path, payload, HTTP_X_CSRFTOKEN=rev_client.cookies['csrftoken'].value)
        self.assertEqual(fresh.status_code, 302)
        self.assertTrue(fresh['Location'].startswith(reverse('staff_login') + '?'))

    def test_flag_only_reactivation_before_rereview_guard_allows_inflight_staff_clinical_publication_rereview(self):
        draft, ev_hash, rev = self._create_approved_draft()
        pub = publish_draft(
            actor=self.publisher, draft_id=draft.pk, expected_draft_hash=draft.payload_sha256,
            expected_evidence_hash=ev_hash, expected_review_id=rev.pk,
            scope_notice='این نسخه ساختگی برای آزمون بازنگری دوره‌ای است.',
            next_review_due_on=date.today() + timedelta(days=60),
        )
        rev_client = self._login_client(self.reviewer, reverse('staff_clinical_publication_detail', args=[pub.pk]))
        path = reverse('staff_clinical_publication_rereview', args=[pub.pk])
        payload = {
            'expected_publication_hash': pub.publication_sha256,
            'expected_periodic_review_id': 0,
            'decision': 'reaffirmed',
            'next_review_due_on': (date.today() + timedelta(days=120)).isoformat(),
            'reason': 'تداوم اعتبار در بازنگری دوره‌ای آزمایشی تایید شد.',
        }
        response = self._paused_post(
            path, payload, 'clinical.publications.validate_periodic_review_inputs', validate_periodic_review_inputs,
            lambda: self._disable_then_reactivate_user(self.reviewer), ClinicalPeriodicReview, client=rev_client,
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(ClinicalPeriodicReview.objects.count(), 1)

    def test_password_invalidation_before_withdraw_guard_denies_inflight_withdraw(self):
        draft, ev_hash, rev = self._create_approved_draft()
        pub = publish_draft(
            actor=self.publisher, draft_id=draft.pk, expected_draft_hash=draft.payload_sha256,
            expected_evidence_hash=ev_hash, expected_review_id=rev.pk,
            scope_notice='این نسخه ساختگی برای آزمون لغو انتشار در حین پرواز است.',
            next_review_due_on=date.today() + timedelta(days=60),
        )
        pub_client = self._login_client(self.publisher, reverse('staff_clinical_publication_detail', args=[pub.pk]))
        path = reverse('staff_clinical_publication_withdraw', args=[pub.pk])
        payload = {
            'expected_publication_hash': pub.publication_sha256,
            'reason': 'دلیل ساختگی لغو انتشار در آزمون هم‌زمانی.',
            'synthetic_ack': 'on',
        }
        self.assertEqual(pub_client.post(path, payload).status_code, 403)
        response = self._paused_post(
            path, payload, 'clinical.publications.validate_withdrawal_reason', validate_withdrawal_reason,
            lambda: self._invalidate_user(self.publisher), ClinicalPublicationWithdrawal, client=pub_client,
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(ClinicalPublicationWithdrawal.objects.exists())
        fresh = pub_client.post(path, payload, HTTP_X_CSRFTOKEN=pub_client.cookies['csrftoken'].value)
        self.assertEqual(fresh.status_code, 302)
        self.assertTrue(fresh['Location'].startswith(reverse('staff_login') + '?'))

    def test_flag_only_reactivation_before_withdraw_guard_allows_inflight_staff_clinical_publication_withdraw(self):
        draft, ev_hash, rev = self._create_approved_draft()
        pub = publish_draft(
            actor=self.publisher, draft_id=draft.pk, expected_draft_hash=draft.payload_sha256,
            expected_evidence_hash=ev_hash, expected_review_id=rev.pk,
            scope_notice='این نسخه ساختگی برای آزمون لغو انتشار در حین پرواز است.',
            next_review_due_on=date.today() + timedelta(days=60),
        )
        pub_client = self._login_client(self.publisher, reverse('staff_clinical_publication_detail', args=[pub.pk]))
        path = reverse('staff_clinical_publication_withdraw', args=[pub.pk])
        payload = {
            'expected_publication_hash': pub.publication_sha256,
            'reason': 'دلیل ساختگی لغو انتشار در آزمون هم‌زمانی.',
            'synthetic_ack': 'on',
        }
        response = self._paused_post(
            path, payload, 'clinical.publications.validate_withdrawal_reason', validate_withdrawal_reason,
            lambda: self._disable_then_reactivate_user(self.publisher), ClinicalPublicationWithdrawal, client=pub_client,
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(ClinicalPublicationWithdrawal.objects.count(), 1)
