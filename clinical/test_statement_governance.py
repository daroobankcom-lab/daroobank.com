"""Typed statements, evidence traceability, reviewer qualification, expiry and correction. ADR 0245."""
from datetime import date, timedelta
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .evidence import evidence_state, reviewed_evidence
from .models import (ClinicalCitationCheck, ClinicalDraft, ClinicalPeriodicReview, ClinicalPublication,
                     ClinicalPublicationWithdrawal, ClinicalReviewerQualification, ClinicalReviewNotice, ClinicalStatement,
                     ClinicalStatementCitation)
from .notices import open_notices, record_review_notices
from .publications import (APPROVED_TEXT_FIELDS, PERIODIC_SCAN_LIMIT, REVIEW_EXPIRY_GRACE_DAYS, effective_review_state,
                           get_active_publication_for_public, periodic_review_fingerprint, publication_fingerprint,
                           publication_search_text, publish_draft, record_periodic_review, valid_periodic_review, valid_publication,
                           withdraw_publication)
from .qualifications import current_qualification, qualification_fingerprint, record_qualification
from .services import DraftConflict, DraftError, create_draft, review_draft
from .statements import (MAX_CITATIONS_PER_STATEMENT, MAX_STATEMENTS, MISSING_SECTION_NOTICE_FA, STATUS_NOTICES_FA,
                         UNSECTIONED_NOTICE_FA, check_fingerprint, publication_problem, validate_statement)
from .synthetic_test_support import (SYNTHETIC_REFERENCE, check_citation, make_statement, qualify_reviewer,
                                     statement_payload)

REASON = 'دلیل ساختگی برای آزمون حاکمیت گزاره‌ها'
SCOPE = 'محدوده ساختگی فقط برای آزمون خودکار.'


def draft_payload(**overrides):
    return {'subject': 'داروی ساختگی گزاره', 'audience': 'patient', 'title': 'عنوان ساختگی گزاره',
            'statement': 'متن کلی ساختگی مطلب.', 'interaction_status': 'not_assessed',
            'reference_title': 'مرجع ساختگی', 'reference_url': 'https://example.org/monograph',
            'reference_location': 'بخش ۱', 'reference_author': '', 'reference_version': '',
            'reference_published_on': None, 'reference_accessed_on': None, **overrides}


class GovernanceCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.author = cls.user('gov-author', 'add')
        cls.contributor = cls.user('gov-contributor', 'add')
        cls.reviewer = cls.user('gov-reviewer', 'review')
        cls.second = cls.user('gov-second-reviewer', 'review')
        cls.publisher = cls.user('gov-publisher', 'publish')
        cls.everything = cls.user('gov-everything', 'add', 'review', 'publish')
        for account in (cls.reviewer, cls.second, cls.everything):
            qualify_reviewer(account)
        cls.manager = get_user_model().objects.get(username='synthetic-qualification-manager')

    @staticmethod
    def user(name, *actions):
        account = get_user_model().objects.create_user(name, password='synthetic-only', is_staff=True)
        account.user_permissions.add(*Permission.objects.filter(
            content_type__app_label='clinical',
            codename__in=['view_clinicaldraft', *(f'{action}_clinicaldraft' for action in actions)]))
        return account

    def draft(self, **overrides):
        return create_draft(actor=self.author, data=draft_payload(**overrides))

    def approve(self, draft, *, actor=None, expected_review=0, decision='approve'):
        return review_draft(actor=actor or self.reviewer, draft_id=draft.pk, decision=decision, reason=REASON,
                            expected_review=expected_review, expected_hash=draft.payload_sha256,
                            expected_evidence_hash=evidence_state(draft)['fingerprint'])

    def publish(self, draft, review, *, actor=None, days=60, supersedes=None, **change):
        return publish_draft(actor=actor or self.publisher, draft_id=draft.pk,
                             expected_draft_hash=draft.payload_sha256,
                             expected_evidence_hash=evidence_state(draft)['fingerprint'],
                             expected_review_id=review.pk, expected_supersedes_id=supersedes, scope_notice=SCOPE,
                             next_review_due_on=timezone.localdate() + timedelta(days=days), **change)

    def published(self, *, days=60, statements=({},), **overrides):
        draft = self.draft(**overrides)
        for values in statements:
            _statement, citation = make_statement(self.author, draft, **values)
            if citation:
                check_citation(self.reviewer, citation)
        return self.publish(draft, self.approve(draft), days=days)

    def later(self, days):
        """Move the clock for review-state and notice code only."""
        day = timezone.localdate() + timedelta(days=days)
        return patch('clinical.publications.timezone.localdate', return_value=day)


class StatementRuleTests(GovernanceCase):
    def test_gap_statuses_carry_no_text_and_claims_need_it(self):
        for status in ('not_assessed', 'unknown'):
            with self.subTest(status=status), self.assertRaises(DraftError):
                validate_statement(statement_payload(evidence_status=status))
            validate_statement(statement_payload(evidence_status=status, body=''))
        for status in ('incomplete_evidence', 'verified_finding', 'verified_negative'):
            with self.subTest(status=status), self.assertRaises(DraftError):
                validate_statement(statement_payload(evidence_status=status, body=''))

    def test_section_specific_rules(self):
        bad = (
            {'section': 'dosage', 'evidence_status': 'incomplete_evidence', 'population': 'بزرگسال'},
            {'section': 'dosage', 'evidence_status': 'verified_negative', 'population': 'بزرگسال'},
            {'section': 'dosage'}, {'section': 'special_population'},
            {'section': 'interaction'}, {'section': 'warning', 'counterpart': 'ماده دوم'},
            {'section': 'unknown-section'}, {'evidence_status': 'safe'}, {'ai_assisted': 1},
            {'body': 'x' * 1001}, {'body': ' فاصله'}, {'population': 'الف\nب'}, {'body': '\u200c'},
        )
        for values in bad:
            with self.subTest(values=values), self.assertRaises(DraftError):
                validate_statement(statement_payload(**values))
        with self.assertRaises(DraftError):
            validate_statement({**statement_payload(), 'extra': ''})

    def test_database_rejects_a_gap_with_text_even_when_the_service_is_bypassed(self):
        draft = self.draft()
        for values in ({'evidence_status': 'unknown'}, {'evidence_status': 'verified_finding', 'body': ''},
                       {'section': 'interaction'}, {'section': 'dosage'}):
            with self.subTest(values=values), self.assertRaises(IntegrityError), transaction.atomic():
                ClinicalStatement.objects.create(draft=draft, draft_payload_sha256=draft.payload_sha256,
                                                 payload_sha256='0' * 64, recorded_by=self.author,
                                                 **statement_payload(**values))

    def test_replay_is_idempotent_and_stale_or_foreign_input_conflicts(self):
        from .statements import add_citation, add_statement
        draft = self.draft()
        before = evidence_state(draft)['fingerprint']
        statement, _ = make_statement(self.author, draft, citation=False)
        with self.assertRaises(DraftConflict):
            add_statement(actor=self.author, draft_id=draft.pk, data=statement_payload(body='متن دیگر ساختگی.'),
                          expected_draft_hash=draft.payload_sha256, expected_evidence_hash=before)
        again, created = add_statement(actor=self.author, draft_id=draft.pk, data=statement_payload(),
                                       expected_draft_hash=draft.payload_sha256,
                                       expected_evidence_hash=evidence_state(draft)['fingerprint'])
        self.assertEqual((again.pk, created), (statement.pk, False))
        with self.assertRaises(DraftConflict):
            add_citation(actor=self.author, statement_id=statement.pk, data=dict(SYNTHETIC_REFERENCE),
                         expected_statement_hash='0' * 64,
                         expected_evidence_hash=evidence_state(draft)['fingerprint'])
        for actor in (self.reviewer, self.publisher):
            with self.subTest(actor=actor.username), self.assertRaises(PermissionDenied):
                make_statement(actor, draft, body='متن بدون مجوز.')

    def test_citation_needs_an_exact_location_and_a_gap_that_nobody_assessed_takes_none(self):
        draft = self.draft()
        with self.assertRaises(DraftError):
            make_statement(self.author, draft, citation={'reference_location': ''})
        with self.assertRaises(DraftError):
            make_statement(self.author, draft, evidence_status='not_assessed', body='', citation={})

    def test_caps(self):
        draft = self.draft()
        statement, _ = make_statement(self.author, draft)
        from .statements import add_citation
        for index in range(MAX_CITATIONS_PER_STATEMENT):
            values = {**SYNTHETIC_REFERENCE, 'reference_location': f'بخش دیگر {index}'}
            call = dict(actor=self.author, statement_id=statement.pk, data=values,
                        expected_statement_hash=statement.payload_sha256,
                        expected_evidence_hash=evidence_state(draft)['fingerprint'])
            if index < MAX_CITATIONS_PER_STATEMENT - 1:
                add_citation(**call)
            else:
                with self.assertRaises(DraftConflict):
                    add_citation(**call)
        for index in range(MAX_STATEMENTS - 1):
            make_statement(self.author, draft, citation=False, body=f'متن ساختگی {index}')
        with self.assertRaises(DraftConflict):
            make_statement(self.author, draft, citation=False, body='یکی بیشتر از سقف')

    def test_rows_are_append_only_in_the_model_and_tampering_is_detected(self):
        draft = self.draft()
        statement, citation = make_statement(self.author, draft)
        check = check_citation(self.reviewer, citation)
        for row in (statement, citation, check, current_qualification(self.reviewer.pk)):
            with self.subTest(row=type(row).__name__):
                with self.assertRaises(ValidationError):
                    row.save()
                with self.assertRaises(ValidationError):
                    row.delete()
        for model, pk, values in (
                (ClinicalStatement, statement.pk, {'body': 'متن دستکاری‌شده'}),
                (ClinicalStatementCitation, citation.pk, {'reference_location': 'جای دیگر'}),
                (ClinicalCitationCheck, check.pk, {'outcome': 'inaccessible'})):
            with self.subTest(model=model.__name__):
                old = model.objects.filter(pk=pk).values(*values).get()
                model.objects.filter(pk=pk).update(**values)
                self.assertEqual(evidence_state(draft)['status'], 'invalid')
                model.objects.filter(pk=pk).update(**old)
        self.assertEqual(evidence_state(draft)['status'], 'available')


