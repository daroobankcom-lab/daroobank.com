"""Withdrawal of a published price observation (AI-05 Stage-A completion).

A published observation can be withdrawn by a reviewer who is not its
author: the status leaves STATUS_PUBLISHED (so the public listing stops
showing it), an append-only withdraw decision with a real reason is
recorded, and the publication timestamps stay for the audit trail.
"""
from datetime import datetime, timezone

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied
from django.test import TestCase, override_settings
from django.urls import reverse

from catalog.models import ProductPresentation
from pricing.approvals import ObservationConflict, approve, publish, submit_for_review, withdraw
from pricing.models import PriceObservation, PriceObservationDecision
from pricing.pipeline import promote_accepted_candidate
from pricing.reviews import product_fingerprint, record_preliminary_review
from pricing.test_pipeline import PipelineFixtureMixin, latest_decision

REASON = 'قیمت منتشرشده نادرست است و باید از نمایش عمومی حذف شود.'


@override_settings(STAFF_PORTAL_ENABLED=True)
class WithdrawalTests(PipelineFixtureMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.build_actors()
        cls.package = cls.build_package()
        ProductPresentation.objects.filter(pk=cls.package.pk).update(
            published=True, verified_at=datetime(2026, 1, 1, tzinfo=timezone.utc))
        cls.package.refresh_from_db()
        cls.viewer = get_user_model().objects.create_user(
            'withdraw-viewer', password='synthetic-only-password', is_staff=True)
        cls.viewer.user_permissions.add(Permission.objects.get(
            content_type__app_label='pricing', codename='view_pricecandidate'))

    def setUp(self):
        candidate = self.stage_candidate('withdraw-1')
        record_preliminary_review(
            candidate_id=candidate.pk, actor=self.reviewer,
            decision='accept_suggestion', reason='پذیرش صرفاً آزمایشی است.',
            expected_review=0, expected_product=self.package.pk,
            expected_product_hash=product_fingerprint(self.package))
        self.observation = promote_accepted_candidate(
            candidate_id=candidate.pk, actor=self.author)

    def _published(self):
        submit_for_review(self.observation, actor=self.author)
        approve(self.observation, reviewer=self.reviewer)
        publish(self.observation, actor=self.reviewer)
        self.observation.refresh_from_db()
        return self.observation

    def test_withdrawal_hides_from_public_and_records_decision(self):
        obs = self._published()
        page = self.client.get(reverse('prices')).content.decode()
        self.assertIn(obs.package.name_fa, page)
        result = withdraw(obs, actor=self.reviewer, reason=REASON)
        self.assertEqual(result.status, PriceObservation.STATUS_WITHDRAWN)
        decision = obs.decisions.order_by('-pk').first()
        self.assertEqual(decision.action, PriceObservationDecision.WITHDRAW)
        self.assertEqual(decision.reason, REASON)
        self.assertIsNotNone(obs.published_at)
        page = self.client.get(reverse('prices')).content.decode()
        self.assertNotIn(obs.source_record_id, page)

    def test_withdrawal_requires_a_real_reason(self):
        obs = self._published()
        with self.assertRaises(ObservationConflict):
            withdraw(obs, actor=self.reviewer, reason='کوتاه')
        with self.assertRaises(ObservationConflict):
            withdraw(obs, actor=self.reviewer, reason='   ')
        obs.refresh_from_db()
        self.assertEqual(obs.status, PriceObservation.STATUS_PUBLISHED)

    def test_only_published_can_be_withdrawn(self):
        submit_for_review(self.observation, actor=self.author)
        with self.assertRaises(ObservationConflict):
            withdraw(self.observation, actor=self.reviewer, reason=REASON)

    def test_author_and_viewer_cannot_withdraw(self):
        obs = self._published()
        with self.assertRaises(PermissionDenied):
            withdraw(obs, actor=self.author, reason=REASON)
        with self.assertRaises(PermissionDenied):
            withdraw(obs, actor=self.viewer, reason=REASON)
        obs.refresh_from_db()
        self.assertEqual(obs.status, PriceObservation.STATUS_PUBLISHED)

    def test_stale_decision_token_is_refused(self):
        obs = self._published()
        with self.assertRaises(ObservationConflict):
            withdraw(obs, actor=self.reviewer, reason=REASON, expected_decision=0)
        obs.refresh_from_db()
        self.assertEqual(obs.status, PriceObservation.STATUS_PUBLISHED)

    def test_http_withdraw_action(self):
        obs = self._published()
        self.client.force_login(self.reviewer)
        response = self.client.post(
            reverse('staff_price_observation_action', args=[obs.pk]), {
                'action': 'withdraw', 'expected_status': obs.status,
                'reason': REASON, 'expected_decision': latest_decision(obs.pk)})
        self.assertEqual(response.status_code, 302)
        obs.refresh_from_db()
        self.assertEqual(obs.status, PriceObservation.STATUS_WITHDRAWN)
        detail = self.client.get(
            reverse('staff_price_observation_detail', args=[obs.pk])).content.decode()
        self.assertIn('لغوشده از انتشار', detail)
        self.assertIn('لغو انتشار', detail)
