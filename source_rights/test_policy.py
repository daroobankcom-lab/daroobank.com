"""Tests for default-deny source authorization.

Every grant below is a SYNTHETIC TEST FIXTURE. None of them records a real legal
right, a real decision or a real source. The registry tests assert that no real
source is authorized.
"""
import json
import socket
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from . import registry
from .guard import SourceNotAuthorized, guarded_fetch, require_use
from .policy import ACTIONS, USE_CASES, Grant, authorized_for_any_use, decide

SYNTHETIC_HASH = 'a' * 64
TODAY = date(2027, 1, 10)


def _sources():
    return registry.load()


def _synthetic_grant(source_id, **overrides):
    values = dict(
        source_id=source_id, decision='allow', actions={'display'},
        use_cases={'internal_price_reference'}, starts_on=date(2027, 1, 1),
        expires_on=date(2027, 12, 31), decided_by='SYNTHETIC-TEST-OWNER',
        authority='owner', decision_ref='SYNTHETIC-DEC-0001', evidence_sha256=SYNTHETIC_HASH,
        legal_review_ref='SYNTHETIC-LEGAL-0001', attribution_text='SYNTHETIC attribution',
    )
    values.update(overrides)
    return Grant(**values)


class RegistryTests(unittest.TestCase):
    def test_registry_loads_the_seven_researched_sources(self):
        loaded = _sources()
        self.assertEqual(
            sorted(loaded),
            ['dailymed', 'iran-fda-nfi', 'medscape', 'nhs-medicines-a-z', 'payam-daroosaz', 'rxnorm', 'ttac'],
        )

    def test_no_registry_entry_carries_an_approval_or_grant_field(self):
        for source in _sources().values():
            self.assertEqual(source.legal_basis, 'none_recorded', source.id)
            self.assertEqual(source.collection_method_documented, 'none', source.id)
            self.assertIsNone(source.evidence['snapshot_sha256'], source.id)
            self.assertIsNone(source.evidence['clause'], source.id)

    def test_every_source_is_denied_every_action_and_use_case_without_a_grant(self):
        for source in _sources().values():
            for action in ACTIONS:
                for use_case in USE_CASES:
                    decision = decide(source, [], action, use_case, TODAY)
                    self.assertFalse(decision.allowed, (source.id, action, use_case))
                    self.assertEqual(decision.reason, 'no_grant_recorded')

    def test_technical_reachability_is_not_authority(self):
        source = _sources()['payam-daroosaz']
        self.assertEqual(source.technical_status, 'observed_reachable')
        self.assertFalse(authorized_for_any_use(source, [], TODAY))

    def test_registry_refuses_an_approval_key(self):
        self._assert_registry_rejected(lambda entry: entry.update({'approved': True}))

    def test_registry_refuses_a_robots_permission_key(self):
        self._assert_registry_rejected(lambda entry: entry.update({'robots_allows_collection': True}))

    def test_registry_refuses_an_unknown_role(self):
        self._assert_registry_rejected(lambda entry: entry.update({'planned_role': 'auto_ingest'}))

    def test_registry_refuses_a_source_with_no_open_question_listed(self):
        self._assert_registry_rejected(lambda entry: entry.update({'unresolved_questions': []}))

    def _assert_registry_rejected(self, mutate):
        data = json.loads(registry.REGISTRY_PATH.read_text(encoding='utf-8'))
        mutate(data['sources'][0])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'registry.json'
            path.write_text(json.dumps(data), encoding='utf-8')
            with self.assertRaises(ValueError):
                registry.load(path)


