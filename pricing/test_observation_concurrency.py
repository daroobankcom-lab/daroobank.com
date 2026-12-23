"""Concurrent decisions on one price observation; synthetic PostgreSQL only.

The locked transitions in ``pricing.approvals`` must serialize so that two
reviewers (or two authors, or two publishers) acting on the same row at
the same time produce exactly one decision row and one resulting status.
"""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.db import close_old_connections, connection
from django.test import TransactionTestCase

from catalog.models import ProductPresentation
from ingestion.receipts import stage_price_with_receipt
from pricing.approvals import (ObservationConflict, approve, create_draft,
                               publish, submit_for_review)
from pricing.models import PriceObservation, PriceObservationDecision
from pricing.pipeline import promote_accepted_candidate
from pricing.reviews import product_fingerprint, record_preliminary_review
from pricing.test_workflow import csv_bytes

ROW = dict(source_record_id='conc-1', irc='۰۰۰۰۱۲۳', manufacturer='شركت فرضی',
           strength='5 میلی گرم', dosage_form='قرص', package_description='10 عدد',
           amount='۱۲۳٫۵', currency='TOMAN', category='retail', unit='package',
           effective_date='2026-01-02', source_published_date='2026-01-01')


class ObservationConcurrencyTests(TransactionTestCase):
    def setUp(self):
        User = get_user_model()
        self.stager = User.objects.create_user('obs-conc-stager', is_staff=True)
        self.stager.user_permissions.add(*Permission.objects.filter(
            content_type__app_label='pricing',
            codename__in=['view_pricecandidate', 'add_pricecandidate']))
        self.author = User.objects.create_user('obs-conc-author', is_staff=True)
        self.author.user_permissions.add(*Permission.objects.filter(
            content_type__app_label='pricing',
            codename__in=['view_pricecandidate', 'review_pricecandidate']))
        self.reviewers = [User.objects.create_user(f'obs-conc-reviewer-{i}', is_staff=True)
                          for i in range(2)]
        for reviewer in self.reviewers:
            reviewer.user_permissions.add(*Permission.objects.filter(
                content_type__app_label='pricing',
                codename__in=['view_pricecandidate', 'review_pricecandidate']))
        self.package = ProductPresentation.objects.create(
            name_fa='فرآورده ساختگی', manufacturer='شرکت فرضی', strength='۵ میلی گرم',
            dosage_form='قرص', package_description='۱۰ عدد', irc='0000123',
            source_name='نمونه', source_url='https://example.org/product')
        stage_price_with_receipt(__import__('io').BytesIO(csv_bytes([ROW])),
                                 'منبع ساختگی', 'https://example.org/feed',
                                 actor=self.stager, rights_attested=True)
        from pricing.models import PriceCandidate
        self.candidate = PriceCandidate.objects.get()
        self.observation = create_draft(candidate=self.candidate, author=self.author)

    def worker(self, fn):
        close_old_connections()
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT set_config('lock_timeout', %s, false)", ['5s'])
                cursor.execute("SET statement_timeout = '15s'")
            return fn()
        finally:
            connection.close()

    def race(self, attempts):
        barrier = Barrier(len(attempts), timeout=10)

        def attempt(fn):
            actor = get_user_model().objects.get(pk=fn[1].pk)
            barrier.wait()
            try:
                fn[0](actor)
                return 'ok'
            except ObservationConflict:
                return 'conflict'
            except PermissionDenied:
                return 'denied'

        from django.core.exceptions import PermissionDenied  # noqa: F401  (named for clarity)
        with ThreadPoolExecutor(max_workers=len(attempts)) as pool:
            futures = [pool.submit(self.worker, lambda fn=fn: attempt(fn)) for fn in attempts]
            return [f.result(timeout=20) for f in futures]

    def test_two_reviewers_approve_once(self):
        submit_for_review(self.observation, actor=self.author)
        results = self.race([
            (lambda actor: approve(self.observation, reviewer=actor), self.reviewers[0]),
            (lambda actor: approve(self.observation, reviewer=actor), self.reviewers[1]),
        ])
        self.assertCountEqual(results, ['ok', 'conflict'])
        self.assertEqual(PriceObservationDecision.objects.filter(
            action=PriceObservationDecision.APPROVE).count(), 1)
        self.observation.refresh_from_db()
        self.assertEqual(self.observation.status, PriceObservation.STATUS_APPROVED)
        self.assertIsNotNone(self.observation.verified_at)

    def test_two_authors_submit_once(self):
        results = self.race([
            (lambda actor: submit_for_review(self.observation, actor=actor), self.author),
            (lambda actor: submit_for_review(self.observation, actor=actor), self.author),
        ])
        self.assertCountEqual(results, ['ok', 'conflict'])
        self.assertEqual(PriceObservationDecision.objects.filter(
            action=PriceObservationDecision.SUBMIT).count(), 1)

    def test_two_publishers_publish_once(self):
        submit_for_review(self.observation, actor=self.author)
        approve(self.observation, reviewer=self.reviewers[0])
        results = self.race([
            (lambda actor: publish(self.observation, actor=actor), self.reviewers[0]),
            (lambda actor: publish(self.observation, actor=actor), self.reviewers[1]),
        ])
        # Either the approver publishes first (the other then conflicts on
        # the status) or the non-approver is denied first; exactly one wins.
        self.assertIn(sorted(results), [['conflict', 'ok'], ['denied', 'ok']])
        self.assertEqual(PriceObservationDecision.objects.filter(
            action=PriceObservationDecision.PUBLISH).count(), 1)
        self.observation.refresh_from_db()
        self.assertEqual(self.observation.status, PriceObservation.STATUS_PUBLISHED)

    def test_two_drafts_of_one_candidate_create_once(self):
        import io
        from pricing.models import PriceCandidate
        stage_price_with_receipt(io.BytesIO(csv_bytes([dict(ROW, source_record_id='conc-2')])),
                                 'منبع ساختگی', 'https://example.org/feed',
                                 actor=self.stager, rights_attested=True)
        candidate = PriceCandidate.objects.get(source_record_id='conc-2')
        results = self.race([
            (lambda actor: create_draft(candidate=candidate, author=actor), self.author),
            (lambda actor: create_draft(candidate=candidate, author=actor), self.author),
        ])
        self.assertCountEqual(results, ['ok', 'conflict'])
        self.assertEqual(PriceObservation.objects.filter(candidate_id=candidate.pk).count(), 1)

    def test_two_promotions_of_one_candidate_create_one_draft(self):
        import io
        from pricing.models import PriceCandidate
        stage_price_with_receipt(io.BytesIO(csv_bytes([dict(ROW, source_record_id='conc-3')])),
                                 'منبع ساختگی', 'https://example.org/feed',
                                 actor=self.stager, rights_attested=True)
        candidate = PriceCandidate.objects.get(source_record_id='conc-3')
        record_preliminary_review(
            candidate_id=candidate.pk, actor=self.reviewers[0],
            decision='accept_suggestion', reason='پذیرش صرفاً آزمایشی است.',
            expected_review=0, expected_product=self.package.pk,
            expected_product_hash=product_fingerprint(self.package))
        results = self.race([
            (lambda actor: promote_accepted_candidate(candidate_id=candidate.pk, actor=actor),
             self.author),
            (lambda actor: promote_accepted_candidate(candidate_id=candidate.pk, actor=actor),
             self.author),
        ])
        # Both callers succeed with the same draft: the loser of the
        # candidate lock returns the winner's observation, never a second.
        self.assertCountEqual(results, ['ok', 'ok'])
        self.assertEqual(PriceObservation.objects.filter(candidate_id=candidate.pk).count(), 1)
