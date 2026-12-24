"""Access gate, outages, retry, resume, scheduling and review of findings."""
import json
import re
import socket
import ssl
import threading
import time
from datetime import timedelta
from io import StringIO
from types import SimpleNamespace
from unittest import mock

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import CommandError, call_command
from django.db import connection
from django.test import SimpleTestCase, TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from catalog.models import ProductPresentation

from .intelligence import fetch
from .intelligence.checks import CheckConflict, decide_held, start_check, stage_delivery
from .intelligence.fetch import SourceUnavailable
from .intelligence.findings import FindingConflict, open_findings, review_finding
from .intelligence.health import due_api_sources, source_health
from .intelligence.models import (MonitoredSource, SourceAuthorization, SourceCheck, SourceCheckRow, SourceFinding,
                                  SourceFindingReview)
from .intelligence.parsing import Delivery
from .intelligence.registry import RegistryConflict, RegistryError, check_access, configure_source, register_source
from .intelligence.runner import run_api_check, run_file_check
from .test_intelligence_support import (FIELD_MAP, PERMISSIONS, REASON, IntelligenceFixture, config, entries, entry,
                                    json_file, reviewed_claim, staff)
from .services import review_claim

API = {'access_method': 'api_json', 'endpoint_url': 'https://source.example.test/api/drugs'}


def pages(records, size=5):
    """A fake API: the cursor is the next offset."""
    def fetch_page(_url, cursor=''):
        start = int(cursor or 0)
        following = str(start + size) if start + size < len(records) else None
        return json.dumps({'records': records[start:start + size], 'total': len(records), 'next': following}).encode()
    return fetch_page


