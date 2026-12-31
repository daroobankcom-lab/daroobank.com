"""The approved price observation slice: approval, comparison, timestamps, publication."""
import hashlib
import io
import json
import re
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, connection, transaction
from django.db.models import PROTECT
from django.test import Client, SimpleTestCase, TestCase, TransactionTestCase, override_settings
from django.urls import reverse

from catalog.models import ProductPresentation
from ingestion.receipts import stage_price_with_receipt
from pricing.approvals import (ObservationConflict, approve, comparable_predecessor,
                               create_draft, publish, reject, submit_for_review,
                               verification_problems)
from pricing.importer import FIELDS
from pricing.models import PriceCandidate, PriceObservation, PriceObservationDecision

ROOT = Path(__file__).resolve().parent.parent
ADR = ROOT / 'docs' / 'ARCHITECTURE_DECISIONS' / '0242-price-observation-publication.md'
ADR_INDEX = ROOT / 'docs' / 'ARCHITECTURE_DECISIONS' / 'README.md'
CHANGELOG = ROOT / 'docs' / 'CHANGELOG.md'
PRICE_MODEL_DOC = ROOT / 'docs' / 'PRICE_DATA_MODEL.md'
SCHEMA_DOC = ROOT / 'docs' / 'DATABASE_SCHEMA.md'
ERD_DOC = ROOT / 'docs' / 'ERD.md'
TESTING_DOC = ROOT / 'docs' / 'TESTING_STRATEGY.md'
EVIDENCE = ROOT / 'docs' / 'PHASE1_RELEASE_EVIDENCE.md'

# The five timestamps, by column name; the slice may never collapse them.
TIMESTAMPS = ('source_effective_date', 'source_published_date', 'collected_at',
              'verified_at', 'published_at')
COMPARISON_COLUMNS = ('previous_observation', 'previous_amount', 'change_percent')
EXPECTED_CONSTRAINTS = {
    'observation_positive_rial', 'observation_positive_amount',
    'observation_comparison_is_complete', 'observation_approval_requires_verification',
    'observation_publication_requires_timestamp', 'observation_publication_after_verification',
}
# Verbatim quotes the record carries, each asserted in the record and in its source.
QUOTES = (
    (ROOT / 'docs' / 'ROADMAP.md',
     'Package-level observations, approved histories, pricing admin and manually authorized '
     'imports; verify currency/units and timestamps.'),
    (PRICE_MODEL_DOC,
     'Store original decimal amount and declared currency separately from a canonical exact '
     'integer or fixed-precision **Iranian rial** amount.'),
    (PRICE_MODEL_DOC,
     'Retain source effective date (nullable if not stated), source publication date, collection '
     'time, verification time and DarooBank publication time separately.'),
    (PRICE_MODEL_DOC,
     'A previous amount and percentage are calculated only against a prior comparable approved '
     'observation for the same package/category/unit/currency and consistent effective ordering.'),
    (PRICE_MODEL_DOC, 'New package candidates require reviewer approval.'),
    (SCHEMA_DOC,
     '`price_observation(package_id, source_id, source_record_id, source_amount, source_currency, '
     'canonical_rial, category, unit, effective_at, published_at, collected_at, verified_at, '
     'verification_status, source_revision)`'),
    (ROOT / 'docs' / 'PRODUCT_REQUIREMENTS.md',
     'Public prices show product/package, category, amount and currency, effective date if known, '
     'verification time, source and freshness. Distinguish unavailable/stale/conflicting from a '
     'verified price. Preserve history.'),
    (EVIDENCE, 'No component records that a read happened'),
    (ROOT / 'docs' / 'GAP_ANALYSIS.md', '`templates/prices.html` transparently unavailable'),
)


def read(path):
    return path.read_text(encoding='utf-8')


def flat(path):
    return ' '.join(line.strip() for line in read(path).splitlines() if line.strip())


def csv_bytes(rows):
    import csv
    import io
    buffer = io.StringIO(newline='')
    writer = csv.DictWriter(buffer, fieldnames=FIELDS)
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    return buffer.getvalue().encode('utf-8')


BASE_ROW = dict(irc='۰۰۰۰۱۲۳', manufacturer='شركت فرضی', strength='5 میلی گرم',
                dosage_form='قرص', package_description='10 عدد', currency='TOMAN',
                category='retail', unit='package')


