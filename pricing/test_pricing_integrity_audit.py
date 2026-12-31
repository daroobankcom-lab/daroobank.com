"""AI-05 pricing integrity audit: HTTP-level authorization, replay/stale safety,
duplicate staging, package-edit refusal, malformed-input atomicity, no automatic
creation/merging, and end-to-end traceability.

Complements (does not duplicate) the existing suites: service-level concurrency
(`test_observation_concurrency`, `test_concurrency`), staging replay integrity
(`test_staging_replay_integrity`), and corrupt-evidence refusal.
"""
import csv
import io
from datetime import datetime, timezone

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from catalog.models import ProductPresentation
from ingestion.receipts import stage_price_with_receipt
from pricing.approvals import (ObservationConflict, approve, publish, reject,
                               submit_for_review, withdraw)
from pricing.importer import FIELDS, ImportValidationError
from pricing.models import PriceCandidate, PriceCandidateReview, PriceObservation, PriceObservationDecision
from pricing.pipeline import promote_accepted_candidate
from pricing.reviews import product_fingerprint, record_preliminary_review

VERIFIED = datetime(2026, 1, 1, tzinfo=timezone.utc)
REASON = 'دلیل آزمایشی کافی برای ممیزی یکپارچگی قیمت است.'


def csv_bytes(rows):
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=FIELDS)
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode('utf-8')


def persian(text):
    return text.translate(str.maketrans('0123456789', '۰۱۲۳۴۵۶۷۸۹'))


class IntegrityFixtureMixin:
    @classmethod
    def build_users(cls):
        User = get_user_model()

        def staff(name, perms):
            user = User.objects.create_user(name, password='synthetic-only-password', is_staff=True)
            if perms:
                user.user_permissions.add(*Permission.objects.filter(
                    content_type__app_label='pricing', codename__in=perms))
            return user

        cls.stager = staff('audit-stager', ['view_pricecandidate', 'add_pricecandidate', 'review_pricecandidate'])
        cls.author = staff('audit-author', ['view_pricecandidate', 'add_pricecandidate', 'review_pricecandidate'])
        cls.reviewer = staff('audit-reviewer', ['view_pricecandidate', 'review_pricecandidate'])
        cls.viewer = staff('audit-viewer', ['view_pricecandidate'])

    @classmethod
    def make_product(cls, tag, irc):
        return ProductPresentation.objects.create(
            name_fa=f'نامداروی{tag}', manufacturer=f'سازنده{tag}', strength=f'قدرت{tag} میلی گرم',
            dosage_form=f'قرص{tag}', package_description=f'بسته{tag} عدد', irc=irc,
            source_name=f'منبع محصول {tag}', source_url=f'https://example.org/product-{tag.lower()}',
            verified_at=VERIFIED, published=True)

    def row_for(self, product, record_id, amount):
        return dict(source_record_id=record_id, irc=persian(product.irc),
                    manufacturer=product.manufacturer, strength=product.strength,
                    dosage_form=product.dosage_form, package_description=product.package_description,
                    amount=str(amount), currency='RIAL', category='retail', unit='package',
                    effective_date='2026-01-02', source_published_date='2026-01-01')

    def stage(self, rows, tag):
        return stage_price_with_receipt(
            io.BytesIO(csv_bytes(rows)), f'منبع قیمت {tag}', f'https://example.org/feed-{tag}',
            actor=self.stager, rights_attested=True)

    def draft(self, product, record_id, amount):
        self.stage([self.row_for(product, record_id, amount)], record_id)
        candidate = PriceCandidate.objects.get(source_record_id=record_id)
        self.assertEqual(candidate.suggested_product_id, product.pk)
        record_preliminary_review(
            candidate_id=candidate.pk, actor=self.reviewer,
            decision=PriceCandidateReview.ACCEPT_SUGGESTION, reason='پذیرش آزمایشی ممیزی یکپارچگی است.',
            expected_review=0, expected_product=product.pk,
            expected_product_hash=product_fingerprint(product))
        return promote_accepted_candidate(candidate_id=candidate.pk, actor=self.author)

    def submitted(self, product, record_id, amount):
        observation = self.draft(product, record_id, amount)
        submit_for_review(observation, actor=self.author)
        observation.refresh_from_db()
        return observation

    def approved(self, product, record_id, amount):
        observation = self.submitted(product, record_id, amount)
        approve(observation, reviewer=self.reviewer)
        observation.refresh_from_db()
        return observation

    def decisions(self, observation):
        return list(observation.decisions.order_by('pk').values_list('action', 'actor_id', flat=False))

    def latest_decision_id(self, observation):
        return (observation.decisions.order_by('-pk').values_list('pk', flat=True).first() or 0)

    def action_url(self, observation):
        return reverse('staff_price_observation_action', args=[observation.pk])