class RegistryTests(IntelligenceFixture, TestCase):
    def test_registration_alone_grants_no_access(self):
        source = self.make_source('new-source', authorized=False)
        self.assertEqual(check_access(source), (None, 'authorization_missing'))
        check = run_file_check(actor=self.admin, source_id=source.pk, file=json_file(entries(3)))
        self.assertEqual((check.state, check.failure_code), ('refused', 'authorization_missing'))
        self.assertFalse(source.records.exists())
        self.assertEqual(check.findings.get().kind, 'access_blocked')
        unknown = self.make_source('unknown', authorized=False, access_method='undetermined', field_map={}, status_map={})
        self.assertEqual(check_access(unknown)[1], 'access_undetermined')
        with self.assertRaises(RegistryError):
            self.authorize(unknown)

    def test_every_way_an_authorization_stops_working_blocks_the_check(self):
        today = timezone.localdate()
        self.assertEqual(check_access(self.source)[1], '')
        self.assertEqual(check_access(self.source, today + timedelta(days=91))[1], 'authorization_expired')
        self.assertEqual(check_access(self.source, today - timedelta(days=1))[1], 'authorization_not_started')
        self.reconfigure(self.source, coverage='incremental')
        self.source.refresh_from_db()
        self.assertEqual(check_access(self.source)[1], 'authorization_scope_changed')
        self.authorize(self.source)
        self.assertEqual(check_access(self.source)[1], '')
        self.reconfigure(self.source, enabled=False)
        self.source.refresh_from_db()
        self.assertEqual(check_access(self.source)[1], 'source_disabled')
        self.reconfigure(self.source, enabled=True)
        self.source.refresh_from_db()
        review_claim(actor=self.claim_reviewer, claim_id=self.claim.pk, decision='reject', reason=REASON,
                     expected_review=self.claim.reviews.get().pk, expected_hash=self.claim.payload_sha256)
        self.assertEqual(check_access(self.source)[1], 'claim_not_supported')
        self.authorize(self.source, decision='withdraw')
        self.assertEqual(check_access(self.source)[1], 'authorization_withdrawn')

    def test_authorization_needs_a_suitable_claim_and_a_different_person(self):
        source = self.make_source('second', authorized=False)
        both = staff('recorder-and-admin', *PERMISSIONS, 'view_sourceclaim', 'add_sourceclaim')
        own = reviewed_claim(both, self.claim_reviewer, owner='مالک دوم')
        with self.assertRaises(PermissionDenied):
            self.authorize(source, actor=both, claim_id=own.pk)
        today = timezone.localdate()
        no_storage = reviewed_claim(self.recorder, self.claim_reviewer, claims_storage=False)
        elsewhere = reviewed_claim(self.recorder, self.claim_reviewer, source_url='https://other.example.test/')
        ending = reviewed_claim(self.recorder, self.claim_reviewer, expires_on=today + timedelta(days=5))
        for changes in ({'claim_id': no_storage.pk}, {'claim_id': elsewhere.pk}, {'claim_id': ending.pk},
                        {'claim_id': 10 ** 6}, {'expires_on': today + timedelta(days=400)},
                        {'expires_on': today - timedelta(days=1)}, {'expires_on': None}, {'min_interval_minutes': 5},
                        {'reason': 'کوتاه'}, {'decision': 'withdraw'}):
            with self.subTest(changes=changes), self.assertRaises(RegistryError):
                self.authorize(source, **changes)
        with self.assertRaises(RegistryConflict):
            self.authorize(source, expected_authorization=99)
        self.assertFalse(source.authorizations.exists())

    def test_keeping_a_different_external_column_needs_a_new_authorization(self):
        self.reconfigure(self.source, field_map={**FIELD_MAP, 'package': 'retail_price'})
        self.source.refresh_from_db()
        self.assertEqual(check_access(self.source)[1], 'authorization_scope_changed')

    def test_superuser_cannot_authorize_a_claim_they_recorded(self):
        owner = staff('owner')
        owner.is_superuser = True
        owner.save()
        claim = reviewed_claim(owner, self.claim_reviewer, owner='مالک سوم')
        with self.assertRaises(PermissionDenied):
            self.authorize(self.make_source('third', authorized=False), actor=owner, claim_id=claim.pk)

    def test_file_check_needs_a_named_person(self):
        with self.assertRaises(PermissionDenied):
            run_file_check(actor=None, source_id=self.source.pk, file=json_file(entries(3)))
        self.assertFalse(SourceCheck.objects.exists())

    def test_held_check_follows_the_current_authorization(self):
        run_file_check(actor=self.admin, source_id=self.source.pk, file=json_file(entries(10)))
        for changes, state, code in (((), 'applied', ''), (('withdraw',), 'failed', 'authorization_withdrawn')):
            maker = f'سازنده {len(changes) + 1}'
            held = run_file_check(actor=self.admin, source_id=self.source.pk,
                                  file=json_file([entry(number, maker=maker) for number in range(1, 11)]))
            self.assertEqual(held.state, 'held')
            self.authorize(self.source, decision='withdraw')
            if not changes:
                self.authorize(self.source)  # A renewal of the same scope.
            decided = decide_held(actor=self.admin, check_id=held.pk, decision='release', reason=REASON)
            self.assertEqual((decided.state, decided.failure_code), (state, code))
        self.assertFalse(SourceCheckRow.objects.exists())

    def test_configuration_is_validated_versioned_and_audited(self):
        for changes in ({'official_url': 'http://source.example.test/'}, {'official_url': 'https://u:p@source.example.test/'},
                        {'endpoint_url': 'https://source.example.test/api'}, {'access_method': 'api_json'},
                        {'access_method': 'scrape'}, {'field_map': {'record_id': 'id'}},
                        {'field_map': {'record_id': 'id', 'name_fa': 'id'}},
                        {'field_map': {'record_id': 'id', 'name_fa': 'n', 'price': 'p'}},
                        {'status_map': {'active': 'safe'}}, {'interval_hours': 0}, {'name': ''}):
            with self.subTest(changes=changes), self.assertRaises(RegistryError):
                register_source(actor=self.admin, code='invalid', data=config(**changes), reason=REASON)
        with self.assertRaises(RegistryConflict):
            register_source(actor=self.admin, code='synthetic', data=config(), reason=REASON)
        self.reconfigure(self.source, interval_hours=24)
        with self.assertRaises(RegistryConflict):
            configure_source(actor=self.admin, source_id=self.source.pk, data=config(interval_hours=48), reason=REASON,
                             expected_version=1)
        change = self.source.changes.first()
        self.assertEqual((change.before, change.after, change.changed_by),
                         ({'interval_hours': 168}, {'interval_hours': 24}, self.admin))

    def test_history_cannot_be_rewritten_through_the_models(self):
        check = run_file_check(actor=self.admin, source_id=self.source.pk, file=json_file(entries(3)))
        for record in (SourceAuthorization.objects.get(), SourceFinding.objects.get(), self.source.changes.get()):
            with self.assertRaises(ValidationError):
                record.save()
            with self.assertRaises(ValidationError):
                record.delete()
        for record in (check, self.source):
            with self.assertRaises(ValidationError):
                record.delete()

    def test_each_service_requires_its_own_permission(self):
        viewer = staff('viewer', 'view_sourceintelligence')
        check = run_file_check(actor=self.admin, source_id=self.source.pk, file=json_file(entries(3)))
        finding = check.findings.get()
        for call in (lambda: register_source(actor=viewer, code='denied', data=config(), reason=REASON),
                     lambda: self.authorize(self.source, actor=viewer),
                     lambda: run_file_check(actor=viewer, source_id=self.source.pk, file=json_file(entries(4))),
                     lambda: review_finding(actor=viewer, finding_id=finding.pk, decision='resolve', reason=REASON,
                                            expected_review=0, expected_hash=finding.evidence_sha256)):
            with self.assertRaises(PermissionDenied):
                call()
        self.assertEqual(SourceCheck.objects.count(), 1)


