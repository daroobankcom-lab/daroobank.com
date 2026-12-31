"""Staff HTTP surface for pending price updates; synthetic data only."""
import io
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied
from django.db import connection
from django.test import TestCase, override_settings
from django.urls import get_resolver, reverse

from catalog.irc_guard import acknowledging_duplicates
from catalog.models import ProductPresentation
from ingestion.receipts import stage_price_with_receipt
from pricing.approvals import (ObservationConflict, approve, create_draft, publish, reject,
                               submit_for_review)
from pricing.forms import PriceObservationActionForm
from pricing.models import PriceCandidate, PriceObservation, PriceObservationDecision
from pricing.pipeline import promote_accepted_candidate
from pricing.reviews import product_fingerprint, record_preliminary_review
from pricing.test_pipeline import PipelineFixtureMixin, latest_decision
from pricing.test_workflow import csv_bytes


@override_settings(STAFF_PORTAL_ENABLED=True)
class StaffObservationTests(PipelineFixtureMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.build_actors()
        cls.package = cls.build_package()
        cls.viewer = get_user_model().objects.create_user(
            'staff-obs-viewer', password='synthetic-only-password', is_staff=True)
        cls.viewer.user_permissions.add(Permission.objects.get(
            content_type__app_label='pricing', codename='view_pricecandidate'))

    def setUp(self):
        self.candidate = self.stage_candidate('http-1')
        record_preliminary_review(
            candidate_id=self.candidate.pk, actor=self.reviewer,
            decision='accept_suggestion', reason='پذیرش صرفاً آزمایشی است.',
            expected_review=0, expected_product=self.package.pk,
            expected_product_hash=product_fingerprint(self.package))
        self.observation = promote_accepted_candidate(
            candidate_id=self.candidate.pk, actor=self.author)

    def action(self, action, *, status, reason=''):
        return self.client.post(reverse('staff_price_observation_action', args=[self.observation.pk]), {
            'action': action, 'expected_status': status, 'reason': reason,
            'expected_decision': latest_decision(self.observation.pk),
        })

    def test_anonymous_and_viewer_access(self):
        self.assertEqual(self.client.get(reverse('staff_price_observations')).status_code, 302)
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get(reverse('staff_price_observations')).status_code, 200)
        self.assertEqual(self.client.get(
            reverse('staff_price_observation_detail', args=[self.observation.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse('staff_price_observations'), {'status': 'bogus'}).status_code, 400)
        # A viewer passes the gate but holds no review permission, so a
        # well-formed approve attempt is denied by the service.
        self.assertEqual(self.client.post(
            reverse('staff_price_observation_action', args=[self.observation.pk]),
            {'action': 'approve', 'expected_status': 'draft', 'expected_decision': 0, 'reason': ''}).status_code, 403)

    def test_queue_shows_pending_and_rejected_matches(self):
        rejected = self.stage_candidate('http-2')
        record_preliminary_review(
            candidate_id=rejected.pk, actor=self.reviewer, decision='reject',
            reason='تطبیق رد شد و مستند است.', expected_review=0,
            expected_product=0, expected_product_hash='')
        unmatched = self.stage_candidate('http-3', irc='۰۰۰۰۹۹۹')
        self.client.force_login(self.reviewer)
        response = self.client.get(reverse('staff_price_observations'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, str(self.observation.pk))
        self.assertContains(response, 'تطبیق‌های ردشده')
        self.assertContains(response, str(rejected.pk))
        self.assertContains(response, 'بدون تطبیق یکتا')
        pending = self.client.get(reverse('staff_price_observations'), {'status': 'pending'})
        self.assertContains(pending, str(self.observation.pk))

    def test_full_decision_flow_through_http(self):
        self.client.force_login(self.author)
        self.assertEqual(self.action('submit', status='draft').status_code, 302)
        # Author cannot approve their own observation.
        self.assertEqual(self.action('approve', status='submitted').status_code, 403)
        self.client.force_login(self.reviewer)
        self.assertEqual(self.action('approve', status='submitted').status_code, 302)
        self.assertEqual(self.action('publish', status='approved').status_code, 302)
        self.observation.refresh_from_db()
        self.assertEqual(self.observation.status, PriceObservation.STATUS_PUBLISHED)
        self.assertEqual(PriceObservationDecision.objects.filter(
            observation_id=self.observation.pk).count(), 3)

    def test_reject_returns_to_draft_through_http(self):
        self.client.force_login(self.author)
        self.action('submit', status='draft')
        self.client.force_login(self.reviewer)
        self.assertEqual(self.action('reject', status='submitted',
                                     reason='مستندات منبع کافی نیست و باید اصلاح شود.').status_code, 302)
        self.observation.refresh_from_db()
        self.assertEqual(self.observation.status, PriceObservation.STATUS_DRAFT)

    def test_stale_expected_status_conflicts_without_a_decision(self):
        self.client.force_login(self.author)
        response = self.action('submit', status='submitted')
        self.assertEqual(response.status_code, 409)
        self.assertEqual(PriceObservationDecision.objects.count(), 0)

    def test_promote_route_requires_add_permission_and_refuses_a_second_promotion(self):
        candidate = self.stage_candidate('http-4')
        record_preliminary_review(
            candidate_id=candidate.pk, actor=self.reviewer,
            decision='accept_suggestion', reason='پذیرش صرفاً آزمایشی است.',
            expected_review=0, expected_product=self.package.pk,
            expected_product_hash=product_fingerprint(self.package))
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.post(
            reverse('staff_price_promote', args=[candidate.pk])).status_code, 403)
        self.client.force_login(self.author)
        response = self.client.post(reverse('staff_price_promote', args=[candidate.pk]),
                                    {'intent': 'promote'})
        self.assertEqual(response.status_code, 302)
        first = PriceObservation.objects.get(candidate_id=candidate.pk)
        self.assertTrue(response['Location'].endswith(
            reverse('staff_price_observation_detail', args=[first.pk])))
        again = self.client.post(reverse('staff_price_promote', args=[candidate.pk]),
                                 {'intent': 'promote'})
        self.assertContains(again, 'این نامزد پیش‌تر به مشاهده تبدیل شده است', status_code=409)
        self.assertContains(again, reverse('staff_price_observation_detail', args=[first.pk]), status_code=409)
        self.assertEqual(PriceObservation.objects.filter(candidate_id=candidate.pk).count(), 1)


REVIEW = 'review_pricecandidate'


@override_settings(STAFF_PORTAL_ENABLED=True)
class PublicationAuthorizationTests(PipelineFixtureMixin, TestCase):
    """Publication needs the approver's current review permission, at the route and in the service."""

    @classmethod
    def setUpTestData(cls):
        cls.build_actors()
        cls.package = cls.build_package()
        ProductPresentation.objects.filter(pk=cls.package.pk).update(
            published=True, verified_at=datetime(2026, 1, 1, tzinfo=timezone.utc))
        cls.package.refresh_from_db()
        User = get_user_model()
        cls.viewer = User.objects.create_user('publish-viewer', password='synthetic-only-password', is_staff=True)
        cls.viewer.user_permissions.add(cls.permission('view_pricecandidate'))
        cls.other = User.objects.create_user('publish-other', password='synthetic-only-password', is_staff=True)
        cls.other.user_permissions.add(cls.permission('view_pricecandidate'), cls.permission(REVIEW))
        cls.superuser = User.objects.create_superuser('publish-superuser', password='synthetic-only-password')

    @staticmethod
    def permission(codename):
        return Permission.objects.get(content_type__app_label='pricing', codename=codename)

    def setUp(self):
        self.observation = self.approved(self.stage_candidate('publish-1'))
        self.url = reverse('staff_price_observation_action', args=[self.observation.pk])
        self.before = self.state()

    def state(self):
        """Everything a refused publication must leave alone."""
        return (PriceObservation.objects.filter(pk=self.observation.pk).values().get(),
                list(PriceObservationDecision.objects.order_by('pk').values()))

    def post(self, actor, action='publish', status='approved', reason=''):
        self.client.force_login(get_user_model().objects.get(pk=actor.pk))
        return self.client.post(self.url, {'action': action, 'expected_status': status, 'reason': reason,
                                           'expected_decision': latest_decision(self.observation.pk)})

    def assert_untouched(self):
        self.assertEqual(self.state(), self.before)

    def test_the_approver_publishes_once_and_is_the_recorded_actor(self):
        self.assertEqual(self.post(self.reviewer).status_code, 302)
        self.observation.refresh_from_db()
        self.assertEqual(self.observation.status, PriceObservation.STATUS_PUBLISHED)
        self.assertEqual(list(self.observation.decisions.order_by('pk').values_list('action', 'actor_id')),
                         [('submit', self.author.pk), ('approve', self.reviewer.pk), ('publish', self.reviewer.pk)])
        self.before = self.state()
        self.assertEqual(self.post(self.reviewer).status_code, 409)
        self.assert_untouched()

    def test_anonymous_and_get_requests_publish_nothing(self):
        data = {'action': 'publish', 'expected_status': 'approved',
                'expected_decision': latest_decision(self.observation.pk)}
        self.assertEqual(self.client.post(self.url, data).status_code, 302)
        self.client.force_login(self.reviewer)
        self.assertEqual(self.client.get(self.url, data).status_code, 405)
        self.assert_untouched()

    def test_view_permission_is_refused_by_the_route_before_the_service(self):
        with patch('pricing.staff_views.publish') as service, patch('pricing.staff_views.approve') as approving, \
                patch('pricing.staff_views.reject') as rejecting:
            for action in ('publish', 'approve', 'reject'):
                for status in ('approved', 'submitted', 'draft'):
                    with self.subTest(action=action, status=status):
                        self.assertEqual(self.post(self.viewer, action, status).status_code, 403)
            # Only a plain submit is exempt: a missing, unknown or repeated action is refused too.
            for actions in ([], [''], ['Publish'], ['publish '], ['submit', 'submit'], ['submit', 'publish'],
                            ['publish', 'submit']):
                with self.subTest(actions=actions):
                    response = self.client.post(self.url, {
                        'action': actions, 'expected_status': 'approved',
                        'expected_decision': latest_decision(self.observation.pk)})
                    self.assertEqual(response.status_code, 403)
            # An unknown record gives a view-only account no different answer.
            missing = reverse('staff_price_observation_action', args=[self.observation.pk + 10_000])
            self.assertEqual(self.client.post(missing, {'action': 'publish', 'expected_status': 'approved'}).status_code, 403)
        for mocked in (service, approving, rejecting):
            mocked.assert_not_called()
        self.assert_untouched()

    def test_view_permission_is_refused_by_the_service_without_the_route(self):
        # Even when the approval on record names this account.
        PriceObservationDecision.objects.create(observation=self.observation, actor=self.viewer,
                                                action=PriceObservationDecision.APPROVE)
        self.before = self.state()
        with self.assertRaises(PermissionDenied):
            publish(self.observation, actor=get_user_model().objects.get(pk=self.viewer.pk))
        self.assert_untouched()

    def test_permission_revoked_after_approval_refuses_the_route_and_the_service(self):
        # Fill this object's permission cache first: the service must not trust it.
        self.assertTrue(self.reviewer.has_perm('pricing.review_pricecandidate'))
        self.reviewer.user_permissions.remove(self.permission(REVIEW))
        self.assertTrue(self.reviewer.has_perm('pricing.review_pricecandidate'))
        with self.assertRaises(PermissionDenied):
            publish(self.observation, actor=self.reviewer)
        self.assertEqual(self.observation.status, PriceObservation.STATUS_APPROVED)
        self.assertEqual(self.post(self.reviewer).status_code, 403)
        self.assert_untouched()
        # Restoring the permission restores the ability; the approval itself was never lost.
        self.reviewer.user_permissions.add(self.permission(REVIEW))
        self.assertEqual(self.post(self.reviewer).status_code, 302)

    def test_permission_held_through_a_group_is_also_rechecked(self):
        from django.contrib.auth.models import Group
        group = Group.objects.create(name='synthetic price reviewers')
        group.permissions.add(self.permission('view_pricecandidate'), self.permission(REVIEW))
        self.reviewer.user_permissions.clear()
        self.reviewer.groups.add(group)
        group.permissions.remove(self.permission(REVIEW))
        with self.assertRaises(PermissionDenied):
            publish(self.observation, actor=self.reviewer)
        self.assert_untouched()

    def test_inactive_or_demoted_reviewer_cannot_publish(self):
        for change in ({'is_active': False}, {'is_staff': False}):
            with self.subTest(change=change):
                get_user_model().objects.filter(pk=self.reviewer.pk).update(is_active=True, is_staff=True)
                stale = get_user_model().objects.get(pk=self.reviewer.pk)
                self.client.force_login(stale)
                get_user_model().objects.filter(pk=self.reviewer.pk).update(**change)
                with self.assertRaises(PermissionDenied):
                    publish(self.observation, actor=stale)
                response = self.client.post(self.url, {
                    'action': 'publish', 'expected_status': 'approved',
                    'expected_decision': latest_decision(self.observation.pk)})
                self.assertIn(response.status_code, (302, 403))
                self.assertNotIn('/observations/', response.get('Location', '').split('?')[0])
                self.assert_untouched()

    def test_nobody_publishes_an_approval_that_is_not_theirs(self):
        for actor in (self.other, self.author, self.stager, self.superuser):
            with self.subTest(actor=actor.username):
                self.assertEqual(self.post(actor).status_code, 403)
                with self.assertRaises(PermissionDenied):
                    publish(self.observation, actor=actor)
                self.assert_untouched()

    def test_only_the_latest_approver_may_publish_after_a_rejection(self):
        observation = self.approved(self.stage_candidate('publish-2'), reviewer=self.reviewer)
        PriceObservation.objects.filter(pk=observation.pk).update(status='draft')
        observation.refresh_from_db()
        submit_for_review(observation, actor=self.author)
        approve(observation, reviewer=self.other)
        with self.assertRaises(PermissionDenied):
            publish(observation, actor=self.reviewer)
        publish(observation, actor=self.other)
        self.assertEqual(observation.decisions.order_by('-pk').first().actor_id, self.other.pk)

    def test_flagged_publication_without_a_reason_keeps_the_flag_and_history(self):
        PriceObservation.objects.filter(pk=self.observation.pk).update(
            anomaly_flagged=True, anomaly_reasons=['currency_change'])
        self.before = self.state()
        for blank in ('', '   ', '\u200c', '\u200b \u2060', '\u202e\u00ad'):
            with self.subTest(blank=ascii(blank)):
                self.assertEqual(self.post(self.reviewer, reason=blank).status_code, 409)
        self.assert_untouched()
        self.assertEqual(self.post(self.reviewer, reason='تغییر ارز با مدرک ساختگی بررسی شد.').status_code, 302)
        self.observation.refresh_from_db()
        self.assertEqual((self.observation.anomaly_flagged, self.observation.anomaly_reasons),
                         (True, ['currency_change']))

    def test_a_failure_while_recording_the_decision_rolls_the_status_back(self):
        with patch('pricing.approvals.PriceObservationDecision.objects.create', side_effect=RuntimeError), \
                self.assertRaises(RuntimeError):
            publish(self.observation, actor=self.reviewer)
        self.assertEqual(self.observation.status, PriceObservation.STATUS_APPROVED)
        self.assert_untouched()

    def test_an_approved_status_without_a_recorded_approval_cannot_publish(self):
        bare = self.approved(self.stage_candidate('publish-3'))
        PriceObservationDecision.objects.filter(observation=bare, action='approve').delete()
        with self.assertRaises(PermissionDenied):
            publish(bare, actor=self.reviewer)

    def test_no_other_price_route_publishes_for_a_view_only_account(self):
        """Post a publication request to every staff price route that takes this record's number."""
        self.client.force_login(self.viewer)
        payload = {'action': 'publish', 'expected_status': 'approved', 'intent': 'promote', 'decision': 'publish',
                   'reason': 'درخواست ساختگی برای دور زدن مجوز', 'status': 'published'}
        tried = []
        for pattern in get_resolver().url_patterns:
            route = str(pattern.pattern)
            if route.startswith('staff/prices/'):
                path = '/' + route.replace('<int:pk>', str(self.observation.pk))
                for method in ('post', 'put', 'patch', 'delete'):
                    response = getattr(self.client, method)(path, payload if method == 'post' else '')
                    self.assertIn(response.status_code, (400, 403, 404, 405), (method, route))
                tried.append(route)
        self.assertIn('staff/prices/observations/<int:pk>/action/', tried)
        self.assert_untouched()

    def test_one_function_publishes_and_only_the_gated_route_calls_it(self):
        root = Path(__file__).resolve().parent.parent
        writers, callers = set(), set()
        for path in root.rglob('*.py'):
            name = path.relative_to(root).as_posix()
            if '/test' in name or '/migrations/' in name or 'tests.py' in name or name.startswith(('.', 'clinical/')):
                continue
            text = path.read_text(encoding='utf-8')
            # Assignments and writing calls only; filtering a list by the status is a read.
            if re.search(r'\.status\s*=\s*PriceObservation\.STATUS_PUBLISHED|\.published_at\s*=[^=]'
                         r'|(?:\bPriceObservation|create|update)\([^)]*(?:STATUS_PUBLISHED|published_at\s*=[^=])', text):
                writers.add(name)
            if re.search(r'from (?:pricing)?\.approvals import[^)]*\bpublish\b|approvals\.publish', text):
                callers.add(name)
        self.assertEqual(writers, {'pricing/approvals.py'})
        self.assertNotRegex((root / 'catalog/views.py').read_text(encoding='utf-8'), r'PriceObservation[^\n]*\.(?:update|create)\(')
        self.assertEqual(callers, {'pricing/staff_views.py'})

    def test_promotion_service_needs_the_same_permission_as_its_route(self):
        candidate = self.stage_candidate('publish-4')
        self.accept(candidate)
        self.author.user_permissions.remove(self.permission('add_pricecandidate'))
        with self.assertRaises(PermissionDenied):
            promote_accepted_candidate(candidate_id=candidate.pk, actor=self.author)
        self.assertFalse(PriceObservation.objects.filter(candidate_id=candidate.pk).exists())

    def test_an_author_without_review_permission_can_still_submit(self):
        candidate = self.stage_candidate('publish-5')
        self.accept(candidate)
        self.author.user_permissions.remove(self.permission(REVIEW))
        draft = promote_accepted_candidate(candidate_id=candidate.pk, actor=self.author)
        self.observation, self.url = draft, reverse('staff_price_observation_action', args=[draft.pk])
        self.assertEqual(self.post(self.author, 'submit', 'draft').status_code, 302)
        self.assertEqual(self.post(self.author, 'approve', 'submitted').status_code, 403)

    def test_nobody_submits_a_draft_that_is_not_theirs(self):
        """Submit is the one action without review rights, so authorship is its only gate."""
        draft = create_draft(candidate=self.stage_candidate('publish-11'), author=self.author)
        self.before = self.state()
        for actor in (self.viewer, self.stager, self.reviewer, self.other, self.superuser):
            with self.subTest(actor=actor.username):
                self.client.force_login(actor)
                self.assertEqual(self.client.post(
                    reverse('staff_price_observation_action', args=[draft.pk]),
                    {'action': 'submit', 'expected_status': 'draft', 'expected_decision': 0}).status_code, 403)
                with self.assertRaises(PermissionDenied):
                    submit_for_review(draft, actor=actor)
        draft.refresh_from_db()
        self.assertEqual(draft.status, PriceObservation.STATUS_DRAFT)
        self.assert_untouched()

    def test_an_author_never_decides_on_their_own_observation(self):
        """Not with review permission, not as a superuser, and not by naming someone else's object."""
        reason = 'دلیل ساختگی برای تصمیم'
        for number, author in enumerate((self.author, self.superuser)):
            own = create_draft(candidate=self.stage_candidate(f'publish-own-{number}'), author=author)
            submit_for_review(own, actor=author)
            self.observation, self.url = own, reverse('staff_price_observation_action', args=[own.pk])
            self.before = self.state()
            # The caller's copy may claim any author; the locked row decides.
            forged = PriceObservation.objects.get(pk=own.pk)
            forged.author_id = self.other.pk
            for action, service in (('approve', lambda row: approve(row, reviewer=author, reason=reason)),
                                    ('reject', lambda row: reject(row, reviewer=author, reason=reason))):
                with self.subTest(author=author.username, action=action):
                    self.assertEqual(self.post(author, action, 'submitted', reason).status_code, 403)
                    for row in (own, forged):
                        with self.assertRaises(PermissionDenied):
                            service(row)
                    self.assert_untouched()

    def test_each_price_route_is_registered_once_and_reaches_its_own_view(self):
        """A merge can keep both sides' copy of a route without a conflict; Django then ignores one."""
        routes = [(str(pattern.pattern), pattern.name, pattern.callback.__name__)
                  for pattern in get_resolver().url_patterns if str(pattern.pattern).startswith('staff/prices/')]
        for position in (0, 1):
            values = [route[position] for route in routes]
            self.assertEqual(sorted(values), sorted(set(values)))
        workflow = {route for route in routes if 'observation' in route[0] or 'promote' in route[0]}
        self.assertEqual(workflow, {
            ('staff/prices/observations/', 'staff_price_observations', 'price_observations'),
            ('staff/prices/observations/<int:pk>/', 'staff_price_observation_detail', 'price_observation_detail'),
            ('staff/prices/observations/<int:pk>/action/', 'staff_price_observation_action', 'price_observation_action'),
            ('staff/prices/<int:pk>/promote/', 'staff_price_promote', 'price_promote')})
        self.assertEqual([value for value, _label in PriceObservationActionForm().fields['action'].choices if value],
                         ['submit', 'approve', 'reject', 'publish', 'withdraw'])

    def test_a_package_that_drifted_after_approval_is_never_published(self):
        ProductPresentation.objects.filter(pk=self.package.pk).update(strength='۱۰ میلی گرم')
        with self.assertRaises(ObservationConflict):
            publish(self.observation, actor=self.reviewer)
        self.assertEqual(self.post(self.reviewer).status_code, 409)
        self.assert_untouched()
        ProductPresentation.objects.filter(pk=self.package.pk).update(strength=self.package.strength)
        self.assertEqual(self.post(self.reviewer).status_code, 302)

    def test_a_package_that_is_no_longer_unique_is_never_published(self):
        with acknowledging_duplicates(
                actor=None, reason='داده آزمایشی ساختگی',
                irc_normalized=self.package.irc_normalized, duplicate_pks=[self.package.pk]):
            ProductPresentation.objects.create(
                name_fa='فرآورده ساختگی دوم', manufacturer=self.package.manufacturer, strength=self.package.strength,
                dosage_form=self.package.dosage_form, package_description=self.package.package_description,
                irc=self.package.irc, source_name='نمونه', source_url='https://example.org/second')
        with self.assertRaises(ObservationConflict):
            publish(self.observation, actor=self.reviewer)
        self.assert_untouched()

    def test_a_price_never_moves_to_another_package_that_now_matches(self):
        """The match is unique again, but it is not the package that was reviewed."""
        ProductPresentation.objects.filter(pk=self.package.pk).update(irc='0000999')
        with acknowledging_duplicates(
                actor=None, reason='داده آزمایشی ساختگی', irc_normalized='0000123',
                duplicate_pks=[self.package.pk]):
            self.build_package()
        self.assertEqual(self.post(self.reviewer).status_code, 409)
        self.assert_untouched()

    def test_only_a_submitted_observation_can_be_rejected(self):
        reason = 'رد صرفاً آزمایشی است.'
        with self.assertRaises(ObservationConflict):
            reject(self.observation, reviewer=self.reviewer, reason=reason)
        self.assert_untouched()
        publish(self.observation, actor=self.reviewer)
        self.before = self.state()
        with self.assertRaises(ObservationConflict):
            reject(self.observation, reviewer=self.reviewer, reason=reason)
        self.assert_untouched()

    def test_a_package_that_drifted_after_submission_is_never_approved(self):
        self.observation = promote_accepted_candidate(
            candidate_id=self.accept(self.stage_candidate('publish-6')).candidate_id, actor=self.author)
        submit_for_review(self.observation, actor=self.author)
        self.before = self.state()
        ProductPresentation.objects.filter(pk=self.package.pk).update(manufacturer='شرکت فرضی دیگر')
        with self.assertRaises(ObservationConflict):
            approve(self.observation, reviewer=self.reviewer)
        self.assert_untouched()

    def test_promotion_needs_the_exact_package_the_reviewer_accepted(self):
        # The name is part of what the reviewer accepted, but not of the source match.
        candidate = self.stage_candidate('publish-7')
        self.accept(candidate)
        ProductPresentation.objects.filter(pk=self.package.pk).update(name_fa='نام ساختگی دیگر')
        with self.assertRaises(ObservationConflict):
            promote_accepted_candidate(candidate_id=candidate.pk, actor=self.author)
        self.assertFalse(PriceObservation.objects.filter(candidate_id=candidate.pk).exists())

    def test_the_decision_form_offers_only_what_the_account_may_do(self):
        path = reverse('staff_price_observation_detail', args=[self.observation.pk])
        for actor, offered in ((self.viewer, False), (self.reviewer, True)):
            self.client.force_login(actor)
            response = self.client.get(path)
            self.assertContains(response, 'value="submit"')
            for action in ('approve', 'reject', 'publish'):
                self.assertEqual(f'value="{action}"' in response.content.decode(), offered, (actor.username, action))

    def test_hostile_requests_get_a_controlled_answer_and_change_nothing(self):
        """The test client re-raises any server error, so a 500 fails here on its own."""
        valid = {'action': 'publish', 'expected_status': 'approved', 'reason': '',
                 'expected_decision': latest_decision(self.observation.pk)}
        self.client.force_login(self.reviewer)
        for change in ({'action': []}, {'action': ''}, {'action': 'publish\0'}, {'action': ' publish'},
                       {'action': '\u202epublish'}, {'action': '{"a": 1}'}, {'action': 'delete'},
                       {'action': ['publish', 'publish']}, {'action': ['submit', 'publish']},
                       {'expected_status': []}, {'expected_status': 'publishedx'}, {'expected_status': 'x' * 100_000},
                       {'expected_status': ['approved', 'approved']}, {'reason': 'a\0b'}, {'reason': 'x' * 1001},
                       {'reason': ['یک', 'دو']}, {'expected_decision': []}, {'expected_decision': 'x'},
                       {'expected_decision': '-1'}, {'expected_decision': '9' * 5000},
                       {'expected_decision': [valid['expected_decision']] * 2}):
            with self.subTest(change=str(change)[:60]):
                self.assertEqual(self.client.post(self.url, {**valid, **change}).status_code, 400)
        form = 'application/x-www-form-urlencoded'
        for name, body, content_type in (
                ('json', json.dumps(valid).encode(), 'application/json'),
                ('broken multipart', b'garbage', 'multipart/form-data; boundary=x'),
                ('multipart without boundary', b'garbage', 'multipart/form-data'),
                ('undecodable bytes', b'action=%FF%FE&expected_status=%C3', form),
                ('unsupported charset', 'action=publish'.encode('utf-16'), form + '; charset=utf-16'),
                ('too many fields', '&'.join(f'f{i}=' for i in range(1500)).encode(), form)):
            with self.subTest(body=name):
                self.assertEqual(self.client.generic('POST', self.url, body, content_type=content_type).status_code, 400)
        self.assert_untouched()
        self.client.force_login(self.stager)
        for number in ('0', '9223372036854775807', '9223372036854775808', '9' * 5000):
            with self.subTest(number=number[:20]):
                self.assertEqual(self.client.post(f'/staff/prices/observations/{number}/action/',
                                                  {'action': 'submit', 'expected_status': 'draft',
                                                   'expected_decision': 0}).status_code, 404)
                self.assertIn(self.client.post(f'/staff/prices/{number}/promote/',
                                               {'intent': 'promote'}).status_code, (400, 404))
        self.assert_untouched()

    def corrupt(self, table, column, value, pk):
        """A stored value no form or service writes, put there directly."""
        with connection.cursor() as cursor:
            cursor.execute(f'UPDATE {table} SET {column} = %s::jsonb WHERE id = %s', [value, pk])

    def test_one_malformed_source_record_neither_breaks_the_queue_nor_passes_a_decision(self):
        submitted = create_draft(candidate=self.stage_candidate('publish-8'), author=self.author)
        submit_for_review(submitted, actor=self.author)
        PriceObservation.objects.filter(pk=self.observation.pk).update(
            anomaly_flagged=True, anomaly_reasons=['currency_change'])
        self.before = self.state()
        self.client.force_login(self.reviewer)
        for name, value in (('null', 'null'), ('text', '"x"'), ('list', '[1]'), ('empty', '{}'),
                            ('wrong type', '{"irc": 5}'), ('nested', '[' * 3000 + ']' * 3000),
                            ('long number', '{"irc": ' + '9' * 5000 + '}'),
                            ('oversized', json.dumps({'irc': 'x' * 70_000}))):
            for observation, action in ((submitted, 'approve'), (self.observation, 'publish')):
                with self.subTest(value=name, action=action):
                    self.corrupt('pricing_pricecandidate', 'source_fields', value, observation.candidate_id)
                    for status in ('', observation.status, 'pending', 'anomaly'):
                        self.assertEqual(self.client.get(
                            reverse('staff_price_observations'), {'status': status}).status_code, 200)
                    self.assertEqual(self.client.get(
                        reverse('staff_price_observation_detail', args=[observation.pk])).status_code, 200)
                    history = observation.decisions.count()
                    response = self.client.post(
                        reverse('staff_price_observation_action', args=[observation.pk]),
                        {'action': action, 'expected_status': observation.status, 'reason': 'دلیل ساختگی',
                         'expected_decision': latest_decision(observation.pk)})
                    self.assertEqual(response.status_code, 409)
                    self.assertEqual(observation.decisions.count(), history)
        self.assert_untouched()

    def test_changed_source_evidence_is_never_approved_or_published(self):
        """The package still matches, so only the evidence check can refuse these."""
        submitted = create_draft(candidate=self.stage_candidate('publish-9'), author=self.author)
        submit_for_review(submitted, actor=self.author)
        self.before = self.state()
        for observation, decide in ((submitted, lambda row: approve(row, reviewer=self.reviewer)),
                                    (self.observation, lambda row: publish(row, actor=self.reviewer))):
            candidate = PriceCandidate.objects.get(pk=observation.candidate_id)
            for change in ({'source_fields': {**candidate.source_fields, 'amount': '1'}},
                           {'payload_sha256': '0' * 64}):
                with self.subTest(status=observation.status, change=list(change)):
                    PriceCandidate.objects.filter(pk=candidate.pk).update(**change)
                    with self.assertRaises(ObservationConflict):
                        decide(PriceObservation.objects.get(pk=observation.pk))
                    PriceCandidate.objects.filter(pk=candidate.pk).update(
                        source_fields=candidate.source_fields, payload_sha256=candidate.payload_sha256)
            with self.subTest(status=observation.status, change='revision'):
                rows = PriceObservation.objects.filter(pk=observation.pk)
                rows.update(source_revision='0' * 64)
                with self.assertRaises(ObservationConflict):
                    decide(rows.get())
                rows.update(source_revision=candidate.payload_sha256)
            with self.subTest(status=observation.status, change='rights'):
                PriceCandidate.objects.filter(pk=candidate.pk).update(source_rights_attested=False)
                with self.assertRaises(ObservationConflict):
                    decide(rows.get())
                PriceCandidate.objects.filter(pk=candidate.pk).update(source_rights_attested=True)
        self.assert_untouched()

    def test_an_observation_that_differs_from_its_evidence_is_never_approved_or_published(self):
        """The evidence is intact; the row that would become public is not."""
        submitted = create_draft(candidate=self.stage_candidate('publish-12'), author=self.author)
        submit_for_review(submitted, actor=self.author)
        self.before = self.state()
        changes = {
            # Consistent with each other, so the conversion check alone accepts them.
            'price': {'original_amount': 999, 'amount_rial': 9990},
            'currency': {'original_amount': 1235, 'declared_currency': 'RIAL'},
            'category': {'price_category': 'wholesale'}, 'unit': {'unit': 'tablet'},
            'effective date': {'source_effective_date': None}, 'published date': {'source_published_date': '2025-01-01'},
            'source name': {'source_name': 'منبع دیگر'}, 'source address': {'source_url': 'https://example.org/other'},
            'record': {'source_record_id': 'other'},
        }
        for observation, decide in ((submitted, lambda row: approve(row, reviewer=self.reviewer)),
                                    (self.observation, lambda row: publish(row, actor=self.reviewer, reason='ساختگی'))):
            rows = PriceObservation.objects.filter(pk=observation.pk)
            for name, change in changes.items():
                with self.subTest(status=observation.status, change=name):
                    original = rows.values(*change).get()
                    rows.update(**change)
                    with self.assertRaises(ObservationConflict):
                        decide(rows.get())
                    rows.update(**original)
        self.assert_untouched()

    def test_a_decision_from_a_page_older_than_the_last_decision_is_refused(self):
        """Rejected and sent again, the row is ``submitted`` once more; the old page must not approve it."""
        observation = create_draft(candidate=self.stage_candidate('publish-13'), author=self.author)
        submit_for_review(observation, actor=self.author)
        old = {'expected_status': 'submitted', 'expected_decision': latest_decision(observation.pk),
               'reason': 'دلیل ساختگی برای تصمیم'}
        reject(observation, reviewer=self.other, reason='رد صرفاً آزمایشی است.')
        submit_for_review(observation, actor=self.author)
        self.observation, self.url = observation, reverse('staff_price_observation_action', args=[observation.pk])
        self.before = self.state()
        self.client.force_login(self.reviewer)
        for action in ('approve', 'reject'):
            with self.subTest(action=action):
                self.assertContains(self.client.post(self.url, {**old, 'action': action}),
                                    'تصمیم دیگری ثبت شده است', status_code=409)
        self.assert_untouched()
        page = self.client.get(reverse('staff_price_observation_detail', args=[observation.pk])).content.decode()
        fresh = re.search(r'name="expected_decision" value="(\d+)"', page).group(1)
        self.assertEqual(self.client.post(self.url, {
            'action': 'approve', 'expected_status': 'submitted', 'expected_decision': fresh}).status_code, 302)

    def test_a_rejection_of_invisible_characters_only_is_refused(self):
        observation = create_draft(candidate=self.stage_candidate('publish-17'), author=self.author)
        submit_for_review(observation, actor=self.author)
        self.before = self.state()
        with self.assertRaises(ObservationConflict):
            reject(observation, reviewer=self.reviewer, reason='\u200c' * 20)
        self.assert_untouched()

    def test_a_flag_that_is_recorded_but_not_marked_still_needs_a_reason(self):
        rows = PriceObservation.objects.filter(pk=self.observation.pk)
        for value in ('["currency_change"]', 'null', '[' * 3000 + ']' * 3000):
            with self.subTest(value=value[:20]):
                self.corrupt('pricing_priceobservation', 'anomaly_reasons', value, self.observation.pk)
                with self.assertRaises(ObservationConflict):
                    publish(rows.get(), actor=self.reviewer)
        self.assertEqual(rows.get().status, PriceObservation.STATUS_APPROVED)

    def test_an_undecodable_flag_list_does_not_break_the_public_price_page(self):
        publish(self.observation, actor=self.reviewer)
        for value in ('[' * 3000 + ']' * 3000, '[' + '9' * 5000 + ']'):
            with self.subTest(value=value[:5]):
                self.corrupt('pricing_priceobservation', 'anomaly_reasons', value, self.observation.pk)
                self.assertContains(self.client.get(reverse('prices')), self.package.name_fa)

    def test_an_undecodable_review_snapshot_does_not_break_promotion(self):
        candidate = self.stage_candidate('publish-14')
        review = self.accept(candidate)
        self.corrupt('pricing_pricecandidatereview', 'review_snapshot', '[' * 3000 + ']' * 3000, review.pk)
        self.client.force_login(self.author)
        self.assertEqual(self.client.get(reverse('staff_price_detail', args=[candidate.pk])).status_code, 200)
        self.assertEqual(self.client.post(reverse('staff_price_promote', args=[candidate.pk]),
                                          {'intent': 'promote'}).status_code, 302)

    def test_a_decision_needs_every_permission_its_route_needs(self):
        """View permission withdrawn after the entry check is seen by the recheck under the lock."""
        submitted = create_draft(candidate=self.stage_candidate('publish-15'), author=self.author)
        submit_for_review(submitted, actor=self.author)
        candidate = self.stage_candidate('publish-16')
        self.accept(candidate)
        self.before = self.state()
        for actor in (self.reviewer, self.author):
            actor.user_permissions.remove(self.permission('view_pricecandidate'))
        for name, decide in (
                ('approve', lambda: approve(submitted, reviewer=self.reviewer)),
                ('reject', lambda: reject(submitted, reviewer=self.reviewer, reason='رد صرفاً آزمایشی است.')),
                ('publish', lambda: publish(self.observation, actor=self.reviewer)),
                ('promote', lambda: promote_accepted_candidate(candidate_id=candidate.pk, actor=self.author))):
            with self.subTest(action=name), self.assertRaises(PermissionDenied):
                decide()
        self.assert_untouched()

    def test_malformed_flag_reasons_do_not_break_the_pages(self):
        self.client.force_login(self.reviewer)
        PriceObservation.objects.filter(pk=self.observation.pk).update(anomaly_flagged=True)
        for value in ('null', '5', '"abc"', '{"a": 1}', '[{"a": 1}]', '[[1]]', '[null, "currency_change"]',
                      '[' * 3000 + ']' * 3000, '[' + '9' * 5000 + ']'):
            with self.subTest(value=value):
                self.corrupt('pricing_priceobservation', 'anomaly_reasons', value, self.observation.pk)
                for path in (reverse('staff_price_observations'),
                             reverse('staff_price_observation_detail', args=[self.observation.pk])):
                    self.assertEqual(self.client.get(path).status_code, 200)

    def test_a_refused_decision_says_why_and_offers_a_fresh_page(self):
        detail = reverse('staff_price_observation_detail', args=[self.observation.pk])
        stale = self.post(self.reviewer, 'approve', 'submitted')
        self.assertContains(stale, 'وضعیت این مشاهده تغییر کرده است', status_code=409)
        self.assertContains(stale, f'href="{detail}"', status_code=409)
        wrong = self.post(self.reviewer, 'approve', 'approved')
        self.assertContains(wrong, 'تأیید متوقف شد', status_code=409)
        self.assertContains(wrong, f'href="{detail}"', status_code=409)
        candidate = self.stage_candidate('publish-10')
        self.accept(candidate)
        ProductPresentation.objects.filter(pk=self.package.pk).update(name_fa='نام ساختگی دیگر')
        self.client.force_login(self.author)
        promote = reverse('staff_price_promote', args=[candidate.pk])
        self.assertContains(self.client.post(promote, {'intent': 'promote'}),
                            'مشخصات بسته‌بندی پس از بازبینی اولیه تغییر کرده است', status_code=409)
        for intent in ([], ['x'], ['promote', 'promote'], ['x', 'promote']):
            with self.subTest(intent=intent):
                self.assertContains(self.client.post(promote, {'intent': intent}),
                                    'تأیید تبدیل نامعتبر است', status_code=400)
        self.assertFalse(PriceObservation.objects.filter(candidate_id=candidate.pk).exists())

    def test_a_price_dated_today_in_tehran_can_be_approved_just_after_midnight(self):
        """Collection dates are Tehran dates; 01:00 there is still the previous day in UTC."""
        for published, approved in (('2026-12-25', True), ('2026-12-26', False)):
            with self.subTest(published=published), \
                    patch('django.utils.timezone.now', return_value=datetime(2026, 12, 24, 21, 30, tzinfo=timezone.utc)):
                observation = create_draft(candidate=self.stage_candidate(
                    f'publish-{published}', published=published, effective=published), author=self.author)
                submit_for_review(observation, actor=self.author)
                if approved:
                    self.assertEqual(approve(observation, reviewer=self.reviewer).status, 'approved')
                else:
                    with self.assertRaises(ObservationConflict):
                        approve(observation, reviewer=self.reviewer)

    def test_flag_reasons_are_shown_in_words(self):
        PriceObservation.objects.filter(pk=self.observation.pk).update(
            anomaly_flagged=True, anomaly_reasons=['currency_change', 'unlisted_code'])
        self.client.force_login(self.reviewer)
        for path in (reverse('staff_price_observation_detail', args=[self.observation.pk]),
                     reverse('staff_price_observations')):
            response = self.client.get(path)
            self.assertContains(response, 'تغییر ارز')
            self.assertContains(response, 'unlisted_code')
