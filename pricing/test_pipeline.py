"""Price-update pipeline: promotion, anomaly detection, history, rollback.

Synthetic data only. A price may move from staged candidate to draft only
through an accepted preliminary review, approval never rewrites a previous
observation, and a failed step leaves the observation where it was.
"""
import io
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied
from django.test import TestCase, override_settings

from catalog.irc_guard import acknowledging_duplicates
from catalog.models import ProductPresentation
from ingestion.receipts import stage_price_with_receipt
from pricing.approvals import (ObservationConflict, approve, create_draft,
                               publish, reject, submit_for_review)
from pricing.importer import FIELDS
from pricing.models import (PriceCandidate, PriceCandidateReview,
                            PriceObservation, PriceObservationDecision)
from pricing.pipeline import (accepted_awaiting_draft, pending_price_updates,
                              promote_accepted_candidate,
                              rejected_matches, run_authorized_price_import)
from pricing.reviews import product_fingerprint, record_preliminary_review
from pricing.test_workflow import csv_bytes


BASE_ROW = dict(irc='۰۰۰۰۱۲۳', manufacturer='شركت فرضی', strength='5 میلی گرم',
                dosage_form='قرص', package_description='10 عدد', currency='TOMAN',
                category='retail', unit='package')


def latest_decision(observation_id):
    """The hidden value a freshly opened observation page carries."""
    return (PriceObservationDecision.objects.filter(observation_id=observation_id)
            .order_by('-pk').values_list('pk', flat=True).first() or 0)


class PipelineFixtureMixin:
    @classmethod
    def build_actors(cls):
        User = get_user_model()
        cls.stager = User.objects.create_user('pipe-stager', password='synthetic-only-password',
                                              is_staff=True)
        cls.stager.user_permissions.add(*Permission.objects.filter(
            content_type__app_label='pricing',
            codename__in=['view_pricecandidate', 'add_pricecandidate', 'review_pricecandidate']))
        cls.author = User.objects.create_user('pipe-author', password='synthetic-only-password',
                                              is_staff=True)
        cls.author.user_permissions.add(*Permission.objects.filter(
            content_type__app_label='pricing',
            codename__in=['view_pricecandidate', 'add_pricecandidate', 'review_pricecandidate']))
        cls.reviewer = User.objects.create_user('pipe-reviewer', password='synthetic-only-password',
                                                is_staff=True)
        cls.reviewer.user_permissions.add(*Permission.objects.filter(
            content_type__app_label='pricing',
            codename__in=['view_pricecandidate', 'review_pricecandidate']))

    @classmethod
    def build_package(cls, irc='0000123'):
        return ProductPresentation.objects.create(
            name_fa='فرآورده ساختگی', manufacturer='شرکت فرضی', strength='۵ میلی گرم',
            dosage_form='قرص', package_description='۱۰ عدد', irc=irc,
            source_name='نمونه', source_url='https://example.org/product')

    @classmethod
    def stage_candidate(cls, record_id, *, amount='۱۲۳٫۵', effective='2026-01-02',
                        published='2026-01-01', **overrides):
        row = dict(BASE_ROW, source_record_id=record_id, amount=amount,
                   effective_date=effective, source_published_date=published, **overrides)
        stage_price_with_receipt(io.BytesIO(csv_bytes([row])), 'منبع ساختگی',
                                 'https://example.org/feed', actor=cls.stager,
                                 rights_attested=True)
        return PriceCandidate.objects.get(source_record_id=record_id)

    def accept(self, candidate, reviewer=None):
        return record_preliminary_review(
            candidate_id=candidate.pk, actor=reviewer or self.reviewer,
            decision=PriceCandidateReview.ACCEPT_SUGGESTION,
            reason='پذیرش صرفاً آزمایشی است.', expected_review=0,
            expected_product=candidate.suggested_product_id,
            expected_product_hash=product_fingerprint(candidate.suggested_product))

    def approved(self, candidate, author=None, reviewer=None):
        observation = create_draft(candidate=candidate, author=author or self.author)
        submit_for_review(observation, actor=author or self.author)
        return approve(observation, reviewer=reviewer or self.reviewer)


