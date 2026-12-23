"""The production image's parts: event lines without content, server settings, lock, build file.

The image itself is built and probed by `deploy/check_image.sh` in CI; these tests need no
container and do not claim that the image is deployed or approved.
"""
import json
import logging
import os
import re
import runpy
import secrets
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

from django.conf import settings
from django.test import SimpleTestCase

from catalog.models import ProductPresentation
from clinical.models import ClinicalPeriodicReview, ClinicalPublication, ClinicalPublicationWithdrawal
from daroobank.log_format import EventFormatter, production_logging
from pricing.models import PriceObservation
from tools.check_lock_metadata import LOCKS, parse_lock
from tools.verify_runtime_lock import verify

ROOT = Path(__file__).resolve().parent.parent
CANARY = 'canary-content'
# Runs outside debug, where every request below must leave a line and none may leave the canary.
PROBE = '''
import django
django.setup()
from django.test import Client
from unittest.mock import patch
client = Client(raise_request_exception=False, headers={'host': 'www.example.test'})
secure = {'secure': True}
def broken(request, *args, **kwargs):
    raise ValueError('%(canary)s')
print(client.get('/%(canary)s/?q=%(canary)s', **secure).status_code)
with patch('django.template.loader.get_template', broken):
    print(client.get('/about/?q=%(canary)s', **secure).status_code)
print(client.get('/', headers={'host': '%(canary)s.test'}, **secure).status_code)
'''


def read(name):
    return (ROOT / name).read_text(encoding='utf-8')


def line(message, *args, **extra):
    exc_info = extra.pop('exc_info', None)
    record = logging.LogRecord('django.request', logging.ERROR, __file__, 1, message, args, exc_info)
    record.__dict__.update(extra)
    return json.loads(EventFormatter().format(record))


class EventFormatterTests(SimpleTestCase):
    def test_arguments_are_withheld_and_numbers_are_kept(self):
        self.assertEqual(line('Not Found: %s', f'/{CANARY}/')['message'], 'Not Found: -')
        self.assertEqual(line('Worker (pid:%s) exited with code %s.', 41, 3)['message'],
                         'Worker (pid:41) exited with code 3.')

    def test_text_that_may_already_hold_content_is_dropped(self):
        for message, args in ((f'Invalid HTTP_HOST header: {CANARY}', ()), (ValueError(CANARY), ()),
                              ('%s: %s', ('Bad Request', CANARY)), ('%d items', (CANARY,)),
                              ('%(name)s', ({'name': CANARY},))):
            with self.subTest(message=str(message)):
                event = line(message, *args)
                self.assertNotIn('message', event)
                self.assertNotIn(CANARY, json.dumps(event))
                self.assertEqual(event['level'], 'ERROR')

    def test_a_request_is_named_by_its_route_pattern(self):
        request = SimpleNamespace(method='GET', path=f'/{CANARY}/',
                                  resolver_match=SimpleNamespace(route='products/<int:pk>/'))
        event = line('%s', CANARY, request=request, status_code=500)
        self.assertEqual((event['status'], event['method'], event['route']), (500, 'GET', 'products/<int:pk>/'))
        request.method, request.resolver_match = CANARY, None
        event = line('%s', CANARY, request=request, status_code=404)
        self.assertEqual((event['method'], event['route']), ('OTHER', None))

    def test_an_exception_keeps_its_type_place_and_sqlstate_only(self):
        class Refused(Exception):
            sqlstate = '53300'

        try:
            try:
                raise Refused(CANARY)
            except Refused as cause:
                raise RuntimeError(CANARY) from cause
        except RuntimeError:
            event = line('%s', CANARY, exc_info=sys.exc_info())
        error = event['error']
        self.assertEqual((error['type'], error['cause'], error['sqlstate']), ('RuntimeError', 'Refused', '53300'))
        self.assertRegex(error['frames'][-1], r'^daroobank/test_production_server\.py:\d+ test_an_exception_')
        self.assertNotIn(CANARY, json.dumps(event))

    def test_debug_keeps_djangos_own_logging(self):
        self.assertEqual(settings.LOGGING, {})


class NonDebugProcessTests(SimpleTestCase):
    def test_every_failure_leaves_a_line_and_no_content(self):
        environment = {key: value for key, value in os.environ.items() if not key.startswith('DAROOBANK_')}
        environment.update(DAROOBANK_SECRET_KEY=secrets.token_hex(32),
                           DAROOBANK_ALLOWED_HOSTS='www.example.test', DJANGO_SETTINGS_MODULE='daroobank.settings')
        done = subprocess.run([sys.executable, '-c', PROBE % {'canary': CANARY}], cwd=ROOT, env=environment,
                              capture_output=True, text=True, timeout=60, check=False)
        self.assertEqual(done.stdout.split(), ['404', '500', '400'], done.stderr[-2000:])
        events = [json.loads(text) for text in done.stderr.splitlines()]
        self.assertEqual([(event['level'], event['status'], event['route']) for event in events],
                         [('WARNING', 404, None), ('ERROR', 500, 'about/'), ('ERROR', 400, None)])
        self.assertEqual(events[1]['error']['type'], 'ValueError')
        self.assertIn('catalog/views.py', ' '.join(events[1]['error']['frames']))
        self.assertNotIn(CANARY, done.stderr)