class ApprovalGateTests(GovernanceCase):
    def assert_blocked(self, draft, fragment):
        with self.assertRaises(DraftConflict) as caught:
            self.approve(draft)
        self.assertIn(fragment, str(caught.exception))
        # A blocked approval never stops a reviewer from recording a non-approving decision.
        self.assertEqual(self.approve(draft, decision='further_review').qualification_id, None)

    def test_claim_needs_a_supporting_citation_with_a_confirmed_source_check(self):
        draft = self.draft()
        make_statement(self.author, draft, citation=False)
        self.assert_blocked(draft, 'ارجاع پشتیبان')
        draft = self.draft()
        make_statement(self.author, draft)
        self.assert_blocked(draft, 'ارجاع پشتیبان')
        for relation, outcome in (('context', 'confirmed'), ('unclear', 'confirmed'), ('contradicts', 'confirmed'),
                                  ('supports', 'inaccessible')):
            with self.subTest(relation=relation, outcome=outcome):
                draft = self.draft()
                _statement, citation = make_statement(self.author, draft, citation={'relation': relation})
                check_citation(self.reviewer, citation, outcome)
                self.assert_blocked(draft, 'ارجاع پشتیبان')

    def test_recorded_mismatch_and_ignored_contradiction_block(self):
        draft = self.draft()
        _statement, citation = make_statement(self.author, draft)
        check_citation(self.reviewer, citation, 'mismatch')
        self.assert_blocked(draft, 'نادرستی')
        from .statements import add_citation
        # A confirmed citation beside it does not outweigh the recorded mismatch.
        draft = self.draft()
        statement, mismatched = make_statement(self.author, draft)
        confirmed, _created = add_citation(
            actor=self.author, statement_id=statement.pk,
            data={**SYNTHETIC_REFERENCE, 'reference_location': 'بخش ۵'},
            expected_statement_hash=statement.payload_sha256,
            expected_evidence_hash=evidence_state(draft)['fingerprint'])
        check_citation(self.reviewer, confirmed)
        check_citation(self.reviewer, mismatched, 'mismatch')
        self.assert_blocked(draft, 'نادرستی')
        draft = self.draft()
        statement, citation = make_statement(self.author, draft, evidence_status='verified_negative')
        add_citation(actor=self.author, statement_id=statement.pk,
                     data={**SYNTHETIC_REFERENCE, 'relation': 'contradicts'},
                     expected_statement_hash=statement.payload_sha256,
                     expected_evidence_hash=evidence_state(draft)['fingerprint'])
        check_citation(self.reviewer, citation)
        self.assert_blocked(draft, 'متناقض')

    def test_one_subject_cannot_be_unknown_and_answered_or_positive_and_negative(self):
        draft = self.draft(interaction_status='known_interaction')
        for status in ('verified_finding', 'verified_negative'):
            _statement, citation = make_statement(self.author, draft, section='interaction', counterpart='ماده کبدی',
                                                  evidence_status=status)
            check_citation(self.reviewer, citation)
        self.assert_blocked(draft, 'مثبت و منفی')
        draft = self.draft()
        _statement, citation = make_statement(self.author, draft)
        check_citation(self.reviewer, citation)
        make_statement(self.author, draft, evidence_status='unknown', body='')
        self.assert_blocked(draft, 'هم‌زمان')

    def test_overall_interaction_status_must_agree_with_pairwise_statements(self):
        draft = self.draft(interaction_status='unknown')
        _statement, citation = make_statement(self.author, draft, section='interaction', counterpart='ماده دوم')
        check_citation(self.reviewer, citation)
        self.assert_blocked(draft, 'هم‌خوان نیست')
        from .evidence import add_reference
        for status, body in (('not_assessed', ''), ('unknown', ''), ('incomplete_evidence', 'شواهد ساختگی اندک.')):
            with self.subTest(status=status):
                draft = self.draft(interaction_status='verified_no_interaction')
                add_reference(actor=self.author, draft_id=draft.pk, data=dict(SYNTHETIC_REFERENCE),
                              expected_draft_hash=draft.payload_sha256,
                              expected_evidence_hash=evidence_state(draft)['fingerprint'])
                make_statement(self.author, draft, section='interaction', counterpart='ماده دوم',
                               evidence_status=status, body=body)
                self.assert_blocked(draft, 'عدم تداخل')

    def test_overall_interaction_status_needs_its_own_checked_statement_in_a_typed_version(self):
        from .evidence import add_reference
        draft = self.draft(interaction_status='verified_no_interaction')
        add_reference(actor=self.author, draft_id=draft.pk, data=dict(SYNTHETIC_REFERENCE),
                      expected_draft_hash=draft.payload_sha256,
                      expected_evidence_hash=evidence_state(draft)['fingerprint'])
        _statement, citation = make_statement(self.author, draft)
        check_citation(self.reviewer, citation)
        self.assert_blocked(draft, 'گزاره منفی مستند')
        _statement, citation = make_statement(self.author, draft, section='interaction', counterpart='ماده دوم',
                                              evidence_status='verified_negative')
        check_citation(self.reviewer, citation)
        latest = draft.reviews.order_by('-pk').first()
        self.publish(draft, self.approve(draft, expected_review=latest.pk if latest else 0))

        known = self.draft(subject='موضوع ساختگی دیگر', interaction_status='known_interaction')
        _statement, citation = make_statement(self.author, known, section='interaction', counterpart='ماده دوم',
                                              evidence_status='verified_negative')
        check_citation(self.reviewer, citation)
        self.assert_blocked(known, 'تداخل شناخته‌شده')

    def test_approval_binds_the_statements_and_any_later_evidence_change_voids_it(self):
        draft = self.draft()
        _statement, citation = make_statement(self.author, draft)
        check_citation(self.reviewer, citation)
        review = self.approve(draft)
        self.assertEqual(reviewed_evidence(review)['status'], 'available')
        self.assertEqual(review.qualification_id, current_qualification(self.reviewer.pk).pk)
        check_citation(self.second, citation)
        with self.assertRaises(DraftConflict):
            self.publish(draft, review)
        self.publish(draft, self.approve(draft, expected_review=review.pk))

    def test_independence_of_author_contributor_checker_and_publisher(self):
        draft = self.draft()
        _statement, citation = make_statement(self.everything, draft)
        for call in (lambda: check_citation(self.everything, citation),
                     lambda: self.approve(draft, actor=self.everything)):
            with self.assertRaises(PermissionDenied):
                call()
        check_citation(self.reviewer, citation)
        review = self.approve(draft)
        with self.assertRaises(PermissionDenied):
            self.publish(draft, review, actor=self.everything)
        # A source checker is part of the review and cannot also release the content.
        draft = self.draft(subject='داروی ساختگی دیگر')
        _statement, citation = make_statement(self.author, draft)
        check_citation(self.everything, citation)
        with self.assertRaises(PermissionDenied):
            self.publish(draft, self.approve(draft), actor=self.everything)
        # A checker who later contributes makes that check no longer independent.
        make_statement(self.everything, draft, evidence_status='unknown', body='', section='indication')
        self.assertIn('بررسی مستقل', self.approval_error(draft, expected_review=draft.reviews.first().pk))

    def approval_error(self, draft, **kwargs):
        with self.assertRaises(DraftConflict) as caught:
            self.approve(draft, **kwargs)
        return str(caught.exception)

    def test_an_approval_that_names_no_evidence_is_refused_when_statements_exist(self):
        draft = self.draft()
        _statement, citation = make_statement(self.author, draft)
        check_citation(self.second, citation)
        blind = dict(actor=self.reviewer, draft_id=draft.pk, decision='approve', reason=REASON, expected_review=0,
                     expected_hash=draft.payload_sha256)
        with self.assertRaises(DraftConflict):
            review_draft(**blind)
        review_draft(**blind, expected_evidence_hash=evidence_state(draft)['fingerprint'])

    def test_every_clinical_write_needs_its_own_permission_and_view_on_the_server(self):
        """Each call is complete and correct, so the missing permission is the only thing that stops it."""
        from .evidence import add_reference
        from .statements import add_citation, add_statement, record_citation_check
        today = timezone.localdate()
        fresh = self.draft(subject='موضوع ساختگی یک')
        fresh_hashes = dict(expected_draft_hash=fresh.payload_sha256,
                            expected_evidence_hash=evidence_state(fresh)['fingerprint'])
        cited = self.draft(subject='موضوع ساختگی دو')
        statement, citation = make_statement(self.author, cited)
        ready = self.draft(subject='موضوع ساختگی سه')
        approval = self.approve(ready)
        live = self.published(subject='موضوع ساختگی چهار')
        released = dict(publication_id=live.pk, expected_publication_hash=live.publication_sha256, reason=REASON)
        colleague = current_qualification(self.reviewer.pk)
        writes = {
            'create': ('add', lambda actor: create_draft(actor=actor, data=draft_payload())),
            'reference': ('add', lambda actor: add_reference(
                actor=actor, draft_id=fresh.pk, data=dict(SYNTHETIC_REFERENCE), **fresh_hashes)),
            'statement': ('add', lambda actor: add_statement(
                actor=actor, draft_id=fresh.pk, data=statement_payload(), **fresh_hashes)),
            'citation': ('add', lambda actor: add_citation(
                actor=actor, statement_id=statement.pk,
                data={**SYNTHETIC_REFERENCE, 'reference_location': 'بخش دیگر'},
                expected_statement_hash=statement.payload_sha256,
                expected_evidence_hash=evidence_state(cited)['fingerprint'])),
            'source check': ('review', lambda actor: record_citation_check(
                actor=actor, citation_id=citation.pk, outcome='confirmed', note=REASON,
                expected_citation_hash=citation.payload_sha256, expected_check_id=0)),
            'approve': ('review', lambda actor: self.approve(fresh, actor=actor)),
            'reaffirm': ('review', lambda actor: record_periodic_review(
                actor=actor, expected_periodic_review_id=0, decision='reaffirmed',
                next_review_due_on=today + timedelta(days=30), **released)),
            'publish': ('publish', lambda actor: self.publish(ready, approval, actor=actor)),
            'withdraw': ('publish', lambda actor: withdraw_publication(actor=actor, **released)),
            'qualification': ('manage', lambda actor: record_qualification(
                actor=actor, reviewer_id=self.reviewer.pk, profession=colleague.profession, decision='recognized',
                basis='بررسی ساختگی صلاحیت.', valid_until=today + timedelta(days=9),
                expected_entry_id=colleague.pk)),
        }
        codenames = {'view': 'view_clinicaldraft', 'add': 'add_clinicaldraft', 'review': 'review_clinicaldraft',
                     'publish': 'publish_clinicaldraft', 'manage': 'manage_clinicalqualification'}
        accounts = {}
        for missing in (None, *codenames):
            account = get_user_model().objects.create_user(f'gov-without-{missing}', is_staff=True)
            account.user_permissions.add(*Permission.objects.filter(
                content_type__app_label='clinical',
                codename__in=[name for key, name in codenames.items() if key != missing]))
            qualify_reviewer(account)
            accounts[missing] = get_user_model().objects.get(pk=account.pk)
        for name, (needed, write) in writes.items():
            for missing in (needed, 'view'):
                with self.subTest(write=name, missing=missing), self.assertRaises(PermissionDenied):
                    write(accounts[missing])
            with self.subTest(write=name, missing=None), transaction.atomic():
                write(accounts[None])
                transaction.set_rollback(True)

    def test_a_source_check_cannot_rest_on_someone_elses_qualification(self):
        draft = self.draft()
        _statement, citation = make_statement(self.author, draft)
        check = check_citation(self.second, citation)
        review = self.approve(draft)
        self.assertEqual(evidence_state(draft)['status'], 'available')
        check.qualification = current_qualification(self.reviewer.pk)
        ClinicalCitationCheck.objects.filter(pk=check.pk).update(
            qualification=check.qualification, check_sha256=check_fingerprint(check))
        self.assertEqual(evidence_state(draft)['status'], 'invalid')
        with self.assertRaises(DraftConflict):
            publish_draft(actor=self.publisher, draft_id=draft.pk, expected_draft_hash=draft.payload_sha256,
                          expected_evidence_hash=review.review_snapshot['evidence_fingerprint'],
                          expected_review_id=review.pk, scope_notice=SCOPE,
                          next_review_due_on=timezone.localdate() + timedelta(days=60))

    def test_published_version_accepts_no_new_statement_or_citation(self):
        publication = self.published()
        with self.assertRaises(DraftConflict):
            make_statement(self.author, publication.draft, body='متن پس از انتشار.')


