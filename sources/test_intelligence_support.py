"""Synthetic builders shared by the source-intelligence tests; no real source data."""
import io
import json
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.utils import timezone

from .intelligence.registry import configure_source, decide_authorization, latest_authorization, register_source
from .services import record_claim, review_claim

URL = 'https://source.example.test/list'
REASON = 'تصمیم آزمایشی با داده ساختگی'
FIELD_MAP = {'record_id': 'id', 'irc': 'irc', 'name_fa': 'name', 'manufacturer': 'maker', 'dosage_form': 'form',
             'strength': 'strength', 'package': 'pack', 'status': 'state'}
STATUS_MAP = {'active': 'active', 'suspended': 'suspended', 'withdrawn': 'withdrawn'}
PERMISSIONS = ('view_sourceintelligence', 'manage_sourceintelligence', 'authorize_sourceintelligence',
               'run_sourceintelligence', 'review_sourceintelligence')


def staff(username, *codenames):
    user = get_user_model().objects.create_user(username, password='synthetic-pass-1', is_staff=True)
    user.user_permissions.set(Permission.objects.filter(content_type__app_label='sources', codename__in=codenames))
    return get_user_model().objects.get(pk=user.pk)


def config(**changes):
    return {'name': 'منبع ساختگی', 'authority': 'مرجع ساختگی', 'official_url': URL, 'access_method': 'file_json',
            'endpoint_url': '', 'coverage': 'full_snapshot', 'field_map': dict(FIELD_MAP),
            'status_map': dict(STATUS_MAP), 'restrictions': '', 'interval_hours': 168, 'enabled': True, **changes}


def reviewed_claim(recorder, reviewer, **changes):
    claim, _created = record_claim(actor=recorder, data={
        'source_name': 'منبع ساختگی', 'source_url': URL, 'owner': 'مالک ساختگی',
        'evidence_url': 'https://source.example.test/permission', 'evidence_note': '', 'claims_collection': True,
        'claims_storage': True, 'claims_publication': False, 'starts_on': None, 'expires_on': None, **changes})
    review_claim(actor=reviewer, claim_id=claim.pk, decision='further_review', reason=REASON, expected_review=0,
                 expected_hash=claim.payload_sha256)
    return claim


class IntelligenceFixture:
    """People, one authorized source and helpers to deliver synthetic rows to it."""

    def setUp(self):
        super().setUp()
        self.recorder = staff('recorder', 'view_sourceclaim', 'add_sourceclaim')
        self.claim_reviewer = staff('claim-reviewer', 'view_sourceclaim', 'review_sourceclaim')
        self.admin = staff('intelligence-admin', *PERMISSIONS)
        self.claim = reviewed_claim(self.recorder, self.claim_reviewer)
        self.source = self.make_source('synthetic')

    def make_source(self, code, *, authorized=True, **changes):
        source = register_source(actor=self.admin, code=code, data=config(**changes), reason=REASON)
        if authorized:
            self.authorize(source)
        return source

    def authorize(self, source, **changes):
        source.refresh_from_db()
        latest = latest_authorization(source)
        today = timezone.localdate()
        return decide_authorization(**{
            'actor': self.admin, 'source_id': source.pk, 'claim_id': self.claim.pk, 'decision': 'authorize',
            'reason': REASON, 'starts_on': today, 'expires_on': today + timedelta(days=90),
            'min_interval_minutes': 60, 'expected_authorization': latest.pk if latest else 0,
            'expected_version': source.config_version, **changes})

    def reconfigure(self, source, **changes):
        source.refresh_from_db()
        current = {key: getattr(source, key) for key in config()}
        return configure_source(actor=self.admin, source_id=source.pk, data={**current, **changes}, reason=REASON,
                                expected_version=source.config_version)


def entry(number, **changes):
    return {'id': f'R-{number}', 'irc': f'{number:016d}', 'name': f'داروی ساختگی {number}', 'maker': 'سازنده الف',
            'form': 'قرص', 'strength': '10 mg', 'pack': '30', 'state': 'active', **changes}


def entries(count):
    return [entry(number) for number in range(1, count + 1)]


def json_file(records, **envelope):
    return io.BytesIO(json.dumps({'records': records, **envelope} if envelope else records,
                                 ensure_ascii=False).encode())
