"""The demo build: only a demo database is filled, and it is always labelled as one."""
import os
import subprocess
import sys
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase, override_settings

from catalog.models import ProductPresentation
from clinical.models import ClinicalDraft
from daroobank.configuration import is_demo_name
from daroobank.demo_data import PRODUCTS
from pricing.models import PriceCandidate, PriceObservation

ROOT = Path(__file__).resolve().parent.parent
BANNER = 'class="demo-banner"'
DEMO = {'DEBUG': True, 'DEMO_DATA_ENABLED': True, 'DEMO_DATABASE': True}
PAGES = ('/', '/about/', '/search/', '/prices/', '/staff/login/')


def seed():
    output = StringIO()
    # The throwaway test database has its own name; only the name check is replaced.
    with patch('daroobank.demo_data.is_demo_name', return_value=True):
        call_command('seed_demo_data', stdout=output)
    return output.getvalue()


class DemoSeedTests(TestCase):
    def assertRefused(self, message, run=seed):
        with self.assertRaisesMessage(CommandError, message):
            run()
        self.assertFalse(ProductPresentation.objects.filter(irc__startswith='DEMO-').exists())

    @override_settings(**DEMO)
    def test_products_are_added_once_without_price_clinical_text_or_account(self):
        self.assertIn(f'Added {PRODUCTS}', seed())
        self.assertIn('nothing was changed', seed())
        self.assertEqual(ProductPresentation.objects.count(), PRODUCTS)
        for model in (PriceCandidate, PriceObservation, ClinicalDraft, get_user_model()):
            self.assertFalse(model.objects.exists(), model.__name__)
        for item in ProductPresentation.objects.all():
            self.assertIn('ساختگی', item.name_fa)
            self.assertIn('ساختگی', item.source_name)
            self.assertTrue(item.source_url.startswith('https://demo.example/'))

    def test_each_guard_refuses_on_its_own(self):
        for name, message in (('DEBUG', 'DAROOBANK_DEBUG'), ('DEMO_DATA_ENABLED', 'DAROOBANK_DEMO_DATA=1'),
                              ('DEMO_DATABASE', '_demo')):
            with self.subTest(guard=name), override_settings(**{**DEMO, name: False}):
                self.assertRefused(message)

    @override_settings(**DEMO)
    def test_the_connected_database_name_is_checked_too(self):
        self.assertRefused('_demo', run=lambda: call_command('seed_demo_data'))

    @override_settings(**DEMO)
    def test_a_database_with_an_account_or_a_record_is_left_alone(self):
        owner = get_user_model().objects.create_user('owner')
        self.assertRefused('already holds other records')
        owner.delete()
        ProductPresentation.objects.create(name_fa='x', manufacturer='m', strength='s', dosage_form='d',
                                           package_description='p', source_name='n', source_url='https://example.org/')
        self.assertRefused('already holds other records')


class DemoLabelTests(TestCase):
    def test_only_a_demo_database_is_labelled(self):
        for demo in (True, False):
            with override_settings(DEMO_DATABASE=demo, STAFF_PORTAL_ENABLED=True):
                for url in PAGES:
                    with self.subTest(url=url, demo=demo):
                        self.assertEqual(BANNER in self.client.get(url).content.decode(), demo)

    @override_settings(DEMO_DATABASE=True)
    def test_the_sample_price_is_marked_unverified_and_the_denial_beside_it_is_gone(self):
        page = self.client.get('/prices/').content.decode()
        self.assertIn('مبلغ ساختگی، تأییدنشده', page)
        self.assertNotIn('هیچ قیمت تأییدنشده یا ساختگی نمایش داده نمی‌شود', page)

    def test_a_real_database_never_shows_the_sample_price(self):
        page = self.client.get('/prices/').content.decode()
        self.assertNotIn('demo-price-sample', page)
        self.assertIn('هیچ قیمت تأییدنشده یا ساختگی نمایش داده نمی‌شود', page)


class DemoSettingsTests(SimpleTestCase):
    def test_the_name_must_end_in_demo(self):
        self.assertTrue(is_demo_name('daroobank_demo'))
        for name in ('daroobank', 'daroobank_dev', 'demo', 'daroobank_demo_old'):
            self.assertFalse(is_demo_name(name), name)

    def test_a_demo_database_cannot_be_opened_outside_debug(self):
        environment = {**os.environ, 'DAROOBANK_SECRET_KEY': settings.SECRET_KEY * 3, 'POSTGRES_DB': 'daroobank_demo',
                       'DAROOBANK_ALLOWED_HOSTS': 'example.org', 'DJANGO_SETTINGS_MODULE': 'daroobank.settings'}
        for debug, accepted in (('1', True), ('0', False)):
            environment['DAROOBANK_DEBUG'] = debug
            result = subprocess.run([sys.executable, '-c', 'from django.conf import settings; settings.DEBUG'],
                                    cwd=ROOT, env=environment, capture_output=True, text=True)
            self.assertEqual(result.returncode == 0, accepted, result.stderr[-500:])
            if not accepted:
                self.assertIn('may only be opened in debug', result.stderr)


class WindowsScriptTests(SimpleTestCase):
    """The scripts themselves run in CI; these are the two promises a later edit could break."""

    def test_no_script_can_remove_the_database(self):
        for script in (ROOT / 'scripts' / 'windows').glob('*-DarooBank.ps1'):
            for command in ('compose down', 'volume rm', 'prune', ' -v '):
                self.assertNotIn(command, script.read_text(encoding='ascii'), script.name)

    def test_scripts_stay_ascii_for_windows_powershell(self):
        scripts = list((ROOT / 'scripts' / 'windows').glob('*.ps1'))
        self.assertGreaterEqual(len(scripts), 4)
        for script in scripts:
            self.assertTrue(script.read_bytes().isascii(), script.name)