class QualificationTests(GovernanceCase):
    def record(self, reviewer, **overrides):
        values = {'actor': self.manager, 'reviewer_id': reviewer.pk, 'profession': 'physician', 'decision': 'recognized',
                  'basis': 'مبنای ساختگی بررسی صلاحیت.', 'valid_until': timezone.localdate() + timedelta(days=30),
                  'expected_entry_id': 0, **overrides}
        return record_qualification(**values)

    def test_nobody_records_their_own_and_only_managers_record(self):
        with self.assertRaises(DraftError):
            self.record(self.manager)
        for actor in (self.reviewer, self.publisher, self.author):
            with self.subTest(actor=actor.username), self.assertRaises(PermissionDenied):
                self.record(self.contributor, actor=actor)
        with self.assertRaises(IntegrityError), transaction.atomic():
            ClinicalReviewerQualification.objects.create(
                reviewer=self.manager, recorded_by=self.manager, profession='physician', decision='recognized',
                basis='دور زدن سرویس', valid_until=timezone.localdate(), qualification_sha256='0' * 64)

    def test_public_profession_is_the_one_held_when_the_review_was_approved(self):
        draft = self.draft()
        review = self.approve(draft)
        self.record(self.reviewer, profession='physician', expected_entry_id=current_qualification(self.reviewer.pk).pk)
        self.assertEqual(self.publish(draft, review).reviewer_profession, 'pharmacist')

    def test_an_approval_cannot_rest_on_someone_elses_qualification(self):
        draft = self.draft()
        review = self.approve(draft)
        reviews = type(review).objects.filter(pk=review.pk)
        reviews.update(qualification=current_qualification(self.second.pk))
        with self.assertRaises(DraftConflict):
            self.publish(draft, review)
        reviews.update(qualification=review.qualification_id)
        publication = self.publish(draft, review)
        reviews.update(qualification=current_qualification(self.second.pk))
        stored = ClinicalPublication.objects.get(pk=publication.pk)
        self.assertFalse(valid_publication(stored, check_editorial_chain=True))

    def test_someone_who_lost_the_account_or_the_permission_can_still_be_withdrawn(self):
        manager_pages = [reverse('staff_clinical_qualifications'),
                         reverse('staff_clinical_qualification_detail', args=[self.reviewer.pk])]
        accounts = get_user_model().objects.filter(pk=self.reviewer.pk)
        for name, change in (('deactivated', lambda: accounts.update(is_active=False)),
                             ('not staff', lambda: accounts.update(is_staff=False)),
                             ('no permission', self.reviewer.user_permissions.clear)):
            with self.subTest(name), transaction.atomic(), override_settings(STAFF_PORTAL_ENABLED=True):
                change()
                self.client.force_login(self.manager)
                listing = self.client.get(manager_pages[0])
                self.assertContains(listing, self.reviewer.username)
                self.assertContains(listing, 'این حساب اکنون نمی‌تواند بازبینی کند', count=1)
                entry = current_qualification(self.reviewer.pk)
                if name != 'no permission':
                    with self.assertRaises(DraftError):
                        self.record(self.reviewer, expected_entry_id=entry.pk)
                page = self.client.get(manager_pages[1])
                self.assertContains(page, '<option value="pharmacist" selected>داروساز</option>', html=True)
                response = self.client.post(manager_pages[1], {
                    'decision': 'withdrawn', 'profession': 'pharmacist', 'valid_until': '',
                    'basis': 'خروج ساختگی بازبین از همکاری.', 'expected_entry_id': entry.pk})
                self.assertEqual(response.status_code, 302)
                self.assertIsNone(current_qualification(self.reviewer.pk))
                transaction.set_rollback(True)
        # An account that never reviewed and holds no entry is not offered.
        with override_settings(STAFF_PORTAL_ENABLED=True):
            self.client.force_login(self.manager)
            self.assertNotContains(self.client.get(manager_pages[0]), self.author.username)

    def test_a_reaffirmation_cannot_skip_or_borrow_a_qualification(self):
        publication = self.published()
        due = timezone.localdate() + timedelta(days=700)
        altered = current_qualification(self.second.pk)
        altered.qualification_sha256 = '0' * 64
        # The public pages see only whether an entry is named; staff pages also check whose it is.
        for name, entry, public, valid in (
                ('none', None, False, False), ('borrowed', current_qualification(self.reviewer.pk), True, False),
                ('altered', altered, True, False), ('own', current_qualification(self.second.pk), True, True)):
            with self.subTest(name), transaction.atomic():
                review = ClinicalPeriodicReview(
                    publication=publication, publication_sha256=publication.publication_sha256, reviewer=self.second,
                    decision='reaffirmed', reason=REASON, next_review_due_on=due, qualification=entry)
                review.review_sha256 = periodic_review_fingerprint(review)
                review.save()
                self.assertEqual(valid_periodic_review(review, publication, check_editorial_chain=True), valid)
                self.assertEqual(effective_review_state(publication, periodic_reviews=[review],
                                                        check_editorial_chain=True)['corrupt'], not valid)
                self.assertEqual(get_active_publication_for_public(publication.pk)[0] is not None, public)
                self.assertEqual(self.client.get(reverse('clinical_search_api'), {'q': publication.subject})
                                 .json()['data'] != [], public)
                if name == 'borrowed':
                    page = reverse('staff_clinical_publication_detail', args=[publication.pk])
                    with override_settings(STAFF_PORTAL_ENABLED=True):
                        self.client.force_login(self.publisher)
                        self.assertTrue(self.client.get(page).context['review_state']['corrupt'])
                        listed = self.client.get(reverse('staff_clinical_publications')).context['page'].object_list
                        self.assertTrue(listed[0].review_state['corrupt'])
                transaction.set_rollback(True)

    def test_a_reaffirmation_survives_the_later_end_of_its_qualification(self):
        publication = self.published()
        record_periodic_review(actor=self.second, publication_id=publication.pk, decision='reaffirmed', reason=REASON,
                               expected_publication_hash=publication.publication_sha256, expected_periodic_review_id=0,
                               next_review_due_on=timezone.localdate() + timedelta(days=30))
        self.record(self.second, decision='withdrawn', valid_until=None, profession='pharmacist',
                    expected_entry_id=current_qualification(self.second.pk).pk)
        self.assertIsNotNone(get_active_publication_for_public(publication.pk)[0])

    def test_qualification_records_stay_with_the_people_who_manage_them(self):
        publication = self.published()
        entry = current_qualification(self.reviewer.pk)
        staff_pages = [reverse('staff_clinical_detail', args=[publication.draft_id]),
                       reverse('staff_clinical_publication_detail', args=[publication.pk]),
                       reverse('staff_clinical_publications'), reverse('staff_clinical_notices')]
        with override_settings(STAFF_PORTAL_ENABLED=True):
            for account in (self.author, self.reviewer, self.publisher, self.everything):
                self.client.force_login(account)
                for url in staff_pages:
                    with self.subTest(account=account.username, url=url):
                        page = self.client.get(url)
                        self.assertEqual(page.status_code, 200)
                        self.assertNotContains(page, entry.basis)
                for url in (reverse('staff_clinical_qualifications'),
                            reverse('staff_clinical_qualification_detail', args=[self.reviewer.pk])):
                    with self.subTest(account=account.username, url=url):
                        self.assertEqual(self.client.get(url).status_code, 403)

    def test_input_bounds_and_stale_history(self):
        today = timezone.localdate()
        for values in ({'valid_until': today}, {'valid_until': today + timedelta(days=731)}, {'valid_until': None},
                       {'decision': 'withdrawn'}, {'decision': 'approved', 'valid_until': None}, {'decision': None},
                       {'profession': 'nurse'}, {'basis': 'کوتاه'}):
            with self.subTest(values=values), self.assertRaises(DraftError) as caught:
                self.record(self.contributor, **values)
            if values.get('decision', 'withdrawn') != 'withdrawn':
                self.assertIn('تصمیم صلاحیت', str(caught.exception))
        for values in ({'reviewer_id': str(self.contributor.pk)}, {'reviewer_id': 0}, {'expected_entry_id': None},
                       {'expected_entry_id': -1}):
            with self.subTest(values=values), self.assertRaisesMessage(DraftConflict, 'اطلاعات صلاحیت'):
                self.record(self.contributor, **values)
        withdrawal = {'decision': 'withdrawn', 'valid_until': None}
        with self.assertRaisesMessage(DraftConflict, 'فعالی برای لغو'):
            self.record(self.contributor, **withdrawal)
        entry = self.record(self.contributor)
        with self.assertRaises(DraftConflict):
            self.record(self.contributor)
        ended = self.record(self.contributor, expected_entry_id=entry.pk, **withdrawal)
        with self.assertRaisesMessage(DraftConflict, 'فعالی برای لغو'):
            self.record(self.contributor, expected_entry_id=ended.pk, **withdrawal)
        self.assertEqual(ClinicalReviewerQualification.objects.filter(reviewer=self.contributor).count(), 2)

    def test_expired_or_revoked_reviewer_cannot_approve_check_or_reaffirm(self):
        publication = self.published(days=60)
        draft = self.draft(subject='داروی ساختگی دوم')
        _statement, citation = make_statement(self.author, draft)
        latest = current_qualification(self.reviewer.pk)
        self.record(self.reviewer, decision='withdrawn', valid_until=None, expected_entry_id=latest.pk)
        self.assertIsNone(current_qualification(self.reviewer.pk))
        with self.assertRaises(DraftConflict):
            check_citation(self.reviewer, citation)
        check_citation(self.second, citation)
        with self.assertRaises(DraftConflict):
            self.approve(draft)
        rereview = dict(actor=self.reviewer, publication_id=publication.pk,
                        expected_publication_hash=publication.publication_sha256, expected_periodic_review_id=0,
                        reason=REASON)
        with self.assertRaises(DraftConflict):
            record_periodic_review(**rereview, decision='reaffirmed',
                                   next_review_due_on=timezone.localdate() + timedelta(days=30))
        # Raising a concern never needs a qualification.
        self.assertIsNone(record_periodic_review(**rereview, decision='revision_needed').qualification_id)
        with patch('clinical.qualifications.timezone.localdate',
                   return_value=timezone.localdate() + timedelta(days=366)):
            self.assertIsNone(current_qualification(self.second.pk))

    def test_qualification_lost_between_approval_and_publication_blocks_release(self):
        draft = self.draft()
        review = self.approve(draft)
        self.record(self.reviewer, decision='withdrawn', valid_until=None,
                    expected_entry_id=current_qualification(self.reviewer.pk).pk)
        with self.assertRaises(DraftConflict):
            self.publish(draft, review)
        self.assertFalse(ClinicalPublication.objects.exists())

    def test_qualification_that_expires_between_approval_and_publication_blocks_release(self):
        draft = self.draft()
        review = self.approve(draft)
        last_day = current_qualification(self.reviewer.pk).valid_until
        for day, released in ((last_day + timedelta(days=1), False), (last_day, True)):
            with self.subTest(day=day), patch('clinical.qualifications.timezone.localdate', return_value=day):
                if released:
                    self.publish(draft, review)
                else:
                    with self.assertRaisesMessage(DraftConflict, 'منقضی یا لغو شده'):
                        self.publish(draft, review)
                self.assertEqual(ClinicalPublication.objects.exists(), released)

    def test_source_check_stops_counting_when_the_checkers_qualification_ends(self):
        for ending in ('withdrawn', 'expired'):
            with self.subTest(ending=ending), transaction.atomic():
                draft = self.draft(subject=f'موضوع ساختگی {ending}')
                _statement, citation = make_statement(self.author, draft)
                check_citation(self.second, citation)
                review = self.approve(draft)
                entry = current_qualification(self.second.pk)
                if ending == 'withdrawn':
                    self.record(self.second, decision='withdrawn', valid_until=None, expected_entry_id=entry.pk)
                else:
                    entry.valid_until = timezone.localdate() - timedelta(days=1)
                    ClinicalReviewerQualification.objects.filter(pk=entry.pk).update(
                        valid_until=entry.valid_until, qualification_sha256=qualification_fingerprint(entry))
                with self.assertRaisesMessage(DraftConflict, 'بررسی‌کنندگان منبع'):
                    self.publish(draft, review)
                with self.assertRaisesMessage(DraftConflict, 'بررسی‌کنندگان منبع'):
                    self.approve(draft, expected_review=review.pk)
                with override_settings(STAFF_PORTAL_ENABLED=True):
                    self.client.force_login(self.publisher)
                    page = self.client.get(reverse('staff_clinical_detail', args=[draft.pk]))
                self.assertContains(page, 'بررسی‌کنندگان منبع')
                # Another qualified reviewer opens the source again, and the approval is repeated.
                check_citation(self.reviewer, citation)
                self.publish(draft, self.approve(draft, expected_review=review.pk))
                transaction.set_rollback(True)

    def test_a_release_stays_public_when_a_checkers_qualification_ends_later(self):
        draft = self.draft()
        _statement, citation = make_statement(self.author, draft)
        check_citation(self.second, citation)
        publication = self.publish(draft, self.approve(draft))
        self.record(self.second, decision='withdrawn', valid_until=None,
                    expected_entry_id=current_qualification(self.second.pk).pk)
        self.assertIsNotNone(get_active_publication_for_public(publication.pk)[0])

    def test_qualification_covers_its_last_day_and_not_the_next(self):
        entry = current_qualification(self.reviewer.pk)
        self.assertIsNotNone(current_qualification(self.reviewer.pk, today=entry.valid_until))
        self.assertIsNone(current_qualification(self.reviewer.pk, today=entry.valid_until + timedelta(days=1)))

    def test_every_decision_counts_the_last_day_of_the_entry_and_not_the_next(self):
        actor = self.user('gov-last-day', 'review')
        entry = qualify_reviewer(actor, days=1)
        last_day = entry.valid_until
        live, waiting = self.published(), self.draft(subject='داروی ساختگی دوم')
        _statement, citation = make_statement(self.author, waiting)
        decisions = (
            lambda: check_citation(actor, citation),
            lambda: self.approve(waiting, actor=actor),
            lambda: record_periodic_review(
                actor=actor, publication_id=live.pk, expected_publication_hash=live.publication_sha256,
                expected_periodic_review_id=0, decision='reaffirmed', reason=REASON,
                next_review_due_on=last_day + timedelta(days=30)),
        )
        for decide in decisions:
            with patch('clinical.qualifications.timezone.localdate', return_value=last_day + timedelta(days=1)), \
                    self.assertRaisesMessage(DraftConflict, 'صلاحیت'):
                decide()
            with patch('clinical.qualifications.timezone.localdate', return_value=last_day):
                self.assertEqual(decide().qualification_id, entry.pk)

    def test_tampered_entry_is_not_current(self):
        entry = current_qualification(self.reviewer.pk)
        ClinicalReviewerQualification.objects.filter(pk=entry.pk).update(
            valid_until=entry.valid_until + timedelta(days=300))
        self.assertIsNone(current_qualification(self.reviewer.pk))