class PromotionTests(PipelineFixtureMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.build_actors()
        cls.package = cls.build_package()

    def test_accepted_candidate_promotes_to_one_draft_and_a_second_promotion_is_refused(self):
        candidate = self.stage_candidate('prom-1')
        self.accept(candidate)
        first = promote_accepted_candidate(candidate_id=candidate.pk, actor=self.author)
        self.assertEqual(first.status, PriceObservation.STATUS_DRAFT)
        self.assertEqual(first.package_id, self.package.pk)
        self.assertEqual(first.amount_rial, 1235)
        for actor in (self.author, self.stager):
            with self.assertRaises(ObservationConflict):
                promote_accepted_candidate(candidate_id=candidate.pk, actor=actor)
        self.assertEqual(PriceObservation.objects.count(), 1)

    def test_promotion_requires_accepted_latest_review(self):
        candidate = self.stage_candidate('prom-2')
        with self.assertRaises(ObservationConflict):
            promote_accepted_candidate(candidate_id=candidate.pk, actor=self.author)
        record_preliminary_review(
            candidate_id=candidate.pk, actor=self.reviewer,
            decision=PriceCandidateReview.DEFER, reason='نیاز به بررسی بیشتر است.',
            expected_review=0, expected_product=0, expected_product_hash='')
        with self.assertRaises(ObservationConflict):
            promote_accepted_candidate(candidate_id=candidate.pk, actor=self.author)

    def test_unmatched_candidate_never_promotes(self):
        candidate = self.stage_candidate('prom-3', irc='۰۰۰۰۹۹۹')
        self.assertEqual(candidate.match_status, PriceCandidate.MATCH_UNMATCHED)
        with self.assertRaises(ObservationConflict):
            promote_accepted_candidate(candidate_id=candidate.pk, actor=self.author)

    def test_create_draft_refuses_a_package_that_drifted_since_staging(self):
        candidate = self.stage_candidate('prom-4')
        ProductPresentation.objects.filter(pk=self.package.pk).update(strength='999 میلی گرم')
        self.package.refresh_from_db()
        with self.assertRaises(ObservationConflict):
            create_draft(candidate=candidate, author=self.author)
        self.assertEqual(PriceObservation.objects.count(), 0)

    def test_duplicate_create_draft_is_refused(self):
        candidate = self.stage_candidate('prom-5')
        create_draft(candidate=candidate, author=self.author)
        with self.assertRaises(ObservationConflict):
            create_draft(candidate=candidate, author=self.author)

    def test_create_draft_refuses_each_identity_field_drifting(self):
        # Every identity field the exact match stands on — IRC, manufacturer,
        # strength, dosage form, package description — must refuse the draft
        # when the package changes after staging, not bind to the new row.
        for record_id, field, value in (
                ('prom-irc', 'irc', '0000999'),
                ('prom-mfr', 'manufacturer', 'شرکت دیگر'),
                ('prom-form', 'dosage_form', 'کپسول'),
                ('prom-pack', 'package_description', '20 عدد')):
            with self.subTest(field=field):
                candidate = self.stage_candidate(record_id)
                ProductPresentation.objects.filter(pk=self.package.pk).update(
                    **{field: value})
                with self.assertRaises(ObservationConflict):
                    create_draft(candidate=candidate, author=self.author)
                self.assertEqual(
                    PriceObservation.objects.filter(candidate_id=candidate.pk).count(), 0)

    def test_same_identity_different_brand_name_is_ambiguous_not_suggested(self):
        # Brand lives in the presentation name, not in the five identity
        # fields: two packages sharing IRC and identity but differing in
        # name must not produce a unique suggestion to attach a price to.
        with acknowledging_duplicates(
                actor=None, reason='داده آزمایشی ساختگی', irc_normalized='0000123',
                duplicate_pks=[self.package.pk]):
            ProductPresentation.objects.create(
                name_fa='برند متفاوت', manufacturer='شرکت فرضی', strength='۵ میلی گرم',
                dosage_form='قرص', package_description='۱۰ عدد', irc='0000123',
                source_name='نمونه', source_url='https://example.org/other')
        candidate = self.stage_candidate('prom-brand')
        self.assertEqual(candidate.match_status, PriceCandidate.MATCH_AMBIGUOUS)
        self.assertIsNone(candidate.suggested_product_id)

    def test_promote_rejects_non_staff_and_bad_id(self):
        candidate = self.stage_candidate('prom-6')
        outsider = get_user_model().objects.create_user('prom-outsider', is_staff=False)
        with self.assertRaises(PermissionDenied):
            promote_accepted_candidate(candidate_id=candidate.pk, actor=outsider)
        with self.assertRaises(ObservationConflict):
            promote_accepted_candidate(candidate_id=0, actor=self.author)

    def test_queues_reflect_pending_rejected_and_awaiting(self):
        accepted = self.stage_candidate('queue-1')
        self.accept(accepted)
        rejected = self.stage_candidate('queue-2')
        record_preliminary_review(
            candidate_id=rejected.pk, actor=self.reviewer,
            decision=PriceCandidateReview.REJECT, reason='تطبیق رد شد و مستند است.',
            expected_review=0, expected_product=0, expected_product_hash='')
        self.assertEqual([c.pk for c in accepted_awaiting_draft()], [accepted.pk])
        self.assertEqual([c.pk for c in rejected_matches()], [rejected.pk])
        observation = promote_accepted_candidate(candidate_id=accepted.pk, actor=self.author)
        self.assertEqual([o.pk for o in pending_price_updates()], [observation.pk])
        self.assertFalse(accepted_awaiting_draft().exists())


class ImportSafetyTests(PipelineFixtureMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.build_actors()
        cls.package = cls.build_package()

    def test_failed_import_stages_nothing_and_keeps_existing_observations(self):
        good = self.stage_candidate('safe-1')
        observation = self.approved(good)
        before = (PriceCandidate.objects.count(), PriceObservation.objects.count())
        bad_row = dict(BASE_ROW, source_record_id='safe-bad', amount='abc',
                       effective_date='2026-02-01', source_published_date='2026-02-01')
        with self.assertRaises(ValueError):
            run_authorized_price_import(
                path=io.BytesIO(csv_bytes([bad_row])), source_name='منبع ساختگی',
                source_url='https://example.org/feed', staged_by=self.stager,
                rights_attested=True)
        self.assertEqual((PriceCandidate.objects.count(), PriceObservation.objects.count()), before)
        observation.refresh_from_db()
        self.assertEqual(observation.status, PriceObservation.STATUS_APPROVED)

    def test_reimport_is_idempotent_and_requires_rights(self):
        row = dict(BASE_ROW, source_record_id='safe-2', amount='۱۰۰',
                   effective_date='2026-02-01', source_published_date='2026-02-01')
        data = io.BytesIO(csv_bytes([row]))
        first = run_authorized_price_import(
            path=data, source_name='منبع ساختگی', source_url='https://example.org/feed',
            staged_by=self.stager, rights_attested=True)
        self.assertEqual(first['created'], 1)
        second = run_authorized_price_import(
            path=io.BytesIO(csv_bytes([row])), source_name='منبع ساختگی',
            source_url='https://example.org/feed', staged_by=self.stager,
            rights_attested=True)
        self.assertEqual(second['duplicates'], 1)
        self.assertEqual(second['created'], 0)
        with self.assertRaises(PermissionDenied):
            run_authorized_price_import(
                path=io.BytesIO(csv_bytes([row])), source_name='منبع ساختگی',
                source_url='https://example.org/feed', staged_by=self.stager,
                rights_attested=False)


class AnomalyAndHistoryTests(PipelineFixtureMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.build_actors()
        cls.package = cls.build_package()

    def test_currency_change_is_flagged_and_has_no_comparable_predecessor(self):
        self.approved(self.stage_candidate('anom-1a', amount='۱۲۳٫۵', effective='2026-01-02'))
        changed = self.approved(self.stage_candidate(
            'anom-1b', amount='1235', currency='RIAL', effective='2026-02-02'))
        self.assertIsNone(changed.previous_observation_id)
        self.assertIsNone(changed.change_percent)
        self.assertTrue(changed.anomaly_flagged)
        self.assertEqual(changed.anomaly_reasons, ['currency_change'])
        with self.assertRaises(ObservationConflict):
            publish(changed, actor=self.reviewer)
        publish(changed, actor=self.reviewer, reason='تغییر ارز با شواهد منبع بررسی شد.')
        self.assertEqual(changed.status, PriceObservation.STATUS_PUBLISHED)

    def test_category_and_unit_changes_are_flagged(self):
        self.approved(self.stage_candidate('anom-2a', effective='2026-01-02'))
        by_category = self.approved(self.stage_candidate(
            'anom-2b', effective='2026-02-02', category='wholesale'))
        self.assertIn('category_change', by_category.anomaly_reasons)
        by_unit = self.approved(self.stage_candidate(
            'anom-2c', effective='2026-03-02', unit='tablet'))
        self.assertIn('unit_change', by_unit.anomaly_reasons)

    def test_missing_effective_date_is_flagged_not_filled(self):
        observation = self.approved(self.stage_candidate('anom-3', effective=None))
        self.assertIsNone(observation.source_effective_date)
        self.assertIn('missing_effective_date', observation.anomaly_reasons)
        self.assertTrue(observation.anomaly_flagged)

    def test_first_observation_with_complete_data_is_not_flagged(self):
        observation = self.approved(self.stage_candidate('anom-4', effective='2026-01-02'))
        self.assertFalse(observation.anomaly_flagged)
        self.assertEqual(observation.anomaly_reasons, [])

    def test_backdated_observation_is_flagged(self):
        # The later-published observation carries an earlier effective date
        # than the approved one: ordering by effective date would move the
        # price backwards, so the change must surface as an exception.
        self.approved(self.stage_candidate('anom-5a', amount='۱۲۳٫۵', effective='2026-02-02',
                                           published='2026-01-01'))
        backdated = self.approved(self.stage_candidate('anom-5b', amount='۱۲۳٫۵',
                                                        effective='2026-01-02',
                                                        published='2026-02-01'))
        self.assertIn('backdated', backdated.anomaly_reasons)
        self.assertTrue(backdated.anomaly_flagged)

    @override_settings(PRICE_ANOMALY_THRESHOLD=25)
    def test_change_above_configured_threshold_is_flagged(self):
        self.approved(self.stage_candidate('anom-6a', amount='۱۰۰', effective='2026-01-02'))
        changed = self.approved(self.stage_candidate('anom-6b', amount='۲۰۰',
                                                     effective='2026-02-02'))
        self.assertEqual(changed.change_percent, Decimal('100.00'))
        self.assertIn('change_above_threshold', changed.anomaly_reasons)
        self.assertTrue(changed.anomaly_flagged)

    def test_huge_change_is_not_flagged_while_threshold_is_disabled(self):
        # The default threshold is None: no business number is invented, so
        # even a 100% change is recorded, not flagged, until an owner sets
        # PRICE_ANOMALY_THRESHOLD.
        self.approved(self.stage_candidate('anom-7a', amount='۱۰۰', effective='2026-01-02'))
        changed = self.approved(self.stage_candidate('anom-7b', amount='۲۰۰',
                                                     effective='2026-02-02'))
        self.assertEqual(changed.change_percent, Decimal('100.00'))
        self.assertNotIn('change_above_threshold', changed.anomaly_reasons)
        self.assertFalse(changed.anomaly_flagged)

    def test_approving_a_new_observation_never_mutates_the_previous_one(self):
        first = self.approved(self.stage_candidate('hist-1', amount='۱۰۰', effective='2026-01-02'))
        snapshot = {field: getattr(first, field) for field in
                    ('status', 'amount_rial', 'verified_at', 'anomaly_flagged', 'previous_amount')}
        second = self.approved(self.stage_candidate('hist-2', amount='۱۵۰', effective='2026-02-02'))
        self.assertEqual(second.previous_observation_id, first.pk)
        self.assertEqual(second.change_percent, Decimal('50.00'))
        first.refresh_from_db()
        self.assertEqual({field: getattr(first, field) for field in snapshot}, snapshot)
        self.assertEqual(PriceObservationDecision.objects.filter(
            observation_id=first.pk, action='approve').count(), 1)


class RollbackTests(PipelineFixtureMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.build_actors()
        cls.package = cls.build_package()

    def test_failed_approval_leaves_submitted_observation_and_no_decision(self):
        observation = create_draft(candidate=self.stage_candidate('roll-1'), author=self.author)
        submit_for_review(observation, actor=self.author)
        PriceObservation.objects.filter(pk=observation.pk).update(amount_rial=999999)
        observation.refresh_from_db()
        with self.assertRaises(ObservationConflict):
            approve(observation, reviewer=self.reviewer)
        observation.refresh_from_db()
        self.assertEqual(observation.status, PriceObservation.STATUS_SUBMITTED)
        self.assertIsNone(observation.verified_at)
        self.assertEqual(PriceObservationDecision.objects.filter(
            observation_id=observation.pk, action='approve').count(), 0)
        self.assertEqual(PriceObservationDecision.objects.filter(
            observation_id=observation.pk).count(), 1)  # only the submit

    def test_rejection_returns_to_draft_and_can_be_resubmitted_and_approved(self):
        observation = create_draft(candidate=self.stage_candidate('roll-2'), author=self.author)
        submit_for_review(observation, actor=self.author)
        reject(observation, reviewer=self.reviewer, reason='مستندات منبع کافی نیست و باید اصلاح شود.')
        self.assertEqual(observation.status, PriceObservation.STATUS_DRAFT)
        submit_for_review(observation, actor=self.author)
        approve(observation, reviewer=self.reviewer)
        self.assertEqual(observation.status, PriceObservation.STATUS_APPROVED)
        self.assertEqual(PriceObservationDecision.objects.filter(
            observation_id=observation.pk).count(), 4)

    def test_unapproved_observation_cannot_publish_and_records_no_decision(self):
        observation = create_draft(candidate=self.stage_candidate('roll-3'), author=self.author)
        with self.assertRaises(ObservationConflict):
            publish(observation, actor=self.reviewer)
        self.assertEqual(observation.status, PriceObservation.STATUS_DRAFT)
        self.assertFalse(PriceObservationDecision.objects.exists())

    def test_reject_with_short_reason_is_refused_and_records_nothing(self):
        observation = create_draft(candidate=self.stage_candidate('roll-4'), author=self.author)
        submit_for_review(observation, actor=self.author)
        with self.assertRaises(ObservationConflict):
            reject(observation, reviewer=self.reviewer, reason='رد')
        observation.refresh_from_db()
        self.assertEqual(observation.status, PriceObservation.STATUS_SUBMITTED)
        self.assertEqual(PriceObservationDecision.objects.filter(
            observation_id=observation.pk, action='reject').count(), 0)

    def test_decision_history_is_append_only(self):
        observation = create_draft(candidate=self.stage_candidate('roll-5'), author=self.author)
        submit_for_review(observation, actor=self.author)
        decision = PriceObservationDecision.objects.get(observation_id=observation.pk)
        from django.core.exceptions import ValidationError
        decision.reason = 'ویرایش غیرمجاز'
        with self.assertRaises(ValidationError):
            decision.save()
        with self.assertRaises(ValidationError):
            decision.delete()
        self.assertTrue(PriceObservationDecision.objects.filter(pk=decision.pk).exists())
