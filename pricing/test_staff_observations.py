"""Staff HTTP surface for pending price updates; synthetic data only."""
import io

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase, override_settings
from django.urls import reverse

from catalog.models import ProductPresentation
from ingestion.receipts import stage_price_with_receipt
from pricing.models import PriceCandidate, PriceObservation, PriceObservationDecision
from pricing.pipeline import promote_accepted_candidate
from pricing.reviews import product_fingerprint, record_preliminary_review
from pricing.test_pipeline import PipelineFixtureMixin
from pricing.test_workflow import csv_bytes


@override_settings(STAFF_PORTAL_ENABLED=True)
class StaffObservationTests(PipelineFixtureMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.build_actors()
        cls.package = cls.build_package()
        cls.viewer = get_user_model().objects.create_user(
            'staff-obs-viewer', password='synthetic-only-password', is_staff=True)
        cls.viewer.user_permissions.add(Permission.objects.get(
            content_type__app_label='pricing', codename='view_pricecandidate'))

    def setUp(self):
        self.candidate = self.stage_candidate('http-1')
        record_preliminary_review(
            candidate_id=self.candidate.pk, actor=self.reviewer,
            decision='accept_suggestion', reason='پذیرش صرفاً آزمایشی است.',
            expected_review=0, expected_product=self.package.pk,
            expected_product_hash=product_fingerprint(self.package))
        self.observation = promote_accepted_candidate(
            candidate_id=self.candidate.pk, actor=self.author)

    def action(self, action, *, status, reason=''):
        return self.client.post(reverse('staff_price_observation_action', args=[self.observation.pk]), {
            'action': action, 'expected_status': status, 'reason': reason,
        })

    def test_anonymous_and_viewer_access(self):
        self.assertEqual(self.client.get(reverse('staff_price_observations')).status_code, 302)
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get(reverse('staff_price_observations')).status_code, 200)
        self.assertEqual(self.client.get(
            reverse('staff_price_observation_detail', args=[self.observation.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse('staff_price_observations'), {'status': 'bogus'}).status_code, 400)
        # A viewer passes the gate but holds no review permission, so a
        # well-formed approve attempt is denied by the service.
        self.assertEqual(self.client.post(
            reverse('staff_price_observation_action', args=[self.observation.pk]),
            {'action': 'approve', 'expected_status': 'draft', 'reason': ''}).status_code, 403)

    def test_queue_shows_pending_and_rejected_matches(self):
        rejected = self.stage_candidate('http-2')
        record_preliminary_review(
            candidate_id=rejected.pk, actor=self.reviewer, decision='reject',
            reason='تطبیق رد شد و مستند است.', expected_review=0,
            expected_product=0, expected_product_hash='')
        unmatched = self.stage_candidate('http-3', irc='۰۰۰۰۹۹۹')
        self.client.force_login(self.reviewer)
        response = self.client.get(reverse('staff_price_observations'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, str(self.observation.pk))
        self.assertContains(response, 'تطبیق‌های ردشده')
        self.assertContains(response, str(rejected.pk))
        self.assertContains(response, 'بدون تطبیق یکتا')
        pending = self.client.get(reverse('staff_price_observations'), {'status': 'pending'})
        self.assertContains(pending, str(self.observation.pk))

    def test_full_decision_flow_through_http(self):
        self.client.force_login(self.author)
        self.assertEqual(self.action('submit', status='draft').status_code, 302)
        # Author cannot approve their own observation.
        self.assertEqual(self.action('approve', status='submitted').status_code, 403)
        self.client.force_login(self.reviewer)
        self.assertEqual(self.action('approve', status='submitted').status_code, 302)
        self.assertEqual(self.action('publish', status='approved').status_code, 302)
        self.observation.refresh_from_db()
        self.assertEqual(self.observation.status, PriceObservation.STATUS_PUBLISHED)
        self.assertEqual(PriceObservationDecision.objects.filter(
            observation_id=self.observation.pk).count(), 3)

    def test_reject_returns_to_draft_through_http(self):
        self.client.force_login(self.author)
        self.action('submit', status='draft')
        self.client.force_login(self.reviewer)
        self.assertEqual(self.action('reject', status='submitted',
                                     reason='مستندات منبع کافی نیست و باید اصلاح شود.').status_code, 302)
        self.observation.refresh_from_db()
        self.assertEqual(self.observation.status, PriceObservation.STATUS_DRAFT)

    def test_stale_expected_status_conflicts_without_a_decision(self):
        self.client.force_login(self.author)
        response = self.action('submit', status='submitted')
        self.assertEqual(response.status_code, 409)
        self.assertEqual(PriceObservationDecision.objects.count(), 0)

    def test_promote_route_requires_add_permission_and_is_idempotent(self):
        candidate = self.stage_candidate('http-4')
        record_preliminary_review(
            candidate_id=candidate.pk, actor=self.reviewer,
            decision='accept_suggestion', reason='پذیرش صرفاً آزمایشی است.',
            expected_review=0, expected_product=self.package.pk,
            expected_product_hash=product_fingerprint(self.package))
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.post(
            reverse('staff_price_promote', args=[candidate.pk])).status_code, 403)
        self.client.force_login(self.author)
        response = self.client.post(reverse('staff_price_promote', args=[candidate.pk]),
                                    {'intent': 'promote'})
        self.assertEqual(response.status_code, 302)
        first = PriceObservation.objects.get(candidate_id=candidate.pk)
        self.assertTrue(response['Location'].endswith(
            reverse('staff_price_observation_detail', args=[first.pk])))
        again = self.client.post(reverse('staff_price_promote', args=[candidate.pk]),
                                 {'intent': 'promote'})
        self.assertEqual(again.status_code, 302)
        self.assertEqual(PriceObservation.objects.filter(candidate_id=candidate.pk).count(), 1)