class ObservationFixtureMixin:
    @classmethod
    def build_actors(cls):
        User = get_user_model()
        cls.stager = User.objects.create_user(
            'obs-stager', password='synthetic-only-password', is_staff=True)
        cls.stager.user_permissions.add(*Permission.objects.filter(
            content_type__app_label='pricing',
            codename__in=['view_pricecandidate', 'add_pricecandidate']))
        cls.author = User.objects.create_user(
            'obs-author', password='synthetic-only-password', is_staff=True)
        # The author holds the reviewer permission as well: the author-is-never-the-reviewer
        # rule has to be what refuses, not a missing permission the account never had.
        cls.author.user_permissions.add(*Permission.objects.filter(
            content_type__app_label='pricing',
            codename__in=['view_pricecandidate', 'review_pricecandidate']))
        cls.reviewer = User.objects.create_user(
            'obs-reviewer', password='synthetic-only-password', is_staff=True)
        cls.reviewer.user_permissions.add(*Permission.objects.filter(
            content_type__app_label='pricing',
            codename__in=['view_pricecandidate', 'review_pricecandidate']))
        cls.other_reviewer = User.objects.create_user(
            'obs-other-reviewer', password='synthetic-only-password', is_staff=True)
        cls.other_reviewer.user_permissions.add(*Permission.objects.filter(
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
                        published='2026-01-01', package=None, **overrides):
        row = dict(BASE_ROW, source_record_id=record_id, amount=amount,
                   effective_date=effective, source_published_date=published, **overrides)
        stage_price_with_receipt(io.BytesIO(csv_bytes([row])), 'منبع ساختگی',
                                 'https://example.org/feed', actor=cls.stager,
                                 rights_attested=True)
        return PriceCandidate.objects.get(source_record_id=record_id)

    def draft(self, candidate, author=None):
        return create_draft(candidate=candidate, author=author or self.author)

    def submitted(self, candidate, author=None):
        observation = self.draft(candidate, author=author)
        submit_for_review(observation, actor=author or self.author)
        return observation

    def approved(self, candidate, author=None, reviewer=None):
        observation = self.submitted(candidate, author=author)
        approve(observation, reviewer=reviewer or self.reviewer)
        return observation


class ModelShapeTests(SimpleTestCase):
    def test_the_five_timestamps_are_five_separate_columns(self):
        fields = {field.name for field in PriceObservation._meta.get_fields()}
        for name in TIMESTAMPS:
            with self.subTest(timestamp=name):
                self.assertIn(name, fields)
        collected = PriceObservation._meta.get_field('collected_at')
        self.assertTrue(collected.auto_now_add)
        for name in ('verified_at', 'published_at'):
            field = PriceObservation._meta.get_field(name)
            self.assertTrue(field.null, f'{name} must start unset')
        self.assertTrue(PriceObservation._meta.get_field('source_effective_date').null,
                        'a source that does not state an effective date must be representable')
        self.assertFalse(PriceObservation._meta.get_field('source_published_date').null)
        # The five names are distinct columns, not an alias of one another.
        self.assertEqual(len(set(TIMESTAMPS)), 5)

    def test_original_amount_currency_and_canonical_rial_stay_separate(self):
        amount = PriceObservation._meta.get_field('original_amount')
        self.assertEqual(amount.__class__.__name__, 'DecimalField')
        self.assertEqual(amount.decimal_places, 1)
        self.assertEqual(PriceObservation._meta.get_field('declared_currency').max_length, 5)
        rial = PriceObservation._meta.get_field('amount_rial')
        self.assertEqual(rial.__class__.__name__, 'PositiveBigIntegerField')

    def test_the_comparison_triple_and_the_anomaly_flag_exist(self):
        fields = {field.name for field in PriceObservation._meta.get_fields()}
        for name in COMPARISON_COLUMNS:
            with self.subTest(column=name):
                self.assertIn(name, fields)
        self.assertTrue(PriceObservation._meta.get_field('previous_amount').null)
        self.assertTrue(PriceObservation._meta.get_field('change_percent').null)
        self.assertIn('anomaly_flagged', fields)

    def test_the_constraints_and_the_comparable_index_exist(self):
        names = {constraint.name for constraint in PriceObservation._meta.constraints}
        self.assertEqual(names, EXPECTED_CONSTRAINTS)
        indexes = {index.name for index in PriceObservation._meta.indexes}
        self.assertIn('observation_comparable_order', indexes)

    def test_every_foreign_key_added_here_is_indexed_and_protected(self):
        for model in (PriceObservation, PriceObservationDecision):
            for field in model._meta.get_fields():
                if not field.is_relation or not field.many_to_one:
                    continue
                with self.subTest(model=model.__name__, field=field.name):
                    self.assertTrue(field.db_index,
                                    'every foreign key this slice adds must be indexed')
                    self.assertIs(field.remote_field.on_delete, PROTECT)

    def test_each_new_model_names_exactly_one_account_and_one_creation_time(self):
        user = get_user_model()
        for model, actor_name in ((PriceObservation, 'author'),
                                  (PriceObservationDecision, 'actor')):
            with self.subTest(model=model.__name__):
                actors = [field.name for field in model._meta.get_fields()
                          if field.is_relation and field.many_to_one
                          and field.remote_field.model is user]
                self.assertEqual(actors, [actor_name])
                field = model._meta.get_field(actor_name)
                self.assertFalse(field.null)
                self.assertIs(field.remote_field.on_delete, PROTECT)
                created = model._meta.get_field('created_at')
                self.assertTrue(created.auto_now_add)
                autos = [f.name for f in model._meta.get_fields()
                         if getattr(f, 'auto_now', False)]
                self.assertEqual(autos, [], 'a modification timestamp appeared')

    def test_decisions_are_append_only_and_status_is_one_of_four(self):
        self.assertEqual(PriceObservationDecision.ACTIONS,
                         [('submit', 'Submit for review'), ('approve', 'Approve observation'),
                          ('reject', 'Reject and return to draft'),
                          ('publish', 'Publish observation'),
                          ('withdraw', 'Withdraw observation from publication')])
        statuses = {value for value, _label in PriceObservation.STATUS_CHOICES}
        self.assertEqual(statuses, {'draft', 'submitted', 'approved', 'published', 'withdrawn'})


class WorkflowTests(ObservationFixtureMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.build_actors()
        cls.package = cls.build_package()

    def test_one_observation_moves_draft_submitted_approved_published_with_four_decisions(self):
        candidate = self.stage_candidate('flow-1')
        observation = self.draft(candidate)
        self.assertEqual(observation.status, 'draft')
        self.assertEqual(observation.decisions.count(), 0)
        submit_for_review(observation, actor=self.author)
        self.assertEqual(observation.status, 'submitted')
        approve(observation, reviewer=self.reviewer)
        self.assertEqual(observation.status, 'approved')
        self.assertIsNotNone(observation.verified_at)
        publish(observation, actor=self.reviewer)
        self.assertEqual(observation.status, 'published')
        self.assertIsNotNone(observation.published_at)
        self.assertEqual(list(observation.decisions.order_by('pk')
                              .values_list('action', flat=True)),
                         ['submit', 'approve', 'publish'])

    def test_the_author_never_reviews_or_rejects_or_publishes_their_own_observation(self):
        candidate = self.stage_candidate('flow-2')
        observation = self.submitted(candidate)
        with self.assertRaises(PermissionDenied):
            approve(observation, reviewer=self.author)
        with self.assertRaises(PermissionDenied):
            reject(observation, reviewer=self.author, reason='not acceptable at all')
        approve(observation, reviewer=self.reviewer)
        with self.assertRaises(PermissionDenied):
            publish(observation, actor=self.author)
        self.assertEqual(observation.status, 'approved')

    def test_rejection_returns_to_draft_and_the_author_can_resubmit(self):
        candidate = self.stage_candidate('flow-3')
        observation = self.submitted(candidate)
        reject(observation, reviewer=self.reviewer, reason='needs another look here')
        self.assertEqual(observation.status, 'draft')
        self.assertIsNone(observation.verified_at)
        self.assertEqual(observation.decisions.latest('pk').action, 'reject')
        submit_for_review(observation, actor=self.author)
        self.assertEqual(observation.status, 'submitted')
        approve(observation, reviewer=self.reviewer)
        self.assertEqual(observation.status, 'approved')

    def test_only_the_approving_reviewer_publishes(self):
        first = self.stage_candidate('flow-4a', amount='۱۰۰', effective='2026-01-02')
        approved_first = self.approved(first)
        second = self.stage_candidate('flow-4b', amount='۲۰۰', effective='2026-02-02')
        approved_second = self.approved(second)
        with self.assertRaises(PermissionDenied):
            publish(approved_second, actor=self.other_reviewer)
        publish(approved_first, actor=self.reviewer)
        self.assertEqual(approved_second.status, 'approved')

    def test_a_draft_never_approves_and_a_non_submitted_never_rejects(self):
        candidate = self.stage_candidate('flow-5')
        observation = self.draft(candidate)
        with self.assertRaises(ObservationConflict):
            approve(observation, reviewer=self.reviewer)
        with self.assertRaises(ObservationConflict):
            reject(observation, reviewer=self.reviewer, reason='too early to reject')
        submit_for_review(observation, actor=self.author)
        with self.assertRaises(ObservationConflict):
            submit_for_review(observation, actor=self.author)
        approve(observation, reviewer=self.reviewer)
        with self.assertRaises(ObservationConflict):
            approve(observation, reviewer=self.reviewer)

    def test_decision_rows_cannot_be_edited_or_deleted(self):
        candidate = self.stage_candidate('flow-6')
        observation = self.submitted(candidate)
        decision = observation.decisions.get()
        with self.assertRaises(ValidationError):
            decision.save()
        with self.assertRaises(ValidationError):
            decision.delete()

    def test_a_candidate_without_a_package_or_rights_or_account_never_becomes_a_draft(self):
        unmatched = PriceCandidate.objects.create(
            source_name='منبع ساختگی', source_url='https://example.org/feed',
            source_record_id='no-package', payload_sha256='a' * 64,
            source_fields={key: 'x' for key in FIELDS},
            original_amount='۱۲۳', original_currency='RIAL', amount_rial=123,
            price_category='retail', unit='package', match_status='unmatched')
        with self.assertRaises(ObservationConflict):
            create_draft(candidate=unmatched, author=self.author)
        cli_staged = self.stage_candidate('flow-6b')
        PriceCandidate.objects.filter(pk=cli_staged.pk).update(staged_by=None)
        cli_staged.refresh_from_db()
        with self.assertRaises(ObservationConflict):
            create_draft(candidate=cli_staged, author=self.author)
        undated = self.stage_candidate('flow-6c')
        # Blank the publication date everywhere the source record carries it
        # (column, source_fields and the payload digest): otherwise the
        # integrity comparison refuses first and masks the create_draft guard.
        fields = dict(undated.source_fields)
        fields['source_published_date'] = ''
        payload = json.dumps({'source_name': undated.source_name, 'fields': fields},
                             sort_keys=True, ensure_ascii=False, separators=(',', ':'))
        digest = hashlib.sha256(payload.encode('utf-8')).hexdigest()
        PriceCandidate.objects.filter(pk=undated.pk).update(
            source_published_date=None, source_fields=fields, payload_sha256=digest)
        undated.refresh_from_db()
        with self.assertRaises(ObservationConflict):
            create_draft(candidate=undated, author=self.author)

    def test_the_same_source_revision_never_becomes_two_observations(self):
        candidate = self.stage_candidate('flow-7')
        self.draft(candidate)
        with self.assertRaises(ObservationConflict):
            self.draft(candidate)


class ComparisonTests(ObservationFixtureMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.build_actors()
        cls.package = cls.build_package()

    def test_a_prior_comparable_observation_gives_an_exact_previous_amount_and_percent(self):
        earlier = self.approved(self.stage_candidate('cmp-1a', amount='۱۲۳٫۵',
                                                      effective='2026-01-02'))
        later = self.approved(self.stage_candidate('cmp-1b', amount='۱۵۰',
                                                    effective='2026-02-02'))
        self.assertEqual(later.previous_observation_id, earlier.pk)
        self.assertEqual(later.previous_amount, 1235)
        # 100 * (1500 - 1235) / 1235 = 21.4574... presented half-up to 21.46.
        self.assertEqual(later.change_percent, Decimal('21.46'))

    def test_without_a_comparable_predecessor_the_answer_is_null_not_zero(self):
        only = self.approved(self.stage_candidate('cmp-2', amount='۱۵۰'))
        self.assertIsNone(comparable_predecessor(only))
        self.assertIsNone(only.previous_observation_id)
        self.assertIsNone(only.previous_amount)
        self.assertIsNone(only.change_percent)
        self.assertNotEqual(only.change_percent, 0)

    def test_a_different_unit_currency_category_or_package_is_not_comparable(self):
        self.approved(self.stage_candidate('cmp-3base', amount='۱۲۳٫۵',
                                           effective='2026-01-02'))
        cases = {
            'unit': {'unit': 'tablet'},
            'currency': {'currency': 'RIAL', 'amount': '1235'},
            'category': {'category': 'wholesale'},
        }
        for label, overrides in cases.items():
            with self.subTest(difference=label):
                row = {'amount': '۱۵۰', 'effective': '2026-02-02'}
                row.update(overrides)
                candidate = self.stage_candidate(f'cmp-3-{label}', **row)
                observation = self.approved(candidate)
                self.assertIsNone(observation.previous_observation_id,
                                  f'a {label} difference must block comparison')
                self.assertIsNone(observation.change_percent)
        self.build_package(irc='0000999')
        # Stage against the second package itself: create_draft re-verifies
        # the exact match, so a bypass-written suggestion no longer binds.
        other = self.stage_candidate('cmp-3-package', amount='۱۵۰',
                                     effective='2026-02-02', irc='0000999')
        observation = self.approved(other)
        self.assertIsNone(observation.previous_observation_id)

    def test_equal_or_unknown_effective_dates_are_never_ordered(self):
        self.approved(self.stage_candidate('cmp-4a', amount='۱۲۳٫۵', effective='2026-01-02'))
        equal = self.approved(self.stage_candidate('cmp-4b', amount='۱۵۰',
                                                    effective='2026-01-02'))
        self.assertIsNone(equal.previous_observation_id)
        unknown = self.approved(self.stage_candidate('cmp-4c', amount='۱۵۰',
                                                      effective=None))
        self.assertIsNone(unknown.source_effective_date)
        self.assertIsNone(unknown.previous_observation_id)
        self.assertIsNone(unknown.change_percent)

    def test_a_backdated_observation_measures_only_against_strictly_earlier_ones(self):
        january = self.approved(self.stage_candidate('cmp-5a', amount='۱۰۰',
                                                      effective='2026-01-02'))
        february = self.approved(self.stage_candidate('cmp-5b', amount='۲۰۰',
                                                       effective='2026-02-02'))
        mid = self.approved(self.stage_candidate('cmp-5c', amount='۱۵۰',
                                                  effective='2026-01-15'))
        self.assertEqual(mid.previous_observation_id, january.pk)
        self.assertNotEqual(mid.previous_observation_id, february.pk)
        self.assertEqual(mid.previous_amount, 1000)
        self.assertEqual(mid.change_percent, Decimal('50.00'))

    def test_only_an_approved_or_published_predecessor_counts(self):
        draft = self.draft(self.stage_candidate('cmp-6a', amount='۱۲۳٫۵',
                                                 effective='2026-01-02'))
        submit_for_review(draft, actor=self.author)
        reject(draft, reviewer=self.reviewer, reason='rejected predecessor')
        later = self.approved(self.stage_candidate('cmp-6b', amount='۱۵۰',
                                                    effective='2026-02-02'))
        self.assertIsNone(later.previous_observation_id)

    def test_a_partial_comparison_triple_is_refused_by_the_database(self):
        candidate = self.stage_candidate('cmp-7')
        observation = self.draft(candidate)
        with transaction.atomic(), self.assertRaises(IntegrityError):
            PriceObservation.objects.filter(pk=observation.pk).update(
                previous_amount=1235, change_percent=Decimal('10.00'))
        observation.refresh_from_db()
        self.assertIsNone(observation.previous_amount)


class TimestampTests(ObservationFixtureMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.build_actors()
        cls.package = cls.build_package()

    def test_source_dates_come_from_the_candidate_and_collection_is_its_own_time(self):
        candidate = self.stage_candidate('time-1', effective='2026-01-02',
                                         published='2026-01-01')
        observation = self.draft(candidate)
        self.assertEqual(observation.source_effective_date, date(2026, 1, 2))
        self.assertEqual(observation.source_published_date, date(2026, 1, 1))
        self.assertIsNotNone(observation.collected_at)
        self.assertIsNone(observation.verified_at)
        self.assertIsNone(observation.published_at)
        self.assertNotEqual(observation.source_effective_date, observation.collected_at.date())

    def test_an_unknown_effective_date_is_never_filled_from_collection(self):
        candidate = self.stage_candidate('time-2', effective=None)
        observation = self.approved(candidate)
        self.assertIsNone(observation.source_effective_date)
        self.assertIsNotNone(observation.collected_at)
        self.assertIsNotNone(observation.verified_at)

    def test_approval_sets_only_verification_and_publication_sets_only_publication(self):
        candidate = self.stage_candidate('time-3')
        observation = self.draft(candidate)
        PriceObservation.objects.filter(pk=observation.pk).update(
            collected_at=datetime(2026, 1, 3, tzinfo=timezone.utc))
        observation.refresh_from_db()
        collected = observation.collected_at
        submit_for_review(observation, actor=self.author)
        approve(observation, reviewer=self.reviewer)
        observation.refresh_from_db()
        self.assertEqual(observation.collected_at, collected)
        self.assertIsNone(observation.published_at)
        self.assertGreater(observation.verified_at, collected)
        publish(observation, actor=self.reviewer)
        observation.refresh_from_db()
        self.assertEqual(observation.collected_at, collected)
        self.assertGreaterEqual(observation.published_at, observation.verified_at)

    def test_verification_consistency_rejects_inconsistent_timestamps_and_amounts(self):
        candidate = self.stage_candidate('time-4')
        observation = self.draft(candidate)
        self.assertEqual(verification_problems(observation), [])
        PriceObservation.objects.filter(pk=observation.pk).update(
            collected_at=datetime(2026, 1, 3, tzinfo=timezone.utc))
        observation.refresh_from_db()
        PriceObservation.objects.filter(pk=observation.pk).update(
            source_published_date=date(2026, 1, 5))
        observation.refresh_from_db()
        problems = verification_problems(observation)
        self.assertTrue(any('collection precedes' in problem for problem in problems))
        PriceObservation.objects.filter(pk=observation.pk).update(
            source_published_date=date(2026, 1, 1), amount_rial=999)
        observation.refresh_from_db()
        problems = verification_problems(observation)
        self.assertTrue(any('disagree' in problem for problem in problems))
        PriceObservation.objects.filter(pk=observation.pk).update(
            amount_rial=1235, declared_currency='USD')
        observation.refresh_from_db()
        problems = verification_problems(observation)
        self.assertTrue(any('RIAL or TOMAN' in problem for problem in problems))


class ThresholdTests(ObservationFixtureMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.build_actors()
        cls.package = cls.build_package()

    def test_the_anomaly_threshold_is_a_disabled_setting_not_a_hardcoded_number(self):
        from django.conf import settings
        self.assertIsNone(settings.PRICE_ANOMALY_THRESHOLD)
        self.approved(self.stage_candidate('thr-1a', amount='۱۰۰', effective='2026-01-02'))
        large = self.approved(self.stage_candidate('thr-1b', amount='۵۰۰',
                                                    effective='2026-02-02'))
        self.assertEqual(large.change_percent, Decimal('400.00'))
        self.assertFalse(large.anomaly_flagged,
                         'with no configured threshold nothing may be flagged')

    @override_settings(PRICE_ANOMALY_THRESHOLD=10)
    def test_a_configured_threshold_flags_the_change_and_gates_publication_on_a_reason(self):
        self.approved(self.stage_candidate('thr-2a', amount='۱۰۰', effective='2026-01-02'))
        flagged = self.approved(self.stage_candidate('thr-2b', amount='۱۵۰',
                                                      effective='2026-02-02'))
        self.assertTrue(flagged.anomaly_flagged)
        with self.assertRaises(ObservationConflict):
            publish(flagged, actor=self.reviewer)
        publish(flagged, actor=self.reviewer,
                reason='reviewed against the configured threshold')
        self.assertEqual(flagged.status, 'published')

    @override_settings(PRICE_ANOMALY_THRESHOLD=50)
    def test_a_change_below_the_configured_threshold_publishes_without_a_reason(self):
        self.approved(self.stage_candidate('thr-3a', amount='۱۰۰', effective='2026-01-02'))
        small = self.approved(self.stage_candidate('thr-3b', amount='۱۲۰',
                                                    effective='2026-02-02'))
        self.assertFalse(small.anomaly_flagged)
        publish(small, actor=self.reviewer)
        self.assertEqual(small.status, 'published')


class PublicationPageTests(ObservationFixtureMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.build_actors()
        cls.package = cls.build_package()
        ProductPresentation.objects.filter(pk=cls.package.pk).update(
            published=True, verified_at=datetime(2026, 1, 1, tzinfo=timezone.utc))
        cls.package.refresh_from_db()

    def test_only_approved_and_published_observations_are_rendered(self):
        draft = self.draft(self.stage_candidate('page-1a', amount='۱۱۱'))
        approved = self.approved(self.stage_candidate('page-1b', amount='۲۲۲'))
        published = self.approved(self.stage_candidate('page-1c', amount='۳۳۳'))
        publish(published, actor=self.reviewer)
        page = Client().get(reverse('prices')).content.decode()
        self.assertNotRegex(page, r'datetime="[^"]*\.\d', 'a time carries microseconds')
        # A package link holds a primary key, whose digits are not an amount.
        page = re.sub(r'href="[^"]*"', '', page)
        self.assertIn('333', page)
        self.assertNotIn('111', page)
        self.assertNotIn('222', page)
        self.assertNotIn(str(draft.source_record_id), page)

    def test_no_comparable_renders_the_phrase_and_never_a_zero_percentage(self):
        published = self.approved(self.stage_candidate('page-2', amount='۱۵۰'))
        publish(published, actor=self.reviewer)
        page = Client().get(reverse('prices')).content.decode()
        self.assertIn('مشاهده قبلی قابل مقایسه وجود ندارد', page)
        self.assertNotIn('0.00٪', page)
        self.assertNotIn('0٪', page)

    def test_a_comparable_published_change_renders_its_exact_percent(self):
        self.approved(self.stage_candidate('page-3a', amount='۱۲۳٫۵',
                                           effective='2026-01-02'))
        later = self.approved(self.stage_candidate('page-3b', amount='۱۵۰',
                                                    effective='2026-02-02'))
        publish(later, actor=self.reviewer)
        page = Client().get(reverse('prices')).content.decode()
        self.assertIn('21.46٪', page)
        self.assertIn('1235', page)
        self.assertNotIn('مشاهده قبلی قابل مقایسه وجود ندارد', page)

    def test_the_page_stays_transparently_empty_until_anything_is_published(self):
        page = Client().get(reverse('prices')).content.decode()
        self.assertIn('هنوز قیمتی برای نمایش نداریم', page)
        self.assertEqual(PriceObservation.objects.count(), 0)

    def test_codes_are_shown_as_persian_labels_and_amounts_are_grouped(self):
        publish(self.approved(self.stage_candidate('page-5', amount='۱۲۳٫۵')), actor=self.reviewer)
        page = Client().get(reverse('prices')).content.decode()
        for text in ('دسته: خرده‌فروشی', 'واحد: بسته', '<bdi>1,235</bdi></data> ریال', 'تومان'):
            self.assertIn(text, page)
        for code in ('retail', 'TOMAN'):
            self.assertNotIn(code, page)

    def test_an_unknown_code_is_unknown_and_never_guessed(self):
        observation = PriceObservation(price_category='other', unit='box', declared_currency='USD')
        self.assertEqual((observation.category_label, observation.unit_label, observation.currency_label),
                         ('نامشخص', 'نامشخص', 'واحد پول نامشخص'))

    def test_ineligible_package_is_not_rendered_and_observation_is_unchanged(self):
        observation = self.approved(self.stage_candidate('page-ineligible', amount='۴۴۴'))
        publish(observation, actor=self.reviewer)
        decisions = list(observation.decisions.order_by('pk').values_list('action', flat=True))
        ProductPresentation.objects.filter(pk=self.package.pk).update(published=False)

        response = Client().get(reverse('prices'))
        self.assertNotContains(response, observation.source_record_id)
        self.assertContains(response, 'هنوز قیمتی برای نمایش نداریم')
        observation.refresh_from_db()
        self.assertEqual(observation.status, PriceObservation.STATUS_PUBLISHED)
        self.assertEqual(list(observation.decisions.order_by('pk').values_list('action', flat=True)), decisions)

    def test_current_package_eligibility_is_rechecked_after_an_eligible_edit(self):
        observation = self.approved(self.stage_candidate('page-eligible-edit', amount='۵۵۵'))
        publish(observation, actor=self.reviewer)
        decisions = list(observation.decisions.order_by('pk').values_list('action', flat=True))
        ProductPresentation.objects.filter(pk=self.package.pk).update(strength='۶ میلی گرم')

        response = Client().get(reverse('prices'))
        self.assertContains(response, observation.source_record_id)
        self.assertContains(response, '۶ میلی گرم')
        observation.refresh_from_db()
        self.assertEqual(observation.status, PriceObservation.STATUS_PUBLISHED)
        self.assertEqual(list(observation.decisions.order_by('pk').values_list('action', flat=True)), decisions)
        # This pins only the current read-side predicate, not a future edit/re-review policy.

    def test_ineligible_rows_do_not_consume_the_display_limit(self):
        eligible = self.approved(self.stage_candidate('page-limit-eligible', amount='۵۵۵'))
        publish(eligible, actor=self.reviewer)
        other = self.build_package(irc='0000456')
        ineligible = self.approved(self.stage_candidate('page-limit-ineligible', amount='۶۶۶', irc='۰۰۰۰۴۵۶'))
        publish(ineligible, actor=self.reviewer)

        with patch('catalog.views.MAX_PUBLISHED_PRICES', 1):
            response = Client().get(reverse('prices'))
        self.assertEqual(response.context['observation_total'], 1)
        self.assertContains(response, eligible.source_record_id)
        self.assertNotContains(response, ineligible.source_record_id)
        self.assertEqual(other.price_observations.get().status, PriceObservation.STATUS_PUBLISHED)

    def test_a_product_shows_only_its_own_published_prices(self):
        url = reverse('presentation_detail', args=[self.package.pk])
        ProductPresentation.objects.filter(pk=self.package.pk).update(
            published=True, verified_at=datetime(2026, 1, 1, tzinfo=timezone.utc))
        self.approved(self.stage_candidate('page-6a', amount='۲۲۲'))
        page = Client().get(url).content.decode()
        self.assertNotIn('قیمت‌های منتشرشده', page)
        self.assertIn('قیمت تأییدشده، موجودی', page)
        publish(self.approved(self.stage_candidate('page-6b', amount='۳۳۳')), actor=self.reviewer)
        page = Client().get(url).content.decode()
        self.assertIn('قیمت‌های منتشرشده', page)
        self.assertIn('3,330', page)
        self.assertNotIn('2,220', page)
        self.assertNotIn('قیمت تأییدشده، موجودی', page)
        other = self.build_package(irc='0000456')
        ProductPresentation.objects.filter(pk=other.pk).update(
            published=True, verified_at=datetime(2026, 1, 1, tzinfo=timezone.utc))
        self.assertNotIn('3,330', Client().get(reverse('presentation_detail', args=[other.pk])).content.decode())


class MigrationReversibilityTests(TransactionTestCase):
    def test_pricing_0003_applies_reverses_and_reapplies(self):
        tables = connection.introspection.table_names()
        self.assertIn('pricing_priceobservation', tables)
        self.assertIn('pricing_priceobservationdecision', tables)
        from django.core.management import call_command
        call_command('migrate', 'pricing', '0002', verbosity=0)
        tables = connection.introspection.table_names()
        self.assertNotIn('pricing_priceobservation', tables)
        self.assertNotIn('pricing_priceobservationdecision', tables)
        call_command('migrate', 'pricing', verbosity=0)
        tables = connection.introspection.table_names()
        self.assertIn('pricing_priceobservation', tables)
        self.assertIn('pricing_priceobservationdecision', tables)


class DocumentationTests(SimpleTestCase):
    def test_the_record_exists_with_its_sections_date_and_suite_line(self):
        text = read(ADR)
        headings = re.findall(r'(?m)^## (.+)$', text)
        self.assertEqual(headings, ['Context', 'Decision', 'Consequences', 'Limitations',
                                    'Red checks'])
        self.assertRegex(text, r'(?m)^Date: \d{4}-\d{2}-\d{2}$')
        self.assertRegex(text, r'(?m)^Suite: `daroobank/test_price_observation_publication'
                              r'\.py`')
        self.assertIn('daroobank/test_price_observation_publication.py', text)

    def test_the_record_quotes_each_source_in_both_documents(self):
        for path, quote in QUOTES:
            with self.subTest(document=path.name, quote=quote[:40]):
                self.assertIn(quote, flat(ADR), 'the record dropped a source quotation')
                self.assertIn(quote, flat(path),
                              'the source no longer carries the quoted sentence')

    def test_the_record_is_listed_in_the_index_in_number_order(self):
        index = read(ADR_INDEX)
        entry = [line for line in index.splitlines()
                 if line.startswith('- [0242:')]
        self.assertEqual(len(entry), 1)
        numbers = [int(match.group(1)) for match in
                   re.finditer(r'(?m)^- \[(\d{4}):', index)]
        self.assertEqual(numbers, sorted(numbers))
        self.assertIn('0242-price-observation-publication.md', entry[0])

    def test_the_changelog_entry_is_first_of_its_date_with_exactly_one_changes_paragraph(self):
        lines = read(CHANGELOG).splitlines()
        headings = [index for index, line in enumerate(lines)
                    if line.startswith('## ')]
        mine = ('## 2026-11-28 — approve, compare and publish one package price '
                'observation')
        self.assertIn(mine, [lines[index] for index in headings],
                      'the entry lost its heading')
        at = lines.index(mine)
        for earlier in headings:
            if earlier < at:
                self.assertGreater(lines[earlier][3:13], '2026-11-28',
                                   'the release notes are not newest first around this entry')
        following = next((index for index in headings if index > at), len(lines))
        body = lines[at + 1:following]
        self.assertEqual(sum(1 for line in body if line.startswith('**Changes:**')), 1)
        self.assertTrue(body[1].startswith('**Changes:**'),
                        'the Changes paragraph must sit directly under the heading')

    def test_the_neighbour_documents_name_the_slice(self):
        self.assertIn('PriceObservation', read(PRICE_MODEL_DOC))
        self.assertIn('PriceObservation', read(SCHEMA_DOC))
        self.assertIn('PRICE_OBSERVATION', read(ERD_DOC).upper())
        self.assertIn('test_price_observation_publication.py', read(TESTING_DOC))

    def test_the_data_model_evidence_row_carries_this_slice_and_stays_open(self):
        rows = [line for line in read(EVIDENCE).splitlines()
                if line.startswith('| Data model and migrations')]
        self.assertEqual(len(rows), 1)
        measured, open_cell = rows[0].split('|')[2], rows[0].split('|')[3]
        self.assertIn('0242-price-observation-publication.md', measured)
        self.assertIn('PriceObservation', measured)
        self.assertIn('**Open:**', open_cell)
        for phrase in ('DATABASE_MIGRATION_PLAN.md', '0233-database-migration-plan.md',
                       'DATABASE_CONNECTION_PLAN.md', '0236-database-connection-plan.md',
                       '0.927', '1,172,320', '3.631', '2.703', '26 migrations',
                       '1,186,535', '2.42 ms', '5,001.98', 'no pooler', 'superuser',
                       'no owner', 'not a staging environment', 'not a capacity plan',
                       'nothing is implemented'):
            with self.subTest(phrase=phrase):
                if phrase in ('no owner', 'not a staging environment', 'not a capacity plan',
                              'nothing is implemented'):
                    self.assertIn(phrase, open_cell)
                else:
                    self.assertIn(phrase, measured,
                                  'a phrase another suite pins left the row')

    def test_the_record_states_the_read_trace_consequence_and_the_no_new_things(self):
        text = read(ADR)
        self.assertIn('no access trace', text)
        for absent in ('gunicorn', 'whitenoise'):
            self.assertNotIn(absent, text)

    def test_the_record_is_hard_wrapped_to_98_columns(self):
        over = [(index, len(line)) for index, line in enumerate(read(ADR).splitlines(), 1)
                if len(line) > 98]
        self.assertEqual(over, [], 'the record must be hard-wrapped to 98 columns')
