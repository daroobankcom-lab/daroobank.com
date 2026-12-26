"""AI-05 continuation probes (temporary; archived to .ai05work3, not committed):
source/evidence mutation, attestation withdrawal, stale decision, duplicate
promotion, package identity drift — each must be refused at service layer.
"""
from django.db import connection
from django.test import TestCase

from pricing.approvals import ObservationConflict, approve, create_draft, submit_for_review
from pricing.models import PriceCandidate
from pricing.pipeline import promote_accepted_candidate
from pricing.test_pipeline import PipelineFixtureMixin


class MutationProbeTests(PipelineFixtureMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.build_actors()
        cls.package = cls.build_package()

    def _submitted(self, record_id):
        candidate = self.stage_candidate(record_id)
        self.accept(candidate)
        obs = promote_accepted_candidate(candidate_id=candidate.pk, actor=self.author)
        submit_for_review(obs, actor=self.author)
        obs.refresh_from_db()
        return candidate, obs

    def test_evidence_amount_mutation_refused_at_approve(self):
        candidate, obs = self._submitted('probe-evidence')
        PriceCandidate.objects.filter(pk=candidate.pk).update(amount_rial=999999)
        with self.assertRaises(ObservationConflict):
            approve(obs, reviewer=self.reviewer)
        obs.refresh_from_db()
        self.assertEqual(obs.status, 'submitted')

    def test_rights_attestation_withdrawal_refused_at_approve(self):
        candidate, obs = self._submitted('probe-attest')
        PriceCandidate.objects.filter(pk=candidate.pk).update(source_rights_attested=False)
        with self.assertRaises(ObservationConflict):
            approve(obs, reviewer=self.reviewer)

    def test_stale_expected_decision_refused(self):
        candidate, obs = self._submitted('probe-stale')
        latest = obs.decisions.order_by('-pk').values_list('pk', flat=True).first()
        with self.assertRaises(ObservationConflict):
            approve(obs, reviewer=self.reviewer, expected_decision=(latest or 0) + 999)

    def test_duplicate_promotion_refused(self):
        candidate = self.stage_candidate('probe-dup')
        self.accept(candidate)
        first = promote_accepted_candidate(candidate_id=candidate.pk, actor=self.author)
        with self.assertRaises(ObservationConflict):
            promote_accepted_candidate(candidate_id=candidate.pk, actor=self.author)
        self.assertIsNotNone(first.pk)

    def test_deep_nest_still_contained(self):
        candidate, obs = self._submitted('probe-deep')
        with connection.cursor() as cur:
            cur.execute(
                "UPDATE pricing_priceobservation SET anomaly_reasons = %s::jsonb WHERE id = %s",
                ['[' * 10000 + '1' + ']' * 10000, obs.pk])
        self.client.force_login(self.reviewer)
        from django.urls import reverse
        self.assertEqual(self.client.get(reverse('staff_price_observations')).status_code, 200)
        self.assertEqual(
            self.client.get(reverse('staff_price_observation_detail', args=[obs.pk])).status_code, 200)