class ApiCheckTests(IntelligenceFixture, TestCase):
    def setUp(self):
        super().setUp()
        self.api = self.make_source('api', **API)

    def age(self, check, **delta):
        SourceCheck.objects.filter(pk=check.pk).update(started_at=timezone.now() - timedelta(**delta))

    def test_outage_changes_nothing_and_is_visible_in_health(self):
        good = run_api_check(source_id=self.api.pk, fetch=pages(entries(12)))
        self.assertEqual((good.state, good.rows_seen, good.checkpoint['pages']), ('applied', 12, 3))
        self.assertEqual(source_health(self.api)['status'], 'healthy')
        before = list(self.api.records.values())
        self.age(good, hours=2)
        down = run_api_check(source_id=self.api.pk, fetch=mock.Mock(side_effect=SourceUnavailable('timeout', 5)))
        self.assertEqual((down.state, down.failure_code), ('failed', 'timeout'))
        self.assertEqual(list(self.api.records.values()), before)
        health = source_health(self.api)
        self.assertEqual((health['status'], health['failures'], health['last_success']), ('failing', 1, good))

    def test_interrupted_read_resumes_after_the_last_stored_page(self):
        serve, requested = pages(entries(12)), []

        def flaky(url, cursor=''):
            requested.append(cursor)
            if len(requested) == 2:
                raise SourceUnavailable('source_error', 0)
            return serve(url, cursor)
        first = run_api_check(source_id=self.api.pk, fetch=flaky)
        self.assertEqual((first.state, first.rows_seen, self.api.records.count()), ('partial', 5, 0))
        self.assertIn(self.api, due_api_sources())
        second = run_api_check(source_id=self.api.pk, fetch=flaky)
        self.assertEqual((second.pk, second.attempt, second.state), (first.pk, 2, 'applied'))
        self.assertEqual(requested, ['', '5', '5', '10'])
        self.assertEqual(self.api.records.count(), 12)

    def test_retry_after_and_minimum_interval_are_respected(self):
        serve = pages(entries(12))

        def limited(url, cursor=''):
            if cursor:
                raise SourceUnavailable('rate_limited', 1800)
            return serve(url, cursor)
        run_api_check(source_id=self.api.pk, fetch=limited)
        never = mock.Mock(side_effect=AssertionError('must not contact the source'))
        with self.assertRaises(CheckConflict):
            run_api_check(source_id=self.api.pk, fetch=never)
        self.assertEqual(due_api_sources(), [])

    def test_permanent_failure_midway_is_partial_and_not_resumed(self):
        serve = pages(entries(12))

        def denied(url, cursor=''):
            if cursor:
                raise SourceUnavailable('access_denied')
            return serve(url, cursor)
        check = run_api_check(source_id=self.api.pk, fetch=denied)
        self.assertEqual((check.state, check.checkpoint['cursor']), ('partial', ''))
        self.assertEqual(due_api_sources(), [])

    def test_source_changing_or_looping_during_a_read_is_not_compared(self):
        def moving(_url, cursor=''):
            return json.dumps({'records': entries(2), 'total': 9 if cursor else 8, 'next': None if cursor else 'x'}).encode()

        def looping(_url, _cursor=''):
            return json.dumps({'records': entries(2), 'next': 'same'}).encode()
        for reader, code in ((moving, 'source_changed_during_read'), (looping, 'pagination_loop')):
            check = run_api_check(source_id=self.api.pk, fetch=reader)
            self.assertEqual((check.state, check.failure_code), ('partial', code))
            self.age(check, hours=2)
        self.assertFalse(self.api.records.exists())

    def test_revocation_between_pages_stops_the_read(self):
        serve = pages(entries(12))

        def revoked(url, cursor=''):
            if cursor:
                self.authorize(self.api, decision='withdraw')
            return serve(url, cursor)
        check = run_api_check(source_id=self.api.pk, fetch=revoked)
        self.assertEqual((check.failure_code, check.rows_seen), ('authorization_withdrawn', 5))
        self.assertFalse(self.api.records.exists())

    def test_replaced_authorization_or_configuration_stops_a_running_read(self):
        serve = pages(entries(12))

        def replace_authorization():
            self.authorize(self.api, decision='withdraw')
            self.authorize(self.api, min_interval_minutes=1440)
        for change, code in ((lambda: self.reconfigure(self.api, interval_hours=24), 'configuration_changed'),
                             (replace_authorization, 'authorization_changed')):
            def changing(url, cursor=''):
                if cursor:
                    change()
                return serve(url, cursor)
            check = run_api_check(source_id=self.api.pk, fetch=changing)
            self.assertEqual((check.state, check.failure_code, check.rows_seen), ('partial', code, 5))
            self.age(check, hours=2)
        self.assertFalse(self.api.records.exists() or SourceCheckRow.objects.exists())

    def test_withdrawal_while_waiting_to_retry_prevents_the_next_request(self):
        read = mock.Mock(side_effect=SourceUnavailable('timeout', 0))
        with (mock.patch.object(fetch, 'fetch_page', read),
              mock.patch.dict(fetch.fetch_with_retry.__kwdefaults__,
                              {'sleep': lambda _seconds: self.authorize(self.api, decision='withdraw')})):
            check = run_api_check(source_id=self.api.pk)
        self.assertEqual((read.call_count, check.failure_code), (1, 'authorization_withdrawn'))

    def test_wait_requested_on_the_first_page_outlives_the_failed_check(self):
        check = run_api_check(source_id=self.api.pk, fetch=mock.Mock(side_effect=SourceUnavailable('rate_limited', 86400)))
        self.age(check, days=30)
        never = mock.Mock(side_effect=AssertionError('must not contact the source'))
        self.assertEqual(due_api_sources(), [])
        with self.assertRaises(CheckConflict):
            run_api_check(source_id=self.api.pk, fetch=never)

    def test_refused_check_does_not_reset_the_authorized_interval(self):
        run_api_check(source_id=self.api.pk, fetch=pages(entries(3)))
        self.authorize(self.api, decision='withdraw')
        never = mock.Mock(side_effect=AssertionError('must not contact the source'))
        self.assertEqual(run_api_check(source_id=self.api.pk, fetch=never).state, 'refused')
        self.authorize(self.api)
        with self.assertRaises(CheckConflict):
            run_api_check(source_id=self.api.pk, fetch=never)

    def test_cursor_loop_of_any_length_ends_early(self):
        for length in (1, 2, 3, 7):
            requested = []

            def looping(_url, cursor=''):
                requested.append(cursor)
                return json.dumps({'records': [], 'next': f'c{len(requested) % length}'}).encode()
            check = run_api_check(source_id=self.api.pk, fetch=looping)
            self.assertEqual(check.failure_code, 'pagination_loop')
            self.assertLess(len(requested), 4 * length + 2)
            self.age(check, hours=2)

    def test_outage_or_partial_read_between_deliveries_is_not_a_second_absence(self):
        self.age(run_api_check(source_id=self.api.pk, fetch=pages(entries(12))), hours=9)
        self.age(run_api_check(source_id=self.api.pk, fetch=pages(entries(11))), hours=8)
        serve = pages(entries(11))

        def cut(url, cursor=''):
            if cursor:
                raise SourceUnavailable('access_denied')
            return serve(url, cursor)
        for reader, state in ((mock.Mock(side_effect=SourceUnavailable('timeout', 0)), 'failed'), (cut, 'partial')):
            check = run_api_check(source_id=self.api.pk, fetch=reader)
            self.assertEqual(check.state, state)
            self.age(check, hours=7)
        record = self.api.records.get(record_key='r-12')
        self.assertEqual((record.presence, record.missing_checks), ('missing', 1))
        self.assertFalse(self.api.findings.filter(kind='removed').exists())

    def test_staged_rows_go_once_a_read_cannot_resume(self):
        serve = pages(entries(12))

        def flaky(url, cursor=''):
            if cursor:
                raise SourceUnavailable('timeout', 0)
            return serve(url, cursor)
        run_api_check(source_id=self.api.pk, fetch=flaky)
        self.assertEqual(SourceCheckRow.objects.count(), 5)
        self.authorize(self.api, decision='withdraw')
        self.assertEqual(run_api_check(source_id=self.api.pk, fetch=flaky).state, 'refused')
        self.assertFalse(SourceCheckRow.objects.exists())

    def test_whole_workflow_writes_only_its_own_tables(self):
        ProductPresentation.objects.create(
            name_fa='رکورد دستی', manufacturer='سازنده داخلی', strength='10 mg', dosage_form='قرص', irc=f'{1:016d}',
            package_description='30', source_name='ثبت دستی', source_url='https://catalog.example.test/')
        before = list(ProductPresentation.objects.values())
        with CaptureQueriesContext(connection) as captured:
            source = self.make_source('whole')

            def check(records, **envelope):
                return run_file_check(actor=self.admin, source_id=source.pk, file=json_file(records, **envelope))
            check(entries(20))
            check([entry(1, name='نام تازه', state='withdrawn'), *entries(21)[1:]])
            check(entries(20)[1:], total=19)
            removed = check(entries(20)[:0:-1], total=19)
            held = check([entry(number, maker='دیگر') for number in range(1, 21)])
            decide_held(actor=self.admin, check_id=held.pk, decision='release', reason=REASON)
            check([])
            run_api_check(source_id=self.api.pk, fetch=pages(entries(12)))
            for finding in SourceFinding.objects.all():
                review_finding(actor=self.admin, finding_id=finding.pk, decision='confirm', reason=REASON,
                               expected_review=0, expected_hash=finding.evidence_sha256)
        self.assertIn('removed', removed.findings.values_list('kind', flat=True))
        self.assertGreater(SourceFindingReview.objects.count(), 20)
        written = {match[1] for query in captured.captured_queries
                   if (match := re.match(r'(?:INSERT INTO|UPDATE|DELETE FROM|MERGE INTO|TRUNCATE) "?(\w+)', query['sql']))}
        own = {model._meta.db_table for model in SourceFinding._meta.apps.get_app_config('sources').get_models()
               if model.__module__ == 'sources.intelligence.models'}
        self.assertEqual(written, own)
        self.assertEqual(list(ProductPresentation.objects.values()), before)

    def test_one_writer_per_source_and_a_lost_lease_cannot_write(self):
        first = start_check(source_id=self.api.pk, methods=('api_json',))
        with self.assertRaises(CheckConflict):
            start_check(source_id=self.api.pk, methods=('api_json',))
        SourceCheck.objects.filter(pk=first.pk).update(heartbeat_at=timezone.now() - timedelta(hours=1))
        self.age(first, hours=2)
        second = start_check(source_id=self.api.pk, methods=('api_json',))
        self.assertNotEqual(second.pk, first.pk)
        with self.assertRaises(CheckConflict):
            stage_delivery(first, Delivery())
        first.refresh_from_db()
        self.assertEqual((first.state, first.failure_code), ('failed', 'interrupted'))

    def test_interrupted_check_is_closed_even_when_a_new_request_is_too_early(self):
        first = start_check(source_id=self.api.pk, methods=('api_json',))
        SourceCheck.objects.filter(pk=first.pk).update(heartbeat_at=timezone.now() - timedelta(minutes=20))
        with self.assertRaises(CheckConflict):
            start_check(source_id=self.api.pk, methods=('api_json',))
        first.refresh_from_db()
        self.assertEqual(first.failure_code, 'interrupted')

    def test_unexpected_error_closes_the_check_without_hiding_the_error(self):
        with self.assertRaises(RuntimeError):
            run_api_check(source_id=self.api.pk, fetch=mock.Mock(side_effect=RuntimeError))
        self.assertEqual(self.api.checks.get().failure_code, 'internal_error')

    def test_crash_while_comparing_leaves_no_partial_result(self):
        with (mock.patch('sources.intelligence.checks._save_findings', side_effect=[RuntimeError, None]),
              self.assertRaises(RuntimeError)):
            run_api_check(source_id=self.api.pk, fetch=pages(entries(4)))
        self.assertFalse(self.api.records.exists())
        self.age(self.api.checks.get(), hours=2)
        self.assertEqual(run_api_check(source_id=self.api.pk, fetch=pages(entries(4))).state, 'applied')
        self.assertEqual(self.api.findings.filter(kind='baseline').count(), 1)

    def test_command_refuses_to_run_outside_debug(self):
        with mock.patch('sources.intelligence.fetch.fetch_page', side_effect=AssertionError):
            with self.assertRaisesMessage(CommandError, 'Only synthetic development environments'):
                call_command('check_official_sources', '--apply', stdout=StringIO())
        self.assertFalse(SourceCheck.objects.exists())

    @override_settings(DEBUG=True)
    def test_command_lists_by_default_and_runs_only_due_sources(self):
        self.make_source('never-authorized', authorized=False, **API)
        out = StringIO()
        with mock.patch('sources.intelligence.fetch.fetch_page', side_effect=AssertionError):
            call_command('check_official_sources', stdout=out)
        self.assertIn('due_sources=1 (read-only', out.getvalue())
        self.assertFalse(SourceCheck.objects.exists())
        with mock.patch('sources.intelligence.fetch.fetch_page', side_effect=pages(entries(3))):
            call_command('check_official_sources', '--apply', stdout=out)
            call_command('check_official_sources', '--apply', stdout=out)
        self.assertEqual(SourceCheck.objects.get().state, 'applied')
        MonitoredSource.objects.filter(pk=self.api.pk).update(official_url='https://changed.example.test/')
        self.age(SourceCheck.objects.get(), days=30)
        with self.assertRaises(CommandError):
            call_command('check_official_sources', '--apply', stdout=out)
        self.assertEqual(SourceFinding.objects.filter(kind='access_blocked').count(), 1)

    def test_api_and_file_paths_are_not_interchangeable(self):
        with self.assertRaises(CheckConflict):
            run_file_check(actor=self.admin, source_id=self.api.pk, file=json_file(entries(3)))
        with self.assertRaises(CheckConflict):
            run_api_check(source_id=self.source.pk, fetch=pages(entries(3)))

    def test_review_is_append_only_and_closes_a_finding_without_touching_it(self):
        finding = run_api_check(source_id=self.api.pk, fetch=pages(entries(3))).findings.get()
        arguments = {'actor': self.admin, 'finding_id': finding.pk, 'reason': REASON,
                     'expected_hash': finding.evidence_sha256}
        first = review_finding(decision='confirm', expected_review=0, **arguments)
        self.assertIn(finding, open_findings())
        with self.assertRaises(FindingConflict):
            review_finding(decision='resolve', expected_review=0, **arguments)
        review_finding(decision='false_positive', expected_review=first.pk, **arguments)
        self.assertNotIn(finding, open_findings())
        self.assertEqual(finding.reviews.count(), 2)