class DefaultDenyTests(unittest.TestCase):
    def setUp(self):
        self.source = _sources()['ttac']

    def test_grant_permits_only_its_named_action(self):
        grants = [_synthetic_grant(self.source.id)]
        self.assertTrue(decide(self.source, grants, 'display', 'internal_price_reference', TODAY).allowed)
        self.assertEqual(decide(self.source, grants, 'collect', 'internal_price_reference', TODAY).reason,
                         'action_not_granted')
        self.assertEqual(decide(self.source, grants, 'redistribute', 'internal_price_reference', TODAY).reason,
                         'action_not_granted')

    def test_grant_permits_only_its_named_use_case(self):
        grants = [_synthetic_grant(self.source.id)]
        self.assertEqual(decide(self.source, grants, 'display', 'public_price_display', TODAY).reason,
                         'use_case_not_granted')

    def test_grant_does_not_leak_to_another_source(self):
        grants = [_synthetic_grant('dailymed')]
        self.assertFalse(decide(self.source, grants, 'display', 'internal_price_reference', TODAY).allowed)

    def test_expired_grant_is_refused_on_the_day_after_expiry(self):
        grants = [_synthetic_grant(self.source.id, expires_on=date(2027, 1, 9))]
        self.assertEqual(decide(self.source, grants, 'display', 'internal_price_reference', TODAY).reason,
                         'authorization_expired')

    def test_grant_not_yet_started_is_refused(self):
        grants = [_synthetic_grant(self.source.id, starts_on=date(2027, 2, 1))]
        self.assertEqual(decide(self.source, grants, 'display', 'internal_price_reference', TODAY).reason,
                         'authorization_not_started')

    def test_later_withdrawal_disables_an_earlier_allowance(self):
        grants = [
            _synthetic_grant(self.source.id),
            _synthetic_grant(self.source.id, decision='withdraw', actions=set(), use_cases=set(),
                             decision_ref='SYNTHETIC-DEC-0002'),
        ]
        self.assertEqual(decide(self.source, grants, 'display', 'internal_price_reference', TODAY).reason,
                         'authorization_withdrawn')

    def test_withdrawal_of_one_action_does_not_touch_another(self):
        grants = [
            _synthetic_grant(self.source.id, actions={'display', 'store'}),
            _synthetic_grant(self.source.id, decision='withdraw', actions={'store'}, use_cases=set(),
                             decision_ref='SYNTHETIC-DEC-0002'),
        ]
        self.assertTrue(decide(self.source, grants, 'display', 'internal_price_reference', TODAY).allowed)
        self.assertEqual(decide(self.source, grants, 'store', 'internal_price_reference', TODAY).reason,
                         'authorization_withdrawn')

    def test_legal_review_must_be_recorded_when_the_source_requires_it(self):
        grants = [_synthetic_grant(self.source.id, legal_review_ref='')]
        self.assertEqual(decide(self.source, grants, 'display', 'internal_price_reference', TODAY).reason,
                         'legal_review_not_recorded')

    def test_attribution_text_is_required_when_the_source_requires_it(self):
        grants = [_synthetic_grant(self.source.id, attribution_text='')]
        self.assertEqual(decide(self.source, grants, 'display', 'internal_price_reference', TODAY).reason,
                         'attribution_text_missing')

    def test_attribution_alone_grants_nothing(self):
        self.assertFalse(decide(self.source, [], 'display', 'internal_price_reference', TODAY).allowed)

    def test_informal_statement_is_not_a_decision(self):
        for overrides, reason in [
            (dict(authority='chat_message'), 'decision_authority_not_documented'),
            (dict(decided_by=''), 'decision_has_no_named_decider'),
            (dict(decision_ref=''), 'decision_has_no_written_reference'),
            (dict(evidence_sha256='not-a-hash'), 'evidence_hash_missing_or_invalid'),
            (dict(expires_on=None), 'validity_window_missing'),
            (dict(starts_on=date(2027, 12, 31), expires_on=date(2027, 1, 1)), 'validity_window_inverted'),
            (dict(actions={'teleport'}), 'unknown_action_in_grant'),
            (dict(use_cases={'anything_goes'}), 'unknown_use_case_in_grant'),
        ]:
            with self.subTest(overrides=overrides):
                grants = [_synthetic_grant(self.source.id, **overrides)]
                self.assertEqual(decide(self.source, grants, 'display', 'internal_price_reference', TODAY).reason,
                                 reason)

    def test_unknown_action_or_use_case_is_refused(self):
        self.assertEqual(decide(self.source, [], 'teleport', 'internal_price_reference', TODAY).reason,
                         'unknown_action')
        self.assertEqual(decide(self.source, [], 'display', 'anything', TODAY).reason, 'unknown_use_case')


class RevocationAndIdentityTests(unittest.TestCase):
    def setUp(self):
        self.source = _sources()['ttac']

    def test_unattributed_withdrawal_cannot_silently_change_a_valid_grant(self):
        grants = [
            _synthetic_grant(self.source.id),
            _synthetic_grant(self.source.id, decision='withdraw', actions=set(), use_cases=set(),
                             decided_by='', decision_ref='SYNTHETIC-DEC-0003'),
        ]
        decision = decide(self.source, grants, 'display', 'internal_price_reference', TODAY)
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.reason, 'decision_has_no_named_decider')

    def test_withdrawal_from_an_undocumented_authority_is_refused(self):
        grants = [
            _synthetic_grant(self.source.id),
            _synthetic_grant(self.source.id, decision='withdraw', actions=set(), use_cases=set(),
                             authority='chat_message', decision_ref='SYNTHETIC-DEC-0004'),
        ]
        self.assertEqual(decide(self.source, grants, 'display', 'internal_price_reference', TODAY).reason,
                         'decision_authority_not_documented')

    def test_a_grant_naming_another_source_is_refused_even_if_filed_under_this_one(self):
        grants = [_synthetic_grant('dailymed')]
        self.assertFalse(decide(self.source, grants, 'display', 'internal_price_reference', TODAY).allowed)

    def test_grant_history_is_read_not_rewritten(self):
        allow = _synthetic_grant(self.source.id)
        withdraw = _synthetic_grant(self.source.id, decision='withdraw', actions=set(), use_cases=set(),
                                    decision_ref='SYNTHETIC-DEC-0002')
        grants = [allow, withdraw]
        decide(self.source, grants, 'display', 'internal_price_reference', TODAY)
        self.assertEqual(grants, [allow, withdraw])
        self.assertTrue(decide(self.source, grants[:1], 'display', 'internal_price_reference', TODAY).allowed)


