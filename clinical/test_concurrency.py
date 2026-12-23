"""PostgreSQL concurrent evidence and triage checks with synthetic data."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier, Event, current_thread
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.db import OperationalError, close_old_connections, connection
from django.test import TransactionTestCase
from django.utils import timezone

from .evidence import MAX_REFERENCES, add_reference, evidence_state, reference_fingerprint, reviewed_evidence
from .models import (ClinicalCitationCheck, ClinicalDraftReview, ClinicalPublication, ClinicalReferenceAssertion,
                     ClinicalReviewerQualification, ClinicalStatement)
from .publications import publish_draft, record_periodic_review
from .qualifications import current_qualification, record_qualification
from .services import DraftConflict, create_draft, review_draft
from .statements import add_statement, record_citation_check
from .synthetic_test_support import check_citation, make_statement, qualify_reviewer, statement_payload


class ClinicalConcurrentEvidenceTests(TransactionTestCase):
    def setUp(self):
        User = get_user_model()
        self.author = User.objects.create_user('concurrent-evidence-author', is_staff=True)
        self.actors = [User.objects.create_user(f'concurrent-evidence-{i}', is_staff=True) for i in range(2)]
        permissions = list(Permission.objects.filter(content_type__app_label='clinical',
                           codename__in=['view_clinicaldraft', 'add_clinicaldraft', 'review_clinicaldraft']))
        for user in [self.author, *self.actors]:
            user.user_permissions.add(*permissions)
        self.draft = create_draft(actor=self.author, data={
            'subject': 'موضوع فرضی', 'audience': 'patient', 'title': 'عنوان ساختگی',
            'statement': 'متن ساختگی جهت آزمایش هم‌زمانی.', 'reference_title': 'ارجاع اصلی ساختگی',
            'reference_url': 'https://example.org/primary', 'reference_location': 'بخش فرضی',
            'reference_author': '', 'reference_version': '', 'reference_published_on': None, 'reference_accessed_on': None,
        })
        self.ref = {'reference_title': 'ارجاع ساختگی', 'reference_url': 'https://example.org/reference',
                    'reference_location': 'بخش فرضی', 'reference_author': '', 'reference_version': '',
                    'reference_published_on': None, 'reference_accessed_on': None, 'relation': 'supports'}

    def race(self, funcs):
        barrier = Barrier(2, timeout=10)
        def worker(index):
            close_old_connections()
            try:
                actor = get_user_model().objects.get(pk=self.actors[index].pk)
                with connection.cursor() as cursor:
                    cursor.execute("SET lock_timeout = '5s'")
                    cursor.execute("SET statement_timeout = '10s'")
                barrier.wait()
                try:
                    funcs[index](actor)
                    return 'created'
                except DraftConflict:
                    return 'conflict'
            finally:
                connection.close()
        with ThreadPoolExecutor(max_workers=2) as pool:
            return list(pool.map(worker, range(2)))

    def additions(self, fingerprint, titles):
        def operation(title):
            return lambda actor: add_reference(actor=actor, draft_id=self.draft.pk,
                data={**self.ref, 'reference_title': title}, expected_draft_hash=self.draft.payload_sha256,
                expected_evidence_hash=fingerprint)
        return [operation(title) for title in titles]

    def test_two_stale_additions_create_only_one_assertion(self):
        initial = evidence_state(self.draft)['fingerprint']
        self.assertCountEqual(self.race(self.additions(initial, ['یک ارجاع فرضی', 'ارجاع فرضی دیگر'])),
                              ['created', 'conflict'])
        self.assertEqual(ClinicalReferenceAssertion.objects.filter(draft=self.draft).count(), 1)
        self.assertEqual(evidence_state(self.draft)['status'], 'available')

    def test_cap_is_not_exceeded_by_concurrent_additions(self):
        for i in range(MAX_REFERENCES - 1):
            state = evidence_state(self.draft)
            add_reference(actor=self.actors[0], draft_id=self.draft.pk,
                data={**self.ref, 'reference_title': f'ارجاع ساختگی {i}'}, expected_draft_hash=self.draft.payload_sha256,
                expected_evidence_hash=state['fingerprint'])
        state = evidence_state(self.draft)
        self.assertCountEqual(self.race(self.additions(state['fingerprint'], ['آخرین ارجاع الف', 'آخرین ارجاع ب'])),
                              ['created', 'conflict'])
        self.assertEqual(ClinicalReferenceAssertion.objects.filter(draft=self.draft).count(), MAX_REFERENCES)
        self.assertEqual(evidence_state(self.draft)['status'], 'available')

    def test_two_reviewers_of_same_version_record_one_and_one_conflicts(self):
        initial = evidence_state(self.draft)['fingerprint']
        def review(actor):
            review_draft(actor=actor, draft_id=self.draft.pk, decision='defer',
                reason='این ارجاع ساختگی نیاز به بررسی دارد.', expected_review=0,
                expected_hash=self.draft.payload_sha256, expected_evidence_hash=initial)
        self.assertCountEqual(self.race([review, review]), ['created', 'conflict'])
        event = ClinicalDraftReview.objects.get(draft=self.draft)
        self.assertEqual(event.review_snapshot['evidence_fingerprint'], initial)
        self.assertEqual(event.review_snapshot['evidence_snapshot'], [])

    def test_review_locks_existing_reference_but_later_bypass_can_stale_snapshot(self):
        initial = evidence_state(self.draft)['fingerprint']
        reference, _ = add_reference(actor=self.actors[0], draft_id=self.draft.pk, data=self.ref,
            expected_draft_hash=self.draft.payload_sha256, expected_evidence_hash=initial)
        current = evidence_state(self.draft)['fingerprint']
        ready, resume = Event(), Event()
        review_thread = []
        def paused_evidence(draft, **kwargs):
            state = evidence_state(draft, **kwargs)
            if review_thread and current_thread() is review_thread[0]:
                ready.set()
                if not resume.wait(8):
                    raise TimeoutError('Synthetic evidence review did not resume')
            return state
        def worker(fn, lock_timeout='2s'):
            close_old_connections()
            try:
                with connection.cursor() as cursor:
                    cursor.execute("SELECT set_config('lock_timeout', %s, false)", [lock_timeout])
                    cursor.execute("SET statement_timeout = '10s'")
                return fn()
            finally:
                connection.close()
        def review():
            review_thread.append(current_thread())
            actor = get_user_model().objects.get(pk=self.actors[1].pk)
            return review_draft(actor=actor, draft_id=self.draft.pk, decision='defer',
                reason='این ارجاع ساختگی نیاز به بررسی دارد.', expected_review=0,
                expected_hash=self.draft.payload_sha256, expected_evidence_hash=current).pk
        def bypass():
            changed = {**self.ref, 'reference_title': 'تغییر ساختگی با bypass'}
            # A bypass writer can make a new coherent payload/hash pair, not
            # merely corrupt an existing one, without locking the draft.
            return ClinicalReferenceAssertion.objects.filter(pk=reference.pk).update(
                reference_title=changed['reference_title'],
                payload_sha256=reference_fingerprint(changed, self.draft.pk, self.draft.payload_sha256))
        with patch('clinical.evidence.evidence_state', side_effect=paused_evidence):
            with ThreadPoolExecutor(max_workers=2) as pool:
                future = pool.submit(worker, review)
                try:
                    self.assertTrue(ready.wait(8), 'Review did not finish reading evidence under lock')
                    with self.assertRaises(OperationalError):
                        pool.submit(worker, bypass, '300ms').result(timeout=10)
                finally:
                    resume.set()
                event = ClinicalDraftReview.objects.get(pk=future.result(timeout=10))
                self.assertEqual(pool.submit(worker, bypass).result(timeout=10), 1)
        self.assertEqual(event.review_snapshot['evidence_fingerprint'], current)
        self.assertEqual(event.review_snapshot['evidence_snapshot'][0]['reference']['reference_title'], self.ref['reference_title'])
        after = evidence_state(self.draft)
        self.assertEqual(after['status'], 'available')
        self.assertNotEqual(after['fingerprint'], current)
        self.assertEqual(after['snapshot'][0]['reference']['reference_title'], 'تغییر ساختگی با bypass')
        self.assertEqual(reviewed_evidence(event)['status'], 'available')
        self.assertEqual(ClinicalDraftReview.objects.count(), 1)

    def test_review_and_reference_addition_share_draft_lock(self):
        initial = evidence_state(self.draft)['fingerprint']
        def add(actor):
            add_reference(actor=actor, draft_id=self.draft.pk, data=self.ref,
                          expected_draft_hash=self.draft.payload_sha256, expected_evidence_hash=initial)
        def review(actor):
            review_draft(actor=actor, draft_id=self.draft.pk, decision='defer',
                reason='این ارجاع ساختگی نیاز به بررسی دارد.', expected_review=0,
                expected_hash=self.draft.payload_sha256, expected_evidence_hash=initial)
        add_result, review_result = self.race([add, review])
        self.assertEqual(add_result, 'created')
        self.assertEqual(ClinicalReferenceAssertion.objects.filter(draft=self.draft).count(), 1)
        if review_result == 'created':
            review_event = ClinicalDraftReview.objects.get(draft=self.draft)
            self.assertEqual(review_event.review_snapshot['evidence_snapshot'], [])
            self.assertEqual(review_event.review_snapshot['evidence_fingerprint'], initial)
            self.assertNotEqual(evidence_state(self.draft)['fingerprint'], initial)
        else:
            self.assertEqual(review_result, 'conflict')
            self.assertFalse(ClinicalDraftReview.objects.filter(draft=self.draft).exists())


class ClinicalConcurrentGovernanceTests(TransactionTestCase):
    """Two staff members act on the same typed evidence at once. ADR 0245."""
    race = ClinicalConcurrentEvidenceTests.race
    REASON = 'دلیل ساختگی برای آزمون هم‌زمانی گزاره‌ها'

    def setUp(self):
        User = get_user_model()
        permissions = list(Permission.objects.filter(content_type__app_label='clinical'))
        self.author, self.reviewer, *self.actors = [
            User.objects.create_user(f'concurrent-governance-{index}', is_staff=True) for index in range(4)]
        for account in (self.author, self.reviewer, *self.actors):
            account.user_permissions.add(*permissions)
        for account in (self.reviewer, *self.actors):
            qualify_reviewer(account)
        self.draft = create_draft(actor=self.author, data={
            'subject': 'موضوع فرضی گزاره', 'audience': 'patient', 'title': 'عنوان ساختگی',
            'statement': 'متن ساختگی جهت آزمایش هم‌زمانی.', 'reference_title': 'ارجاع اصلی ساختگی',
            'reference_url': 'https://example.org/primary', 'reference_location': 'بخش فرضی',
            'reference_author': '', 'reference_version': '', 'reference_published_on': None,
            'reference_accessed_on': None})
        self.statement, self.citation = make_statement(self.author, self.draft)

    def check(self, outcome, expected=0):
        return lambda actor: record_citation_check(
            actor=actor, citation_id=self.citation.pk, outcome=outcome, note=self.REASON,
            expected_citation_hash=self.citation.payload_sha256, expected_check_id=expected)

    def approved(self):
        check = check_citation(self.reviewer, self.citation)
        fingerprint = evidence_state(self.draft)['fingerprint']
        review = review_draft(actor=self.reviewer, draft_id=self.draft.pk, decision='approve', reason=self.REASON,
                              expected_review=0, expected_hash=self.draft.payload_sha256,
                              expected_evidence_hash=fingerprint)
        return check, dict(
            draft_id=self.draft.pk, expected_draft_hash=self.draft.payload_sha256,
            expected_evidence_hash=fingerprint, expected_review_id=review.pk, expected_supersedes_id=None,
            scope_notice='محدوده ساختگی فقط برای آزمون.',
            next_review_due_on=timezone.localdate() + timedelta(days=30))

    def test_two_opposite_source_checks_keep_only_the_first(self):
        self.assertCountEqual(self.race([self.check('confirmed'), self.check('mismatch')]), ['created', 'conflict'])
        self.assertEqual(ClinicalCitationCheck.objects.count(), 1)

    def test_release_holds_the_draft_until_it_commits(self):
        """Pause a release after it has read the evidence: a mismatch has to wait, not slip in between."""
        check, publish = self.approved()
        ready, resume, releasing = Event(), Event(), []

        def paused(draft, **kwargs):
            state = evidence_state(draft, **kwargs)
            if releasing and current_thread() is releasing[0]:
                ready.set()
                if not resume.wait(8):
                    raise TimeoutError('Synthetic release did not resume')
            return state

        def worker(fn, actor, lock_timeout):
            close_old_connections()
            try:
                with connection.cursor() as cursor:
                    cursor.execute("SELECT set_config('lock_timeout', %s, false)", [lock_timeout])
                    cursor.execute("SET statement_timeout = '10s'")
                return fn(get_user_model().objects.get(pk=actor.pk))
            finally:
                connection.close()

        def release(actor):
            releasing.append(current_thread())
            return publish_draft(actor=actor, **publish)
        mismatch = self.check('mismatch', expected=check.pk)
        with patch('clinical.publications.evidence_state', side_effect=paused), \
                ThreadPoolExecutor(max_workers=2) as pool:
            future = pool.submit(worker, release, self.actors[0], '2s')
            try:
                self.assertTrue(ready.wait(8), 'Release did not reach the evidence read')
                with self.assertRaises((DraftConflict, OperationalError)):
                    pool.submit(worker, mismatch, self.actors[1], '300ms').result(timeout=10)
                self.assertEqual(ClinicalCitationCheck.objects.count(), 1)
            finally:
                resume.set()
            publication = future.result(timeout=10)
            self.assertEqual(pool.submit(worker, mismatch, self.actors[1], '2s').result(timeout=10).outcome,
                             'mismatch')
        self.assertEqual(publication.statements_snapshot[0]['citations'][0]['check']['id'], check.pk)

    def test_a_mismatch_recorded_during_release_is_never_published_over(self):
        check, publish = self.approved()
        published, mismatch = self.race([lambda actor: publish_draft(actor=actor, **publish),
                                         self.check('mismatch', expected=check.pk)])
        # The draft lock orders them: either the release came first, or the mismatch stopped it.
        self.assertEqual(mismatch, 'created')
        self.assertEqual(ClinicalPublication.objects.count(), 1 if published == 'created' else 0)
        for publication in ClinicalPublication.objects.all():
            frozen = publication.statements_snapshot[0]['citations'][0]['check']
            self.assertEqual((frozen['id'], frozen['outcome']), (check.pk, 'confirmed'))

    def test_two_publishers_release_one_version(self):
        _check, publish = self.approved()
        self.assertCountEqual(self.race([lambda actor: publish_draft(actor=actor, **publish)] * 2),
                              ['created', 'conflict'])
        self.assertEqual(ClinicalPublication.objects.count(), 1)

    def test_two_stale_statement_additions_create_only_one(self):
        """Only the draft lock orders these: a new row is not there yet for a row lock to hold."""
        initial = evidence_state(self.draft)['fingerprint']

        def add(body):
            return lambda actor: add_statement(
                actor=actor, draft_id=self.draft.pk, data=statement_payload(body=body),
                expected_draft_hash=self.draft.payload_sha256, expected_evidence_hash=initial)
        self.assertCountEqual(self.race([add('گزاره ساختگی الف.'), add('گزاره ساختگی ب.')]), ['created', 'conflict'])
        self.assertEqual(ClinicalStatement.objects.count(), 2)

    def test_a_statement_added_during_approval_is_never_covered_by_it(self):
        check_citation(self.reviewer, self.citation)
        initial = evidence_state(self.draft)['fingerprint']

        def approve(actor):
            review_draft(actor=actor, draft_id=self.draft.pk, decision='approve', reason=self.REASON,
                         expected_review=0, expected_hash=self.draft.payload_sha256, expected_evidence_hash=initial)

        def add(actor):
            add_statement(actor=actor, draft_id=self.draft.pk, data=statement_payload(body='گزاره ساختگی هم‌زمان.'),
                          expected_draft_hash=self.draft.payload_sha256, expected_evidence_hash=initial)
        approval, addition = self.race([approve, add])
        self.assertEqual(addition, 'created')
        self.assertEqual(ClinicalStatement.objects.count(), 2)
        reviews = list(ClinicalDraftReview.objects.all())
        self.assertEqual(len(reviews), 1 if approval == 'created' else 0)
        for review in reviews:
            self.assertEqual(len(review.review_snapshot['statement_snapshot']), 1)
            self.assertNotEqual(evidence_state(self.draft)['fingerprint'],
                                review.review_snapshot['evidence_fingerprint'])

    def test_two_managers_cannot_both_change_one_reviewers_qualification(self):
        entry = current_qualification(self.reviewer.pk)

        def withdraw(actor):
            record_qualification(actor=actor, reviewer_id=self.reviewer.pk, profession='pharmacist',
                                 decision='withdrawn', basis=self.REASON, expected_entry_id=entry.pk)

        def renew(actor):
            record_qualification(actor=actor, reviewer_id=self.reviewer.pk, profession='pharmacist',
                                 decision='recognized', basis=self.REASON, expected_entry_id=entry.pk,
                                 valid_until=timezone.localdate() + timedelta(days=60))
        self.assertCountEqual(self.race([withdraw, renew]), ['created', 'conflict'])
        self.assertEqual(ClinicalReviewerQualification.objects.filter(reviewer=self.reviewer).count(), 2)

    def test_two_reaffirmations_extend_the_due_date_once(self):
        _check, publish = self.approved()
        publisher = get_user_model().objects.create_user('concurrent-governance-publisher', is_staff=True)
        publisher.user_permissions.add(*Permission.objects.filter(
            content_type__app_label='clinical', codename__in=['view_clinicaldraft', 'publish_clinicaldraft']))
        publication = publish_draft(actor=publisher, **publish)

        def reaffirm(actor):
            record_periodic_review(
                actor=actor, publication_id=publication.pk, decision='reaffirmed', reason=self.REASON,
                expected_publication_hash=publication.publication_sha256, expected_periodic_review_id=0,
                next_review_due_on=timezone.localdate() + timedelta(days=90))
        self.assertCountEqual(self.race([reaffirm, reaffirm]), ['created', 'conflict'])
        self.assertEqual(publication.periodic_reviews.count(), 1)
