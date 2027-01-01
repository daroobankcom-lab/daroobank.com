"""Concurrent decisions on one price observation; synthetic PostgreSQL only.

The locked transitions in ``pricing.approvals`` must serialize so that two
reviewers (or two authors, or two publishers) acting on the same row at
the same time produce exactly one decision row and one resulting status.
"""
import io
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied
from django.db import close_old_connections, connection, transaction
from django.test import TransactionTestCase

from catalog.models import ProductPresentation
from ingestion.receipts import stage_price_with_receipt
from pricing import approvals
from pricing.approvals import (ObservationConflict, approve, create_draft,
                               publish, reject, re_review, submit_for_review)
from pricing.models import PriceCandidate, PriceObservation, PriceObservationDecision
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
            codename__in=['view_pricecandidate', 'add_pricecandidate', 'review_pricecandidate']))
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
        stage_price_with_receipt(io.BytesIO(csv_bytes([ROW])),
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

    def test_two_reviewers_start_one_fresh_cycle(self):
        submit_for_review(self.observation, actor=self.author)
        approve(self.observation, reviewer=self.reviewers[0])
        third = get_user_model().objects.create_user('obs-conc-fresh-third', is_staff=True)
        third.user_permissions.add(*Permission.objects.filter(
            content_type__app_label='pricing',
            codename__in=['view_pricecandidate', 'review_pricecandidate']))
        results = self.race([
            (lambda actor: re_review(self.observation, reviewer=actor,
                                     reason='بازبینی تازه برای تغییر شواهد'),
             self.reviewers[1]),
            (lambda actor: re_review(self.observation, reviewer=actor,
                                     reason='بازبینی تازه برای تغییر شواهد'), third),
        ])
        self.assertCountEqual(results, ['ok', 'conflict'])
        self.observation.refresh_from_db()
        self.assertEqual(self.observation.status, PriceObservation.STATUS_SUBMITTED)
        self.assertEqual(self.observation.review_cycle, 2)
        self.assertTrue(self.observation.re_review_required)
        self.assertEqual(self.observation.decisions.filter(
            action=PriceObservationDecision.SUBMIT).count(), 2)
        self.assertEqual(self.observation.decisions.filter(
            action=PriceObservationDecision.APPROVE).count(), 1)

    def test_two_fresh_reviewers_approve_only_once(self):
        submit_for_review(self.observation, actor=self.author)
        approve(self.observation, reviewer=self.reviewers[0])
        re_review(self.observation, reviewer=self.reviewers[1],
                  reason='دوره تازه برای بررسی مستقل')
        third = get_user_model().objects.create_user('obs-conc-fresh-approver', is_staff=True)
        third.user_permissions.add(*Permission.objects.filter(
            content_type__app_label='pricing',
            codename__in=['view_pricecandidate', 'review_pricecandidate']))
        results = self.race([
            (lambda actor: approve(self.observation, reviewer=actor), self.reviewers[1]),
            (lambda actor: approve(self.observation, reviewer=actor), third),
        ])
        self.assertCountEqual(results, ['ok', 'conflict'])
        self.observation.refresh_from_db()
        self.assertEqual(self.observation.status, PriceObservation.STATUS_APPROVED)
        self.assertEqual(self.observation.review_cycle, 2)
        self.assertFalse(self.observation.re_review_required)
        self.assertEqual(self.observation.decisions.filter(
            action=PriceObservationDecision.APPROVE).count(), 2)

    def test_re_review_rechecks_account_inside_transaction(self):
        submit_for_review(self.observation, actor=self.author)
        approve(self.observation, reviewer=self.reviewers[0])
        permission = Permission.objects.get(content_type__app_label='pricing',
                                            codename='review_pricecandidate')
        before = list(self.observation.decisions.values_list('pk', flat=True))
        for withdrawn in ('permission', 'active'):
            with self.subTest(withdrawn=withdrawn):
                account = get_user_model().objects.get(pk=self.reviewers[1].pk)
                account.user_permissions.add(permission)
                get_user_model().objects.filter(pk=account.pk).update(is_active=True)
                account = get_user_model().objects.get(pk=account.pk)
                self.assertTrue(account.has_perm('pricing.review_pricecandidate'))

                def attempt():
                    try:
                        re_review(self.observation, reviewer=account,
                                  reason='درخواست بازبینی تازه')
                        return 'ok'
                    except PermissionDenied:
                        return 'denied'

                def withdraw():
                    if withdrawn == 'permission':
                        get_user_model().objects.get(pk=account.pk).user_permissions.remove(permission)
                    else:
                        get_user_model().objects.filter(pk=account.pk).update(is_active=False)

                self.assertEqual(self.change_while_waiting(
                    PriceObservation.objects.filter(pk=self.observation.pk), attempt, withdraw),
                    'denied')
                self.observation.refresh_from_db()
                self.assertEqual(self.observation.status, PriceObservation.STATUS_APPROVED)
                self.assertEqual(list(self.observation.decisions.values_list('pk', flat=True)), before)

    def test_fresh_approval_rechecks_account_inside_transaction(self):
        submit_for_review(self.observation, actor=self.author)
        approve(self.observation, reviewer=self.reviewers[0])
        re_review(self.observation, reviewer=self.reviewers[1],
                  reason='دوره تازه برای تأیید مستقل')
        permission = Permission.objects.get(content_type__app_label='pricing',
                                            codename='review_pricecandidate')
        for withdrawn in ('permission', 'active'):
            with self.subTest(withdrawn=withdrawn):
                account = get_user_model().objects.get(pk=self.reviewers[1].pk)
                account.user_permissions.add(permission)
                get_user_model().objects.filter(pk=account.pk).update(is_active=True)
                account = get_user_model().objects.get(pk=account.pk)
                self.assertTrue(account.has_perm('pricing.review_pricecandidate'))

                def attempt():
                    try:
                        approve(self.observation, reviewer=account)
                        return 'ok'
                    except PermissionDenied:
                        return 'denied'

                def withdraw():
                    if withdrawn == 'permission':
                        get_user_model().objects.get(pk=account.pk).user_permissions.remove(permission)
                    else:
                        get_user_model().objects.filter(pk=account.pk).update(is_active=False)

                self.assertEqual(self.change_while_waiting(
                    PriceObservation.objects.filter(pk=self.observation.pk), attempt, withdraw),
                    'denied')
                self.observation.refresh_from_db()
                self.assertEqual(self.observation.status, PriceObservation.STATUS_SUBMITTED)
                self.assertTrue(self.observation.re_review_required)
                self.assertEqual(self.observation.decisions.filter(
                    action=PriceObservationDecision.APPROVE).count(), 1)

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
        # The loser of the candidate lock finds the winner's draft and is refused.
        self.assertCountEqual(results, ['ok', 'conflict'])
        self.assertEqual(PriceObservation.objects.filter(candidate_id=candidate.pk).count(), 1)

    def change_while_waiting(self, rows, attempt, change, *, by_lock_holder=False):
        """Hold the row lock, let ``attempt`` queue behind it, apply ``change``, then release.

        The change commits first on its own connection, or together with the
        release when the lock holder makes it.
        """
        with ThreadPoolExecutor(max_workers=2) as pool:
            with transaction.atomic():
                rows.select_for_update().get()
                future = pool.submit(self.worker, attempt)
                deadline = time.monotonic() + 10
                while True:
                    with connection.cursor() as cursor:
                        cursor.execute('SELECT count(*) FROM pg_locks WHERE NOT granted '
                                       'AND %s = ANY(pg_blocking_pids(pid))',
                                       [connection.connection.info.backend_pid])
                        if cursor.fetchone()[0]:
                            break
                    self.assertLess(time.monotonic(), deadline, 'the write never waited for the row lock')
                    time.sleep(0.02)
                if by_lock_holder:
                    change()
                else:
                    pool.submit(self.worker, change).result(timeout=10)
            return future.result(timeout=20)

    def publish_while_locked(self, change):
        """Commit ``change`` while a publication that already started waits for the row lock."""
        submit_for_review(self.observation, actor=self.author)
        approve(self.observation, reviewer=self.reviewers[0])
        publisher = get_user_model().objects.get(pk=self.reviewers[0].pk)
        # A passed entry check, with the old permissions cached on the caller's object.
        self.assertTrue(publisher.has_perm('pricing.review_pricecandidate'))

        def attempt():
            try:
                publish(self.observation, actor=publisher)
                return 'ok'
            except PermissionDenied:
                return 'denied'

        outcome = self.change_while_waiting(
            PriceObservation.objects.filter(pk=self.observation.pk), attempt, change)
        self.observation.refresh_from_db()
        published = PriceObservationDecision.objects.filter(action=PriceObservationDecision.PUBLISH).count()
        return outcome, self.observation.status, self.observation.published_at is not None, published

    def test_permission_revoked_while_publication_waits_is_seen(self):
        permission = Permission.objects.get(content_type__app_label='pricing', codename='review_pricecandidate')
        self.assertEqual(
            self.publish_while_locked(lambda: self.reviewers[0].user_permissions.remove(permission)),
            ('denied', PriceObservation.STATUS_APPROVED, False, 0))

    def test_account_deactivated_while_publication_waits_is_seen(self):
        self.assertEqual(
            self.publish_while_locked(
                lambda: get_user_model().objects.filter(pk=self.reviewers[0].pk).update(is_active=False)),
            ('denied', PriceObservation.STATUS_APPROVED, False, 0))

    def test_unrelated_change_while_publication_waits_does_not_block_it(self):
        self.assertEqual(
            self.publish_while_locked(
                lambda: get_user_model().objects.filter(pk=self.reviewers[1].pk).update(is_active=False)),
            ('ok', PriceObservation.STATUS_PUBLISHED, True, 1))

    def test_approval_and_rejection_racing_record_one_decision(self):
        submit_for_review(self.observation, actor=self.author)
        results = self.race([
            (lambda actor: approve(self.observation, reviewer=actor), self.reviewers[0]),
            (lambda actor: reject(self.observation, reviewer=actor, reason='رد صرفاً آزمایشی است.'),
             self.reviewers[1]),
        ])
        self.assertCountEqual(results, ['ok', 'conflict'])
        self.observation.refresh_from_db()
        decisions = list(self.observation.decisions.order_by('pk').values_list('action', 'actor_id'))
        # The one recorded decision, its actor and the row's state all describe the same winner.
        self.assertIn((self.observation.status, self.observation.verified_at is not None, decisions), [
            ('approved', True, [('submit', self.author.pk), ('approve', self.reviewers[0].pk)]),
            ('draft', False, [('submit', self.author.pk), ('reject', self.reviewers[1].pk)])])

    def test_access_withdrawn_while_a_review_decision_waits_is_seen(self):
        permission = Permission.objects.get(content_type__app_label='pricing', codename='review_pricecandidate')
        account = get_user_model().objects.filter(pk=self.reviewers[0].pk)
        submit_for_review(self.observation, actor=self.author)
        decisions = {
            'approve': lambda actor: approve(self.observation, reviewer=actor),
            'reject': lambda actor: reject(self.observation, reviewer=actor, reason='رد صرفاً آزمایشی است.'),
        }
        withdrawals = {
            'permission': lambda: self.reviewers[0].user_permissions.remove(permission),
            'active': lambda: account.update(is_active=False),
            'staff': lambda: account.update(is_staff=False),
        }
        for action, decide in decisions.items():
            for name, withdraw in withdrawals.items():
                with self.subTest(action=action, withdrawn=name):
                    account.update(is_active=True, is_staff=True)
                    self.reviewers[0].user_permissions.add(permission)
                    reviewer = account.get()
                    self.assertTrue(reviewer.has_perm('pricing.review_pricecandidate'))

                    def attempt():
                        try:
                            decide(reviewer)
                            return 'ok'
                        except PermissionDenied:
                            return 'denied'

                    self.assertEqual(self.change_while_waiting(
                        PriceObservation.objects.filter(pk=self.observation.pk), attempt, withdraw), 'denied')
                    self.observation.refresh_from_db()
                    self.assertEqual((self.observation.status, self.observation.verified_at), ('submitted', None))
                    self.assertEqual(list(self.observation.decisions.values_list('action', flat=True)), ['submit'])

    def test_account_withdrawn_while_a_submission_waits_is_seen(self):
        account = get_user_model().objects.filter(pk=self.author.pk)
        for withdrawn in ('is_active', 'is_staff'):
            with self.subTest(withdrawn=withdrawn):
                account.update(is_active=True, is_staff=True)
                author = account.get()

                def attempt():
                    try:
                        submit_for_review(self.observation, actor=author)
                        return 'ok'
                    except PermissionDenied:
                        return 'denied'

                self.assertEqual(self.change_while_waiting(
                    PriceObservation.objects.filter(pk=self.observation.pk), attempt,
                    lambda: account.update(**{withdrawn: False})), 'denied')
                self.observation.refresh_from_db()
                self.assertEqual((self.observation.status, self.observation.decisions.count()), ('draft', 0))

    def promote_while_locked(self, change, **options):
        from pricing.models import PriceCandidate
        stage_price_with_receipt(io.BytesIO(csv_bytes([dict(ROW, source_record_id='conc-4')])),
                                 'منبع ساختگی', 'https://example.org/feed',
                                 actor=self.stager, rights_attested=True)
        candidate = PriceCandidate.objects.get(source_record_id='conc-4')
        review = record_preliminary_review(
            candidate_id=candidate.pk, actor=self.reviewers[0],
            decision='accept_suggestion', reason='پذیرش صرفاً آزمایشی است.',
            expected_review=0, expected_product=self.package.pk,
            expected_product_hash=product_fingerprint(self.package))
        author = get_user_model().objects.get(pk=self.author.pk)
        self.assertTrue(author.has_perm('pricing.add_pricecandidate'))

        def attempt():
            try:
                promote_accepted_candidate(candidate_id=candidate.pk, actor=author)
                return 'ok'
            except PermissionDenied:
                return 'denied'
            except ObservationConflict:
                return 'conflict'

        outcome = self.change_while_waiting(PriceCandidate.objects.filter(pk=candidate.pk), attempt,
                                            lambda: change(candidate, review), **options)
        return outcome, PriceObservation.objects.filter(candidate_id=candidate.pk).count()

    def test_review_withdrawn_while_promotion_waits_is_seen(self):
        from pricing.models import PriceCandidateReview

        def defer(candidate, review):
            # The review service holds the candidate lock while it records a decision.
            PriceCandidateReview.objects.create(
                candidate=candidate, reviewer=self.reviewers[1], decision=PriceCandidateReview.DEFER,
                reason='نیاز به بررسی بیشتر است.', candidate_payload_sha256=candidate.payload_sha256,
                review_snapshot=review.review_snapshot)

        self.assertEqual(self.promote_while_locked(defer, by_lock_holder=True), ('conflict', 0))

    def test_evidence_changed_while_a_decision_waits_is_seen(self):
        """Approval and publication lock the candidate too, so neither can use a version being replaced."""
        candidates = PriceCandidate.objects.filter(pk=self.candidate.pk)
        submit_for_review(self.observation, actor=self.author)
        for decide in (lambda: approve(self.observation, reviewer=self.reviewers[0]),
                       lambda: publish(self.observation, actor=self.reviewers[0])):
            def attempt(decide=decide):
                try:
                    decide()
                    return 'ok'
                except ObservationConflict:
                    return 'conflict'

            before = PriceObservation.objects.values('status', 'published_at').get(pk=self.observation.pk)
            with self.subTest(status=before['status']):
                self.assertEqual(self.change_while_waiting(
                    candidates, attempt, lambda: candidates.update(source_rights_attested=False),
                    by_lock_holder=True), 'conflict')
                self.assertEqual(PriceObservation.objects.values('status', 'published_at').get(
                    pk=self.observation.pk), before)
            candidates.update(source_rights_attested=True)
            self.assertEqual(attempt(), 'ok')

    def test_approving_a_newer_price_never_waits_for_the_older_one_being_published(self):
        """The newer row refers to the older one; waiting for it there would deadlock on the package."""
        submit_for_review(self.observation, actor=self.author)
        approve(self.observation, reviewer=self.reviewers[0])
        stage_price_with_receipt(
            io.BytesIO(csv_bytes([dict(ROW, source_record_id='conc-newer', effective_date='2026-02-02')])),
            'منبع ساختگی', 'https://example.org/feed', actor=self.stager, rights_attested=True)
        newer = create_draft(candidate=PriceCandidate.objects.get(source_record_id='conc-newer'), author=self.author)
        submit_for_review(newer, actor=self.author)
        holding, release = Event(), Event()
        check = approvals._require_current_package

        def check_after_release(locked):
            if locked.pk == self.observation.pk:
                holding.set()
                self.assertTrue(release.wait(timeout=10))
            return check(locked)

        with patch.object(approvals, '_require_current_package', check_after_release), \
                ThreadPoolExecutor(max_workers=2) as pool:
            published = pool.submit(self.worker, lambda: publish(self.observation, actor=self.reviewers[0]))
            try:
                self.assertTrue(holding.wait(timeout=10))
                pool.submit(self.worker, lambda: approve(newer, reviewer=self.reviewers[1])).result(timeout=20)
            finally:
                release.set()
            published.result(timeout=20)
        newer.refresh_from_db()
        self.assertEqual(newer.previous_observation_id, self.observation.pk)
        self.assertEqual([row.status for row in PriceObservation.objects.order_by('pk')], ['published', 'approved'])

    def test_an_old_page_loses_to_a_rejection_and_resubmission_it_waited_for(self):
        """Same status before and after the wait; only the recorded decisions tell the rounds apart."""
        submit_for_review(self.observation, actor=self.author)
        seen = self.observation.decisions.order_by('-pk').first().pk

        def attempt():
            try:
                approve(self.observation, reviewer=self.reviewers[0], expected_decision=seen)
                return 'ok'
            except ObservationConflict:
                return 'conflict'

        def another_round():
            row = PriceObservation.objects.get(pk=self.observation.pk)
            reject(row, reviewer=self.reviewers[1], reason='رد صرفاً آزمایشی است.')
            submit_for_review(row, actor=self.author)

        self.assertEqual(self.change_while_waiting(
            PriceObservation.objects.filter(pk=self.observation.pk), attempt, another_round,
            by_lock_holder=True), 'conflict')
        self.assertFalse(PriceObservationDecision.objects.filter(action='approve').exists())

    def test_add_permission_revoked_while_promotion_waits_is_seen(self):
        permission = Permission.objects.get(content_type__app_label='pricing', codename='add_pricecandidate')
        self.assertEqual(
            self.promote_while_locked(lambda *_: self.author.user_permissions.remove(permission)),
            ('denied', 0))