class ServerSettingsTests(SimpleTestCase):
    def test_the_server_trusts_no_forwarded_header_and_opens_no_control_socket(self):
        server = runpy.run_path(str(ROOT / 'deploy' / 'gunicorn.conf.py'))
        self.assertEqual(server['forwarded_allow_ips'], '')
        self.assertIs(server['control_socket_disable'], True)
        # Two plain-text handlers would repeat every line beside the event line.
        self.assertIsNone(server['accesslog'])
        self.assertIsNone(server['errorlog'])
        self.assertEqual(server['logconfig_dict'], production_logging())
        self.assertGreater(server['timeout'], 0)

    def test_the_server_lock_is_exact_and_separate(self):
        verify(read('requirements-production.in'), read('requirements-production.txt'))
        records = parse_lock(read('requirements-production.txt'))
        self.assertEqual([(name, len(hashes)) for name, _version, hashes in records], [('gunicorn', 2)])
        self.assertNotIn('gunicorn', read('requirements.txt'))
        self.assertIn(ROOT / 'requirements-production.txt', LOCKS)

    def test_ci_audits_every_lock_and_both_images(self):
        workflow = read('.github/workflows/checks.yml')
        for path in ROOT.glob('requirements*.txt'):
            with self.subTest(lock=path.name):
                self.assertRegex(workflow, rf'pip-audit" --strict .* -r {re.escape(path.name)}( |\n)')
        for name in ('image-packages.txt', 'production-packages.txt'):
            with self.subTest(packages=name):
                self.assertRegex(workflow, rf'pip list --format=freeze > "\$RUNNER_TEMP/{re.escape(name)}"')
                self.assertRegex(workflow, rf'pip-audit" --strict .* -r "\$RUNNER_TEMP/{re.escape(name)}"')


class BuildFileTests(SimpleTestCase):
    def test_the_image_is_locked_unprivileged_and_does_not_migrate(self):
        text = read('Dockerfile.production')
        instructions = [row for row in text.splitlines() if not row.lstrip().startswith('#')]
        body = '\n'.join(instructions)
        self.assertEqual(body.count('pip install'), body.count('--require-hashes'))
        self.assertEqual(body.count('--require-hashes'), 3)
        self.assertLess(body.index('COPY . .'), body.index('USER 10001'))
        self.assertLess(body.index('USER 10001'), body.index('CMD ["gunicorn"'))
        self.assertNotIn('runserver', body)
        self.assertNotIn('migrate', body)
        # Debug is a placeholder of one build step and never reaches the running container.
        self.assertEqual([row for row in instructions if 'DAROOBANK_DEBUG' in row],
                         ['RUN DAROOBANK_DEBUG=1 POSTGRES_DB=unused POSTGRES_USER=unused POSTGRES_HOST=unused \\'])

    def test_the_context_excludes_everything_the_development_image_excludes(self):
        shared = read('.dockerignore').splitlines()
        production = read('Dockerfile.production.dockerignore').splitlines()
        self.assertEqual(production[:len(shared)], shared)
        for pattern in ('docs', 'tests', '**/test_*.py', 'daroobank/*_test_settings.py'):
            self.assertIn(pattern, production)
        # A later exception could bring an excluded secret or test back.
        self.assertEqual([row for row in production[len(shared):] if row.startswith('!')], [])

    def test_the_image_check_uses_a_role_that_only_reads_the_public_tables(self):
        script = read('deploy/check_image.sh')
        granted = re.search(r'GRANT SELECT ON ([\w,\s]+) TO \$role;', script).group(1)
        # The same models as in test_readonly_runtime_role.py, which proves them on real rows.
        models = (ProductPresentation, ClinicalPublication, ClinicalPublicationWithdrawal,
                  ClinicalPeriodicReview, PriceObservation)
        self.assertEqual({name.strip() for name in granted.split(',')},
                         {model._meta.db_table for model in models} | {'django_migrations'})
        self.assertEqual(script.count('GRANT '), 2)
        self.assertIn('NOSUPERUSER NOCREATEDB NOCREATEROLE', script)
        self.assertIn('--env POSTGRES_USER="$role"', script)

    def test_ci_builds_and_probes_the_image_before_the_audit_that_may_stop_the_job(self):
        workflow = read('.github/workflows/checks.yml')
        self.assertLess(workflow.index('run: sh deploy/check_image.sh'),
                        workflow.index('Audit Python packages installed in both images'))
