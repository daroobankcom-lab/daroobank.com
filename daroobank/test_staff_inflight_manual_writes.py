"""Selected in-flight manual catalog write boundaries; not global revocation."""
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import close_old_connections
from django.test import Client, TransactionTestCase, override_settings
from django.urls import reverse

from catalog.intake import require_staff
from catalog.models import PresentationRevision, ProductPresentation
from catalog.test_manual_entry import DATA, REASON, make_user

PERMS = ('view_productpresentation', 'add_productpresentation', 'change_productpresentation')


def form_payload(**overrides):
    payload = {key: ('' if value is None else str(value)) for key, value in DATA.items()}
    payload.update({'reason': REASON, 'synonyms': '', 'package_quantity': '20'})
    payload.update(overrides)
    return payload


@override_settings(STAFF_PORTAL_ENABLED=True,
                   AUTHENTICATION_BACKENDS=['django.contrib.auth.backends.ModelBackend'],
                   SESSION_ENGINE='django.contrib.sessions.backends.db')
class StaffInflightManualWriteTests(TransactionTestCase):
    def setUp(self):
        self.owner = make_user('synthetic-inflight-manual-owner', *PERMS)

    def client_for(self, account):
        client = Client(enforce_csrf_checks=True)
        client.force_login(account)
        client.get(reverse('staff_catalog_manual_list'))  # obtain the CSRF cookie
        return client

    def token(self, client):
        return client.cookies['csrftoken'].value

    def _paused_post(self, client, path, payload, change_account, unchanged):
        """Park one CSRF-valid manual-entry POST at its service entry."""
        ready, resume = Event(), Event()

        def paused(*args, **kwargs):
            # The view's own permission checks have already passed.
            ready.set()
            if not resume.wait(10):
                raise TimeoutError('Synthetic in-flight manual write did not resume')
            return require_staff(*args, **kwargs)

        def post_write():
            close_old_connections()
            try:
                return client.post(path, payload, HTTP_X_CSRFTOKEN=self.token(client))
            finally:
                close_old_connections()

        # The view imports require_catalog_staff by name, so this patch only
        # parks the service entry, after view checks and before the recheck.
        with patch('catalog.manual_entry.require_staff', side_effect=paused):
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(post_write)
                try:
                    self.assertTrue(ready.wait(10), 'Synthetic manual write did not reach its service entry')
                    change_account()
                    for model, count in unchanged:
                        self.assertEqual(model.objects.count(), count)
                finally:
                    resume.set()
                return future.result(timeout=20)

    def invalidate_and_reactivate(self, account):
        def change():
            current = get_user_model().objects.get(pk=account.pk)
            current.is_active = False
            current.set_unusable_password()
            current.save(update_fields=['is_active', 'password'])
            get_user_model().objects.filter(pk=account.pk).update(is_active=True)
        return change

    def test_create_denied_after_password_invalidation(self):
        client = self.client_for(self.owner)
        response = self._paused_post(
            client, reverse('staff_catalog_manual_create'), form_payload(),
            self.invalidate_and_reactivate(self.owner),
            [(ProductPresentation, 0), (PresentationRevision, 0)])
        self.assertIn(response.status_code, (302, 403))
        self.assertEqual(ProductPresentation.objects.count(), 0)

    def test_edit_denied_after_password_invalidation(self):
        from catalog.manual_entry import create_presentation
        item = create_presentation(actor=self.owner, data=DATA, reason=REASON)
        client = self.client_for(self.owner)
        response = self._paused_post(
            client, reverse('staff_catalog_manual_edit', kwargs={'pk': item.pk}),
            form_payload(strength='250 mg'),
            self.invalidate_and_reactivate(self.owner),
            [(PresentationRevision, 1)])
        self.assertIn(response.status_code, (302, 403))
        item.refresh_from_db()
        self.assertEqual(item.strength, DATA['strength'])

    def test_import_confirm_denied_after_password_invalidation(self):
        client = self.client_for(self.owner)
        session = client.session
        session['manual_csv_preview'] = {
            'rows': [{'source_record_id': '1', 'name_fa': 'داروی آزمایشی', 'name_en': '',
                      'manufacturer': 'سازنده فرضی', 'strength': '10 mg', 'dosage_form': 'قرص',
                      'package_description': 'بسته ۱۰ عددی', 'irc': ''}],
            'source_name': 'فایل مدیر', 'source_url': 'https://example.org/manual', 'reason': 'ورود کمکی'}
        session.save()
        response = self._paused_post(
            client, reverse('staff_catalog_manual_import'), {'action': 'confirm'},
            self.invalidate_and_reactivate(self.owner),
            [(ProductPresentation, 0)])
        self.assertIn(response.status_code, (302, 403))
        self.assertEqual(ProductPresentation.objects.count(), 0)