class PublicProjectionTests(GovernanceCase):
    STATEMENTS = (
        {'section': 'interaction', 'counterpart': 'ماده كبدي ساختگی', 'body': 'متن ساختگی تداخل.', 'ai_assisted': True},
        {'section': 'contraindication', 'evidence_status': 'unknown', 'body': ''},
        {'section': 'dosage', 'evidence_status': 'not_assessed', 'body': '', 'population': 'کودکان'},
    )

    def test_api_keeps_gaps_visible_and_exposes_no_staff_identity(self):
        publication = self.published(statements=self.STATEMENTS, interaction_status='known_interaction')
        response = self.client.get(reverse('clinical_monograph_api', args=[publication.pk]))
        data = response.json()['data']
        sections = {item['section']: item for item in data['sections']}
        self.assertEqual(len(sections), len(ClinicalStatement.SECTIONS))
        for name in ('indication', 'warning', 'adverse_effect', 'special_population'):
            self.assertEqual((sections[name]['recorded'], sections[name]['notice']), (False, MISSING_SECTION_NOTICE_FA))
        for name, status in (('contraindication', 'unknown'), ('dosage', 'not_assessed')):
            item = sections[name]['statements'][0]
            self.assertEqual((item['evidence_status'], item['verified'], item['body']), (status, False, ''))
            self.assertEqual(item['notice'], STATUS_NOTICES_FA[status])
        interaction = sections['interaction']['statements'][0]
        self.assertTrue(interaction['verified'] and interaction['ai_assisted'])
        citation = interaction['citations'][0]
        self.assertEqual((citation['location'], citation['source_checked']),
                         (SYNTHETIC_REFERENCE['reference_location'], True))
        self.assertEqual(data['reviewer_profession'], 'pharmacist')
        html = self.client.get(reverse('clinical_monograph_detail', args=[publication.pk]))
        self.assertContains(html, MISSING_SECTION_NOTICE_FA, count=4)
        for body in (response.content.decode(), html.content.decode()):
            for private in (self.author.username, self.reviewer.username, self.publisher.username,
                            'recorded_by', 'checked_by', 'بررسی ساختگی منبع', REASON):
                self.assertNotIn(private, body)

    def test_a_version_whose_sources_are_not_confirmed_never_becomes_public(self):
        """Unchecked, wrong or unreachable sources stop the version, and nothing of it is readable outside."""
        for outcomes in ((), ('mismatch',), ('inaccessible',), ('confirmed', 'mismatch'),
                         ('confirmed', 'inaccessible')):
            with self.subTest(outcomes=outcomes), transaction.atomic():
                secret = 'MARKER-UNCONFIRMED-SOURCE'
                draft = self.draft(title=secret, statement=secret, subject=secret)
                _statement, citation = make_statement(self.author, draft, body=secret,
                                                      citation={'reference_title': secret})
                approval = None
                for outcome in outcomes:
                    if approval is None and outcome != 'confirmed' and 'confirmed' in outcomes:
                        approval = self.approve(draft)
                    check_citation(self.second, citation, outcome)
                if approval is None:
                    with self.assertRaises(DraftConflict):
                        self.approve(draft)
                else:
                    with self.assertRaises(DraftConflict):
                        self.publish(draft, approval)
                self.assertFalse(ClinicalPublication.objects.exists())
                for route, args in (('clinical_monograph_detail', [draft.pk]), ('clinical_monograph_api', [draft.pk])):
                    self.assertEqual(self.client.get(reverse(route, args=args)).status_code, 404)
                response = self.client.get(reverse('clinical_search_api'), {'q': secret})
                self.assertEqual(response.json()['data'], [])
                self.assertNotIn(f'/clinical/{draft.pk}/',
                                 self.client.get(reverse('search'), {'q': secret}).content.decode())
                transaction.set_rollback(True)

    def test_staff_are_told_whether_an_altered_release_is_still_public(self):
        """Public reads cannot compare the main text with the draft, so staff must not read "hidden"."""
        publication = self.published()
        rows = ClinicalPublication.objects.filter(pk=publication.pk)
        page = reverse('staff_clinical_publication_detail', args=[publication.pk])
        public = reverse('clinical_monograph_detail', args=[publication.pk])
        listing = reverse('staff_clinical_publications')
        recomputed = rows.get()
        recomputed.title = 'عنوانی که تأیید نشده است'
        recomputed.search_text = publication_search_text(recomputed)
        cases = (
            (dict(title=recomputed.title, search_text=recomputed.search_text,
                  publication_sha256=publication_fingerprint(recomputed)), 200, 'هنوز در صفحه‌های عمومی نمایش داده می‌شود', 'هنوز عمومی است'),
            (dict(title=recomputed.title), 404, 'در دسترس عموم نیست', 'در صفحه‌های عمومی نمایش داده نمی‌شود'),
        )
        for values, status, detail_text, list_text in cases:
            with self.subTest(public=status), transaction.atomic(), override_settings(STAFF_PORTAL_ENABLED=True):
                rows.update(**values)
                self.assertEqual(self.client.get(public).status_code, status)
                self.client.force_login(self.second)
                response = self.client.get(page)
                self.assertEqual((response.context['valid'], response.context['is_public']), (False, status == 200))
                self.assertContains(response, detail_text)
                self.assertEqual(f'href="{public}"' in response.content.decode(), status == 200)
                self.assertContains(self.client.get(listing), list_text)
                self.client.logout()
                transaction.set_rollback(True)

    def test_staff_never_read_hidden_while_an_altered_periodic_review_keeps_a_release_public(self):
        """Public reads cannot see whose entry a reaffirmation names, so the two sides disagree on the date."""
        publication = self.published(days=5)
        review = record_periodic_review(
            actor=self.second, publication_id=publication.pk, decision='reaffirmed', reason=REASON,
            expected_publication_hash=publication.publication_sha256, expected_periodic_review_id=0,
            next_review_due_on=timezone.localdate() + timedelta(days=400))
        stored = ClinicalPeriodicReview.objects.get(pk=review.pk)
        stored.qualification_id = current_qualification(self.reviewer.pk).pk
        ClinicalPeriodicReview.objects.filter(pk=review.pk).update(
            qualification_id=stored.qualification_id, review_sha256=periodic_review_fingerprint(stored))
        with self.later(200), override_settings(STAFF_PORTAL_ENABLED=True):
            self.assertEqual(self.client.get(reverse('clinical_monograph_detail', args=[publication.pk])).status_code, 200)
            self.client.force_login(self.publisher)
            detail = self.client.get(reverse('staff_clinical_publication_detail', args=[publication.pk]))
            self.assertContains(detail, 'هم‌اکنون در جست‌وجو و مسیر عمومی در دسترس است')
            self.assertContains(detail, 'سابقه بازنگری دوره‌ای آن ناسازگار است')
            self.assertNotContains(detail, 'از دید عموم خارج است')
            listing = self.client.get(reverse('staff_clinical_publications'))
            self.assertContains(listing, 'عمومی؛ سابقه بازنگری ناسازگار')
            self.assertNotContains(listing, 'منقضی؛ خارج از دید عموم')

    def test_one_impossible_review_date_never_takes_public_search_down(self):
        intact = self.published(subject='داروی ساختگی سالم')
        broken = self.published(subject='داروی ساختگی خراب')
        stored = ClinicalPublication.objects.get(pk=broken.pk)
        stored.next_review_due_on = date.max
        ClinicalPublication.objects.filter(pk=broken.pk).update(
            next_review_due_on=date.max, publication_sha256=publication_fingerprint(stored))
        for name in ('search', 'clinical_search_api'):
            with self.subTest(name):
                response = self.client.get(reverse(name), {'q': 'ساختگی'})
                self.assertEqual(response.status_code, 200)
                self.assertIn(reverse('clinical_monograph_detail', args=[intact.pk]) if name == 'search' else intact.subject,
                              response.content.decode() if name == 'search'
                              else [item['subject'] for item in response.json()['data']])
        reaffirmation = record_periodic_review(
            actor=self.second, publication_id=intact.pk, expected_publication_hash=intact.publication_sha256,
            expected_periodic_review_id=0, decision='reaffirmed', reason=REASON,
            next_review_due_on=timezone.localdate() + timedelta(days=30))
        reaffirmation.next_review_due_on = date.max
        ClinicalPeriodicReview.objects.filter(pk=reaffirmation.pk).update(
            next_review_due_on=date.max, review_sha256=periodic_review_fingerprint(reaffirmation))
        for publication in (broken, intact):
            for name in ('clinical_monograph_detail', 'clinical_monograph_api'):
                with self.subTest(name, publication=publication.subject):
                    self.assertLess(self.client.get(reverse(name, args=[publication.pk])).status_code, 500)
        with override_settings(STAFF_PORTAL_ENABLED=True):
            self.client.force_login(self.publisher)
            for url in (reverse('staff_clinical_publications'),
                        *(reverse('staff_clinical_publication_detail', args=[item.pk]) for item in (broken, intact))):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_an_outcome_recorded_after_release_reaches_staff_and_the_public_claim_stays_dated(self):
        """Pins today's behaviour. Hiding the text or refusing reaffirmation is an open owner decision."""
        messages = {'mismatch': 'نادرستی یکی از ارجاع‌ها را ثبت کرده', 'inaccessible': 'منبع‌ها را در دسترس نیافته است'}
        for outcome, message in messages.items():
            with self.subTest(outcome), transaction.atomic(), override_settings(STAFF_PORTAL_ENABLED=True):
                publication = self.published()
                citation = publication.draft.statements.get().citations.get()
                public = reverse('clinical_monograph_detail', args=[publication.pk])
                before = self.client.get(public).content
                checked_on = timezone.localtime(citation.checks.get().created_at)
                self.assertIn(f'>{checked_on:%Y/%m/%d}</time> (میلادی) باز و بررسی شده', before.decode())
                check_citation(self.second, citation, outcome)
                self.assertEqual(self.client.get(public).content, before)
                self.assertNotIn(outcome, self.client.get(
                    reverse('clinical_monograph_api', args=[publication.pk])).content.decode())
                self.client.force_login(self.second)
                staff = self.client.get(reverse('staff_clinical_publication_detail', args=[publication.pk]))
                for key, text in messages.items():
                    (self.assertContains if key == outcome else self.assertNotContains)(staff, text)
                self.client.logout()
                transaction.set_rollback(True)

    def test_search_results_carry_the_same_concern_as_the_detail_page(self):
        publication = self.published()
        latest = 0
        for decision, label in (('revision_needed', 'نیازمند بازنگری و تهیه نسخه جدید اعلام شده است'),
                                ('withdraw_recommended', 'توصیه به بازبینی فوری یا لغو انتشار ثبت شده است')):
            self.assertNotContains(self.client.get(reverse('search'), {'q': 'ساختگی'}), label)
            latest = record_periodic_review(
                actor=self.second, publication_id=publication.pk, decision=decision, reason=REASON,
                expected_publication_hash=publication.publication_sha256, expected_periodic_review_id=latest).pk
            for url, query in ((reverse('search'), {'q': 'ساختگی'}),
                               (reverse('clinical_monograph_detail', args=[publication.pk]), {})):
                response = self.client.get(url, query)
                self.assertContains(response, label)
                self.assertNotContains(response, REASON)

    def test_search_finds_the_interacting_substance_and_never_an_unpublished_one(self):
        publication = self.published(statements=self.STATEMENTS, interaction_status='known_interaction')
        hidden = self.draft(subject='پیش‌نویس پنهان')
        make_statement(self.author, hidden, section='interaction', counterpart='ماده محرمانه ساختگی')
        url = reverse('clinical_search_api')
        self.assertEqual([item['id'] for item in self.client.get(url, {'q': 'کبدی ساختگی'}).json()['data']],
                         [publication.pk])
        self.assertEqual(self.client.get(url, {'q': 'محرمانه'}).json()['data'], [])

    def test_monograph_without_typed_statements_reports_no_sections(self):
        publication = self.published(statements=())
        data = self.client.get(reverse('clinical_monograph_api', args=[publication.pk])).json()['data']
        self.assertEqual((data['sections'], data['sections_notice']), ([], UNSECTIONED_NOTICE_FA))
        page = self.client.get(reverse('clinical_monograph_detail', args=[publication.pk]))
        self.assertContains(page, UNSECTIONED_NOTICE_FA)
        typed = self.published(subject='داروی ساختگی بخش‌دار')
        self.assertEqual(self.client.get(reverse('clinical_monograph_api', args=[typed.pk])).json()['data']['sections_notice'], '')

    def test_a_publication_from_before_this_change_keeps_its_fingerprint_and_stays_readable(self):
        publication = self.published(statements=())
        review = publication.approving_review
        # Rebuild the row as migration 0004 leaves an older one: no qualification, no profession.
        type(review).objects.filter(pk=review.pk).update(qualification=None)
        publication.reviewer_profession = ''
        digest = publication_fingerprint(publication)
        ClinicalPublication.objects.filter(pk=publication.pk).update(reviewer_profession='', publication_sha256=digest)
        stored = ClinicalPublication.objects.get(pk=publication.pk)
        self.assertTrue(valid_publication(stored, check_editorial_chain=True))
        self.assertIsNotNone(get_active_publication_for_public(stored.pk)[0])

    def test_tampered_snapshot_fails_closed_even_with_a_recomputed_fingerprint(self):
        publication = self.published(statements=self.STATEMENTS, interaction_status='known_interaction')
        original = publication.statements_snapshot

        def claim_without_check(entries):
            entries[0]['citations'][0]['check'] = None

        def gap_with_text(entries):
            entries[1]['statement']['body'] = 'ایمن است'

        def moved_source(entries):
            entries[0]['citations'][0]['reference']['reference_location'] = 'جای دیگر'

        def reworded_claim(entries):
            entries[0]['statement']['body'] = 'متن ساختگی دیگر.'

        def other_checker(entries):
            entries[0]['citations'][0]['check']['checked_by_id'] = self.second.pk

        def dropped_gap(entries):
            del entries[1]

        import copy
        for change in (claim_without_check, gap_with_text, moved_source, reworded_claim, other_checker, dropped_gap):
            with self.subTest(change=change.__name__):
                entries = copy.deepcopy(original)
                change(entries)
                publication.statements_snapshot = entries
                ClinicalPublication.objects.filter(pk=publication.pk).update(
                    statements_snapshot=entries, publication_sha256=publication_fingerprint(publication))
                self.assertEqual(
                    self.client.get(reverse('clinical_monograph_api', args=[publication.pk])).status_code, 404)


    def test_main_text_title_and_reference_are_bound_to_the_approved_draft(self):
        today = timezone.localdate()
        publication = self.published(days=5, reference_published_on=today - timedelta(days=9))
        rows = ClinicalPublication.objects.filter(pk=publication.pk)
        page = reverse('staff_clinical_publication_detail', args=[publication.pk])
        self.assertTrue(valid_publication(rows.get(), check_editorial_chain=True))
        changed = {
            'audience': 'professional', 'interaction_status': 'unknown', 'reference_url': 'https://example.org/other',
            'reference_published_on': None, 'reference_accessed_on': today,
        }
        for field in APPROVED_TEXT_FIELDS:
            with self.subTest(field), transaction.atomic(), override_settings(STAFF_PORTAL_ENABLED=True):
                stored = rows.get()
                setattr(stored, field, changed.get(field, 'متنی که هیچ بازبینی تأیید نکرده است'))
                values = {field: getattr(stored, field)}
                if field == 'subject':
                    stored.subject_normalized = values['subject_normalized'] = stored.subject
                stored.search_text = publication_search_text(stored)
                rows.update(**values, search_text=stored.search_text, publication_sha256=publication_fingerprint(stored))
                self.assertFalse(valid_publication(rows.get(), check_editorial_chain=True))
                self.client.force_login(self.second)
                context = self.client.get(page).context
                self.assertEqual((context['valid'], context['can_rereview']), (False, False))
                self.assertEqual(record_review_notices()['unverifiable'], 1)
                with self.assertRaises(DraftConflict):
                    record_periodic_review(
                        actor=self.second, publication_id=publication.pk, decision='reaffirmed', reason=REASON,
                        expected_publication_hash=rows.get().publication_sha256, expected_periodic_review_id=0,
                        next_review_due_on=today + timedelta(days=30))
                # The responsible person can still take the altered text off the site.
                withdraw_publication(actor=self.publisher, publication_id=publication.pk, reason=REASON,
                                     expected_publication_hash=rows.get().publication_sha256)
                self.assertIsNone(get_active_publication_for_public(publication.pk)[0])
                transaction.set_rollback(True)

    def test_text_altered_in_both_the_draft_and_the_release_is_still_refused(self):
        publication = self.published()
        publication.title = 'عنوانی که تأیید نشده است'
        publication.search_text = publication_search_text(publication)
        ClinicalPublication.objects.filter(pk=publication.pk).update(
            title=publication.title, search_text=publication.search_text,
            publication_sha256=publication_fingerprint(publication))
        ClinicalDraft.objects.filter(pk=publication.draft_id).update(title=publication.title)
        self.assertFalse(valid_publication(ClinicalPublication.objects.get(pk=publication.pk),
                                           check_editorial_chain=True))

    def test_a_stored_release_keeps_the_review_date_and_version_that_were_approved(self):
        publication = self.published()
        reviews = type(publication.approving_review).objects.filter(pk=publication.approving_review_id)
        for values in ({'draft_payload_sha256': '0' * 64}, {'created_at': timezone.now() + timedelta(days=1)}):
            with self.subTest(values=values), transaction.atomic():
                reviews.update(**values)
                self.assertFalse(valid_publication(ClinicalPublication.objects.get(pk=publication.pk),
                                                   check_editorial_chain=True))
                transaction.set_rollback(True)
        self.assertTrue(valid_publication(ClinicalPublication.objects.get(pk=publication.pk),
                                          check_editorial_chain=True))

    def test_frozen_extra_reference_is_bound_to_the_approved_evidence(self):
        from .evidence import add_reference
        draft = self.draft()
        add_reference(actor=self.author, draft_id=draft.pk, data=dict(SYNTHETIC_REFERENCE),
                      expected_draft_hash=draft.payload_sha256,
                      expected_evidence_hash=evidence_state(draft)['fingerprint'])
        publication = self.publish(draft, self.approve(draft))
        self.assertIsNotNone(get_active_publication_for_public(publication.pk)[0])
        publication.citations_snapshot[0]['reference']['reference_location'] = 'جای دیگر'
        ClinicalPublication.objects.filter(pk=publication.pk).update(
            citations_snapshot=publication.citations_snapshot, publication_sha256=publication_fingerprint(publication))
        self.assertIsNone(get_active_publication_for_public(publication.pk)[0])