class FetchTests(SimpleTestCase):
    """The adapter against a scripted connection; no test contacts a network."""

    def respond(self, status=200, body=b'[]', content_type='application/json', length=0, **headers):
        headers = {'Content-Type': content_type, **{key.replace('_', '-'): value for key, value in headers.items()}}
        chunks = iter([body, b''])
        response = SimpleNamespace(status=status, length=length, read1=lambda _size: next(chunks),
                                   getheader=lambda name, default=None: headers.get(name, default))
        connection = mock.Mock()
        connection.getresponse.return_value = response
        return connection

    def fetch(self, connection):
        with mock.patch.object(fetch, '_PinnedConnection', return_value=connection):
            return fetch.fetch_page('https://source.example.test/api', 'a b')

    def test_success_sends_no_credentials_and_encodes_the_cursor(self):
        connection = self.respond(body=b'[1]')
        self.assertEqual(self.fetch(connection), b'[1]')
        (method, target), options = connection.request.call_args
        self.assertEqual((method, target), ('GET', '/api?cursor=a+b'))
        self.assertFalse({'Authorization', 'Cookie'} & set(options['headers']))

    def test_responses_map_to_fixed_codes_and_only_transient_ones_may_be_repeated(self):
        for connection, code, retry in (
                (self.respond(401), 'access_denied', None), (self.respond(403), 'access_denied', None),
                (self.respond(302), 'redirect_refused', None), (self.respond(404), 'unexpected_response', None),
                (self.respond(content_type='text/html'), 'unexpected_content_type', None),
                (self.respond(429, Retry_After='120'), 'rate_limited', 120), (self.respond(503), 'source_error', 0),
                (self.respond(length=4), 'truncated_response', 0),
                (mock.Mock(request=mock.Mock(side_effect=TimeoutError)), 'timeout', 0),
                (mock.Mock(request=mock.Mock(side_effect=socket.gaierror)), 'connection_failed', 0),
                (mock.Mock(request=mock.Mock(side_effect=ssl.SSLCertVerificationError)), 'certificate_invalid', None)):
            with self.subTest(code=code), self.assertRaises(SourceUnavailable) as caught:
                self.fetch(connection)
            self.assertEqual((caught.exception.code, caught.exception.retry_after), (code, retry))

    def test_slow_headers_or_body_cannot_outlive_the_total_time_limit(self):
        for opening in (b'HTTP/1.1 200 OK\r\n', b'HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n\r\n'):
            with self.subTest(opening=opening):
                client, server = socket.socketpair()
                stop = threading.Event()

                def drip():
                    server.sendall(opening)
                    for _line in range(80):  # Each wait is far below the per-read timeout; the end is bounded.
                        if stop.wait(0.05):
                            return
                        try:
                            server.sendall(b'X-Slow: 1\r\n')
                        except OSError:
                            return
                    server.shutdown(socket.SHUT_WR)
                sender = threading.Thread(target=drip, daemon=True)
                sender.start()

                def connect(pinned):
                    pinned.sock = client
                started = time.monotonic()
                try:
                    with (mock.patch.object(fetch._PinnedConnection, 'connect', connect),
                          mock.patch.object(fetch, 'TOTAL_SECONDS', 0.3), self.assertRaises(SourceUnavailable) as caught):
                        fetch.fetch_page('https://source.example.test/api')
                finally:
                    elapsed = time.monotonic() - started
                    stop.set()
                    sender.join()
                    client.close()
                    server.close()
                self.assertEqual((caught.exception.code, caught.exception.retry_after), ('timeout', 0))
                self.assertLess(elapsed, 3)

    def test_oversized_body_is_refused(self):
        with mock.patch.object(fetch, 'MAX_FILE_BYTES', 3), self.assertRaises(SourceUnavailable) as caught:
            self.fetch(self.respond(body=b'1234'))
        self.assertEqual(caught.exception.code, 'file_too_large')

    def test_names_resolving_to_internal_addresses_are_refused(self):
        for address in ('127.0.0.1', '10.0.0.5', '169.254.169.254', '::1', 'fd00::1'):
            found = [(socket.AF_INET, None, None, '', ('8.8.8.8', 443)), (socket.AF_INET, None, None, '', (address, 443))]
            with (self.subTest(address=address), mock.patch.object(fetch.socket, 'getaddrinfo', return_value=found),
                  self.assertRaises(SourceUnavailable)):
                fetch._public_address('source.example.test', 443)

    def test_retry_is_bounded_backs_off_and_skips_permanent_failures(self):
        sleeps = []
        with mock.patch.object(fetch, 'fetch_page', side_effect=[SourceUnavailable('timeout', 0),
                                                                 SourceUnavailable('timeout', 7), b'[]']):
            self.assertEqual(fetch.fetch_with_retry('https://x.example.test/', sleep=sleeps.append), b'[]')
        self.assertTrue(1 <= sleeps[0] <= 2)
        self.assertEqual(sleeps[1], 7)
        for error, calls in ((SourceUnavailable('timeout', 0), fetch.TRIES), (SourceUnavailable('access_denied'), 1),
                             (SourceUnavailable('rate_limited', 3600), 1)):
            with (mock.patch.object(fetch, 'fetch_page', side_effect=error) as page,
                  self.assertRaises(SourceUnavailable)):
                fetch.fetch_with_retry('https://x.example.test/', sleep=lambda _seconds: None)
            self.assertEqual(page.call_count, calls)

    def test_retry_after_accepts_dates_and_ignores_nonsense(self):
        self.assertEqual(fetch._retry_after('Wed, 21 Oct 2015 07:28:00 GMT'), 0)
        self.assertEqual(fetch._retry_after('soon'), 0)
        self.assertEqual(fetch._retry_after('9' * 12), fetch.RETRY_AFTER_CAP)

    @staticmethod
    def _resolved(*addresses):
        return [(socket.AF_INET, None, None, '', (address, 443)) for address in addresses]

    def test_unusable_resolutions_are_refused_not_raised(self):
        # Empty, unparseable, CGNAT and IPv4-mapped private addresses all fail closed.
        for found in ([], self._resolved('not-an-address'), self._resolved('100.64.0.1'),
                       self._resolved('93.184.216.34', '::ffff:127.0.0.1'), self._resolved('::ffff:10.0.0.1')):
            with (self.subTest(found=found), mock.patch.object(fetch.socket, 'getaddrinfo', return_value=found),
                  self.assertRaises(SourceUnavailable) as caught):
                fetch._public_address('source.example.test', 443)
            self.assertEqual(caught.exception.code, 'address_not_public')

    def test_a_name_that_turns_internal_between_connections_is_refused(self):
        # Each connection re-resolves and re-validates; a second answer that points
        # inside cannot ride on the first, public answer.
        answers = [self._resolved('93.184.216.34'), self._resolved('127.0.0.1')]
        with mock.patch.object(fetch.socket, 'getaddrinfo', side_effect=answers):
            self.assertEqual(fetch._public_address('source.example.test', 443), '93.184.216.34')
            with self.assertRaises(SourceUnavailable) as caught:
                fetch._public_address('source.example.test', 443)
        self.assertEqual(caught.exception.code, 'address_not_public')

    def test_every_redirect_status_is_refused_and_never_repeated(self):
        for status in (301, 302, 303, 307, 308):
            with (self.subTest(status=status), self.assertRaises(SourceUnavailable) as caught):
                self.fetch(self.respond(status))
            self.assertEqual((caught.exception.code, caught.exception.retry_after), ('redirect_refused', None))
        with mock.patch.object(fetch, 'fetch_page', side_effect=SourceUnavailable('redirect_refused')) as page, \
                self.assertRaises(SourceUnavailable):
            fetch.fetch_with_retry('https://x.example.test/', sleep=lambda _seconds: None)
        self.assertEqual(page.call_count, 1)

    def test_permanent_read_failures_are_not_retried(self):
        for code in ('address_not_public', 'certificate_invalid', 'unexpected_content_type'):
            with (self.subTest(code=code),
                  mock.patch.object(fetch, 'fetch_page', side_effect=SourceUnavailable(code)) as page,
                  self.assertRaises(SourceUnavailable)):
                fetch.fetch_with_retry('https://x.example.test/', sleep=lambda _seconds: None)
            self.assertEqual(page.call_count, 1)