@override_settings(STAFF_PORTAL_ENABLED=True)
class HttpAuthorizationAudit(IntegrityFixtureMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.build_users()
        cls.product = cls.make_product('HA', '710001')

    def test_anonymous_action_post_redirects_and_mutates_nothing(self):
        observation = self.submitted(self.product, 'ha-anon', 110001)
        before = self.decisions(observation)
        response = Client().post(self.action_url(observation), {
            'action': 'approve', 'expected_status': 'submitted',
            'expected_decision': self.latest_decision_id(observation)})
        self.assertEqual(response.status_code, 302)
        self.assertIn('staff/login', response['Location'])
        observation.refresh_from_db()
        self.assertEqual(observation.status, PriceObservation.STATUS_SUBMITTED)
        self.assertEqual(self.decisions(observation), before)

    def test_csrf_missing_token_on_action_post_is_403_and_mutates_nothing(self):
        observation = self.submitted(self.product, 'ha-csrf', 110002)
        before = self.decisions(observation)
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.reviewer)
        response = client.post(self.action_url(observation), {
            'action': 'approve', 'expected_status': 'submitted',
            'expected_decision': self.latest_decision_id(observation)})
        self.assertEqual(response.status_code, 403)
        observation.refresh_from_db()
        self.assertEqual(observation.status, PriceObservation.STATUS_SUBMITTED)
        self.assertEqual(self.decisions(observation), before)

    def test_view_only_account_cannot_decide_via_http(self):
        observation = self.submitted(self.product, 'ha-viewer', 110003)
        before = self.decisions(observation)
        self.client.force_login(self.viewer)
        response = self.client.post(self.action_url(observation), {
            'action': 'approve', 'expected_status': 'submitted',
            'expected_decision': self.latest_decision_id(observation)})
        self.assertEqual(response.status_code, 403)
        observation.refresh_from_db()
        self.assertEqual(observation.status, PriceObservation.STATUS_SUBMITTED)
        self.assertEqual(self.decisions(observation), before)

    def test_revoked_review_permission_blocks_http_publish(self):
        observation = self.approved(self.product, 'ha-revoked', 110004)
        before = self.decisions(observation)
        self.reviewer.user_permissions.remove(*Permission.objects.filter(
            content_type__app_label='pricing', codename='review_pricecandidate'))
        self.client.force_login(self.reviewer)
        response = self.client.post(self.action_url(observation), {
            'action': 'publish', 'expected_status': 'approved',
            'expected_decision': self.latest_decision_id(observation)})
        self.assertEqual(response.status_code, 403)
        observation.refresh_from_db()
        self.assertEqual(observation.status, PriceObservation.STATUS_APPROVED)
        self.assertEqual(self.decisions(observation), before)

    def test_replayed_http_approve_loses_and_records_once(self):
        observation = self.submitted(self.product, 'ha-replay', 110005)
        payload = {'action': 'approve', 'expected_status': 'submitted',
                   'expected_decision': self.latest_decision_id(observation)}
        self.client.force_login(self.reviewer)
        first = self.client.post(self.action_url(observation), payload)
        self.assertEqual(first.status_code, 302)
        observation.refresh_from_db()
        self.assertEqual(observation.status, PriceObservation.STATUS_APPROVED)
        after_first = self.decisions(observation)
        replay = self.client.post(self.action_url(observation), payload)
        self.assertEqual(replay.status_code, 409)
        observation.refresh_from_db()
        self.assertEqual(observation.status, PriceObservation.STATUS_APPROVED)
        self.assertEqual(self.decisions(observation), after_first)
        self.assertEqual([a for a, _ in after_first].count('approve'), 1)