class WriteGuardTests(GovernanceCase):
    """Each write refuses stale, malformed or out-of-range input with its own error and stores nothing."""
    ROWS = (ClinicalDraft, ClinicalStatement, ClinicalStatementCitation, ClinicalCitationCheck, ClinicalPublication,
            ClinicalPublicationWithdrawal, ClinicalPeriodicReview, ClinicalReviewerQualification)

    def refuse(self, call, fragment, error=DraftConflict, **values):
        before = [model.objects.count() for model in self.ROWS]
        with self.subTest(**{key: str(value)[:40] for key, value in values.items()}):
            with self.assertRaises(error) as caught:
                call(**values)
            self.assertIn(fragment, str(caught.exception))
            self.assertEqual([model.objects.count() for model in self.ROWS], before)

    def release(self, draft, review, **values):
        return publish_draft(**{
            'actor': self.publisher, 'draft_id': draft.pk, 'expected_draft_hash': draft.payload_sha256,
            'expected_evidence_hash': evidence_state(draft)['fingerprint'], 'expected_review_id': review.pk,
            'scope_notice': SCOPE, 'next_review_due_on': timezone.localdate() + timedelta(days=60), **values})

    def withdraw(self, publication, **values):
        return withdraw_publication(**{
            'actor': self.publisher, 'publication_id': publication.pk, 'reason': REASON,
            'expected_publication_hash': publication.publication_sha256, **values})

    def rereview(self, publication, **values):
        return record_periodic_review(**{
            'actor': self.second, 'publication_id': publication.pk, 'decision': 'reaffirmed', 'reason': REASON,
            'expected_publication_hash': publication.publication_sha256, 'expected_periodic_review_id': 0,
            'next_review_due_on': timezone.localdate() + timedelta(days=60), **values})

    def replaced(self):
        old = self.published()
        child = create_draft(actor=self.author, data=draft_payload(statement='متن کلی اصلاح‌شده ساختگی.'),
                             parent_id=old.draft_id, expected_parent_hash=old.draft_payload_sha256,
                             change_reason=REASON, carry_statement_ids=[])
        self.publish(child, self.approve(child), supersedes=old.pk, change_kind='correction',
                     change_note='اصلاح ساختگی متن کلی نسخه پیشین.')
        return old

    def test_publication_input(self):
        today = timezone.localdate()
        draft = self.draft()
        review = self.approve(draft)

        def release(**values):
            return self.release(draft, review, **values)
        for scope in (None, 'کوتاه', ' ' * 20, 'x' * 301, 'محدوده ساختگی\x00برای آزمون', '\u200c' * 20):
            self.refuse(release, 'یادآوری محدوده', DraftError, scope_notice=scope)
        for due in (None, today.isoformat(), timezone.now()):
            self.refuse(release, 'معتبر نیست', DraftError, next_review_due_on=due)
        for days in (-1, 0, 731):
            self.refuse(release, '۷۳۰ روز', DraftError, next_review_due_on=today + timedelta(days=days))
        for values in ({'draft_id': str(draft.pk)}, {'draft_id': True}, {'draft_id': 0},
                       {'expected_draft_hash': None}, {'expected_draft_hash': 'A' * 64},
                       {'expected_evidence_hash': None}, {'expected_evidence_hash': 'x'},
                       {'expected_review_id': None}, {'expected_review_id': 0},
                       {'expected_supersedes_id': -1}, {'expected_supersedes_id': '1'}):
            self.refuse(release, 'شناسه‌های هم‌زمانی', **values)
        for days in (1, 730):
            with self.subTest(days=days), transaction.atomic():
                self.assertEqual(release(next_review_due_on=today + timedelta(days=days)).version_number, 1)
                transaction.set_rollback(True)

    def test_publication_needs_the_newest_approval_and_the_evidence_that_was_shown(self):
        draft = self.draft()
        first = self.approve(draft)

        def release(review=first, **values):
            return self.release(draft, review, **values)
        self.refuse(release, 'برای جایگزینی وجود ندارد', expected_supersedes_id=first.pk + 1)
        self.refuse(release, 'ارجاع‌های تکمیلی تغییر', expected_evidence_hash='0' * 64)
        second = self.approve(draft, actor=self.second, expected_review=first.pk)
        self.refuse(release, 'معتبر و به‌روز', review=first)
        for decision in ('further_review', 'reject'):
            with self.subTest(decision=decision), transaction.atomic():
                later = self.approve(draft, expected_review=second.pk, decision=decision)
                for review in (second, later):
                    self.refuse(release, 'معتبر و به‌روز', review=review)
                transaction.set_rollback(True)
        self.assertEqual(release(review=second).approving_review_id, second.pk)

    def test_an_altered_release_cannot_be_replaced_automatically(self):
        old = self.published()
        child = create_draft(actor=self.author, data=draft_payload(statement='متن کلی اصلاح‌شده ساختگی.'),
                             parent_id=old.draft_id, expected_parent_hash=old.draft_payload_sha256,
                             change_reason=REASON, carry_statement_ids=[])
        review = self.approve(child)
        rows = ClinicalPublication.objects.filter(pk=old.pk)
        stored = rows.get()
        stored.title = 'عنوانی که هیچ بازبینی تأیید نکرده است'
        stored.search_text = publication_search_text(stored)
        rows.update(title=stored.title, search_text=stored.search_text,
                    publication_sha256=publication_fingerprint(stored))

        def release(**values):
            return self.release(child, review, **values)
        self.refuse(release, 'جایگزینی خودکار متوقف شد', expected_supersedes_id=old.pk, change_kind='correction',
                    change_note='اصلاح ساختگی متن کلی نسخه پیشین.')

    def test_an_altered_approval_or_two_live_versions_stop_a_release(self):
        draft = self.draft()
        review = self.approve(draft)
        altered = {**review.review_snapshot, 'title': 'عنوانی که بازبین ندیده است'}
        with transaction.atomic():
            type(review).objects.filter(pk=review.pk).update(review_snapshot=altered)
            self.refuse(lambda **_: self.release(draft, review), 'تصویر بازبینی تأیید')
            transaction.set_rollback(True)
        old = self.replaced()
        # Only direct database access can leave two live versions of one subject.
        ClinicalPublication.objects.filter(supersedes=old).update(supersedes=None, supersedes_sha256='',
                                                                  version_number=1, change_kind='', change_note='')
        self.refuse(lambda **_: self.release(draft, review), 'فعال قبلی نامعتبر')

    def test_withdrawal_input_and_state(self):
        publication = self.published()

        def withdraw(target=publication, **values):
            return self.withdraw(target, **values)
        for values in ({'publication_id': str(publication.pk)}, {'publication_id': True}, {'publication_id': 0},
                       {'expected_publication_hash': None}, {'expected_publication_hash': 'A' * 64}):
            self.refuse(withdraw, 'اطلاعات لغو انتشار', **values)
        self.refuse(withdraw, 'هم‌خوانی ندارد', expected_publication_hash='0' * 64)
        self.refuse(withdraw, 'لغو انتشار باید', DraftError, reason='کوتاه')
        self.assertIsNotNone(get_active_publication_for_public(publication.pk)[0])
        withdraw()
        self.refuse(withdraw, 'پیش‌تر لغو')
        self.assertIsNone(get_active_publication_for_public(publication.pk)[0])

    def test_a_replaced_version_takes_no_withdrawal_or_periodic_review(self):
        old = self.replaced()
        self.refuse(lambda **_: self.withdraw(old), 'جایگزین شده')
        for decision, due in (('reaffirmed', timezone.localdate() + timedelta(days=60)), ('revision_needed', None)):
            self.refuse(lambda **values: self.rereview(old, **values), 'جایگزین شده', decision=decision,
                        next_review_due_on=due)

    def test_periodic_review_input_and_stale_page(self):
        today = timezone.localdate()
        publication = self.published()

        def rereview(**values):
            return self.rereview(publication, **values)
        for values in ({'publication_id': str(publication.pk)}, {'publication_id': 0},
                       {'expected_publication_hash': None}, {'expected_publication_hash': 'A' * 64},
                       {'expected_periodic_review_id': None}, {'expected_periodic_review_id': -1},
                       {'expected_periodic_review_id': False}):
            self.refuse(rereview, 'اطلاعات بازنگری', **values)
        for decision in (None, 'approve', ['reaffirmed']):
            self.refuse(rereview, 'نتیجه بازنگری', DraftError, decision=decision)
        self.refuse(rereview, 'توضیح بازنگری', DraftError, reason='کوتاه')
        for due in (None, today.isoformat(), timezone.now()):
            self.refuse(rereview, 'الزامی است', DraftError, next_review_due_on=due)
        for days in (-1, 0, 731):
            self.refuse(rereview, '۷۳۰ روز', DraftError, next_review_due_on=today + timedelta(days=days))
        # A concern can never move the review date.
        self.refuse(rereview, 'فقط برای تصمیم', DraftError, decision='revision_needed')
        self.refuse(rereview, 'ناسازگار است', expected_publication_hash='0' * 64)
        concern = rereview(decision='revision_needed', next_review_due_on=None)
        # A page opened before the concern was recorded cannot reaffirm over it.
        self.refuse(rereview, 'جدیدی ثبت شده', expected_periodic_review_id=0)
        rereview(expected_periodic_review_id=concern.pk)

    def test_statement_citation_and_check_input(self):
        from .statements import add_citation, add_statement, record_citation_check
        draft = self.draft()
        statement, citation = make_statement(self.author, draft)

        def state():
            return evidence_state(draft)['fingerprint']

        def state_a_claim(**values):
            return add_statement(**{'actor': self.author, 'draft_id': draft.pk, 'expected_evidence_hash': state(),
                                    'data': statement_payload(body='متن دیگر ساختگی.'),
                                    'expected_draft_hash': draft.payload_sha256, **values})

        def cite(**values):
            return add_citation(**{'actor': self.author, 'statement_id': statement.pk,
                                   'data': {**SYNTHETIC_REFERENCE, 'reference_location': 'بخش ۹'},
                                   'expected_statement_hash': statement.payload_sha256,
                                   'expected_evidence_hash': state(), **values})

        def check(**values):
            return record_citation_check(**{'actor': self.reviewer, 'citation_id': citation.pk, 'outcome': 'confirmed',
                                            'note': REASON, 'expected_citation_hash': citation.payload_sha256,
                                            'expected_check_id': 0, **values})
        for values in ({'draft_id': str(draft.pk)}, {'expected_draft_hash': None}, {'expected_evidence_hash': 'x'}):
            self.refuse(state_a_claim, 'شناسه پیش‌نویس', **values)
        self.refuse(state_a_claim, 'تغییر کرده', expected_draft_hash='0' * 64)
        for values in ({'statement_id': str(statement.pk)}, {'expected_statement_hash': None},
                       {'expected_evidence_hash': 'x'}):
            self.refuse(cite, 'شناسه گزاره', **values)
        self.refuse(cite, 'گزاره در دسترس', statement_id=statement.pk + 1000)
        for values in ({'citation_id': str(citation.pk)}, {'outcome': 'safe'}, {'outcome': None}, {'note': 'کوتاه'},
                       {'expected_citation_hash': None}, {'expected_check_id': None}, {'expected_check_id': -1}):
            self.refuse(check, 'اطلاعات بررسی منبع', **values)
        self.refuse(check, 'ارجاع در دسترس', citation_id=citation.pk + 1000)
        self.refuse(check, 'جدیدی ثبت شده', expected_citation_hash='0' * 64)
        again, created = cite(data=dict(SYNTHETIC_REFERENCE))
        self.assertEqual((again.pk, created, statement.citations.count()), (citation.pk, False, 1))
        first = check(outcome='mismatch')
        # A page opened before the mismatch was recorded cannot confirm over it.
        self.refuse(check, 'جدیدی ثبت شده')
        self.assertEqual(citation.checks.get().pk, first.pk)

    def test_an_altered_draft_or_statement_stops_every_evidence_write(self):
        from .statements import record_citation_check
        for table, change in ((ClinicalDraft, {'title': 'عنوان دستکاری‌شده'}),
                              (ClinicalStatement, {'body': 'متن دستکاری‌شده'})):
            draft = self.draft()
            _statement, citation = make_statement(self.author, draft)
            state = evidence_state(draft)['fingerprint']
            rows = ClinicalDraft.objects.filter(pk=draft.pk) if table is ClinicalDraft else draft.statements.all()
            rows.update(**change)
            self.refuse(lambda **_: record_citation_check(
                actor=self.reviewer, citation_id=citation.pk, outcome='confirmed', note=REASON,
                expected_citation_hash=citation.payload_sha256, expected_check_id=0), 'ناسازگار', table=table.__name__)
            from .statements import add_statement
            self.refuse(lambda **_: add_statement(
                actor=self.author, draft_id=draft.pk, data=statement_payload(body='متن دیگر ساختگی.'),
                expected_draft_hash=draft.payload_sha256, expected_evidence_hash=state), 'ناسازگار',
                table=table.__name__)

    def test_altered_statements_are_not_carried_into_a_revision(self):
        publication = self.published()
        statement = publication.draft.statements.get()
        publication.draft.statements.update(body='متن دستکاری‌شده')
        self.refuse(lambda **_: create_draft(
            actor=self.author, data=draft_payload(statement='متن کلی اصلاح‌شده ساختگی.'),
            parent_id=publication.draft_id, expected_parent_hash=publication.draft_payload_sha256,
            change_reason=REASON, carry_statement_ids=[statement.pk]), 'انتقال متوقف شد')

    def test_evidence_gaps_and_oversized_versions_are_not_approved(self):
        draft = self.draft()
        make_statement(self.author, draft, evidence_status='incomplete_evidence', citation=False)
        self.refuse(lambda **_: self.approve(draft), 'شواهد ناکافی')
        draft = self.draft()
        _statement, citation = make_statement(self.author, draft)
        check_citation(self.reviewer, citation)
        with patch('clinical.statements.MAX_FROZEN_JSON_LENGTH', 100):
            self.refuse(lambda **_: self.approve(draft), 'سقف انتشار')
        entries = evidence_state(draft)['statement_entries']
        entries[0]['statement']['evidence_status'] = 'not_assessed'
        self.assertIn('ارزیابی‌نشده', publication_problem(entries, 'not_assessed'))

    def test_a_version_chain_too_long_to_check_is_not_treated_as_independent(self):
        old = self.published()
        child = create_draft(actor=self.author, data=draft_payload(statement='متن کلی اصلاح‌شده ساختگی.'),
                             parent_id=old.draft_id, expected_parent_hash=old.draft_payload_sha256,
                             change_reason=REASON, carry_statement_ids=[old.draft.statements.get().pk])
        check_citation(self.reviewer, child.statements.get().citations.get())
        fingerprint = evidence_state(child)['fingerprint']
        with patch('clinical.statements.MAX_LINEAGE', 0):
            self.refuse(lambda **_: review_draft(
                actor=self.reviewer, draft_id=child.pk, decision='approve', reason=REASON, expected_review=0,
                expected_hash=child.payload_sha256, expected_evidence_hash=fingerprint), 'ناسازگارند')
        self.assertIsNotNone(self.approve(child).pk)


