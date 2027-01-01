"""Synthetic regression coverage for fresh price-observation review cycles."""
import hashlib
import io
import json

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from pricing.approvals import (ObservationConflict, approve, publish, re_review,
                               submit_for_review)
from pricing.importer import parse_csv, suggest_product
from pricing.models import PriceCandidate, PriceObservation, PriceObservationDecision
from pricing.reviews import product_fingerprint
from pricing.test_pipeline import PipelineFixtureMixin
from pricing.test_workflow import csv_bytes
from daroobank.review_content_bounds import MAX_REVIEW_JSON_TEXT_LENGTH, MAX_REVIEW_REASON_LENGTH


class FreshReviewTests(PipelineFixtureMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.build_actors()
        cls.package = cls.build_package()
        User = get_user_model()
        cls.fresh_reviewer = User.objects.create_user(
            'fresh-reviewer', password='synthetic-only-password', is_staff=True)
        cls.fresh_reviewer.user_permissions.add(*Permission.objects.filter(
            content_type__app_label='pricing',
            codename__in=['view_pricecandidate', 'review_pricecandidate']))

    def approved_observation(self, record_id):
        return self.approved(self.stage_candidate(record_id), reviewer=self.reviewer)

    def latest(self, observation):
        observation.refresh_from_db()
        return observation.decisions.order_by('-pk').first()

    def history(self, observation):
        return list(observation.decisions.order_by('pk').values_list(
            'pk', 'actor_id', 'action', 'reason', 'created_at', 'review_snapshot'))

    def rewrite_evidence(self, candidate, **changes):
        """Make a coherent synthetic source revision, including derived fields."""
        row = dict(candidate.source_fields)
        row.update(changes)
        parsed, currency, amount, effective, published = parse_csv(
            io.BytesIO(csv_bytes([row])))[0]
        payload = json.dumps({'source_name': candidate.source_name, 'fields': row},
                             sort_keys=True, ensure_ascii=False, separators=(',', ':'))
        digest = hashlib.sha256(payload.encode('utf-8')).hexdigest()
        status, product = suggest_product(row)
        PriceCandidate.objects.filter(pk=candidate.pk).update(
            source_fields=row, original_amount=row['amount'], original_currency=currency,
            amount_rial=amount, price_category=row['category'], unit=row['unit'],
            effective_date=effective, source_published_date=published,
            payload_sha256=digest, match_status=status, suggested_product=product)
        candidate.refresh_from_db()
        return candidate

    def test_normal_fresh_cycle_requires_new_approval_and_preserves_old_approval(self):
        observation = self.approved_observation('fresh-normal')
        original = observation.decisions.get(action='approve')
        original_history = self.history(observation)
        request = re_review(observation, reviewer=self.fresh_reviewer, reason='خ')
        self.assertEqual(observation.status, PriceObservation.STATUS_SUBMITTED)
        self.assertEqual(observation.review_cycle, 2)
        self.assertTrue(observation.re_review_required)
        self.assertIsNone(observation.verified_at)
        request_row = self.latest(observation)
        self.assertEqual(request_row.actor_id, self.fresh_reviewer.pk)
        with self.assertRaises(ObservationConflict):
            publish(observation, actor=self.fresh_reviewer)
        fresh = approve(observation, reviewer=self.fresh_reviewer,
                        reason='تأیید تازه با شواهد فعلی')
        self.assertEqual(fresh.status, PriceObservation.STATUS_APPROVED)
        self.assertFalse(fresh.re_review_required)
        new_approval = fresh.decisions.get(action='approve', actor=self.fresh_reviewer)
        self.assertEqual(new_approval.review_cycle, 2)
        self.assertEqual(new_approval.previous_decision_id, request_row.pk)
        self.assertEqual(original.actor_id, self.reviewer.pk)
        self.assertEqual(original.reason, '')
        self.assertEqual(original.created_at, original_history[1][4])
        publish(fresh, actor=self.fresh_reviewer)
        self.assertEqual(fresh.status, PriceObservation.STATUS_PUBLISHED)
        self.assertEqual(fresh.decisions.filter(action='publish').count(), 1)

    def test_inactive_original_approver_cannot_use_old_approval(self):
        observation = self.approved_observation('fresh-inactive')
        get_user_model().objects.filter(pk=self.reviewer.pk).update(is_active=False)
        inactive = get_user_model().objects.get(pk=self.reviewer.pk)
        with self.assertRaises(PermissionDenied):
            publish(observation, actor=inactive)
        observation.refresh_from_db()
        self.assertEqual(observation.status, PriceObservation.STATUS_APPROVED)
        self.assertFalse(observation.decisions.filter(action='publish').exists())
        re_review(observation, reviewer=self.fresh_reviewer, reason='حساب قبلی غیرفعال است')
        approve(observation, reviewer=self.fresh_reviewer)
        publish(observation, actor=self.fresh_reviewer)
        self.assertEqual(observation.status, PriceObservation.STATUS_PUBLISHED)

    def test_revoked_original_approver_cannot_use_old_approval(self):
        observation = self.approved_observation('fresh-revoked')
        self.reviewer.user_permissions.remove(*Permission.objects.filter(
            content_type__app_label='pricing', codename='review_pricecandidate'))
        revoked = get_user_model().objects.get(pk=self.reviewer.pk)
        with self.assertRaises(PermissionDenied):
            publish(observation, actor=revoked)
        observation.refresh_from_db()
        self.assertEqual(observation.status, PriceObservation.STATUS_APPROVED)
        re_review(observation, reviewer=self.fresh_reviewer, reason='مجوز مرورگر قبلی لغو شده است')
        approve(observation, reviewer=self.fresh_reviewer)
        publish(observation, actor=self.fresh_reviewer)
        self.assertEqual(observation.status, PriceObservation.STATUS_PUBLISHED)

    def test_medicine_and_irc_identity_change_invalidates_old_approval(self):
        for field, value in (('irc', '0000999'), ('manufacturer', 'سازنده دیگر'),
                             ('strength', '999 میلی گرم'), ('dosage_form', 'کپسول')):
            with self.subTest(field=field):
                observation = self.approved_observation('identity-' + field)
                ProductPresentation = self.package.__class__
                ProductPresentation.objects.filter(pk=self.package.pk).update(**{field: value})
                with self.assertRaises(ObservationConflict):
                    publish(observation, actor=self.reviewer)
                observation.refresh_from_db()
                self.assertEqual(observation.status, PriceObservation.STATUS_APPROVED)
                re_review(observation, reviewer=self.fresh_reviewer,
                          reason='شناسه دارویی یا بسته‌بندی تغییر کرده است')
                with self.assertRaises(ObservationConflict):
                    approve(observation, reviewer=self.fresh_reviewer)
                ProductPresentation.objects.filter(pk=self.package.pk).update(
                    **{field: getattr(self.package, field)})
                approve(observation, reviewer=self.fresh_reviewer)
                self.assertEqual(observation.status, PriceObservation.STATUS_APPROVED)
                # Each subtest starts with a clean package and a new observation.
                PriceObservation.objects.filter(pk=observation.pk).update(status='draft')

    def test_package_identity_change_invalidates_old_approval(self):
        observation = self.approved_observation('package-identity')
        self.package.__class__.objects.filter(pk=self.package.pk).update(
            package_description='20 عدد')
        with self.assertRaises(ObservationConflict):
            publish(observation, actor=self.reviewer)
        re_review(observation, reviewer=self.fresh_reviewer,
                  reason='بسته‌بندی منبع با تأیید قبلی متفاوت است')
        with self.assertRaises(ObservationConflict):
            approve(observation, reviewer=self.fresh_reviewer)
        self.package.__class__.objects.filter(pk=self.package.pk).update(
            package_description=self.package.package_description)
        approve(observation, reviewer=self.fresh_reviewer)
        self.assertEqual(observation.status, PriceObservation.STATUS_APPROVED)

    def test_changed_evidence_is_validated_not_reused(self):
        observation = self.approved_observation('evidence-change')
        candidate = observation.candidate
        old_revision = observation.source_revision
        self.rewrite_evidence(candidate, amount='200')
        re_review(observation, reviewer=self.fresh_reviewer,
                  reason='مقدار منبع پس از تأیید تغییر کرده است')
        fresh = approve(observation, reviewer=self.fresh_reviewer)
        self.assertNotEqual(fresh.source_revision, old_revision)
        self.assertEqual(fresh.amount_rial, candidate.amount_rial)
        self.assertEqual(fresh.decisions.filter(action='approve').count(), 2)
        publish(fresh, actor=self.fresh_reviewer)
        self.assertEqual(fresh.status, PriceObservation.STATUS_PUBLISHED)

    def test_tampered_evidence_cannot_be_approved_from_old_snapshot(self):
        observation = self.approved_observation('evidence-tampered')
        PriceCandidate.objects.filter(pk=observation.candidate_id).update(amount_rial=999999)
        re_review(observation, reviewer=self.fresh_reviewer, reason='شواهد تغییر کرده‌اند')
        with self.assertRaises(ObservationConflict):
            approve(observation, reviewer=self.fresh_reviewer)
        observation.refresh_from_db()
        self.assertEqual(observation.status, PriceObservation.STATUS_SUBMITTED)
        self.assertEqual(observation.decisions.filter(action='approve').count(), 1)

    def test_history_is_append_only_and_links_cycles_and_actor_timestamp(self):
        observation = self.approved_observation('history-cycle')
        before = self.history(observation)
        original = observation.decisions.get(action='approve')
        request = re_review(observation, reviewer=self.fresh_reviewer,
                            reason='بازبینی مستقل برای مستندات')
        request_row = self.latest(observation)
        self.assertEqual(request_row.previous_decision_id, original.pk)
        self.assertTrue(request_row.re_review_request)
        self.assertIn('independent_re_review_requested', request_row.re_review_reasons)
        self.assertEqual(request_row.actor_id, self.fresh_reviewer.pk)
        self.assertIsNotNone(request_row.created_at)
        approve(observation, reviewer=self.fresh_reviewer)
        after = self.history(observation)
        self.assertEqual(after[:len(before)], before)
        self.assertEqual(len(after), len(before) + 2)
        self.assertEqual(after[-1][1], self.fresh_reviewer.pk)
        with self.assertRaises(ValidationError):
            original.save()
        with self.assertRaises(ValidationError):
            original.delete()

    def test_stale_approval_is_blocked_after_re_review_starts(self):
        observation = self.approved_observation('stale-approval')
        old_approval = observation.decisions.get(action='approve')
        re_review(observation, reviewer=self.fresh_reviewer, reason='دوره تازه آغاز شد')
        with self.assertRaises(ObservationConflict):
            approve(observation, reviewer=self.fresh_reviewer,
                    expected_decision=old_approval.pk)
        observation.refresh_from_db()
        self.assertEqual(observation.status, PriceObservation.STATUS_SUBMITTED)
        self.assertEqual(observation.decisions.filter(action='approve').count(), 1)

    def test_publication_retry_is_safe_and_does_not_duplicate_history(self):
        observation = self.approved_observation('publication-retry')
        # The original approver remains the only publisher until a fresh cycle.
        publish(observation, actor=self.reviewer)
        seen = self.latest(observation).pk
        before = self.history(observation)
        with self.assertRaises(ObservationConflict):
            publish(observation, actor=self.reviewer, expected_decision=seen)
        self.assertEqual(self.history(observation), before)
        self.assertEqual(observation.decisions.filter(action='publish').count(), 1)

    def test_flagged_publication_rejects_empty_whitespace_and_invisible_reasons(self):
        observation = self.approved_observation('flagged-reasons')
        PriceObservation.objects.filter(pk=observation.pk).update(
            anomaly_flagged=True, anomaly_reasons=['currency_change'])
        observation.refresh_from_db()
        before = self.history(observation)
        for reason in ('', '   ', '\t\n', '\u200c', '\u200b \u2060', '\u202e\u00ad'):
            with self.subTest(reason=ascii(reason)):
                with self.assertRaises(ObservationConflict):
                    publish(observation, actor=self.reviewer, reason=reason)
                self.assertEqual(self.history(observation), before)
        publish(observation, actor=self.reviewer, reason='خ')
        self.assertEqual(observation.status, PriceObservation.STATUS_PUBLISHED)
        self.assertEqual(observation.decisions.filter(action='publish').last().reason, 'خ')

    def test_re_review_reason_has_no_invented_minimum_length(self):
        observation = self.approved_observation('short-reason')
        for reason in ('', ' ', '\u200c\u200b'):
            with self.subTest(reason=ascii(reason)):
                with self.assertRaises(ObservationConflict):
                    re_review(observation, reviewer=self.fresh_reviewer, reason=reason)
        re_review(observation, reviewer=self.fresh_reviewer, reason='خ')
        self.assertEqual(self.latest(observation).reason, 'خ')

    def test_anomaly_threshold_remains_disabled(self):
        self.assertIsNone(settings.PRICE_ANOMALY_THRESHOLD)

    def test_http_re_review_uses_separate_form_and_existing_action_route(self):
        observation = self.approved_observation('http-re-review')
        self.client.force_login(self.fresh_reviewer)
        url = reverse('staff_price_observation_action', args=[observation.pk])
        payload = {'intent': 're_review', 'expected_status': 'approved',
                   'expected_decision': self.latest(observation).pk, 'reason': 'خ'}
        response = self.client.post(url, payload)
        self.assertEqual(response.status_code, 302)
        observation.refresh_from_db()
        self.assertTrue(observation.re_review_required)
        self.assertEqual(observation.decisions.order_by('-pk').first().actor_id,
                         self.fresh_reviewer.pk)

    def test_http_re_review_rejects_invisible_reason_without_decision(self):
        observation = self.approved_observation('http-invalid-reason')
        self.client.force_login(self.fresh_reviewer)
        before = self.history(observation)
        response = self.client.post(
            reverse('staff_price_observation_action', args=[observation.pk]),
            {'intent': 're_review', 'expected_status': 'approved',
             'expected_decision': self.latest(observation).pk, 'reason': '\u200c'})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.history(observation), before)

    def observation_history(self, observation):
        self.client.force_login(self.fresh_reviewer)
        return self.client.get(reverse('staff_price_observation_detail', args=[observation.pk]))

    def test_observation_history_does_not_transfer_or_render_oversized_snapshot(self):
        observation = self.approved_observation('bounded-observation-history')
        decision = observation.decisions.order_by('-pk').first()
        PriceObservationDecision.objects.filter(pk=decision.pk).update(
            review_snapshot={'private-canary': 'آ' * 100_000},
            reason='private-reason-canary' + 'ر' * 100_000)
        with CaptureQueriesContext(connection) as queries:
            response = self.observation_history(observation)
        self.assertEqual(response.status_code, 200)
        row = next(item for item in response.context['decisions'] if item.pk == decision.pk)
        self.assertEqual(row.technical_status, 'oversized')
        self.assertIsNone(row.review_snapshot)
        self.assertIsNone(row.reason)
        self.assertEqual(row.get_deferred_fields(), set())
        self.assertNotContains(response, 'private-canary')
        self.assertNotContains(response, 'private-reason-canary')
        decision_queries = [query for query in queries
                            if 'FROM "pricing_priceobservationdecision"' in query['sql']]
        self.assertTrue(decision_queries)
        for query in decision_queries:
            selected = query['sql'].split(' FROM ', 1)[0].lower()
            self.assertNotRegex(
                selected,
                r'(?:^select |, )"pricing_priceobservationdecision"\."(?:reason|review_snapshot)"(?:,|$)')

    def test_observation_history_malformed_snapshot_is_invalid_without_echo(self):
        observation = self.approved_observation('malformed-observation-history')
        decision = observation.decisions.order_by('-pk').first()
        payloads = (
            'null', '[]', '"private-canary"',
            '{"private-canary": ' + '9' * 5000 + '}',
            '{"private-canary": ' + '[' * 1200 + '0' + ']' * 1200 + '}',
        )
        for payload in payloads:
            with self.subTest(payload_length=len(payload)):
                with connection.cursor() as cursor:
                    cursor.execute(
                        'UPDATE pricing_priceobservationdecision '
                        'SET review_snapshot = %s::jsonb WHERE id = %s', [payload, decision.pk])
                response = self.observation_history(observation)
                self.assertEqual(response.status_code, 200)
                row = next(item for item in response.context['decisions'] if item.pk == decision.pk)
                self.assertEqual(row.technical_status, 'invalid_record')
                self.assertIsNone(row.review_snapshot)
                self.assertEqual(row.get_deferred_fields(), set())
                self.assertNotContains(response, 'private-canary')

    def test_observation_history_snapshot_and_reason_exact_boundaries(self):
        observation = self.approved_observation('bounded-observation-thresholds')
        decision = observation.decisions.order_by('-pk').first()
        for size in (MAX_REVIEW_JSON_TEXT_LENGTH, MAX_REVIEW_JSON_TEXT_LENGTH + 1):
            with self.subTest(snapshot_length=size):
                payload = {'x': 'آ' * (size - len('{"x": ""}'))}
                PriceObservationDecision.objects.filter(pk=decision.pk).update(
                    review_snapshot=payload, reason='')
                response = self.observation_history(observation)
                row = next(item for item in response.context['decisions'] if item.pk == decision.pk)
                self.assertEqual(row.technical_status,
                                 'consistent' if size == MAX_REVIEW_JSON_TEXT_LENGTH else 'oversized')
        for size in (MAX_REVIEW_REASON_LENGTH, MAX_REVIEW_REASON_LENGTH + 1):
            with self.subTest(reason_length=size):
                PriceObservationDecision.objects.filter(pk=decision.pk).update(
                    review_snapshot={}, reason='ر' * size)
                response = self.observation_history(observation)
                row = next(item for item in response.context['decisions'] if item.pk == decision.pk)
                self.assertEqual(row.technical_status,
                                 'consistent' if size == MAX_REVIEW_REASON_LENGTH else 'oversized')