class ServiceIntegrityAudit(IntegrityFixtureMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.build_users()
        cls.product = cls.make_product('SI', '720001')

    def test_repeated_service_decisions_are_refused_without_new_rows(self):
        observation = self.approved(self.product, 'si-repeat', 120001)
        before = self.decisions(observation)
        with self.assertRaises((ObservationConflict, PermissionDenied)):
            approve(observation, reviewer=self.reviewer)
        publish(observation, actor=self.reviewer)
        observation.refresh_from_db()
        after_publish = self.decisions(observation)
        self.assertNotEqual(after_publish, before)
        with self.assertRaises((ObservationConflict, PermissionDenied)):
            publish(observation, actor=self.reviewer)
        with self.assertRaises((ObservationConflict, PermissionDenied)):
            reject(observation, reviewer=self.reviewer, reason=REASON)
        withdraw(observation, actor=self.reviewer, reason=REASON)
        observation.refresh_from_db()
        after_withdraw = self.decisions(observation)
        with self.assertRaises((ObservationConflict, PermissionDenied)):
            withdraw(observation, actor=self.reviewer, reason=REASON)
        observation.refresh_from_db()
        self.assertEqual([a for a, _ in self.decisions(observation)],
                         ['submit', 'approve', 'publish', 'withdraw'])
        self.assertEqual(self.decisions(observation), after_withdraw)
        self.assertEqual(observation.status, PriceObservation.STATUS_WITHDRAWN)

    def test_package_edit_after_submission_blocks_approval(self):
        observation = self.submitted(self.product, 'si-edit1', 120002)
        before = self.decisions(observation)
        ProductPresentation.objects.filter(pk=self.product.pk).update(strength='قدرت ویرایش‌شده')
        with self.assertRaises(ObservationConflict):
            approve(observation, reviewer=self.reviewer)
        observation.refresh_from_db()
        self.assertEqual(observation.status, PriceObservation.STATUS_SUBMITTED)
        self.assertEqual(self.decisions(observation), before)

    def test_package_edit_after_approval_blocks_publication(self):
        observation = self.approved(self.product, 'si-edit2', 120003)
        before = self.decisions(observation)
        ProductPresentation.objects.filter(pk=self.product.pk).update(strength='قدرت ویرایش‌شده')
        with self.assertRaises(ObservationConflict):
            publish(observation, actor=self.reviewer)
        observation.refresh_from_db()
        self.assertEqual(observation.status, PriceObservation.STATUS_APPROVED)
        self.assertIsNone(observation.published_at)
        self.assertEqual(self.decisions(observation), before)

    def test_duplicate_receipt_staging_is_idempotent(self):
        rows = [self.row_for(self.product, 'si-dup', 120004)]
        counts_first, _receipt_first = self.stage(rows, 'si-dup')
        self.assertEqual(counts_first['created'], 1)
        counts_second, _receipt_second = self.stage(rows, 'si-dup')
        self.assertEqual(counts_second['created'], 0)
        self.assertEqual(counts_second['duplicates'], 1)
        self.assertEqual(PriceCandidate.objects.filter(source_record_id='si-dup').count(), 1)

    def test_malformed_csv_is_rejected_atomically(self):
        good = self.row_for(self.product, 'si-good', 120005)
        bad = self.row_for(self.product, 'si-bad', 120006)
        bad['amount'] = 'مبلغ نامعتبر!'
        with self.assertRaises(ImportValidationError):
            self.stage([good, bad], 'si-atomic')
        self.assertFalse(PriceCandidate.objects.filter(
            source_record_id__in=['si-good', 'si-bad']).exists())

    def test_staging_never_creates_or_merges_products(self):
        before_count = ProductPresentation.objects.count()
        before_fields = (self.product.name_fa, self.product.manufacturer, self.product.strength)
        unknown = self.row_for(self.product, 'si-unknown', 120007)
        unknown['irc'] = persian('729999')
        counts, _receipt = self.stage([unknown], 'si-unknown')
        self.assertEqual(counts['unmatched'], 1)
        candidate = PriceCandidate.objects.get(source_record_id='si-unknown')
        self.assertIsNone(candidate.suggested_product_id)
        mismatched = self.row_for(self.product, 'si-mismatch', 120008)
        mismatched['manufacturer'] = 'سازنده متفاوت آزمایشی'
        self.stage([mismatched], 'si-mismatch')
        candidate = PriceCandidate.objects.get(source_record_id='si-mismatch')
        self.assertIsNone(candidate.suggested_product_id)
        self.assertEqual(ProductPresentation.objects.count(), before_count)
        self.product.refresh_from_db()
        self.assertEqual((self.product.name_fa, self.product.manufacturer, self.product.strength),
                         before_fields)

    def test_traceability_chain_from_candidate_to_published_price(self):
        first = self.approved(self.product, 'si-trace-1', 120010)
        publish(first, actor=self.reviewer)
        second_row = self.row_for(self.product, 'si-trace-2', 132000)
        second_row['effective_date'] = '2026-02-02'
        self.stage([second_row], 'si-trace-2')
        candidate2 = PriceCandidate.objects.get(source_record_id='si-trace-2')
        record_preliminary_review(
            candidate_id=candidate2.pk, actor=self.reviewer,
            decision=PriceCandidateReview.ACCEPT_SUGGESTION, reason='پذیرش آزمایشی ممیزی یکپارچگی است.',
            expected_review=0, expected_product=self.product.pk,
            expected_product_hash=product_fingerprint(self.product))
        second = promote_accepted_candidate(candidate_id=candidate2.pk, actor=self.author)
        submit_for_review(second, actor=self.author)
        approve(second, reviewer=self.reviewer)
        second.refresh_from_db()
        self.assertEqual(second.previous_observation_id, first.pk)
        self.assertEqual(second.previous_amount, first.amount_rial)
        self.assertIsNotNone(second.change_percent)
        publish(second, actor=self.reviewer)
        second.refresh_from_db()
        self.assertEqual(second.candidate_id, candidate2.pk)
        self.assertEqual(candidate2.staged_by_id, self.stager.pk)
        self.assertEqual(second.source_record_id, 'si-trace-2')
        self.assertEqual(second.source_name, candidate2.source_name)
        self.assertTrue(second.source_revision)
        self.assertIsNotNone(second.published_at)
        self.assertEqual([(a, actor) for a, actor in self.decisions(second)],
                         [('submit', self.author.pk), ('approve', self.reviewer.pk),
                          ('publish', self.reviewer.pk)])