class LifecycleTests(GovernanceCase):
    def revise(self, publication, *, carry):
        return create_draft(actor=self.author, data=draft_payload(statement='متن کلی اصلاح‌شده ساختگی.'),
                            parent_id=publication.draft_id, expected_parent_hash=publication.draft_payload_sha256,
                            change_reason=REASON, carry_statement_ids=carry)

    def test_correction_flow_carries_statements_but_not_source_checks(self):
        publication = self.published()
        old = publication.draft.statements.get()
        child = self.revise(publication, carry=[old.pk])
        carried = child.statements.get()
        self.assertEqual((carried.body, carried.citations.count()), (old.body, 1))
        with self.assertRaises(DraftConflict):
            self.approve(child)
        check_citation(self.reviewer, carried.citations.get())
        review = self.approve(child)
        for change in ({}, {'change_kind': 'correction'}, {'change_kind': 'other', 'change_note': 'x' * 20},
                       {'change_kind': 'correction', 'change_note': 'کوتاه'}):
            with self.subTest(change=change), self.assertRaises(DraftError):
                self.publish(child, review, supersedes=publication.pk, **change)
        note = 'اصلاح ساختگی متن کلی نسخه پیشین.'
        new = self.publish(child, review, supersedes=publication.pk, change_kind='correction', change_note=note)
        self.assertEqual(self.client.get(reverse('clinical_monograph_api', args=[publication.pk])).status_code, 404)
        data = self.client.get(reverse('clinical_monograph_api', args=[new.pk])).json()['data']
        self.assertEqual((data['change_kind'], data['change_note'], data['supersedes_id']),
                         ('correction', note, publication.pk))
        self.assertContains(self.client.get(reverse('clinical_monograph_detail', args=[new.pk])), note)
        # The replaced version and its decisions are still there, unchanged.
        old_row = ClinicalPublication.objects.get(pk=publication.pk)
        self.assertTrue(valid_publication(old_row, check_editorial_chain=True))
        self.assertEqual(old_row.statements_snapshot, publication.statements_snapshot)

    def test_the_first_writer_of_a_carried_statement_cannot_return_as_its_reviewer(self):
        publication = self.published()
        reviser = self.user('gov-reviser', 'add', 'review')
        child = create_draft(actor=reviser, data=draft_payload(statement='متن کلی اصلاح‌شده ساختگی.'),
                             parent_id=publication.draft_id, expected_parent_hash=publication.draft_payload_sha256,
                             change_reason=REASON,
                             carry_statement_ids=[publication.draft.statements.get().pk])
        citation = child.statements.get().citations.get()
        self.assertEqual(citation.recorded_by_id, reviser.pk)
        self.author.user_permissions.add(Permission.objects.get(codename='review_clinicaldraft'))
        first_writer = get_user_model().objects.get(pk=self.author.pk)
        qualify_reviewer(first_writer)
        with self.assertRaises(PermissionDenied):
            check_citation(first_writer, citation)
        check_citation(self.reviewer, citation)
        with self.assertRaises(PermissionDenied):
            self.approve(child, actor=first_writer)
        released = self.publish(child, self.approve(child), supersedes=publication.pk,
                                change_kind='correction', change_note='اصلاح ساختگی متن کلی.')
        with self.assertRaises(PermissionDenied):
            record_periodic_review(
                actor=first_writer, publication_id=released.pk, decision='reaffirmed', reason=REASON,
                next_review_due_on=timezone.localdate() + timedelta(days=90),
                expected_publication_hash=released.publication_sha256, expected_periodic_review_id=0)
        self.assertEqual(ClinicalCitationCheck.objects.filter(checked_by=first_writer).count(), 0)

    def test_an_earlier_writer_is_not_offered_the_reaffirmation_form(self):
        first = self.draft()
        revision = create_draft(actor=self.contributor, data=draft_payload(), parent_id=first.pk,
                                expected_parent_hash=first.payload_sha256, change_reason=REASON)
        _statement, citation = make_statement(self.contributor, revision)
        check_citation(self.reviewer, citation)
        publication = self.publish(revision, self.approve(revision))
        self.author.user_permissions.add(Permission.objects.get(codename='review_clinicaldraft'))
        page = reverse('staff_clinical_publication_detail', args=[publication.pk])
        with override_settings(STAFF_PORTAL_ENABLED=True):
            for account, offered in ((self.author, False), (self.second, True)):
                self.client.force_login(account)
                self.assertEqual(self.client.get(page).context['can_rereview'], offered)

    def test_first_release_takes_no_change_reason_and_foreign_statements_do_not_carry(self):
        draft = self.draft()
        with self.assertRaises(DraftError):
            self.publish(draft, self.approve(draft), change_kind='update', change_note='توضیح بی‌مورد ساختگی.')
        publication = self.published(subject='داروی ساختگی مستقل')
        other = self.draft()
        statement, _ = make_statement(self.author, other)
        with self.assertRaises(DraftConflict):
            create_draft(actor=self.author, data=draft_payload(subject='داروی ساختگی مستقل'),
                         parent_id=publication.draft_id, expected_parent_hash=publication.draft_payload_sha256,
                         change_reason=REASON, carry_statement_ids=[statement.pk])
        self.assertEqual(ClinicalDraft.objects.filter(parent=publication.draft).count(), 0)

    def test_mismatch_found_after_publication_blocks_reaffirmation_and_is_dropped_from_the_revision(self):
        publication = self.published()
        citation = publication.draft.statements.get().citations.get()
        check_citation(self.second, citation, 'mismatch')
        with self.assertRaises(DraftConflict):
            record_periodic_review(actor=self.second, publication_id=publication.pk,
                                   expected_publication_hash=publication.publication_sha256,
                                   expected_periodic_review_id=0, decision='reaffirmed', reason=REASON,
                                   next_review_due_on=timezone.localdate() + timedelta(days=30))
        child = self.revise(publication, carry=[publication.draft.statements.get().pk])
        self.assertEqual(child.statements.get().citations.count(), 0)

    def test_withdrawn_content_is_gone_and_its_draft_cannot_be_released_again(self):
        publication = self.published()
        withdraw_publication(actor=self.publisher, publication_id=publication.pk,
                             expected_publication_hash=publication.publication_sha256, reason=REASON)
        for route in ('clinical_monograph_detail', 'clinical_monograph_api'):
            response = self.client.get(reverse(route, args=[publication.pk]))
            self.assertEqual(response.status_code, 404)
            self.assertNotIn(REASON, response.content.decode())
        self.assertEqual(self.client.get(reverse('clinical_search_api'), {'q': 'ساختگی'}).json()['data'], [])
        self.assertNotContains(self.client.get(reverse('search'), {'q': 'ساختگی'}),
                               reverse('clinical_monograph_detail', args=[publication.pk]))
        with self.assertRaises(DraftConflict):
            self.publish(publication.draft, publication.approving_review)
        self.assertTrue(valid_publication(ClinicalPublication.objects.get(pk=publication.pk),
                                          check_editorial_chain=True))

    def test_expired_content_leaves_every_public_read_until_reaffirmed(self):
        publication = self.published(days=10)
        routes = [reverse('clinical_monograph_detail', args=[publication.pk]),
                  reverse('clinical_monograph_api', args=[publication.pk])]
        search = reverse('clinical_search_api')

        def visible():
            found = len(self.client.get(search, {'q': 'داروی ساختگی'}).json()['data'])
            self.assertEqual(routes[0] in self.client.get(reverse('search'), {'q': 'داروی ساختگی'}).content.decode(),
                             bool(found))
            return [self.client.get(route).status_code for route in routes], found
        with self.later(10 + REVIEW_EXPIRY_GRACE_DAYS):
            self.assertEqual(visible(), ([200, 200], 1))
        with self.later(11 + REVIEW_EXPIRY_GRACE_DAYS):
            self.assertEqual(visible(), ([404, 404], 0))
            with patch('clinical.qualifications.timezone.localdate', return_value=timezone.localdate()):
                record_periodic_review(actor=self.second, publication_id=publication.pk,
                                       expected_publication_hash=publication.publication_sha256,
                                       expected_periodic_review_id=0, decision='reaffirmed', reason=REASON,
                                       next_review_due_on=timezone.localdate() + timedelta(days=200))
            self.assertEqual(visible(), ([200, 200], 1))

    def periodic(self, publication, decision, *, days=None):
        latest = publication.periodic_reviews.order_by('-pk').first()
        return record_periodic_review(
            actor=self.second, publication_id=publication.pk, decision=decision, reason=REASON,
            expected_publication_hash=publication.publication_sha256,
            expected_periodic_review_id=latest.pk if latest else 0,
            next_review_due_on=timezone.localdate() + timedelta(days=days) if days else None)

    def test_later_concerns_never_bring_back_the_date_chosen_at_publication(self):
        """Only the newest reviews are read, so the reaffirmation that set the date must be read as well."""
        publication = self.published(days=700)
        shorter = self.periodic(publication, 'reaffirmed', days=10)
        for _ in range(PERIODIC_SCAN_LIMIT):
            self.periodic(publication, 'revision_needed')
        with self.assertNumQueries(2):
            self.assertEqual(effective_review_state(publication)['due_on'], shorter.next_review_due_on)
        expired_on = 11 + REVIEW_EXPIRY_GRACE_DAYS
        search, listing = reverse('clinical_search_api'), reverse('staff_clinical_publications')
        with self.later(expired_on), override_settings(STAFF_PORTAL_ENABLED=True):
            for route in ('clinical_monograph_detail', 'clinical_monograph_api'):
                with self.subTest(route=route):
                    self.assertEqual(self.client.get(reverse(route, args=[publication.pk])).status_code, 404)
            self.assertEqual(self.client.get(search, {'q': 'ساختگی'}).json()['data'], [])
            self.client.force_login(self.second)
            self.assertContains(self.client.get(listing, {'status': 'expired'}), 'منقضی؛ خارج از دید عموم')
            page = self.client.get(reverse('staff_clinical_publication_detail', args=[publication.pk]))
            self.assertTrue(page.context['review_state']['expired'])
            self.assertFalse(page.context['is_public'])
        self.assertEqual(record_review_notices(today=timezone.localdate() + timedelta(days=expired_on)),
                         {'recorded': 1, 'already_recorded': 0, 'unverifiable': 0})
        # An altered reaffirmation is still noticed when it lies outside the newest rows.
        ClinicalPeriodicReview.objects.filter(pk=shorter.pk).update(
            next_review_due_on=timezone.localdate() + timedelta(days=600))
        self.assertIsNone(get_active_publication_for_public(publication.pk)[0])

    def test_withdrawing_a_replacement_does_not_bring_the_old_version_back(self):
        first = self.published()
        child = self.revise(first, carry=[])
        second = self.publish(child, self.approve(child), supersedes=first.pk, change_kind='correction',
                              change_note='اصلاح ساختگی متن کلی.')
        pages = [reverse('clinical_monograph_detail', args=[version.pk]) for version in (first, second)]
        for shown in ([False, True], [False, False]):
            html = self.client.get(reverse('search'), {'q': 'ساختگی'}).content.decode()
            self.assertEqual([page in html for page in pages], shown)
            if any(shown):
                withdraw_publication(actor=self.publisher, publication_id=second.pk, reason=REASON,
                                     expected_publication_hash=second.publication_sha256)
        with self.assertRaises(DraftConflict):
            withdraw_publication(actor=self.publisher, publication_id=second.pk, reason=REASON,
                             expected_publication_hash=second.publication_sha256)
        for publication in (first, second):
            for route in ('clinical_monograph_detail', 'clinical_monograph_api'):
                with self.subTest(version=publication.version_number, route=route):
                    self.assertEqual(self.client.get(reverse(route, args=[publication.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse('clinical_search_api'), {'q': 'ساختگی'}).json()['data'], [])

    def test_the_approval_history_is_only_ever_added_to(self):
        """Every stored review, check, entry and release stays byte for byte through the whole life cycle."""
        from .models import ClinicalDraftReview, ClinicalPublicationWithdrawal
        models = (ClinicalDraft, ClinicalDraftReview, ClinicalStatement, ClinicalStatementCitation,
                  ClinicalCitationCheck, ClinicalReviewerQualification, ClinicalPublication,
                  ClinicalPeriodicReview, ClinicalPublicationWithdrawal)
        seen, added = {}, []

        def step(action):
            result = action()
            now = {(model, row['id']): row for model in models for row in model.objects.values()}
            self.assertEqual({key: now.get(key) for key in seen}, seen)
            added.append(len(now) - len(seen))
            seen.update(now)
            return result
        draft = step(self.draft)
        citation = step(lambda: make_statement(self.author, draft))[1]
        step(lambda: check_citation(self.reviewer, citation))
        refused = step(lambda: self.approve(draft, decision='further_review'))
        approval = step(lambda: self.approve(draft, expected_review=refused.pk))
        publication = step(lambda: self.publish(draft, approval))
        step(lambda: self.periodic(publication, 'revision_needed'))
        step(lambda: self.periodic(publication, 'reaffirmed', days=30))
        entry = current_qualification(self.reviewer.pk)
        step(lambda: record_qualification(
            actor=self.manager, reviewer_id=self.reviewer.pk, profession=entry.profession, decision='withdrawn',
            basis='پایان ساختگی صلاحیت.', valid_until=None, expected_entry_id=entry.pk))
        step(lambda: withdraw_publication(actor=self.publisher, publication_id=publication.pk, reason=REASON,
                                          expected_publication_hash=publication.publication_sha256))
        self.assertEqual(added[1:], [2, 1, 1, 1, 1, 1, 1, 1, 1])

    def test_notices_follow_the_stage_once_and_close_with_the_cause(self):
        publication = self.published(days=60)
        today = timezone.localdate()

        def run(days):
            return record_review_notices(today=today + timedelta(days=days))['recorded']
        self.assertEqual([run(29), run(30), run(31), run(61), run(62), run(61 + REVIEW_EXPIRY_GRACE_DAYS)],
                         [0, 1, 0, 1, 0, 1])
        self.assertEqual(list(ClinicalReviewNotice.objects.order_by('pk').values_list('kind', flat=True)),
                         ['due_soon', 'overdue', 'expired'])
        self.assertEqual([notice.kind for notice in open_notices()], ['expired'])
        periodic = record_periodic_review(actor=self.second, publication_id=publication.pk,
                                          expected_publication_hash=publication.publication_sha256,
                                          expected_periodic_review_id=0, decision='reaffirmed', reason=REASON,
                                          next_review_due_on=today + timedelta(days=100))
        self.assertEqual(periodic.qualification_id, current_qualification(self.second.pk).pk)
        self.assertEqual(list(open_notices()), [])
        self.assertEqual(run(75), 1)
        withdraw_publication(actor=self.publisher, publication_id=publication.pk,
                             expected_publication_hash=publication.publication_sha256, reason=REASON)
        self.assertEqual((list(open_notices()), run(101)), ([], 0))

    def test_notice_command_reports_unverifiable_content_instead_of_a_notice(self):
        publication = self.published(days=5)
        ClinicalPublication.objects.filter(pk=publication.pk).update(title='عنوان دستکاری‌شده')
        output = StringIO()
        call_command('record_clinical_review_notices', stdout=output)
        self.assertEqual(output.getvalue().strip(), 'recorded=0 already_recorded=0 unverifiable=1')
        self.assertFalse(ClinicalReviewNotice.objects.exists())


@override_settings(STAFF_PORTAL_ENABLED=True)
class StaffPageTests(GovernanceCase):
    def post(self, account, url, data):
        """Load the form first, as a browser does, and return its hidden values with `data`."""
        self.client.force_login(account)
        page = self.client.get(url)
        self.assertEqual(page.status_code, 200)
        form = page.context['form']
        hidden = {field.name: field.value() for field in form if field.is_hidden}
        return self.client.post(url, {**hidden, **data})

    def form_values(self, **overrides):
        values = {key: value or '' for key, value in draft_payload(**overrides).items()}
        return {**values, 'synthetic_ack': 'on'}

    def test_interaction_status_chosen_in_the_forms_is_stored(self):
        """Both views dropped it, so a known interaction was saved as not assessed."""
        self.client.force_login(self.author)
        response = self.client.post(reverse('staff_clinical_create'),
                                    self.form_values(interaction_status='known_interaction'))
        self.assertEqual(response.status_code, 302)
        draft = ClinicalDraft.objects.get()
        self.assertEqual(draft.interaction_status, 'known_interaction')
        response = self.post(self.author, reverse('staff_clinical_revise', args=[draft.pk]),
                             {**self.form_values(interaction_status='incomplete_evidence'), 'change_reason': REASON})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(ClinicalDraft.objects.get(parent=draft).interaction_status, 'incomplete_evidence')

    def test_a_revision_never_drops_the_interaction_status_silently(self):
        draft = self.draft(interaction_status='known_interaction')
        url = reverse('staff_clinical_revise', args=[draft.pk])
        self.client.force_login(self.author)
        self.assertEqual(self.client.get(url).context['form']['interaction_status'].value(), 'known_interaction')
        values = {**self.form_values(), 'change_reason': REASON}
        for sent in ({}, {'interaction_status': ''}):
            data = {key: value for key, value in values.items() if key != 'interaction_status'}
            with self.subTest(sent=sent):
                response = self.post(self.author, url, {**data, **sent})
                self.assertIn('interaction_status', response.context['form'].errors)
        self.assertFalse(ClinicalDraft.objects.filter(parent=draft).exists())
        # Choosing it explicitly is an editorial decision and stays possible.
        self.assertEqual(self.post(self.author, url, values).status_code, 302)

    def test_an_overridden_mismatch_stays_visible_to_staff(self):
        draft = self.draft()
        _statement, citation = make_statement(self.author, draft)
        warning = 'پیش‌تر برای همین ارجاع نادرستی منبع ثبت شده بود'
        pages = (reverse('staff_clinical_detail', args=[draft.pk]),
                 reverse('staff_clinical_citation_check', args=[citation.pk]))
        self.client.force_login(self.reviewer)
        check_citation(self.reviewer, citation, 'mismatch')
        for url in pages:
            self.assertNotContains(self.client.get(url), warning)
        check_citation(self.second, citation)
        for url in pages:
            self.assertContains(self.client.get(url), warning)

    def test_full_browser_path_from_statement_to_correction(self):
        draft = self.draft()
        reference = {key: value or '' for key, value in SYNTHETIC_REFERENCE.items()}
        response = self.post(self.author, reverse('staff_clinical_statement_create', args=[draft.pk]),
                             {'section': 'warning', 'evidence_status': 'verified_finding', 'body': 'هشدار ساختگی.',
                              'synthetic_ack': 'on'})
        self.assertRedirects(response, reverse('staff_clinical_detail', args=[draft.pk]))
        statement = draft.statements.get()
        response = self.post(self.author, reverse('staff_clinical_citation_create', args=[statement.pk]),
                             {**reference, 'synthetic_ack': 'on'})
        self.assertEqual(response.status_code, 302)
        citation = statement.citations.get()
        response = self.post(self.reviewer, reverse('staff_clinical_citation_check', args=[citation.pk]),
                             {'outcome': 'confirmed', 'note': REASON, 'opened_ack': 'on'})
        self.assertEqual(response.status_code, 302)
        publication = self.publish(draft, self.approve(draft))
        page = self.client.get(reverse('staff_clinical_publication_detail', args=[publication.pk]))
        self.assertContains(page, 'گزاره‌های منجمدشده')
        response = self.post(self.author, reverse('staff_clinical_revise', args=[draft.pk]),
                             {**self.form_values(), 'change_reason': REASON, 'carry_statement_ids': [statement.pk]})
        self.assertEqual(response.status_code, 302)
        child = ClinicalDraft.objects.get(parent=draft)
        self.assertEqual(child.statements.count(), 1)
        check_citation(self.reviewer, child.statements.get().citations.get())
        self.approve(child)
        self.client.force_login(self.publisher)
        page = self.client.get(reverse('staff_clinical_detail', args=[child.pk]))
        hidden = {field.name: field.value() for field in page.context['publish_form'] if field.is_hidden}
        data = {**hidden, 'scope_notice': SCOPE, 'synthetic_ack': 'on',
                'next_review_due_on': (timezone.localdate() + timedelta(days=30)).isoformat()}
        url = reverse('staff_clinical_publish', args=[child.pk])
        self.assertContains(self.client.post(url, data), 'نوع تغییر', status_code=400)
        response = self.client.post(url, {**data, 'change_kind': 'update', 'change_note': 'به‌روزرسانی ساختگی متن.'})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(ClinicalPublication.objects.get(draft=child).supersedes_id, publication.pk)

    def test_form_errors_are_shown_and_write_nothing(self):
        draft = self.draft()
        url = reverse('staff_clinical_statement_create', args=[draft.pk])
        response = self.post(self.author, url, {'section': 'warning', 'evidence_status': 'unknown',
                                                'body': 'متن برای خلأ', 'synthetic_ack': 'on'})
        self.assertContains(response, 'staff-form-errors')
        response = self.post(self.author, url, {'section': 'warning', 'evidence_status': 'unknown',
                                                'synthetic_ack': 'on', 'expected_evidence_hash': '0' * 64})
        self.assertEqual(response.status_code, 409)
        self.assertFalse(ClinicalStatement.objects.exists())

    def test_check_page_refuses_contributors_and_unqualified_reviewers(self):
        draft = self.draft()
        _statement, citation = make_statement(self.everything, draft)
        url = reverse('staff_clinical_citation_check', args=[citation.pk])
        self.client.force_login(self.everything)
        self.assertEqual(self.client.get(url).status_code, 403)
        unqualified = self.user('gov-unqualified', 'review')
        response = self.post(unqualified, url, {'outcome': 'confirmed', 'note': REASON, 'opened_ack': 'on'})
        self.assertEqual(response.status_code, 409)
        self.assertFalse(ClinicalCitationCheck.objects.exists())
        self.assertContains(self.client.get(reverse('staff_clinical_detail', args=[draft.pk])), 'صلاحیت حرفه‌ای معتبری')

    def test_qualification_pages(self):
        reviewer = self.user('gov-new-reviewer', 'review')
        self.client.force_login(self.manager)
        self.assertContains(self.client.get(reverse('staff_clinical_qualifications')), reviewer.username)
        self.assertContains(self.client.get(reverse('staff_workspace')), reverse('staff_clinical_qualifications'))
        url = reverse('staff_clinical_qualification_detail', args=[reviewer.pk])
        response = self.post(self.manager, url, {
            'decision': 'recognized', 'profession': 'physician', 'basis': REASON,
            'valid_until': (timezone.localdate() + timedelta(days=90)).isoformat()})
        self.assertRedirects(response, url)
        self.assertEqual(current_qualification(reviewer.pk).recorded_by_id, self.manager.pk)
        own = reverse('staff_clinical_qualification_detail', args=[self.manager.pk])
        self.assertIsNone(self.client.get(own).context['form'])
        self.assertEqual(self.client.post(own, {}).status_code, 403)

    def test_notice_page_and_expired_filter(self):
        publication = self.published(days=1)
        record_review_notices()
        self.client.force_login(self.reviewer)
        self.assertContains(self.client.get(reverse('staff_clinical_notices')), publication.title)
        url = reverse('staff_clinical_publications')
        self.assertNotContains(self.client.get(url, {'status': 'expired'}), publication.title)
        with self.later(2 + REVIEW_EXPIRY_GRACE_DAYS):
            self.assertContains(self.client.get(url, {'status': 'expired'}), publication.title)
            self.assertContains(self.client.get(reverse('staff_clinical_publication_detail', args=[publication.pk])),
                                'مهلت بازنگری این نسخه پایان یافته')

    def test_unknown_ids_are_404_on_every_new_object_route(self):
        account = self.everything
        self.client.force_login(account)
        for route in ('staff_clinical_statement_create', 'staff_clinical_citation_create',
                      'staff_clinical_citation_check'):
            for pk in (999_999, 10 ** 30):
                with self.subTest(route=route, pk=pk):
                    self.assertEqual(self.client.get(reverse(route, args=[pk])).status_code, 404)


class DatabaseConstraintTests(GovernanceCase):
    """Rules PostgreSQL enforces even when code writes around the services."""

    def test_every_constraint_added_by_adr_0245_refuses_its_bad_row(self):
        publication = self.published()
        statement = publication.draft.statements.get()
        citation = statement.citations.get()
        check = citation.checks.get()
        entry = current_qualification(self.reviewer.pk)
        notice = ClinicalReviewNotice.objects.create(publication=publication, kind='due_soon',
                                                     due_on=publication.next_review_due_on)
        rows = {ClinicalStatement: statement, ClinicalStatementCitation: citation, ClinicalCitationCheck: check,
                ClinicalReviewerQualification: entry, ClinicalPublication: publication, ClinicalReviewNotice: notice}
        updates = {
            'clinical_statement_valid_section': (ClinicalStatement, {'section': 'price'}),
            'clinical_statement_status_body': (ClinicalStatement, {'evidence_status': 'not_assessed'}),
            'clinical_statement_dosage_status': (ClinicalStatement, {
                'section': 'dosage', 'population': 'بزرگسال', 'evidence_status': 'verified_negative'}),
            'clinical_statement_counterpart': (ClinicalStatement, {'counterpart': 'ماده دوم'}),
            'clinical_statement_population': (ClinicalStatement, {'section': 'special_population'}),
            'clinical_citation_valid_relation': (ClinicalStatementCitation, {'relation': 'proves'}),
            'clinical_check_valid_outcome': (ClinicalCitationCheck, {'outcome': 'skipped'}),
            'clinical_check_nonempty_note': (ClinicalCitationCheck, {'note': ''}),
            'clinical_qual_valid_profession': (ClinicalReviewerQualification, {'profession': 'other'}),
            'clinical_qual_decision_expiry': (ClinicalReviewerQualification, {'valid_until': None}),
            'clinical_qual_nonempty_basis': (ClinicalReviewerQualification, {'basis': ''}),
            'clinical_qual_not_self_recorded': (ClinicalReviewerQualification, {'recorded_by': self.reviewer}),
            'clinical_pub_change_consistent': (ClinicalPublication, {
                'change_kind': 'correction', 'change_note': 'نخستین نسخه چیزی را اصلاح نمی‌کند.'}),
            'clinical_pub_valid_profession': (ClinicalPublication, {'reviewer_profession': 'other'}),
            'clinical_notice_valid_kind': (ClinicalReviewNotice, {'kind': 'emailed'}),
        }
        duplicates = {'unique_clinical_statement': statement, 'unique_clinical_statement_citation': citation,
                      'unique_clinical_review_notice': notice}
        declared = {constraint.name for model in rows for constraint in model._meta.constraints}
        older = {'clinical_pub_valid_audience', 'clinical_pub_valid_interaction', 'clinical_pub_positive_version',
                 'clinical_pub_supersedes_consistent', 'clinical_pub_nonempty_scope'}
        self.assertEqual(declared - older, set(updates) | set(duplicates), 'a constraint has no bad row here')
        for name, (model, values) in updates.items():
            with self.subTest(constraint=name), self.assertRaisesMessage(IntegrityError, name), transaction.atomic():
                model.objects.filter(pk=rows[model].pk).update(**values)
        for name, row in duplicates.items():
            copy = type(row).objects.get(pk=row.pk)
            copy.pk = None
            with self.subTest(constraint=name), self.assertRaisesMessage(IntegrityError, name), transaction.atomic():
                copy.save()


class SchemaTests(TestCase):
    def test_no_actor_or_evidence_row_can_be_removed_by_a_cascade(self):
        """Every new link is PROTECT, so an account or draft cannot take its history with it."""
        from django.db.models import PROTECT
        for model in (ClinicalStatement, ClinicalStatementCitation, ClinicalCitationCheck, ClinicalReviewNotice,
                      ClinicalReviewerQualification, ClinicalPeriodicReview):
            for field in model._meta.get_fields():
                if field.many_to_one:
                    with self.subTest(model=model.__name__, field=field.name):
                        self.assertIs(field.remote_field.on_delete, PROTECT)


class DocumentationTests(SimpleTestCase):
    def test_the_changelog_records_adr_0245_once_and_leaves_the_policy_open(self):
        """The place among later entries is left open, so another branch can add its own above."""
        changelog = (Path(__file__).resolve().parent.parent / 'docs' / 'CHANGELOG.md').read_text(encoding='utf-8')
        entries = [entry for entry in changelog.split('\n## ') if entry.startswith('2026-12-22 — trace each clinical')]
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].count('\n**Changes:**'), 1)
        self.assertIn('0245-clinical-statement-evidence-and-reviewer-qualification.md', entries[0])
        self.assertIn('The policy values stay unapproved', entries[0])
