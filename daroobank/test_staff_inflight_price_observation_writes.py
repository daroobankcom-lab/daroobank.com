"""In-flight price-observation writes; synthetic evidence, not revocation.

Park a valid POST inside the service call, change the account behind its
back, then resume: the recheck inside the locked transition must deny
the write. This records the partial mitigation in ``pricing.approvals``,
not durable revocation (ADR 0191).
"""
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.db import close_old_connections
from django.test import Client, TransactionTestCase, override_settings
from django.urls import reverse

from pricing.models import PriceCandidate, PriceObservation, PriceObservationDecision
from pricing.pipeline import promote_accepted_candidate
from pricing.reviews import product_fingerprint, record_preliminary_review
from pricing.test_pipeline import PipelineFixtureMixin, latest_decision


@override_settings(STAFF_PORTAL_ENABLED=True,
                   AUTHENTICATION_BACKENDS=['django.contrib.auth.backends.ModelBackend'],
                   SESSION_ENGINE='django.contrib.sessions.backends.db')
class StaffInflightPriceObservationWriteTests(PipelineFixtureMixin, TransactionTestCase):
    def setUp(self):
        self.build_actors()
        self.package = self.build_package()
        self.candidate = self.stage_candidate('inflight-1')
        record_preliminary_review(
            candidate_id=self.candidate.pk, actor=self.reviewer,
            decision='accept_suggestion', reason='پذیرش صرفاً آزمایشی است.',
            expected_review=0, expected_product=self.package.pk,
            expected_product_hash=product_fingerprint(self.package))
        self.observation = promote_accepted_candidate(
            candidate_id=self.candidate.pk, actor=self.author)

    def invalidate_and_reactivate(self, actor):
        current = get_user_model().objects.get(pk=actor.pk)
        current.is_active = False
        current.set_unusable_password()
        current.save(update_fields=['is_active', 'password'])
        get_user_model().objects.filter(pk=actor.pk).update(is_active=True)

    def paused_post(self, client, path, payload, target, original, actor):
        ready, resume = Event(), Event()

        def paused(*args, **kwargs):
            ready.set()
            if not resume.wait(10):
                raise TimeoutError('Synthetic in-flight write did not resume')
            return original(*args, **kwargs)

        def post():
            close_old_connections()
            try:
                return client.post(path, payload, HTTP_X_CSRFTOKEN=client.cookies['csrftoken'].value)
            finally:
                close_old_connections()

        with patch(target, side_effect=paused):
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(post)
                try:
                    self.assertTrue(ready.wait(10), 'Write did not reach the service')
                    self.invalidate_and_reactivate(actor)
                finally:
                    resume.set()
                return future.result(timeout=20)

    def test_password_invalidation_before_approve_denies_inflight_approve(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.reviewer)
        self.assertEqual(client.get(
            reverse('staff_price_observation_detail', args=[self.observation.pk])).status_code, 200)
        # Move the observation into the state approve acts on, directly.
        PriceObservation.objects.filter(pk=self.observation.pk).update(status='submitted')
        self.observation.refresh_from_db()
        response = self.paused_post(
            client, reverse('staff_price_observation_action', args=[self.observation.pk]),
            {'action': 'approve', 'expected_status': 'submitted', 'reason': '',
             'expected_decision': latest_decision(self.observation.pk)},
            'pricing.staff_views.approve', __import__('pricing.approvals', fromlist=['approve']).approve,
            self.reviewer)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(PriceObservationDecision.objects.filter(
            action=PriceObservationDecision.APPROVE).count(), 0)

    def test_password_invalidation_before_publish_denies_inflight_publish(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.reviewer)
        self.assertEqual(client.get(
            reverse('staff_price_observation_detail', args=[self.observation.pk])).status_code, 200)
        # Move the observation into the state publish acts on, directly, and
        # record an approval by this reviewer so only the recheck can stop it.
        from django.utils import timezone
        PriceObservation.objects.filter(pk=self.observation.pk).update(
            status='approved', verified_at=timezone.now())
        self.observation.refresh_from_db()
        PriceObservationDecision.objects.create(
            observation=self.observation, actor=self.reviewer,
            action=PriceObservationDecision.APPROVE)
        response = self.paused_post(
            client, reverse('staff_price_observation_action', args=[self.observation.pk]),
            {'action': 'publish', 'expected_status': 'approved', 'reason': '',
             'expected_decision': latest_decision(self.observation.pk)},
            'pricing.staff_views.publish', __import__('pricing.approvals', fromlist=['publish']).publish,
            self.reviewer)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(PriceObservationDecision.objects.filter(
            action=PriceObservationDecision.PUBLISH).count(), 0)

    def test_password_invalidation_before_promote_denies_inflight_promote(self):
        candidate = self.stage_candidate('inflight-2')
        record_preliminary_review(
            candidate_id=candidate.pk, actor=self.reviewer,
            decision='accept_suggestion', reason='پذیرش صرفاً آزمایشی است.',
            expected_review=0, expected_product=self.package.pk,
            expected_product_hash=product_fingerprint(self.package))
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.author)
        self.assertEqual(client.get(reverse('staff_price_detail', args=[candidate.pk])).status_code, 200)
        response = self.paused_post(
            client, reverse('staff_price_promote', args=[candidate.pk]),
            {'intent': 'promote'}, 'pricing.staff_views.promote_accepted_candidate',
            promote_accepted_candidate, self.author)
        self.assertEqual(response.status_code, 403)
        self.assertFalse(PriceObservation.objects.filter(candidate_id=candidate.pk).exists())
