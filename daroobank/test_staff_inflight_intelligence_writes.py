"""Selected in-flight source-intelligence write boundaries; not global revocation."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Event
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import close_old_connections
from django.test import Client, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from sources.intelligence import checks, findings, registry
from sources.intelligence.models import (MonitoredSource, SourceAuthorization, SourceCheck, SourceFindingReview,
                                         SourceRegistryChange)
from sources.intelligence.runner import run_file_check
from sources.test_intelligence_support import REASON, IntelligenceFixture, entries, entry, json_file


@override_settings(STAFF_PORTAL_ENABLED=True,
                   AUTHENTICATION_BACKENDS=['django.contrib.auth.backends.ModelBackend'],
                   SESSION_ENGINE='django.contrib.sessions.backends.db')
class StaffInflightIntelligenceWriteTests(IntelligenceFixture, TransactionTestCase):
    def setUp(self):
        super().setUp()
        self.client = Client(enforce_csrf_checks=True)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse('staff_intelligence_source_create')).status_code, 200)

    def _paused_post(self, path, payload, module, change_account):
        """Park the write just before its locked account recheck."""
        ready, resume, original = Event(), Event(), module.recheck_actor

        def paused(*args, **kwargs):
            ready.set()
            if not resume.wait(10):
                raise TimeoutError('Synthetic in-flight intelligence write did not resume')
            return original(*args, **kwargs)

        def post_write():
            close_old_connections()
            try:
                return self.client.post(path, payload, HTTP_X_CSRFTOKEN=self.client.cookies['csrftoken'].value)
            finally:
                close_old_connections()

        with patch.object(module, 'recheck_actor', side_effect=paused):
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(post_write)
                try:
                    self.assertTrue(ready.wait(10), 'Synthetic intelligence write did not reach its recheck')
                    change_account()
                finally:
                    resume.set()
                return future.result(timeout=20)

    def invalidate_and_reactivate(self):
        current = get_user_model().objects.get(pk=self.admin.pk)
        current.is_active = False
        current.set_unusable_password()
        current.save(update_fields=['is_active', 'password'])
        get_user_model().objects.filter(pk=self.admin.pk).update(is_active=True)

    def disable_then_reactivate(self):
        get_user_model().objects.filter(pk=self.admin.pk).update(is_active=False)
        get_user_model().objects.filter(pk=self.admin.pk).update(is_active=True)

    def config_payload(self, **changes):
        return {'name': 'منبع هم‌زمان', 'authority': 'مرجع ساختگی', 'official_url': 'https://inflight.example.test/',
                'access_method': 'undetermined', 'coverage': 'full_snapshot', 'interval_hours': '24', 'enabled': 'on',
                'reason': REASON, **changes}

    def assert_denied_then_allowed(self, path, payload, module, rows):
        """A credential change before the recheck denies; toggled flags alone still allow."""
        self.assertEqual(self.client.post(path, payload()).status_code, 403)  # CSRF negative control
        before = rows().count()
        self.assertEqual(self._paused_post(path, payload(), module, self.invalidate_and_reactivate).status_code, 403)
        self.assertEqual(rows().count(), before)
        self.client.force_login(get_user_model().objects.get(pk=self.admin.pk))
        self.client.get(reverse('staff_intelligence_source_create'))
        self.assertEqual(self._paused_post(path, payload(), module, self.disable_then_reactivate).status_code, 302)
        self.assertEqual(rows().count(), before + 1)

    def test_register_and_configure(self):
        self.assert_denied_then_allowed(reverse('staff_intelligence_source_create'),
                                        lambda: self.config_payload(code='inflight'), registry,
                                        MonitoredSource.objects.all)
        source = MonitoredSource.objects.get(code='inflight')
        self.assert_denied_then_allowed(
            reverse('staff_intelligence_source_edit', args=[source.pk]),
            lambda: self.config_payload(interval_hours='48', expected_version='1'), registry,
            lambda: SourceRegistryChange.objects.filter(action='configured'))

    def test_authorize(self):
        source = self.make_source('inflight-authorize', authorized=False)
        today = timezone.localdate()
        self.assert_denied_then_allowed(
            reverse('staff_intelligence_source_authorize', args=[source.pk]),
            lambda: {'decision': 'authorize', 'claim_id': self.claim.pk, 'starts_on': today.isoformat(),
                     'expires_on': (today + timedelta(days=30)).isoformat(), 'min_interval_minutes': '60',
                     'reason': REASON, 'attestation': 'on', 'expected_authorization': '0', 'expected_version': '1'},
            registry, lambda: SourceAuthorization.objects.filter(source=source))

    def test_file_check(self):
        self.assert_denied_then_allowed(
            reverse('staff_intelligence_source_check', args=[self.source.pk]),
            lambda: {'file': SimpleUploadedFile('synthetic.json', json_file(entries(3)).getvalue()),
                     'rights_attested': 'on'}, checks, SourceCheck.objects.all)

    def test_hold_decision(self):
        run_file_check(actor=self.admin, source_id=self.source.pk, file=json_file(entries(10)))
        held = run_file_check(actor=self.admin, source_id=self.source.pk,
                              file=json_file([entry(number, maker='دیگر') for number in range(1, 11)]))
        self.assertEqual(held.state, 'held')
        self.assert_denied_then_allowed(
            reverse('staff_intelligence_check_decide', args=[held.pk]),
            lambda: {'decision': 'discard', 'reason': REASON}, checks,
            lambda: SourceRegistryChange.objects.filter(action='hold_discarded'))

    def test_finding_review(self):
        finding = run_file_check(actor=self.admin, source_id=self.source.pk, file=json_file(entries(3))).findings.get()
        self.assert_denied_then_allowed(
            reverse('staff_intelligence_finding_review', args=[finding.pk]),
            lambda: {'decision': 'resolve', 'reason': REASON, 'expected_review': '0',
                     'expected_hash': finding.evidence_sha256}, findings, SourceFindingReview.objects.all)
