"""Editorial clinical publication lifecycle, separation of duties, and public monograph views."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
import re
from threading import Barrier
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, close_old_connections, transaction
from django.test import Client, SimpleTestCase, TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from catalog.models import ProductPresentation

ROOT = Path(__file__).resolve().parent.parent
ADR = ROOT / 'docs' / 'ARCHITECTURE_DECISIONS' / '0243-clinical-editorial-publication-lifecycle.md'
ADR_INDEX = ROOT / 'docs' / 'ARCHITECTURE_DECISIONS' / 'README.md'
CHANGELOG = ROOT / 'docs' / 'CHANGELOG.md'
TESTING = ROOT / 'docs' / 'TESTING_STRATEGY.md'
from .evidence import add_reference, evidence_state
from .models import (ClinicalDraft, ClinicalDraftReview, ClinicalPeriodicReview,
                     ClinicalPublication, ClinicalPublicationWithdrawal)
from .publications import (effective_review_state, get_active_publication_for_public, publish_draft,
                           record_periodic_review, valid_periodic_review, valid_publication,
                           valid_withdrawal, withdraw_publication)
from .services import DraftConflict, DraftError, create_draft, draft_data, fingerprint, review_draft, validate_data
from .synthetic_test_support import qualify_reviewer


def _grant(user, *codenames):
    perms = Permission.objects.filter(content_type__app_label='clinical', codename__in=codenames)
    user.user_permissions.add(*perms)
    for attr in ('_perm_cache', '_user_perm_cache'):
        user.__dict__.pop(attr, None)
    return user


def _make_user(username, *codenames):
    user = get_user_model().objects.create_user(username, password='synthetic-only', is_staff=True)
    if codenames:
        _grant(user, *codenames)
    return user


def _sample_draft_data(**overrides):
    data = {
        'subject': 'داروی ساختگی تست انتشار',
        'audience': 'patient',
        'title': 'توضیح بالینی ساختگی برای دارو',
        'statement': 'متن تکمیلی ساختگی جهت آزمایش چرخه تایید، انتشار، بازنگری دوره‌ای و لغو انتشار.',
        'interaction_status': ClinicalDraft.INTERACTION_KNOWN,
        'reference_title': 'مرجع بالینی ساختگی اول',
        'reference_url': 'https://example.org/primary-ref',
        'reference_location': 'فصل ۱، بند ۲',
        'reference_author': 'کمیته تالیف نمونه',
        'reference_version': 'ویرایش ۱',
        'reference_published_on': date(2025, 1, 1),
        'reference_accessed_on': date(2025, 2, 1),
    }
    data.update(overrides)
    return data


def _sample_reference(**overrides):
    ref = {
        'reference_title': 'مرجع تکمیلی پشتیبان نمونه',
        'reference_url': 'https://example.org/supporting-ref',
        'reference_location': 'صفحه ۱۲',
        'reference_author': 'گروه نمونه',
        'reference_version': 'v1',
        'reference_published_on': date(2025, 1, 15),
        'reference_accessed_on': date(2025, 2, 15),
        'relation': 'supports',
    }
    ref.update(overrides)
    return ref


@override_settings(STAFF_PORTAL_ENABLED=True)
class ClinicalPublicationLifecycleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.author = _make_user('pub-author', 'view_clinicaldraft', 'add_clinicaldraft')
        cls.contributor = _make_user('pub-contrib', 'view_clinicaldraft', 'add_clinicaldraft')
        cls.reviewer = _make_user('pub-reviewer', 'view_clinicaldraft', 'review_clinicaldraft')
        cls.publisher = _make_user('pub-publisher', 'view_clinicaldraft', 'publish_clinicaldraft')
        cls.rereviewer = _make_user('pub-rereviewer', 'view_clinicaldraft', 'review_clinicaldraft')
        cls.superuser_like = _make_user('pub-all', 'view_clinicaldraft', 'add_clinicaldraft',
                                        'review_clinicaldraft', 'publish_clinicaldraft')
        cls.viewer = _make_user('pub-viewer', 'view_clinicaldraft')
        for account in (cls.reviewer, cls.rereviewer, cls.superuser_like):
            qualify_reviewer(account)

    def _approve_and_publish(self, *, subject='داروی ساختگی تست انتشار', audience='patient',
                             interaction_status=ClinicalDraft.INTERACTION_KNOWN,
                             add_supporting=True, due_days=90, scope_notice='این داده صرفا ساختگی است و جایگزین مشاوره پزشکی نیست.'):
        draft = create_draft(actor=self.author, data=_sample_draft_data(
            subject=subject, audience=audience, interaction_status=interaction_status,
        ))
        if add_supporting:
            add_reference(actor=self.contributor, draft_id=draft.pk, data=_sample_reference(),
                          expected_draft_hash=draft.payload_sha256,
                          expected_evidence_hash=evidence_state(draft)['fingerprint'])
        ev = evidence_state(draft)
        rev = review_draft(actor=self.reviewer, draft_id=draft.pk, decision='approve',
                           reason='تایید بالینی ساختگی پیش‌نویس برای آزمایش انتشار',
                           expected_review=0, expected_hash=draft.payload_sha256,
                           expected_evidence_hash=ev['fingerprint'])
        pub = publish_draft(actor=self.publisher, draft_id=draft.pk,
                            expected_draft_hash=draft.payload_sha256,
                            expected_evidence_hash=ev['fingerprint'],
                            expected_review_id=rev.pk,
                            scope_notice=scope_notice,
                            next_review_due_on=date.today() + timedelta(days=due_days))
        return draft, rev, pub

    def test_verified_no_interaction_requires_supporting_evidence_to_approve_and_publish(self):
        draft = create_draft(actor=self.author, data=_sample_draft_data(
            interaction_status=ClinicalDraft.INTERACTION_VERIFIED_NONE,
        ))
        ev_empty = evidence_state(draft)
        # Adding only context evidence is NOT sufficient for verified_no_interaction.
        add_reference(actor=self.contributor, draft_id=draft.pk,
                      data=_sample_reference(relation='context'),
                      expected_draft_hash=draft.payload_sha256,
                      expected_evidence_hash=ev_empty['fingerprint'])
        ev_ctx = evidence_state(draft)
        with self.assertRaises(DraftConflict):
            review_draft(actor=self.reviewer, draft_id=draft.pk, decision='approve',
                         reason='تایید بدون منبع پشتیبان باید رد شود',
                         expected_review=0, expected_hash=draft.payload_sha256,
                         expected_evidence_hash=ev_ctx['fingerprint'])
        # Other interaction statuses (e.g., unknown / incomplete_evidence / not_assessed) do allow defer/approve without supports.
        draft_unknown = create_draft(actor=self.author, data=_sample_draft_data(
            subject='داروی نامشخص', interaction_status=ClinicalDraft.INTERACTION_UNKNOWN,
        ))
        rev_unknown = review_draft(actor=self.reviewer, draft_id=draft_unknown.pk, decision='approve',
                                   reason='وضعیت تداخل نامشخص با صراحت ثبت شده است.',
                                   expected_review=0, expected_hash=draft_unknown.payload_sha256,
                                   expected_evidence_hash=evidence_state(draft_unknown)['fingerprint'])
        pub_unknown = publish_draft(actor=self.publisher, draft_id=draft_unknown.pk,
                                    expected_draft_hash=draft_unknown.payload_sha256,
                                    expected_evidence_hash=evidence_state(draft_unknown)['fingerprint'],
                                    expected_review_id=rev_unknown.pk,
                                    scope_notice='این اطلاعات آزمایشی برای وضعیت تداخل نامشخص است.',
                                    next_review_due_on=date.today() + timedelta(days=30))
        self.assertEqual(pub_unknown.interaction_status, ClinicalDraft.INTERACTION_UNKNOWN)

        # Adding a 'supports' assertion enables approval & publication for verified_no_interaction.
        add_reference(actor=self.contributor, draft_id=draft.pk,
                      data=_sample_reference(relation='supports', reference_url='https://example.org/support2'),
                      expected_draft_hash=draft.payload_sha256,
                      expected_evidence_hash=ev_ctx['fingerprint'])
        ev_sup = evidence_state(draft)
        rev = review_draft(actor=self.reviewer, draft_id=draft.pk, decision='approve',
                           reason='اکنون حداقل یک منبع پشتیبان ثبت شده است.',
                           expected_review=0, expected_hash=draft.payload_sha256,
                           expected_evidence_hash=ev_sup['fingerprint'])
        pub = publish_draft(actor=self.publisher, draft_id=draft.pk,
                            expected_draft_hash=draft.payload_sha256,
                            expected_evidence_hash=ev_sup['fingerprint'],
                            expected_review_id=rev.pk,
                            scope_notice='این منبع پشتیبانی تداخل نداشتن را نشان می‌دهد.',
                            next_review_due_on=date.today() + timedelta(days=90))
        self.assertTrue(valid_publication(pub, check_editorial_chain=True))

    def test_backward_compatible_11_field_legacy_draft_and_form_default_not_assessed(self):
        legacy_payload = _sample_draft_data()
        legacy_11 = {k: v for k, v in legacy_payload.items() if k != 'interaction_status'}
        validate_data(legacy_11)
        legacy_hash = fingerprint(legacy_11, None, '', '')
        legacy_row = ClinicalDraft.objects.create(
            **legacy_11, interaction_status=ClinicalDraft.INTERACTION_NOT_ASSESSED,
            author=self.author, parent=None, parent_payload_sha256='', change_reason='',
            payload_sha256=legacy_hash,
        )
        # Re-check via service validation & review: legacy 11-field hash validates cleanly!
        rev = review_draft(actor=self.reviewer, draft_id=legacy_row.pk, decision='defer',
                           reason='بازبینی پیش‌نویس قدیمی با ۱۱ فیلد بدون شکست',
                           expected_review=0, expected_hash=legacy_hash, expected_evidence_hash=None)
        self.assertEqual(rev.draft_id, legacy_row.pk)

        # Staff create POST omitting interaction_status defaults cleanly to 'not_assessed'.
        self.client.force_login(self.author)
        post_data = {
            'subject': 'موضوع پیش‌فرض تداخل', 'audience': 'patient', 'title': 'عنوان پیش‌فرض',
            'statement': 'متن ساختگی برای پیش‌فرض تداخل', 'reference_title': 'مرجع نمونه',
            'reference_url': 'https://example.org/default-ref', 'reference_location': 'بخش اول',
            'reference_author': '', 'reference_version': '', 'reference_published_on': '',
            'reference_accessed_on': '', 'synthetic_ack': 'on',
        }
        resp = self.client.post(reverse('staff_clinical_create'), post_data)
        self.assertEqual(resp.status_code, 302)
        created = ClinicalDraft.objects.order_by('-pk').first()
        self.assertEqual(created.interaction_status, ClinicalDraft.INTERACTION_NOT_ASSESSED)

    def test_strict_separation_of_duties_and_permissions_on_publish_rereview_and_withdraw(self):
        # Single-user all-permissions account cannot bypass author/contributor/reviewer SoD!
        d_self = create_draft(actor=self.superuser_like, data=_sample_draft_data(subject='موضوع تفکیک نقش'))
        with self.assertRaises(PermissionDenied):
            review_draft(actor=self.superuser_like, draft_id=d_self.pk, decision='approve',
                         reason='تلاش نویسنده برای تایید نسخه خود',
                         expected_review=0, expected_hash=d_self.payload_sha256,
                         expected_evidence_hash=evidence_state(d_self)['fingerprint'])

        # Separate author, contributor, reviewer — publisher MUST be a distinct 4th account (or at least distinct from all 3)!
        draft = create_draft(actor=self.author, data=_sample_draft_data(subject='موضوع چهار نقش'))
        add_reference(actor=self.contributor, draft_id=draft.pk, data=_sample_reference(),
                      expected_draft_hash=draft.payload_sha256,
                      expected_evidence_hash=evidence_state(draft)['fingerprint'])
        ev = evidence_state(draft)
        rev = review_draft(actor=self.reviewer, draft_id=draft.pk, decision='approve',
                           reason='تایید مستقل بالینی نسخه پیش‌نویس',
                           expected_review=0, expected_hash=draft.payload_sha256,
                           expected_evidence_hash=ev['fingerprint'])

        for forbidden_actor in (self.author, self.contributor, self.reviewer, self.viewer):
            _grant(forbidden_actor, 'publish_clinicaldraft') if forbidden_actor in (self.author, self.contributor, self.reviewer) else None
            with self.subTest(actor=forbidden_actor.username), self.assertRaises(PermissionDenied):
                publish_draft(
                    actor=forbidden_actor, draft_id=draft.pk,
                    expected_draft_hash=draft.payload_sha256,
                    expected_evidence_hash=ev['fingerprint'],
                    expected_review_id=rev.pk,
                    scope_notice='تلاش غیرمجاز برای شکستن تفکیک نقش در انتشار',
                    next_review_due_on=date.today() + timedelta(days=30),
                )

        # Viewer without publish permission gets 403 via HTTP too.
        self.client.force_login(self.viewer)
        r = self.client.post(reverse('staff_clinical_publish', args=[draft.pk]), {
            'expected_draft_hash': draft.payload_sha256,
            'expected_evidence_hash': ev['fingerprint'],
            'expected_review_id': rev.pk,
            'expected_supersedes_id': 0,
            'scope_notice': 'یادآوری ساختگی آزمون دسترسی ۴۰۳',
            'next_review_due_on': (date.today() + timedelta(days=30)).isoformat(),
            'synthetic_ack': 'on',
        })
        self.assertEqual(r.status_code, 403)

        # Valid 4th publisher succeeds.
        pub = publish_draft(actor=self.publisher, draft_id=draft.pk,
                            expected_draft_hash=draft.payload_sha256,
                            expected_evidence_hash=ev['fingerprint'],
                            expected_review_id=rev.pk,
                            scope_notice='انتشار رسمی با تفکیک چهار نقش مختلف.',
                            next_review_due_on=date.today() + timedelta(days=30))
        self.assertEqual(pub.version_number, 1)

        # Periodic re-review forbids author, contributor, and publisher; approving reviewer OR new 5th reviewer allowed!
        for same_side in (self.author, self.contributor, self.publisher):
            _grant(same_side, 'review_clinicaldraft')
            with self.subTest(rereview_forbidden=same_side.username), self.assertRaises(PermissionDenied):
                record_periodic_review(
                    actor=same_side, publication_id=pub.pk,
                    expected_publication_hash=pub.publication_sha256,
                    expected_periodic_review_id=0,
                    decision='reaffirmed',
                    reason='تلاش فرد هم‌سمت برای بازنگری دوره‌ای باید رد شود.',
                    next_review_due_on=date.today() + timedelta(days=120),
                )

        # Independent periodic reviewer succeeds.
        pr = record_periodic_review(
            actor=self.rereviewer, publication_id=pub.pk,
            expected_publication_hash=pub.publication_sha256,
            expected_periodic_review_id=0,
            decision='reaffirmed',
            reason='بازنگری دوره‌ای مستقل با موفقیت ثبت شد.',
            next_review_due_on=date.today() + timedelta(days=120),
        )
        self.assertTrue(valid_periodic_review(pr, pub))

    def test_publish_rejects_stale_or_non_approve_review_and_post_review_reference_mutation(self):
        draft = create_draft(actor=self.author, data=_sample_draft_data(subject='موضوع تاخیر تایید'))
        ev1 = evidence_state(draft)
        rev1 = review_draft(actor=self.reviewer, draft_id=draft.pk, decision='approve',
                            reason='تایید قبل از اضافه شدن ارجاع جدید',
                            expected_review=0, expected_hash=draft.payload_sha256,
                            expected_evidence_hash=ev1['fingerprint'])
        # Adding an extra reference invalidates rev1 for publish.
        add_reference(actor=self.contributor, draft_id=draft.pk, data=_sample_reference(),
                      expected_draft_hash=draft.payload_sha256,
                      expected_evidence_hash=ev1['fingerprint'])
        ev2 = evidence_state(draft)
        with self.assertRaises(DraftConflict):
            publish_draft(actor=self.publisher, draft_id=draft.pk,
                          expected_draft_hash=draft.payload_sha256,
                          expected_evidence_hash=ev1['fingerprint'],
                          expected_review_id=rev1.pk,
                          scope_notice='انتشار با اثر انگشت ارجاع قدیمی باید شکست بخورد.',
                          next_review_due_on=date.today() + timedelta(days=30))
        with self.assertRaises(DraftConflict):
            publish_draft(actor=self.publisher, draft_id=draft.pk,
                          expected_draft_hash=draft.payload_sha256,
                          expected_evidence_hash=ev2['fingerprint'],
                          expected_review_id=rev1.pk,
                          scope_notice='تصویر تایید قدیمی است و شواهد تغییر کرده‌اند.',
                          next_review_due_on=date.today() + timedelta(days=30))
        # Recording a subsequent defer review also blocks publishing under rev1.
        review_draft(actor=self.reviewer, draft_id=draft.pk, decision='defer',
                     reason='بازبینی جدیدتر نیاز به بررسی بیشتر را ثبت کرد.',
                     expected_review=rev1.pk, expected_hash=draft.payload_sha256,
                     expected_evidence_hash=ev2['fingerprint'])
        with self.assertRaises(DraftConflict):
            publish_draft(actor=self.publisher, draft_id=draft.pk,
                          expected_draft_hash=draft.payload_sha256,
                          expected_evidence_hash=ev2['fingerprint'],
                          expected_review_id=rev1.pk,
                          scope_notice='آخرین بازبینی دیگر تایید نیست.',
                          next_review_due_on=date.today() + timedelta(days=30))

    def test_linear_supersession_persian_normalization_and_public_visibility(self):
        # Publish v1 using Arabic Yeh/Kaf variant in subject, then v2 using Persian Yeh/Kaf!
        _, _, pub1 = self._approve_and_publish(subject='داروي نمونه كبدي', audience='patient')
        self.assertEqual(pub1.version_number, 1)

        draft2 = create_draft(actor=self.author, data=_sample_draft_data(
            subject='داروی نمونه کبدی', audience='patient',
            title='نسخه دوم به‌روزشده مونوگراف', statement='گزاره نسخه دوم جایگزین نسخه اول می‌شود.',
            interaction_status=ClinicalDraft.INTERACTION_VERIFIED_NONE,
        ))
        add_reference(actor=self.contributor, draft_id=draft2.pk, data=_sample_reference(relation='supports'),
                      expected_draft_hash=draft2.payload_sha256,
                      expected_evidence_hash=evidence_state(draft2)['fingerprint'])
        ev2 = evidence_state(draft2)
        rev2 = review_draft(actor=self.reviewer, draft_id=draft2.pk, decision='approve',
                            reason='تایید نسخه دوم با منبع پشتیبان',
                            expected_review=0, expected_hash=draft2.payload_sha256,
                            expected_evidence_hash=ev2['fingerprint'])
        # Stale expected_supersedes_id=0 must fail with DraftConflict!
        with self.assertRaises(DraftConflict):
            publish_draft(actor=self.publisher, draft_id=draft2.pk,
                          expected_draft_hash=draft2.payload_sha256,
                          expected_evidence_hash=ev2['fingerprint'],
                          expected_review_id=rev2.pk, expected_supersedes_id=0,
                          scope_notice='شناسه جایگزینی اشتباه باید رد شود.',
                          next_review_due_on=date.today() + timedelta(days=90))
        pub2 = publish_draft(actor=self.publisher, draft_id=draft2.pk,
                             expected_draft_hash=draft2.payload_sha256,
                             expected_evidence_hash=ev2['fingerprint'],
                             expected_review_id=rev2.pk, expected_supersedes_id=pub1.pk,
                             change_kind='update', change_note='به‌روزرسانی ساختگی متن نسخه نخست.',
                             scope_notice='نسخه دوم جایگزین نسخه اول شد.',
                             next_review_due_on=date.today() + timedelta(days=90))
        self.assertEqual(pub2.version_number, 2)
        self.assertEqual(pub2.supersedes_id, pub1.pk)
        self.assertEqual(pub2.supersedes_sha256, pub1.publication_sha256)

        # Public search & detail hide pub1 and show pub2 (across Persian/Arabic variants!).
        self.assertEqual(self.client.get(reverse('clinical_monograph_detail', args=[pub1.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse('clinical_monograph_api', args=[pub1.pk])).status_code, 404)
        detail2 = self.client.get(reverse('clinical_monograph_detail', args=[pub2.pk]))
        self.assertContains(detail2, 'نسخه دوم به‌روزشده مونوگراف', status_code=200)
        self.assertContains(detail2, 'پشتیبان ادعایی')
        self.assertContains(detail2, 'عدم تداخل دارویی تأییدشده با منبع')
        self.assertEqual(detail2['Cache-Control'], 'no-store')
        self.assertEqual(detail2['Referrer-Policy'], 'no-referrer')
        self.assertEqual(detail2['X-Robots-Tag'], 'noindex, follow')
        # Zero private staff identities in public HTML or JSON.
        for private_val in (self.author.username, self.reviewer.username, self.publisher.username,
                            self.contributor.username, 'تایید نسخه دوم با منبع پشتیبان'):
            self.assertNotContains(detail2, private_val)

        search_api = self.client.get(reverse('clinical_search_api'), {'q': 'كبدي', 'audience': 'patient'})
        self.assertEqual(search_api.status_code, 200)
        self.assertEqual([item['id'] for item in search_api.json()['data']], [pub2.pk])

    def test_periodic_review_overdue_and_warning_states_surface_publicly_and_in_staff_queue(self):
        _, _, pub = self._approve_and_publish(subject='داروی سررسید گذشته', due_days=5)
        # Shift next_review_due_on via raw update + recomputed hash? No — simulate today after due date by
        # checking effective_review_state(today=...) and testing SQL overdue filter via valid future due date -> Wait:
        # also test revision_needed & withdraw_recommended!
        rev1 = record_periodic_review(
            actor=self.rereviewer, publication_id=pub.pk,
            expected_publication_hash=pub.publication_sha256,
            expected_periodic_review_id=0,
            decision='revision_needed',
            reason='نیاز به به‌روزرسانی برچسب جدید در بازنگری دوره‌ای.',
        )
        # Revision-needed public banner visible, monograph still published until superseded/withdrawn.
        resp = self.client.get(reverse('clinical_monograph_detail', args=[pub.pk]))
        self.assertContains(resp, 'نیازمند بازنگری و تهیه نسخه جدید اعلام شده است', status_code=200)
        self.assertNotContains(resp, 'نیاز به به‌روزرسانی برچسب جدید در بازنگری دوره‌ای.')
        api_data = self.client.get(reverse('clinical_monograph_api', args=[pub.pk])).json()['data']
        self.assertEqual(api_data['review_status'], 'revision_needed')
        self.assertFalse(api_data['review_overdue'])

        # withdraw_recommended surfaces withdraw_recommended status.
        rev2 = record_periodic_review(
            actor=self.rereviewer, publication_id=pub.pk,
            expected_publication_hash=pub.publication_sha256,
            expected_periodic_review_id=rev1.pk,
            decision='withdraw_recommended',
            reason='توصیه به جمع‌آوری تا رفع ابهام بالینی.',
        )
        resp2 = self.client.get(reverse('clinical_monograph_detail', args=[pub.pk]))
        self.assertContains(resp2, 'توصیه به بازبینی فوری یا لغو انتشار ثبت شده است', status_code=200)
        self.assertEqual(self.client.get(reverse('clinical_monograph_api', args=[pub.pk])).json()['data']['review_status'],
                         'withdraw_recommended')

        # Reaffirmed with new future due date resets status to current, and staff queue due filter includes due_days=5.
        record_periodic_review(
            actor=self.rereviewer, publication_id=pub.pk,
            expected_publication_hash=pub.publication_sha256,
            expected_periodic_review_id=rev2.pk,
            decision='reaffirmed',
            reason='رفع ابهام و تایید ادامه اعتبار بالینی.',
            next_review_due_on=date.today() + timedelta(days=20),
        )
        self.client.force_login(self.publisher)
        queue_due = self.client.get(reverse('staff_clinical_publications'), {'status': 'due'})
        self.assertContains(queue_due, pub.title, status_code=200)

        # Overdue date check via timezone.localdate mock -> both HTML & JSON reflect review_overdue=True, and staff ?status=overdue shows it!
        with patch('clinical.publications.timezone.localdate', return_value=date.today() + timedelta(days=25)), \
             patch('clinical.staff_views.timezone.localdate', return_value=date.today() + timedelta(days=25)):
            overdue_html = self.client.get(reverse('clinical_monograph_detail', args=[pub.pk]))
            self.assertContains(overdue_html, 'سررسید بازنگری دوره‌ای گذشته', status_code=200)
            overdue_api = self.client.get(reverse('clinical_monograph_api', args=[pub.pk])).json()['data']
            self.assertTrue(overdue_api['review_overdue'])
            self.assertEqual(overdue_api['review_status'], 'overdue')
            queue_overdue = self.client.get(reverse('staff_clinical_publications'), {'status': 'overdue'})
            self.assertContains(queue_overdue, pub.title, status_code=200)

    def test_withdrawal_removes_from_public_and_blocks_duplicate_or_rereview(self):
        _, _, pub = self._approve_and_publish(subject='داروی لغو انتشار')
        withdrawal = withdraw_publication(
            actor=self.publisher, publication_id=pub.pk,
            expected_publication_hash=pub.publication_sha256,
            reason='تست لغو انتشار فوری با دلیل خصوصی همکاران.',
        )
        self.assertTrue(valid_withdrawal(withdrawal))
        # Immediately gone from public detail & search & combined search.
        self.assertEqual(self.client.get(reverse('clinical_monograph_detail', args=[pub.pk])).status_code, 404)
        not_found = self.client.get(reverse('clinical_monograph_detail', args=[pub.pk]))
        self.assertNotContains(not_found, 'تست لغو انتشار فوری', status_code=404)
        self.assertEqual(self.client.get(reverse('clinical_monograph_api', args=[pub.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse('clinical_search_api'), {'q': 'داروی لغو انتشار'}).json()['data'], [])
        # Duplicate withdrawal and periodic review rejected.
        with self.assertRaises(DraftConflict):
            withdraw_publication(actor=self.publisher, publication_id=pub.pk,
                                 expected_publication_hash=pub.publication_sha256,
                                 reason='تلاش تکراری لغو انتشار')
        with self.assertRaises(DraftConflict):
            record_periodic_review(actor=self.rereviewer, publication_id=pub.pk,
                                   expected_publication_hash=pub.publication_sha256,
                                   expected_periodic_review_id=0, decision='reaffirmed',
                                   reason='بازنگری نسخه لغوشده نباید ثبت شود.',
                                   next_review_due_on=date.today() + timedelta(days=30))

    def test_tampering_immutability_and_database_check_constraints(self):
        _, _, pub = self._approve_and_publish(subject='داروی دستکاری و محدودیت')
        pr = record_periodic_review(
            actor=self.rereviewer, publication_id=pub.pk,
            expected_publication_hash=pub.publication_sha256,
            expected_periodic_review_id=0, decision='reaffirmed',
            reason='بازنگری سالم اولیه',
            next_review_due_on=date.today() + timedelta(days=90),
        )
        # Immutability hooks.
        for obj in (pub, pr):
            with self.assertRaises(ValidationError):
                obj.save()
            with self.assertRaises(ValidationError):
                obj.delete()

        # Raw DB tampering of periodic review fails closed publicly.
        ClinicalPeriodicReview.objects.filter(pk=pr.pk).update(reason='دستکاری پنهان')
        self.assertFalse(valid_periodic_review(ClinicalPeriodicReview.objects.get(pk=pr.pk), pub))
        self.assertEqual(self.client.get(reverse('clinical_monograph_detail', args=[pub.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse('clinical_search_api'), {'q': 'داروی دستکاری و محدودیت'}).json()['data'], [])

        # Restore periodic review and tamper with publication statement directly in DB.
        ClinicalPeriodicReview.objects.filter(pk=pr.pk).update(reason='بازنگری سالم اولیه')
        self.assertEqual(self.client.get(reverse('clinical_monograph_api', args=[pub.pk])).status_code, 200)
        ClinicalPublication.objects.filter(pk=pub.pk).update(statement='گزاره دستکاری‌شده خارج از زنجیره')
        self.assertFalse(valid_publication(ClinicalPublication.objects.get(pk=pub.pk)))
        self.assertEqual(self.client.get(reverse('clinical_monograph_api', args=[pub.pk])).status_code, 404)

        # PostgreSQL CHECK constraints.
        with self.assertRaises(IntegrityError), transaction.atomic():
            ClinicalPublication.objects.filter(pk=pub.pk).update(interaction_status='bad_status')
        with self.assertRaises(IntegrityError), transaction.atomic():
            ClinicalPublication.objects.filter(pk=pub.pk).update(version_number=2)
        with self.assertRaises(IntegrityError), transaction.atomic():
            ClinicalPeriodicReview.objects.filter(pk=pr.pk).update(decision='reaffirmed', next_review_due_on=None)

    def test_combined_search_pagination_cursors_and_accessibility_basics(self):
        ProductPresentation.objects.create(
            name_fa='آتورواستاتین تست ترکیبی', manufacturer='سازنده نمونه', strength='20 mg',
            dosage_form='قرص', package_description='30 عدد', irc='111',
            source_name='منبع نمونه', source_url='https://example.org/prod-combined',
            verified_at=timezone.now(), published=True,
        )
        pubs = []
        for idx in range(32):
            _, _, p = self._approve_and_publish(subject=f'آتورواستاتین نمونه {idx:02d}', audience='patient')
            pubs.append(p)
        # Combined /search/?q= shows both product presentations AND clinical monographs.
        combined = self.client.get(reverse('search'), {'q': 'آتورواستاتین'})
        self.assertContains(combined, 'آتورواستاتین تست ترکیبی', status_code=200)
        self.assertContains(combined, 'آتورواستاتین نمونه 00')
        self.assertContains(combined, reverse('clinical_monograph_detail', args=[pubs[0].pk]))

        # Keyset pagination on /api/v1/clinical/.
        page1 = self.client.get(reverse('clinical_search_api'), {'q': 'آتورواستاتین', 'audience': 'patient'})
        self.assertEqual(page1.status_code, 200)
        body1 = page1.json()
        self.assertEqual(len(body1['data']), 30)
        cursor1 = body1['meta']['next_cursor']
        self.assertIsNotNone(cursor1)
        page2 = self.client.get(reverse('clinical_search_api'),
                                {'q': 'آتورواستاتین', 'audience': 'patient', 'cursor': cursor1})
        self.assertEqual(page2.status_code, 200)
        body2 = page2.json()
        self.assertEqual(len(body2['data']), 2)
        self.assertIsNone(body2['meta']['next_cursor'])
        # Cursor scoped to audience cannot be replayed across audience filter.
        bad_audience_cursor = self.client.get(reverse('clinical_search_api'),
                                              {'q': 'آتورواستاتین', 'audience': 'professional', 'cursor': cursor1})
        self.assertEqual(bad_audience_cursor.status_code, 400)

    def test_staff_http_forms_validation_conflict_and_accessibility(self):
        draft = create_draft(actor=self.author, data=_sample_draft_data(subject='موضوع فرم اچ‌تی‌تی‌پی'))
        add_reference(actor=self.contributor, draft_id=draft.pk, data=_sample_reference(),
                      expected_draft_hash=draft.payload_sha256,
                      expected_evidence_hash=evidence_state(draft)['fingerprint'])
        ev = evidence_state(draft)
        rev = review_draft(actor=self.reviewer, draft_id=draft.pk, decision='approve',
                           reason='تایید بالینی برای آزمایش فرم‌های کارکنان',
                           expected_review=0, expected_hash=draft.payload_sha256,
                           expected_evidence_hash=ev['fingerprint'])
        self.client.force_login(self.publisher)
        # Missing synthetic_ack -> 400 form error with error title prefix and accessible summary.
        bad_pub = self.client.post(reverse('staff_clinical_publish', args=[draft.pk]), {
            'expected_draft_hash': draft.payload_sha256,
            'expected_evidence_hash': ev['fingerprint'],
            'expected_review_id': rev.pk,
            'expected_supersedes_id': 0,
            'scope_notice': 'این یادآوری به اندازه کافی طولانی است.',
            'next_review_due_on': (date.today() + timedelta(days=30)).isoformat(),
        })
        self.assertEqual(bad_pub.status_code, 400)
        self.assertContains(bad_pub, 'خطا در فرم', status_code=400)
        self.assertContains(bad_pub, 'id="staff-form-errors"', status_code=400)

        # Tampered hidden hash -> 200 retry banner without saving.
        bad_hidden = self.client.post(reverse('staff_clinical_publish', args=[draft.pk]), {
            'expected_draft_hash': '0' * 64,
            'expected_evidence_hash': ev['fingerprint'],
            'expected_review_id': rev.pk,
            'expected_supersedes_id': 0,
            'scope_notice': 'این یادآوری به اندازه کافی طولانی است.',
            'next_review_due_on': (date.today() + timedelta(days=30)).isoformat(),
            'synthetic_ack': 'on',
        })
        self.assertEqual(bad_hidden.status_code, 409)
        self.assertFalse(ClinicalPublication.objects.exists())

        # Valid publish via staff POST -> 302 to publication detail.
        ok_pub = self.client.post(reverse('staff_clinical_publish', args=[draft.pk]), {
            'expected_draft_hash': draft.payload_sha256,
            'expected_evidence_hash': ev['fingerprint'],
            'expected_review_id': rev.pk,
            'expected_supersedes_id': 0,
            'scope_notice': 'این یادآوری ساختگی پس از بررسی ثبت شد.',
            'next_review_due_on': (date.today() + timedelta(days=30)).isoformat(),
            'synthetic_ack': 'on',
        })
        pub = ClinicalPublication.objects.get(draft_id=draft.pk)
        self.assertEqual(ok_pub.status_code, 302)
        self.assertEqual(ok_pub['Location'], reverse('staff_clinical_publication_detail', args=[pub.pk]))

        # Staff publications list supports status and audience filters.
        self.assertContains(self.client.get(reverse('staff_clinical_publications'), {'status': 'active', 'audience': 'patient'}),
                            pub.title, status_code=200)

        # Reviewer submits periodic re-review via staff POST.
        self.client.force_login(self.rereviewer)
        bad_rr = self.client.post(reverse('staff_clinical_publication_rereview', args=[pub.pk]), {
            'expected_publication_hash': pub.publication_sha256,
            'expected_periodic_review_id': 0,
            'decision': 'reaffirmed',
            'reason': 'نیاز به تاریخ سررسید معتبر برای تایید تداوم دارد.',
        })
        self.assertEqual(bad_rr.status_code, 400)
        self.assertContains(bad_rr, 'خطا در فرم', status_code=400)

        ok_rr = self.client.post(reverse('staff_clinical_publication_rereview', args=[pub.pk]), {
            'expected_publication_hash': pub.publication_sha256,
            'expected_periodic_review_id': 0,
            'decision': 'reaffirmed',
            'next_review_due_on': (date.today() + timedelta(days=90)).isoformat(),
            'reason': 'تایید تداوم اعتبار از مسیر فرم وب همکاران.',
        })
        self.assertEqual(ok_rr.status_code, 302)

        # Publisher withdraws via staff POST, and publication becomes withdrawn in queue & hidden publicly.
        self.client.force_login(self.publisher)
        ok_wd = self.client.post(reverse('staff_clinical_publication_withdraw', args=[pub.pk]), {
            'expected_publication_hash': pub.publication_sha256,
            'reason': 'لغو انتشار از مسیر فرم وب همکاران.',
            'synthetic_ack': 'on',
        })
        self.assertEqual(ok_wd.status_code, 302)
        self.assertContains(self.client.get(reverse('staff_clinical_publications'), {'status': 'withdrawn'}),
                            pub.title, status_code=200)
        self.assertEqual(self.client.get(reverse('clinical_monograph_detail', args=[pub.pk])).status_code, 404)


@override_settings(STAFF_PORTAL_ENABLED=True)
class ClinicalPublicationConcurrencyTests(TransactionTestCase):
    def test_concurrent_publish_for_same_subject_and_audience_allows_only_one_active_row(self):
        author = _make_user('conc-author', 'view_clinicaldraft', 'add_clinicaldraft')
        reviewer = _make_user('conc-reviewer', 'view_clinicaldraft', 'review_clinicaldraft')
        qualify_reviewer(reviewer)
        pub_a = _make_user('conc-pub-a', 'view_clinicaldraft', 'publish_clinicaldraft')
        pub_b = _make_user('conc-pub-b', 'view_clinicaldraft', 'publish_clinicaldraft')

        def make_approved(idx):
            draft = create_draft(actor=author, data=_sample_draft_data(
                subject='هم‌زمانی انتشار بالینی', title=f'پیش‌نویس موازی {idx}',
            ))
            ev = evidence_state(draft)
            rev = review_draft(actor=reviewer, draft_id=draft.pk, decision='approve',
                               reason=f'تایید موازی {idx}', expected_review=0,
                               expected_hash=draft.payload_sha256, expected_evidence_hash=ev['fingerprint'])
            return draft, ev, rev

        d1, e1, r1 = make_approved(1)
        d2, e2, r2 = make_approved(2)
        barrier = Barrier(2)

        def worker(actor, draft, ev, rev):
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                return publish_draft(
                    actor=actor, draft_id=draft.pk,
                    expected_draft_hash=draft.payload_sha256,
                    expected_evidence_hash=ev['fingerprint'],
                    expected_review_id=rev.pk,
                    expected_supersedes_id=0,
                    scope_notice='انتشار هم‌زمان با قفل مشورتی باید خطی بماند.',
                    next_review_due_on=date.today() + timedelta(days=90),
                )
            except DraftConflict as exc:
                return exc
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(worker, pub_a, d1, e1, r1)
            f2 = pool.submit(worker, pub_b, d2, e2, r2)
            res1, res2 = f1.result(timeout=20), f2.result(timeout=20)

        outcomes = [res1, res2]
        published = [r for r in outcomes if isinstance(r, ClinicalPublication)]
        conflicts = [r for r in outcomes if isinstance(r, DraftConflict)]
        self.assertEqual(len(published), 1)
        self.assertEqual(len(conflicts), 1)
        self.assertEqual(ClinicalPublication.objects.filter(
            withdrawal__isnull=True, superseded_by__isnull=True,
        ).count(), 1)


class ClinicalDocumentationTests(SimpleTestCase):
    def test_record_is_listed_in_index_in_number_order(self):
        self.assertTrue(ADR.is_file())
        self.assertTrue(ADR.read_text(encoding='utf-8').splitlines()[0].startswith('# 0243 —'))
        index = ADR_INDEX.read_text(encoding='utf-8')
        entries = [line for line in index.splitlines() if line.startswith('- [0243:')]
        self.assertEqual(len(entries), 1)
        self.assertIn('0243-clinical-editorial-publication-lifecycle.md', entries[0])
        numbers = [int(m.group(1)) for m in re.finditer(r'(?m)^- \[(\d{4}):', index)]
        self.assertEqual(numbers, list(range(1, len(numbers) + 1)))
        self.assertEqual(numbers[-1], 245)

    def test_changelog_entry_follows_0245_with_single_changes_paragraph(self):
        lines = CHANGELOG.read_text(encoding='utf-8').splitlines()
        headings = [idx for idx, line in enumerate(lines) if line.startswith('## ')]
        mine = ('## 2026-11-29 — development-only clinical editorial approval, publication, '
                'supersession, withdrawal, and periodic re-review lifecycle')
        self.assertTrue(lines[headings[0]].startswith('## 2026-12-22 — trace each clinical statement'))
        self.assertEqual(lines[headings[1]], mine)
        body = lines[headings[1] + 1:headings[2]]
        self.assertEqual(sum(1 for line in body if line.startswith('**Changes:**')), 1)
        self.assertTrue(body[1].startswith('**Changes:**'))
        self.assertIn('0243-clinical-editorial-publication-lifecycle.md', body[1])

    def test_neighbour_documents_reference_0243_and_suites(self):
        target = '0243-clinical-editorial-publication-lifecycle.md'
        stale = '0242-clinical-editorial-publication-lifecycle.md'
        for rel in (
            'README.md',
            'docs/API_DESIGN.md',
            'docs/CLINICAL_CONTENT_STANDARDS.md',
            'docs/DATABASE_SCHEMA.md',
            'docs/GAP_ANALYSIS.md',
            'docs/PRODUCT_REQUIREMENTS.md',
            'docs/ROADMAP.md',
            'docs/TESTING_STRATEGY.md',
            'docs/PHASE1_RELEASE_EVIDENCE.md',
            'docs/MFA_IMPLEMENTATION_PLAN.md',
            'docs/READ_AUDIT_PLAN.md',
            'docs/CHANGELOG.md',
            'docs/ARCHITECTURE_DECISIONS/README.md',
        ):
            text = (ROOT / rel).read_text(encoding='utf-8')
            with self.subTest(document=rel):
                self.assertIn(target, text)
                self.assertNotIn(stale, text)
        testing = TESTING.read_text(encoding='utf-8')
        self.assertIn('clinical/test_publications.py', testing)
        self.assertIn('daroobank/test_staff_inflight_clinical_writes.py', testing)
        self.assertIn('## Red checks', ADR.read_text(encoding='utf-8'))