class RegistryValueTests(unittest.TestCase):
    def _mutate(self, mutate):
        data = json.loads(registry.REGISTRY_PATH.read_text(encoding='utf-8'))
        mutate(data['sources'][0])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'registry.json'
            path.write_text(json.dumps(data), encoding='utf-8')
            with self.assertRaises(ValueError):
                registry.load(path)

    def test_plain_http_url_is_refused(self):
        self._mutate(lambda e: e.update({'official_url': 'http://irc.fda.gov.ir/nfi'}))

    def test_url_with_credentials_is_refused(self):
        self._mutate(lambda e: e.update({'official_url': 'https://user:secret@irc.fda.gov.ir/nfi'}))

    def test_terms_url_must_be_null_or_https(self):
        self._mutate(lambda e: e.update({'terms_url': 'javascript:alert(1)'}))

    def test_data_categories_must_be_text_list(self):
        self._mutate(lambda e: e.update({'data_categories': 'prices'}))

    def test_slug_identifier_is_enforced(self):
        self._mutate(lambda e: e.update({'id': 'Bad ID'}))

    def test_clause_cannot_be_recorded_without_a_hash_path(self):
        self._mutate(lambda e: e['evidence'].update({'clause': 'Section 4 says anything'}))


class PointOfUseTests(unittest.TestCase):
    def test_guarded_fetch_refuses_without_calling_the_transport(self):
        source = _sources()['iran-fda-nfi']
        transport = mock.Mock(name='transport')
        with self.assertRaises(SourceNotAuthorized) as caught:
            guarded_fetch(source, [], 'internal_reference_research', 'https://irc.fda.gov.ir/nfi', transport,
                          today=TODAY)
        self.assertEqual(caught.exception.reason, 'no_grant_recorded')
        transport.assert_not_called()

    def test_guarded_fetch_refuses_when_only_display_is_granted(self):
        source = _sources()['iran-fda-nfi']
        grants = [_synthetic_grant(source.id, actions={'display'}, use_cases={'internal_reference_research'})]
        transport = mock.Mock(name='transport')
        with self.assertRaises(SourceNotAuthorized):
            guarded_fetch(source, grants, 'internal_reference_research', 'x', transport, today=TODAY)
        transport.assert_not_called()

    def test_recheck_at_point_of_use_stops_the_next_request_after_expiry(self):
        source = _sources()['iran-fda-nfi']
        grants = [_synthetic_grant(source.id, actions={'collect'}, use_cases={'internal_reference_research'},
                                   expires_on=date(2027, 1, 10))]
        transport = mock.Mock(name='transport', return_value='ok')
        self.assertEqual(guarded_fetch(source, grants, 'internal_reference_research', 'x', transport,
                                       today=date(2027, 1, 10)), 'ok')
        with self.assertRaises(SourceNotAuthorized) as caught:
            guarded_fetch(source, grants, 'internal_reference_research', 'x', transport, today=date(2027, 1, 11))
        self.assertEqual(caught.exception.reason, 'authorization_expired')
        self.assertEqual(transport.call_count, 1)

    def test_require_use_reads_the_clock_when_no_day_is_given(self):
        source = _sources()['iran-fda-nfi']
        with self.assertRaises(SourceNotAuthorized):
            require_use(source, [], 'collect', 'internal_reference_research')

    def test_denial_paths_open_no_network_socket(self):
        source = _sources()['ttac']
        with mock.patch.object(socket, 'socket', side_effect=AssertionError('network used')):
            for action in ACTIONS:
                for use_case in USE_CASES:
                    with self.assertRaises(SourceNotAuthorized):
                        require_use(source, [], action, use_case, today=TODAY)


if __name__ == '__main__':
    unittest.main()
