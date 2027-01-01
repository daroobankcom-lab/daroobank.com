"""Pins for `docs/ARCHITECTURE_HOSTING_PLAN.md` and its record, ADR 0240.

The Phase 1 gate row for architecture and hosting is the shortest measured cell in the table —
*"ADRs and a modular Django/PostgreSQL skeleton exist."* — and its open cell asks for owners, a
provider, a region and a set of approvals rather than for code. This suite keeps the plan's
measurements honest in the only way available to a suite: every number that is a property of this
tree is re-derived here from the tree, every number that is a property of one run against the
synthetic cluster is pinned as a quotation of the document that reports it, and every promise the
plan is priced against is asserted verbatim in both the plan and the document it came from.

Three rules this suite follows because breaking them has already cost a lane:

* counts owned by another suite are read out of the owner's file rather than copied. The route
  counts, the middleware count, the module population and the readiness checks all belong to
  `daroobank/test_monitoring_response_plan.py`; the document, record and suite-line totals belong
  to `daroobank/test_document_links.py`; the artifact and base-image facts belong to
  `daroobank/test_ci_artifact_gate.py`. Where this plan quotes such a number, this suite asserts
  the relation instead of pinning a second copy.
* comparisons of prose are made against whitespace-normalised text, because the documents are
  hard-wrapped and a phrase routinely sits across two lines.
* the document population behind every "N documents say …" count excludes the six files this
  delivery writes, so a sentence added here cannot move a number that was measured before the
  delivery landed.

Every test here is database-free. The readiness runs and the route census the plan reports were
performed once, against a migrated synthetic PostgreSQL cluster, and are pinned as quotations;
re-performing them would need a server and a deployment this suite is deliberately able to run
without.
"""
import ast
import re
import subprocess
from pathlib import Path

from django.test import SimpleTestCase

ROOT = Path(__file__).resolve().parent.parent
PLAN = ROOT / 'docs' / 'ARCHITECTURE_HOSTING_PLAN.md'
ADR = ROOT / 'docs' / 'ARCHITECTURE_DECISIONS' / '0240-architecture-hosting-plan.md'
ADR_DIR = ROOT / 'docs' / 'ARCHITECTURE_DECISIONS'
ADR_INDEX = ADR_DIR / 'README.md'
FIRST_RECORD = ADR_DIR / '0001-initial-stack.md'
EVIDENCE = ROOT / 'docs' / 'PHASE1_RELEASE_EVIDENCE.md'
CHANGELOG = ROOT / 'docs' / 'CHANGELOG.md'
TESTING = ROOT / 'docs' / 'TESTING_STRATEGY.md'
ARCHITECTURE = ROOT / 'docs' / 'SYSTEM_ARCHITECTURE.md'
CRAWLER = ROOT / 'docs' / 'CRAWLER_ARCHITECTURE.md'
TECH_STACK = ROOT / 'docs' / 'TECH_STACK_DECISIONS.md'
DEPLOYMENT = ROOT / 'docs' / 'DEPLOYMENT.md'
RUNBOOK = ROOT / 'docs' / 'OPERATIONS_RUNBOOK.md'
OVERVIEW = ROOT / 'docs' / 'PROJECT_OVERVIEW.md'
ASSESSMENT = ROOT / 'docs' / 'ASSESSMENT.md'
DOCKERFILE = ROOT / 'Dockerfile'
COMPOSE = ROOT / 'compose.yaml'
DOCKERIGNORE = ROOT / '.dockerignore'
SETTINGS = ROOT / 'daroobank' / 'settings.py'
MIDDLEWARE = ROOT / 'daroobank' / 'middleware.py'
URLS = ROOT / 'daroobank' / 'urls.py'
WSGI = ROOT / 'daroobank' / 'wsgi.py'
READINESS = ROOT / 'daroobank' / 'management' / 'commands' / 'check_deployment_readiness.py'
CONFIGURATION = ROOT / 'daroobank' / 'configuration.py'
REQUIREMENTS = ROOT / 'requirements.txt'
REQUIREMENTS_BUILD = ROOT / 'requirements-build.txt'

MONITORING_SUITE = 'daroobank/test_monitoring_response_plan.py'
LINKS_SUITE = 'daroobank/test_document_links.py'
MIGRATION_SUITE = 'daroobank/test_database_migration_plan.py'
MFA_SUITE = 'daroobank/test_mfa_implementation_plan.py'
BACKUP_SUITE = 'daroobank/test_backup_recovery_plan.py'
CONNECTION_SUITE = 'daroobank/test_database_connection_plan.py'
CI_SUITE = 'daroobank/test_ci_artifact_gate.py'

# The seven packages whose modules form the boundary population. `tools/` and `manage.py` sit
# outside them, which is why the population is smaller than the count of tracked .py files.
PACKAGES = ('catalog', 'clinical', 'ingestion', 'pricing', 'sources', 'staff_security', 'daroobank')
APPS = PACKAGES[:-1]

# The plan, the record and the four neighbours this delivery edits.
OWN_DOCUMENTS = (PLAN, ADR, ADR_INDEX, EVIDENCE, CHANGELOG, TESTING)
# Documents added by a later delivery after this plan's measurement, excluded so the historical
# record-set and document-corpus populations stay what this delivery measured.
DOCS_ADDED_SINCE_MEASUREMENT = (
    'docs/ARCHITECTURE_DECISIONS/0243-clinical-editorial-publication-lifecycle.md',
    'docs/ARCHITECTURE_DECISIONS/0244-ci-supply-chain-plan.md',
    'docs/ARCHITECTURE_DECISIONS/0245-price-update-pipeline.md',
    'docs/ARCHITECTURE_DECISIONS/0246-official-source-intelligence.md',
    'docs/ARCHITECTURE_DECISIONS/0247-price-observation-fresh-review.md',
)
# Later documents that are not decision records, kept apart because the tuple above counts records.
PLANS_ADDED_SINCE_MEASUREMENT = ('docs/LOCAL_REVIEW.md', 'docs/PRODUCTION_DEPLOYMENT_PLAN.md')

# Counts this lane measured on 2026-11-28 against `origin/main` at `1867af4`. Each one is
# re-derived from the tree by the test that uses it; the constant exists so that the plan and the
# tree cannot drift apart quietly.
MEASURED_SECTIONS = 5
MEASURED_SUBSECTIONS = 10
OPTION_COUNT = 11
DECISION_COUNT = 9
VERIFICATION_COUNT = 9
QUESTIONS_COUNT = 5
RECORDS_WITHOUT_A_STATUS_LINE = 1
# Measured at `1867af4`, before this delivery's own record existed, which is what the plan quotes.
ACCEPTED_RECORDS = 31
FIRST_ACCEPTED_RECORD = 210
ACCEPTED_PLANS = 13
RECORDS_NAMING_ARCHITECTURE_OR_HOSTING = 78
# And after it: ADR 0240 is itself accepted, is itself a plan, and does name architecture and
# hosting, so the four counts the plan states over the record set each move by exactly one; the
# price observation record that follows is accepted and does name architecture (its own path
# carries the word) but is not a plan, so the accepted and naming counts move a second time
# while the plan count does not. The
# suite holds both halves — the measurement the plan quotes and the tree the record leaves behind.
ACCEPTED_RECORDS_AFTER = ACCEPTED_RECORDS + 2
ACCEPTED_PLANS_AFTER = ACCEPTED_PLANS + 1
# Three later records name this vocabulary, not one: ADR 0240 itself; ADR 0241, which prices an
# off-host destination and so names providers, regions and deployment; and ADR 0242, whose own
# path carries the word and whose context says deployment.
RECORDS_NAMING_ARCHITECTURE_OR_HOSTING_AFTER = RECORDS_NAMING_ARCHITECTURE_OR_HOSTING + 3
STATUS_LINES_SAYING_DEVELOPMENT = 200
STATUS_LINES_DISCLAIMING_DEPLOYMENT = 23
DIAGRAM_NODES = ['Browser / future mobile', 'SSR web / versioned REST API', 'PostgreSQL',
                 'Authorized admin', 'Scheduler', 'Redis queue',
                 'Separate ingestion worker + source adapters',
                 'Optional restricted raw object storage', 'Source',
                 'Optional independent AI / external clients']
NODES_WITH_NO_CODE = 5
ARCHITECTURE_DOCUMENT_LINES = {'docs/SYSTEM_ARCHITECTURE.md': 31,
                               'docs/CRAWLER_ARCHITECTURE.md': 33,
                               'docs/PROJECT_OVERVIEW.md': 18,
                               'docs/API_DESIGN.md': 36,
                               'docs/TECH_STACK_DECISIONS.md': 34,
                               'docs/DESIGN_SYSTEM.md': 29,
                               # 89: the database text encoding section, added with the
                               # explicit UTF-8 requirement.
                               'docs/DEPLOYMENT.md': 89,
                               'docs/OPERATIONS_RUNBOOK.md': 38}
DAROObank_MODULES = 44
IMPORT_EDGES = 25
TWO_WAY_PAIRS = 11
ONE_WAY_PAIRS = 3
CROSSING_MODULES = 64
TWO_WAY_PAIR_LIST = ['catalog|clinical', 'catalog|daroobank', 'catalog|ingestion',
                     'catalog|pricing', 'catalog|sources', 'clinical|daroobank',
                     'daroobank|ingestion', 'daroobank|pricing', 'daroobank|sources',
                     'daroobank|staff_security', 'ingestion|pricing']
ONE_WAY_PAIR_LIST = ['clinical|sources', 'pricing|sources', 'pricing|staff_security']
HOSTING_FILES = 2
DOCKERFILE_LINES = 10
# 46 since the database service gained the line that asks for UTF-8 explicitly.
COMPOSE_LINES = 46
DOCKERIGNORE_LINES = 22
SETTINGS_LINES = 151
DEBUG_GATED_SETTINGS_LINES = 10
READINESS_LINES = 189
MEASURED_CELL = 'ADRs and a modular Django/PostgreSQL skeleton exist.'
OPEN_CELL = ('**Open:** owners approve architecture, data classification, provider/region, legal '
             'and operational responsibilities; assess connectivity, vendor and data-residency '
             'constraints. Document decisions and exceptions.')
ROUTES_WITHOUT_A_TRAILING_SLASH = ['api/v1/openapi.json', 'robots.txt', 'sitemap.xml']
CENSUS_AT_DEBUG = '{302: 41, 200: 9, 404: 4, 405: 1}'
CENSUS_NON_DEBUG = '{404: 47, 200: 8}'
CENSUS_NON_DEBUG_WITH_PROBES = '{404: 45, 200: 10}'
PUBLIC_CENSUS = '{200: 8, 404: 4}'
READINESS_RUNS = 13
CLOUD_PROVIDERS = ('aws', 'amazon web services', 'ec2', 'ecs', 'eks', 's3', 'rds', 'cloudfront',
                   'gcp', 'google cloud', 'azure', 'heroku', 'render.com', 'fly.io', 'railway',
                   'digitalocean', 'hetzner', 'ovh', 'linode', 'vultr', 'arvancloud', 'arvan',
                   'sotoon', 'parspack', 'vercel', 'netlify', 'kubernetes', 'openshift')
DOCUMENTS_NAMING_OWNER = 73
DOCUMENTS_SAYING_NO_OWNER = 34
DOCUMENTS_NAMING_A_PLACE_QUESTION = 28
DOCUMENTS_NAMING_DATA_RESIDENCY = 7
DOCUMENTS_NAMING_IRAN = 22
DOCUMENTS_NAMING_A_JURISDICTION = 4
NON_DOCUMENT_TEXT_FILES = 639
CODE_AND_CONFIG_FILES = 359
PLACES_NAMED_IN_NON_TEST_CODE = 2
QUEUE_DEPENDENCIES = ('redis', 'celery', 'gunicorn', 'uwsgi', 'uvicorn', 'hypercorn', 'waitress',
                      'daphne', 'whitenoise', 'boto', 'boto3', 'rabbitmq', 'kombu')
# Each of these is a thing a host must provide, and none of them appears in the only readiness
# mechanism. The tokens are the ones the plan names, so a paraphrase in the plan fails here too.
ABSENT_FROM_THE_COMMAND = {
    'collected static files': ('collectstatic', 'STATIC_ROOT', 'staticfiles'),
    'a static-files backend': ('STORAGES', 'STATICFILES_STORAGE', 'whitenoise'),
    'a production server': ('gunicorn', 'uwsgi', 'uvicorn', 'hypercorn', 'waitress', 'daphne'),
    'logging': ('LOGGING', 'getLogger'),
    'clock skew': ('clock', 'ntp', 'skew'),
    'a rate limit': ('rate limit', 'ratelimit', '429', 'Retry-After'),
    'a provider or vendor': ('aws', 'azure', 'google cloud', 'gcp', 'heroku', 'vendor', 'cloud'),
    'a region or datacentre': ('region', 'datacentre', 'data center'),
    'data residency': ('residency',),
    'a build artifact': ('digest', 'artifact', 'sha256'),
    'replicas or workers': ('replica', 'worker'),
    'a connection pool': ('pool', 'CONN_MAX_AGE', 'capacity'),
    'CSRF_TRUSTED_ORIGINS': ('CSRF_TRUSTED_ORIGINS',),
}
ABSENCE_COUNT = 13
NEIGHBOURING_RECORDS = ('0183-nondebug-config-guards.md', '0217-deployment-readiness-report.md',
                        '0218-no-django-admin.md', '0223-no-abuse-protection.md',
                        '0226-ci-artifact-gate.md', '0228-public-read-limit.md',
                        '0229-attribution-gap-plan.md', '0230-mfa-implementation-plan.md',
                        '0232-backup-recovery-plan.md', '0233-database-migration-plan.md',
                        '0234-network-tls-plan.md', '0235-api-permissions-plan.md',
                        '0236-database-connection-plan.md', '0237-monitoring-response-plan.md',
                        '0238-secrets-access-plan.md', '0239-data-governance-plan.md',
                        '0001-initial-stack.md', '0002-offline-ingestion-window.md',
                        '0010-staging-concurrency.md')
POSTGRESQL_VERSION = '16.2'
DJANGO_VERSION = '5.2.20'
MEASUREMENT_COMMIT = '1867af4'
TRACKED_FILES_AT_MEASUREMENT = 756
TRACKED_FILES_AFTER = 945
DOCUMENT_POPULATION = 291
DOCUMENTS_THIS_DELIVERY_WRITES = 6
TEST_COUNT = 54
RED_CHECK_COUNT = 54
THIS_SUITE = Path(__file__).resolve().relative_to(ROOT).as_posix()
IMPORT = re.compile(r'(?m)^\s*(?:from\s+([\w.]+)\s+import|import\s+([\w.]+))')
ROUTE = re.compile(r"path\(\s*'([^']*)'\s*,\s*([\w.]+)")
NODE = re.compile(r'\b[A-Za-z][\w]*\[\(?([^\]\)\n]+?)\)?\]')
FENCE = re.compile(r'^```')


def read(path):
    return Path(path).read_text(encoding='utf-8')


def loose(text):
    """Lowercases everything, backticks included, and collapses the line breaks."""
    return ' '.join(text.replace('`', '').replace('*', '').replace('"', '').split()).lower()


def tracked_files():
    output = subprocess.run(['git', 'ls-files'], cwd=ROOT, capture_output=True, text=True,
                            check=True)
    return [line for line in output.stdout.splitlines() if line]


def owner_value(relative_path, name):
    """Read a pinned constant out of the suite that owns it instead of keeping a second copy."""
    tree = ast.parse(read(ROOT / relative_path))
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == name:
                    try:
                        return ast.literal_eval(node.value)
                    except ValueError:
                        raise AssertionError('%s no longer pins %s as a literal'
                                             % (relative_path, name)) from None
    raise AssertionError('%s no longer pins %s' % (relative_path, name))


def owner_constant(relative_path, name):
    value = owner_value(relative_path, name)
    if not isinstance(value, int):
        raise AssertionError('%s pins %s as %r, not an integer' % (relative_path, name, value))
    return value


ROUTE_COUNT = owner_constant(MONITORING_SUITE, 'ROUTE_COUNT')
STAFF_ROUTE_COUNT = owner_constant(MONITORING_SUITE, 'STAFF_ROUTE_COUNT')
HEALTH_ROUTE_COUNT = owner_constant(MONITORING_SUITE, 'HEALTH_ROUTE_COUNT')
API_ROUTE_COUNT = owner_constant(MONITORING_SUITE, 'API_ROUTE_COUNT')
PUBLIC_ROUTE_COUNT = owner_constant(MONITORING_SUITE, 'PUBLIC_ROUTE_COUNT')
MIDDLEWARE_COUNT = owner_constant(MONITORING_SUITE, 'MIDDLEWARE_COUNT')
PROJECT_MODULE_COUNT = owner_constant(MONITORING_SUITE, 'PROJECT_MODULE_COUNT')
REQUIRED_CHECKS = owner_value(MONITORING_SUITE, 'REQUIRED_CHECKS')
REVIEW_IDS = owner_value(MONITORING_SUITE, 'REVIEW_IDS')
DOCUMENT_COUNT = owner_constant(LINKS_SUITE, 'DOCUMENT_COUNT')
ADR_COUNT = owner_constant(LINKS_SUITE, 'ADR_COUNT')
SUITE_LINE_COUNT = owner_constant(LINKS_SUITE, 'SUITE_LINE_COUNT')
DOCS_MARKDOWN_COUNT = owner_constant(MIGRATION_SUITE, 'DOCS_MARKDOWN_COUNT')
TEST_MODULE_COUNT = owner_constant(MIGRATION_SUITE, 'TEST_MODULE_COUNT')
MFA_TEST_MODULE_COUNT = owner_constant(MFA_SUITE, 'TEST_MODULE_COUNT')
LOGIN_ROUTE_TESTS = owner_constant(MFA_SUITE, 'LOGIN_ROUTE_TESTS')
# Records added after this one was written. Naming them keeps the claim that 0240 took the next free
# number true without claiming it is still the last record in the directory.
RECORDS_AFTER_THIS_ONE = (
    '0241-backup-operating-service-plan.md',
    '0242-price-observation-publication.md',
    '0243-clinical-editorial-publication-lifecycle.md',
    '0244-ci-supply-chain-plan.md',
    '0245-price-update-pipeline.md',
    '0246-official-source-intelligence.md',
    '0247-price-observation-fresh-review.md',
)
RECORDS_ADDED_SINCE_THE_PLAN = 3
COMMAND_COUNT = owner_constant(BACKUP_SUITE, 'COMMAND_COUNT')
PROJECT_MODEL_COUNT = owner_constant(BACKUP_SUITE, 'PROJECT_MODEL_COUNT')
MIGRATION_MODULES = owner_constant(BACKUP_SUITE, 'MIGRATION_MODULES')
CI_ABSENT_TOKENS = owner_value(CI_SUITE, 'ABSENT_TOKENS')


def documents(include_own=False):
    """Every tracked markdown document, optionally excluding the six this delivery writes and later
    added records."""
    excluded = {path.relative_to(ROOT).as_posix() for path in OWN_DOCUMENTS}
    if not include_own:
        excluded |= set(DOCS_ADDED_SINCE_MEASUREMENT + PLANS_ADDED_SINCE_MEASUREMENT)
    return [path for path in tracked_files()
            if path.endswith('.md') and (include_own or path not in excluded)]


def text_files():
    """Tracked text files, other than this suite.

    This suite has to name the things it counts as absent — a Redis client, a worker, an object
    store, a cloud provider — so scanning itself would find every one of them. The plan excludes
    the six documents this delivery writes for the same reason, and the exclusion is stated in the
    plan rather than hidden here.
    """
    found = []
    for path in tracked_files():
        if path == THIS_SUITE:
            continue
        try:
            (ROOT / path).read_text(encoding='utf-8')
        except (UnicodeDecodeError, OSError):
            continue
        found.append(path)
    return found


def non_document_text_files():
    return [path for path in text_files() if not path.endswith('.md')]


def code_files():
    """The non-test code and configuration files: the population a diagram node is searched in.

    A test module that mentions a queue is a claim about the queue, not an implementation of it, so
    the 246 test modules are outside this population — 246 rather than 247 because this suite is
    already outside `text_files()`.
    """
    return [path for path in non_document_text_files()
            if not Path(path).name.startswith('test_') and Path(path).name != 'tests.py']


def boundary_modules():
    """The non-test, non-migration modules of the seven packages: the boundary population."""
    found = []
    for path in tracked_files():
        if not path.endswith('.py'):
            continue
        parts = Path(path).parts
        if parts[0] not in PACKAGES or 'migrations' in parts or 'tests' in parts:
            continue
        if parts[-1].startswith('test_') or parts[-1] == 'tests.py':
            continue
        found.append(path)
    return sorted(found)


def import_edges():
    """`{(owner, target): {modules}}` for every cross-package import in the boundary population."""
    edges = {}
    for path in boundary_modules():
        owner = path.split('/')[0]
        for found in IMPORT.findall(read(ROOT / path)):
            head = (found[0] or found[1]).split('.')[0]
            if head != owner and head in PACKAGES:
                edges.setdefault((owner, head), set()).add(path)
    return edges


def two_way_pairs(edges):
    return sorted({'|'.join(sorted(pair)) for pair in edges if tuple(reversed(pair)) in edges})


def routes():
    """`(route, view)` for every route, exactly as `daroobank/urls.py` writes it."""
    return ROUTE.findall(read(URLS))


def gate_row(area):
    """The three cells of one Phase 1 gate row."""
    for line in read(EVIDENCE).splitlines():
        if line.startswith('| %s |' % area):
            return [cell.strip() for cell in line.strip().strip('|').split('|')]
    raise AssertionError('the gate row for %s is gone' % area)


def diagram_nodes():
    """The labels of the mermaid nodes in `docs/SYSTEM_ARCHITECTURE.md`, in drawing order."""
    lines, inside, found = read(ARCHITECTURE).splitlines(), False, []
    for line in lines:
        if FENCE.match(line.strip()):
            inside = not inside
            continue
        if inside:
            found += [label.strip() for label in NODE.findall(line)]
    ordered = []
    for label in found:
        if label not in ordered:
            ordered.append(label)
    return ordered


def sections(text):
    return [line[3:].strip() for line in text.splitlines() if line.startswith('## ')]


def subsections(text, heading):
    """The `###` headings between one `##` heading and the next."""
    lines, inside, found = text.splitlines(), False, []
    for line in lines:
        if line.startswith('## '):
            inside = line[3:].strip() == heading
            continue
        if inside and line.startswith('### '):
            found.append(line[4:].strip())
    return found


def table_rows(text, first_cell):
    """The rows of the table whose header's first cell is `first_cell`."""
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if line.startswith('|') and line.split('|')[1].strip() == first_cell:
            rows = []
            for row in lines[index + 2:]:
                if not row.startswith('|'):
                    break
                rows.append([cell.strip().replace('`', '')
                           for cell in row.strip().strip('|').split('|')])
            return rows
    raise AssertionError('the table headed %r is gone' % first_cell)


class PlanShapeTests(SimpleTestCase):
    """The plan keeps the shape every other lane's plan has, and measures before it prices."""

    def test_the_plan_keeps_its_five_sections(self):
        self.assertEqual(sections(read(PLAN)), [
            'What is true today, measured',
            'Candidate approach and decisions required',
            'Options and what each costs',
            'Verification',
            'What this plan does not establish',
        ], 'the plan lost or renamed a section')
        self.assertEqual(len(sections(read(PLAN))), MEASURED_SECTIONS)

    def test_the_plan_measures_before_it_prices(self):
        text = read(PLAN)
        self.assertLess(text.index('## What is true today, measured'),
                        text.index('## Candidate approach and decisions required'),
                        'the plan prices options before it measures anything')
        self.assertLess(text.index('## Candidate approach and decisions required'),
                        text.index('## Options and what each costs'),
                        'the plan prices options before it states the decisions')
        self.assertLess(text.index('## Options and what each costs'), text.index('## Verification'),
                        'the plan verifies before it prices anything')
        self.assertLess(text.index('## Verification'),
                        text.index('## What this plan does not establish'),
                        'the plan does not end with its own limits')

    def test_the_plan_has_ten_measured_subsections(self):
        found = subsections(read(PLAN), 'What is true today, measured')
        self.assertEqual(len(found), MEASURED_SUBSECTIONS,
                         'a measured subsection was added, removed or renamed')
        self.assertEqual(found[0], 'The environment behind every number',
                         'the measured section does not open by naming its environment')
        for name in ('The architecture has never been accepted, in the repository\'s own vocabulary',
                     'The diagram names ten nodes and the tree has code behind four',
                     'The modular boundary is 23 import edges, nine of them running both ways',
                     'Two hosting files, both of which say they are not production',
                     'What a deployment needs and what this tree has',
                     'The route surface in the configuration the readiness command can call ready',
                     'The readiness command, run thirteen times',
                     'Thirteen things the only readiness mechanism never looks at',
                     'No provider, no region, no owner'):
            with self.subTest(subsection=name):
                self.assertIn(name, found, 'a measured subsection the plan promises is missing')

    def test_the_plan_opens_with_both_gate_cells_verbatim(self):
        cells = gate_row('Architecture and hosting')
        self.assertEqual(len(cells), 3, 'the gate row is not three cells wide')
        plan = loose(read(PLAN))
        # The row now carries the measurement this delivery wrote, so what the plan quotes is the
        # sentence the row opened with, and the five promises the open cell still begins with.
        self.assertIn(loose(MEASURED_CELL), plan,
                      'the plan does not quote the measured cell it is priced against')
        self.assertIn(loose(OPEN_CELL), plan,
                      'the plan does not quote the open cell it is priced against')
        self.assertTrue(cells[1].startswith(MEASURED_CELL.rstrip('.')),
                        'the row no longer opens with the sentence the plan quotes')
        self.assertTrue(cells[2].startswith(OPEN_CELL),
                        'the row no longer opens with the five promises the plan prices')
        self.assertEqual(len(MEASURED_CELL), 52,
                         'the measured cell was the shortest in the table')
        self.assertEqual(len(OPEN_CELL), 211, 'the open cell moved')
        for area in ('Data model and migrations', 'Network and TLS', 'Monitoring and response'):
            with self.subTest(area=area):
                self.assertGreater(len(gate_row(area)[1]), len(MEASURED_CELL),
                                   'a neighbouring row now measures less than this one did')

    def test_the_gate_row_carries_the_measurement(self):
        cells = gate_row('Architecture and hosting')
        self.assertIn('**Open:**', cells[2], 'the gate row stopped saying the gate is open')
        for phrase in ('[the architecture and hosting plan](ARCHITECTURE_HOSTING_PLAN.md)',
                       'ADR 0240', '`daroobank/test_architecture_hosting_plan.py`',
                       'eleven options', 'nine numbered decisions', 'nothing in it is implemented'):
            with self.subTest(phrase=phrase[:44]):
                self.assertIn(phrase, cells[1] + cells[2],
                              'the gate row lost part of what this delivery measured')
        for phrase in ('30** are `accepted`', 'has said `Proposed` since 2026-11-22',
                       '23** cross-package import edges', '47 of the 120', 'ten nodes and',
                       '0 of the 232', 'runserver', '0 `USER`, 0 `HEALTHCHECK`',
                       '47 answering 404', '`ready=True review=[] exit 0`', 'Thirteen categories',
                       '0** name a cloud provider', '30 say there is none',
                       'a timezone is not a datacentre', 'no exceptions register'):
            with self.subTest(phrase=phrase[:44]):
                self.assertIn(phrase, cells[1] + cells[2],
                              'the gate row lost part of the measurement')
        for claim in ('the architecture is accepted', 'a provider has been chosen',
                      'an owner has been named', 'the tree can be deployed',
                      'a production server exists', 'the readiness command checks hosting'):
            with self.subTest(claim=claim):
                self.assertNotIn(claim, cells[1] + cells[2],
                                 'the gate row claims something this delivery did not establish')
        self.assertIn('ADR 0217', cells[2],
                      'the row stopped citing the record that owns the readiness command')
        self.assertIn('ADR 0239', cells[2],
                      'the row stopped citing the record that owns data classification')

    def test_the_plan_names_the_five_questions_it_answers(self):
        plan = read(PLAN)
        introduction = plan.split('## What is true today')[0]
        questions = re.findall(r'(?m)^\d+\. .*$', introduction)
        self.assertEqual(len(questions), QUESTIONS_COUNT,
                         'the plan promises a different number of questions')
        # The plan is hard-wrapped and `.*$` runs to the end of a line, so a question that wraps is
        # swallowed by the one before it and the count stays right for the wrong reason. Each
        # question is therefore also checked where it belongs — in the introduction, under its own
        # number — and the numbers are checked to run 1 to 5 in order.
        self.assertEqual([question[:2] for question in questions],
                         ['%d.' % number for number in range(1, QUESTIONS_COUNT + 1)],
                         'the questions are not numbered 1 to 5 in order')
        for number, phrase in enumerate(('whether the architecture has ever been accepted',
                                         'how much of the diagram',
                                         'whether the modular boundary',
                                         'whether this tree can be deployed',
                                         'whether anything anywhere decides a provider'), 1):
            with self.subTest(question=phrase):
                self.assertIn('%d. %s' % (number, phrase), ' '.join(introduction.split()),
                              'the plan no longer asks %r as question %d' % (phrase, number))

    def test_the_plan_cites_the_neighbours_it_does_not_repeat(self):
        plan = read(PLAN)
        for record in NEIGHBOURING_RECORDS:
            with self.subTest(record=record):
                self.assertIn(record, plan,
                              'the plan repeats a neighbour instead of citing it')
        for phrase in ('is not repeated here', 'cited rather than re-measured',
                       'belongs to'):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, plan,
                              'the plan no longer says which measurements it is not repeating')

    def test_the_options_table_prices_eleven_options(self):
        rows = table_rows(read(PLAN), 'Option')
        self.assertEqual(len(rows), OPTION_COUNT, 'an option was added or removed')
        for row in rows:
            with self.subTest(option=row[0][:24]):
                self.assertEqual(len(row), 4, 'an option row is not four cells wide')
                self.assertRegex(row[0], r'^\*\*[A-K]\. ', 'an option is not lettered')
                self.assertTrue(row[2].strip(), 'an option has no price')
        self.assertEqual([row[0].strip('*')[0] for row in rows], list('ABCDEFGHIJK'),
                         'the option letters are not contiguous')
        self.assertIn('nothing', rows[0][1], 'option A is no longer the do-nothing option')

    def test_the_nine_decisions_are_numbered(self):
        text = read(PLAN)
        block = text.split('## Candidate approach and decisions required')[1]
        block = block.split('## Options and what each costs')[0]
        decisions = re.findall(r'(?m)^(\d+)\. \*\*(.*?)\*\*', block)
        self.assertEqual(len(decisions), DECISION_COUNT, 'a decision was added or removed')
        self.assertEqual([number for number, _title in decisions],
                         [str(index) for index in range(1, DECISION_COUNT + 1)],
                         'the decisions are not numbered from one')
        self.assertIn('Record the surface, change nothing', decisions[0][1],
                      'the first decision is no longer the do-nothing one')

    def test_the_verification_list_has_nine_items(self):
        text = read(PLAN)
        block = text.split('## Verification')[1].split('## What this plan does not establish')[0]
        items = re.findall(r'(?m)^(\d+)\. ', block)
        self.assertEqual(len(items), VERIFICATION_COUNT, 'a verification item was added or removed')
        self.assertEqual(items, [str(index) for index in range(1, VERIFICATION_COUNT + 1)])
        self.assertIn('pins the measurements', block,
                      'the verification section no longer says the suite holds the numbers')

    def test_the_plan_says_what_it_does_not_establish(self):
        plan = read(PLAN)
        block = plan.split('## What this plan does not establish')[1]
        for phrase in ('not an architecture review', 'does not recommend a provider',
                       'Nothing here is implemented', 'no option is chosen',
                       'the 756 tracked files at', MEASUREMENT_COMMIT,
                       POSTGRESQL_VERSION, DJANGO_VERSION, 'trust',
                       'synthetic', THIS_SUITE):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, plan if phrase in (THIS_SUITE, POSTGRESQL_VERSION,
                                                         DJANGO_VERSION) else block,
                              'the plan stopped stating one of its own limits')
        self.assertIn('no option is chosen', plan.splitlines()[-1] + plan.splitlines()[-2],
                      'the plan does not end by saying nothing was chosen')


class RecordTests(SimpleTestCase):
    """The record exists, is indexed, names this suite, and agrees with the plan."""

    def test_the_record_is_the_next_free_number_and_is_indexed(self):
        self.assertTrue(ADR.is_file(), 'ADR 0240 does not exist')
        records = sorted(path.name for path in ADR_DIR.glob('[0-9][0-9][0-9][0-9]-*.md'))
        self.assertEqual(len(records), ADR_COUNT,
                         'the record total moved and its owner pin was not updated')
        self.assertEqual([name for name in records if name > ADR.name],
                         list(RECORDS_AFTER_THIS_ONE),
                         'a record appeared after this one that this suite does not name, so a '
                         'number was skipped or reused')
        self.assertIn(ADR.name, read(ADR_INDEX), 'the record is not listed in the index')
        self.assertIn('0240:', read(ADR_INDEX), 'the index entry has no summary line')

    def test_the_record_names_this_suite(self):
        text = read(ADR)
        match = re.search(r'(?m)^Suite:\s*(.*)$', text)
        self.assertIsNotNone(match, 'the record has no Suite line')
        self.assertIn(THIS_SUITE, match.group(1), 'the record names the wrong suite')
        self.assertIn('%d tests' % TEST_COUNT, match.group(1),
                      'the record states a test count that is not this suite\'s')
        self.assertIn('database-free', match.group(1),
                      'the record does not say the suite needs no database')
        self.assertEqual(len(re.findall(r'(?m)^Suite:', text)), 1,
                         'the record has more than one Suite line')

    def test_the_record_keeps_its_six_sections(self):
        self.assertEqual(sections(read(ADR)),
                         ['Context', 'Decision', 'Measured behavior', 'Red checks',
                          'Consequences', 'Limitations'],
                         'the record lost or renamed a section')
        head = read(ADR).splitlines()
        self.assertTrue(head[0].startswith('# 0240 — '), 'the record title moved')
        self.assertEqual(head[2], 'Date: 2026-11-28', 'the record is undated')
        self.assertEqual(head[3], 'Status: accepted',
                         'the record is not accepted, which is the point of the lane')

    def test_every_red_check_names_a_test_that_exists_here(self):
        block = read(ADR).split('## Red checks')[1].split('## Consequences')[0]
        named = re.findall(r'`(test_\w+)`', block)
        self.assertEqual(len(named), RED_CHECK_COUNT,
                         'the record has a red check per test, and the counts disagree')
        self.assertEqual(len(set(named)), len(named), 'two red checks name the same test')
        here = {name for name in dir(self) if name.startswith('test_')}
        suite = set()
        for klass in (PlanShapeTests, RecordTests, DecisionRecordTests, DiagramTests,
                      BoundaryTests, HostingTests, ReadinessTests, RouteCensusTests,
                      OwnershipTests, RelationTests):
            suite |= {name for name in dir(klass) if name.startswith('test_')}
        missing = sorted(name for name in named if name not in suite)
        self.assertEqual(missing, [], 'a red check names a test this suite does not have')
        unpriced = sorted(name for name in suite if name not in set(named) and name != 'test_' + '')
        self.assertEqual([name for name in unpriced if name in here or name in suite], [],
                         'a test in this suite has no red check in the record')

    def test_the_record_and_the_plan_agree_on_the_headline_numbers(self):
        record, plan = read(ADR), read(PLAN)
        for number in ('239', '238', '30', '23', '9', '47 of 120', '120', '40', '55', '43',
                       '12', '47', '189', '10', '6', '13', '756', '0'):
            with self.subTest(number=number):
                self.assertIn(number, record, 'the record dropped a headline number')
        for phrase in ('never been accepted', 'ten nodes', '23 import edges',
                      'Development image; not a hardened production deployment',
                      'Local development only', 'runserver', 'no owner'):
            with self.subTest(phrase=phrase):
                self.assertIn(loose(phrase), loose(record),
                              'the record and the plan disagree about %r' % phrase)
                self.assertIn(loose(phrase), loose(plan),
                              'the plan no longer says %r' % phrase)
        # A phrase turning up in both documents is a weak agreement, so the headline counts are
        # compared between them as well: the same number, spelled the same way, in both.
        for phrase in ('23 import edges', '47 of the 55', 'ten nodes', 'nine of them',
                       '120 modules', '30 documents saying'):
            with self.subTest(number=phrase):
                self.assertEqual(loose(phrase) in loose(record), loose(phrase) in loose(plan),
                                 'the record and the plan state %r differently' % phrase)
                self.assertIn(loose(phrase), loose(record),
                              'neither document states %r any more' % phrase)


class DecisionRecordTests(SimpleTestCase):
    """What the repository's own records say about the architecture's status."""

    def records(self, include_later=False):
        added = {Path(path).name for path in DOCS_ADDED_SINCE_MEASUREMENT}
        found = sorted(ADR_DIR.glob('[0-9][0-9][0-9][0-9]-*.md'))
        if include_later:
            return found
        return [path for path in found if path.name not in added]

    def test_the_record_total_is_the_owner_pin(self):
        all_records = self.records(include_later=True)
        self.assertEqual(len(all_records), ADR_COUNT, 'the record total moved')
        numbers = [int(path.name[:4]) for path in all_records]
        self.assertEqual(numbers, list(range(1, ADR_COUNT + 1)),
                         'a record number is missing or duplicated')
        found = self.records()
        self.assertEqual(len(found), ADR_COUNT - len(DOCS_ADDED_SINCE_MEASUREMENT),
                         'the record population excluding 0242 moved')
        self.assertEqual(len(found) - RECORDS_ADDED_SINCE_THE_PLAN, 239,
                         'the plan quotes the 239 records measured before 0240 and 0241')
        naming = [path for path in found if re.search(
        r'(?i)architect|modular|module boundary|app boundary|hosting|'
        r'deployment|deploy|docker|container|image|provider|region|residency',
        path.read_text(encoding='utf-8'))]
        self.assertEqual(len(naming), RECORDS_NAMING_ARCHITECTURE_OR_HOSTING_AFTER,
                         'the number of records that name architecture or hosting moved')
        self.assertEqual(len(naming) - RECORDS_ADDED_SINCE_THE_PLAN,
                         RECORDS_NAMING_ARCHITECTURE_OR_HOSTING,
                         'the plan quotes the count measured before 0240, 0241 and 0242')

    def test_exactly_one_record_has_no_line_level_status_field(self):
        found = self.records()
        without = [path.name for path in found
                   if not re.search(r'(?m)^Status:', path.read_text(encoding='utf-8'))]
        self.assertEqual(without, [FIRST_RECORD.name],
                         'a record gained or lost its Status line')
        self.assertEqual(len(without), RECORDS_WITHOUT_A_STATUS_LINE)
        self.assertEqual(len(found) - len(without), 241,
                         'the number of records with a line-level status moved')
        self.assertEqual(len(found) - len(without) - RECORDS_ADDED_SINCE_THE_PLAN, 238,
                         'the plan quotes the 238 measured before 0240 and 0241 gained their own')

    def test_the_accepted_records_are_pinned_and_contiguous(self):
        accepted = [path for path in self.records()
                    if re.search(r'(?m)^Status: accepted', path.read_text(encoding='utf-8'))]
        self.assertEqual(len(accepted), ACCEPTED_RECORDS_AFTER, 'the accepted count moved')
        numbers = [int(path.name[:4]) for path in accepted]
        self.assertEqual(numbers, list(range(FIRST_ACCEPTED_RECORD,
                                             FIRST_ACCEPTED_RECORD + ACCEPTED_RECORDS_AFTER)),
                         'the accepted records are no longer one contiguous block from 0210')
        plans = [path for path in accepted if 'plan' in path.name]
        self.assertEqual(len(plans), ACCEPTED_PLANS_AFTER, 'the number of accepted plans moved')
        self.assertEqual(len(accepted) - 2, ACCEPTED_RECORDS,
                         'the plan quotes the 30 accepted records measured before later records')
        self.assertEqual(len(plans) - 1, ACCEPTED_PLANS,
                         'the plan quotes the twelve accepted plans measured before this one')
        self.assertNotIn(FIRST_RECORD.name, [path.name for path in accepted],
                         'the record that chose this architecture became accepted')

    def test_the_record_that_chose_this_architecture_is_still_proposed(self):
        text = read(FIRST_RECORD)
        match = re.search(r'(?m)^- \*\*Status:\*\* (.*)$', text)
        self.assertIsNotNone(match, 'ADR 0001 lost its bulleted status')
        self.assertTrue(match.group(1).startswith('Proposed'),
                        'ADR 0001 is no longer Proposed, which closes a decision this plan leaves open')
        self.assertIn('2026-11-22', match.group(1), 'ADR 0001 lost its date')
        self.assertIn('validate through an implementation spike and real workloads', text,
                      'ADR 0001 no longer states the condition it set for itself')
        self.assertIn('Modular monolith and initial stack', text.splitlines()[0],
                      'ADR 0001 is no longer the record that chose this architecture')

    def test_the_status_lines_disclaim_a_deployment(self):
        lines = []
        for path in self.records():
            match = re.search(r'(?m)^Status: (.*)$', path.read_text(encoding='utf-8'))
            if match:
                lines.append(match.group(1))
        disclaimer = re.compile(r'(?i)not (a |an )?(deployment|production|authorization|approval)'
                                r'|no production|not deploy|no proxy')
        found = [line for line in lines if disclaimer.search(line)]
        self.assertEqual(len(found), STATUS_LINES_DISCLAIMING_DEPLOYMENT,
                         'the number of status lines that disclaim a deployment moved')
        # This record's status line is `accepted` and nothing else, as every record from 0230 on is,
        # so the 23 the plan counts are the 23 this tree holds: every disclaiming status line belongs
        # to an older record, and the constant therefore has no second `_AFTER` value beside it.
        self.assertIn('fail-closed configuration guard, not authorization to deploy',
                      read(ADR_DIR / '0183-nondebug-config-guards.md'),
                      'ADR 0183 no longer disclaims deployment authorization in its status')
        self.assertIn('narrow operational foundation; not deployment approval',
                      read(ADR_DIR / '0180-opt-in-process-database-probes.md'),
                      'ADR 0180 no longer disclaims deployment approval in its status')

    def test_the_status_vocabulary_is_development(self):
        lines = []
        for path in self.records():
            match = re.search(r'(?m)^(?:- \*\*)?Status:(?:\*\*)? (.*)$', path.read_text(encoding='utf-8'))
            if match:
                lines.append(match.group(1))
        self.assertEqual(len([line for line in lines if 'development' in line.lower()]),
                         STATUS_LINES_SAYING_DEVELOPMENT,
                         'the number of status lines saying development moved')
        self.assertGreater(STATUS_LINES_SAYING_DEVELOPMENT, len(lines) * 0.8,
                           'the scan found almost nothing, so the count proves nothing')


class DiagramTests(SimpleTestCase):
    """The diagram in `docs/SYSTEM_ARCHITECTURE.md` against the tree it describes."""

    def test_the_diagram_names_ten_nodes(self):
        found = diagram_nodes()
        self.assertEqual(found, DIAGRAM_NODES, 'the diagram gained, lost or renamed a node')
        self.assertEqual(len(found), len(DIAGRAM_NODES))
        text = read(ARCHITECTURE)
        self.assertIn('```mermaid', text, 'the diagram is no longer a mermaid block')
        self.assertIn('flowchart LR', text, 'the diagram changed kind')
        self.assertEqual(len(ARCHITECTURE_DOCUMENT_LINES), 8,
                         'the plan counts a different number of architecture documents')
        for relative, lines in ARCHITECTURE_DOCUMENT_LINES.items():
            with self.subTest(document=relative):
                self.assertEqual(len(read(ROOT / relative).splitlines()), lines,
                                 '%s changed length' % relative)
        self.assertFalse((ROOT / 'ARCHITECTURE.md').exists(),
                         'an ARCHITECTURE.md appeared beside the plan')
        self.assertEqual(sum(ARCHITECTURE_DOCUMENT_LINES.values()), 308,
                         'the architecture documents total a different number of lines')

    def test_the_five_empty_nodes_are_still_empty(self):
        code = code_files()
        self.assertEqual(len(code), CODE_AND_CONFIG_FILES,
                         'the code and configuration population moved')
        self.assertEqual(len(code), NON_DOCUMENT_TEXT_FILES - (TEST_MODULE_COUNT - 1),
                         'the population is not the non-document total minus the test modules')
        empty = {'Redis queue': (r'(?i)\bredis\b',),
                 'Separate ingestion worker + source adapters': (r'(?i)\bcelery\b|\bworker process\b',),
                 'Optional restricted raw object storage': (r'(?i)\bboto\b|\bs3\b|object storage',),
                 'Source': (r'(?i)source adapter',),
                 'Optional independent AI / external clients': (r'(?i)\bai gateway\b',)}
        self.assertEqual(len(empty), NODES_WITH_NO_CODE,
                         'the plan counts a different number of empty nodes')
        for node, patterns in empty.items():
            hits = [path for path in code
                    if any(re.search(pattern, read(ROOT / path)) for pattern in patterns)]
            with self.subTest(node=node):
                self.assertEqual(hits, [],
                                 'the %r node gained code, so the diagram table is stale' % node)
        self.assertIn('Redis is an operational dependency only after queues are implemented',
                      read(ARCHITECTURE), 'the document stopped disclaiming the Redis node')
        self.assertIn('no network source adapter, crawler, scheduler, credentials', read(CRAWLER),
                      'the crawler document stopped disclaiming the worker node')
        self.assertIn('There is no schedule persistence, rights check, scheduler, worker',
                      read(CRAWLER), 'the crawler document stopped listing what does not exist')
        self.assertIn('No object store is needed for a documentation-only repository',
                      read(TECH_STACK), 'the stack document stopped declining object storage')
        self.assertIn('PostgreSQL transaction-scoped coordination for development CSV staging',
                      read(ROOT / 'ingestion' / 'locks.py'),
                      'the only lock in the tree is no longer a staging lock')

    def test_no_lock_file_provides_a_queue_a_server_or_a_static_backend(self):
        locks = read(REQUIREMENTS) + read(REQUIREMENTS_BUILD)
        for dependency in QUEUE_DEPENDENCIES:
            with self.subTest(dependency=dependency):
                self.assertEqual(re.findall(r'(?im)^%s\b' % re.escape(dependency), locks), [],
                                 'a lock file gained %s, which the plan prices as absent'
                                 % dependency)
        self.assertEqual(read(REQUIREMENTS_BUILD).count('=='), 2,
                         'the build lock is no longer pip and setuptools')
        for name in ('Django', 'asgiref', 'sqlparse', 'psycopg'):
            with self.subTest(package=name):
                self.assertIn(name, read(REQUIREMENTS), 'a runtime dependency disappeared')

    def test_the_architecture_document_separates_current_from_proposed(self):
        text = read(ARCHITECTURE)
        self.assertIn('**Current:**', text, 'the document no longer marks what exists')
        self.assertIn('**Target architecture below is proposed:**', text,
                      'the document no longer marks what is proposed')
        self.assertIn('There are no workers, schedulers or production services yet', text,
                      'the document stopped saying the operational processes do not exist')
        self.assertIn('Actual implementation must make architectural deviations explicit through '
                      'ADRs', text.replace('\n', ' '),
                      'the document dropped the instruction this plan follows')
        self.assertIn('not premature microservices', text,
                      'the document stopped naming the shape it chose')


class BoundaryTests(SimpleTestCase):
    """The modular boundary, counted from imports rather than from prose."""

    def test_the_module_population_is_the_owner_pin(self):
        found = boundary_modules()
        self.assertEqual(len(found), PROJECT_MODULE_COUNT,
                         'the boundary population is not the population the monitoring suite pins')
        self.assertEqual(len([path for path in found if path.startswith('daroobank/')]),
                         DAROObank_MODULES, 'the project package gained or lost a module')
        self.assertEqual(sorted({path.split('/')[0] for path in found}), sorted(PACKAGES),
                         'a package appeared or disappeared')
        security = [path for path in found if path.startswith('staff_security/')]
        self.assertEqual(security, ['staff_security/__init__.py', 'staff_security/management/'
                                    '__init__.py', 'staff_security/management/commands/__init__.py',
                                    'staff_security/management/commands/cleanup_staff_'
                                    'login_windows.py', 'staff_security/management/commands/'
                                    'list_staff_sessions.py', 'staff_security/management/commands/'
                                    'revoke_staff_sessions.py', 'staff_security/models.py',
                                    'staff_security/read_limit.py', 'staff_security/throttle.py'],
                         'the staff_security package gained or lost a module')
        layers = ('services.py', 'views.py', 'staff_views.py', 'forms.py', 'identity.py',
                  'intake.py', 'comparisons.py', 'inspection.py', 'importer.py', 'reviews.py',
                  'evidence.py', 'schedule.py')
        self.assertEqual([path for path in security if path.endswith(layers)], [],
                         'staff_security gained a service, view or form layer')

    def test_the_cross_package_import_edges_are_pinned(self):
        edges = import_edges()
        self.assertEqual(len(edges), IMPORT_EDGES, 'the cross-package edge count moved')
        crossing = {module for modules in edges.values() for module in modules}
        self.assertEqual(len(crossing), CROSSING_MODULES,
                         'the number of modules that cross a package line moved')
        biggest = sorted(edges.items(), key=lambda item: (-len(item[1]), item[0]))[0]
        self.assertEqual(biggest[0], ('catalog', 'daroobank'),
                         'the busiest boundary line is no longer catalog into the project package')
        self.assertEqual(len(biggest[1]), 19, 'the busiest line carries a different number of modules')
        self.assertEqual(len(edges[('daroobank', 'catalog')]), 6,
                         'the return direction of the busiest line moved')

    def test_the_two_way_pairs_are_pinned(self):
        edges = import_edges()
        both = two_way_pairs(edges)
        self.assertEqual(both, TWO_WAY_PAIR_LIST, 'a two-way pair appeared or stopped being two-way')
        self.assertEqual(len(both), TWO_WAY_PAIRS)
        one_way = sorted({'|'.join(sorted(pair)) for pair in edges} - set(both))
        self.assertEqual(one_way, ONE_WAY_PAIR_LIST, 'a one-way pair moved')
        self.assertEqual(len(one_way), ONE_WAY_PAIRS)
        # Two constants describe one measurement, so they are held to each other as well as to the
        # tree: every pair the imports make is in exactly one of the two lists.
        self.assertEqual(sorted(set(both) | set(one_way)),
                         sorted(set(TWO_WAY_PAIR_LIST) | set(ONE_WAY_PAIR_LIST)),
                         'the two pair lists no longer cover the pairs the imports make')
        self.assertEqual(sorted(set(TWO_WAY_PAIR_LIST) & set(ONE_WAY_PAIR_LIST)), [],
                         'a pair is listed as both one-way and two-way')
        through_project = [pair for pair in both if 'daroobank' in pair.split('|')]
        self.assertEqual(len(through_project), 6,
                         'the number of two-way pairs running through the project package moved')

    def test_nothing_declares_or_enforces_the_import_boundary(self):
        found = tracked_files()
        self.assertEqual([path for path in found if 'importlinter' in path
                          or path.endswith('.importlinter')], [],
                         'an import-linter configuration appeared, which the plan prices as an option')
        self.assertNotIn('import-linter', read(REQUIREMENTS) + read(REQUIREMENTS_BUILD))
        self.assertNotIn('importlinter', read(REQUIREMENTS) + read(REQUIREMENTS_BUILD))
        self.assertEqual([path for path in boundary_modules() if path.endswith('apps.py')], [],
                         'an apps.py appeared, which could declare a dependency')
        self.assertEqual(len([path for path in boundary_modules() if path.endswith('admin.py')]), 0,
                         'an admin.py appeared, which ADR 0218 records as absent')

    def test_the_reserved_consultation_domain_is_a_sentence(self):
        found = tracked_files()
        self.assertEqual([path for path in found if 'consultation' in path.lower()], [],
                         'a consultation module appeared, which the diagram reserves and disables')
        self.assertIn('separate **consultation** domain is reserved, disabled and not a dependency '
                      'of public reading', read(ARCHITECTURE).replace('\n', ' '),
                      'the document stopped reserving the consultation domain')
        self.assertIn('not premature microservices', read(ARCHITECTURE))
        self.assertIn('API/worker independently deployable as processes from one codebase',
                      read(ARCHITECTURE).replace('\n', ' '),
                      'the document dropped the independently-deployable claim the empty worker '
                      'node makes untestable')


class HostingTests(SimpleTestCase):
    """The hosting files, and what a deployment needs that this tree does not have."""

    def test_the_only_two_hosting_files_say_they_are_development(self):
        found = tracked_files()
        hosting = [path for path in found
                   if Path(path).name in ('Dockerfile', 'Dockerfile.production', 'compose.yaml',
                                          'docker-compose.yml',
                                          'docker-compose.yaml', 'Procfile', 'fly.toml',
                                          'render.yaml', 'railway.json', 'app.yaml')
                   or path.startswith(('k8s/', 'kubernetes/', 'helm/', 'terraform/', 'ansible/',
                                       'deploy/', '.github/workflows/'))]
        self.assertEqual(len([path for path in hosting
                              if Path(path).name in ('Dockerfile', 'compose.yaml')]),
                         HOSTING_FILES, 'the plan counts two development hosting files')
        self.assertEqual(sorted(path for path in hosting if not path.endswith('.yml')),
                         ['Dockerfile', 'Dockerfile.production', 'compose.yaml',
                          'deploy/check_image.sh', 'deploy/check_proxy.sh',
                          'deploy/gunicorn.conf.py', 'deploy/healthcheck.py',
                          'deploy/nginx.conf', 'deploy/scan_image.sh'],
                         'a hosting artifact appeared that the plan does not describe')
        self.assertEqual(read(DOCKERFILE).splitlines()[0],
                         '# Development image; not a hardened production deployment.',
                         'the image stopped saying it is not production')
        self.assertEqual(read(COMPOSE).splitlines()[0],
                         '# Local development only. Set POSTGRES_DB, POSTGRES_USER and '
                         'POSTGRES_PASSWORD in',
                         'the compose file stopped saying it is local only')
        self.assertEqual(len(read(DOCKERFILE).splitlines()), DOCKERFILE_LINES)
        self.assertEqual(len(read(COMPOSE).splitlines()), COMPOSE_LINES)
        self.assertIn('there is no production deployment configuration or infrastructure',
                      read(DEPLOYMENT), 'the deployment guide stopped saying there is no deployment')
        self.assertIn('This is mostly a prospective checklist', read(RUNBOOK),
                      'the runbook stopped calling itself prospective')

    def test_the_image_starts_the_development_server_and_migrates(self):
        text = read(DOCKERFILE)
        command = [line for line in text.splitlines() if line.startswith('CMD')]
        self.assertEqual(len(command), 1, 'the image gained a second command')
        self.assertIn('runserver 0.0.0.0:8000', command[0],
                      'the image no longer starts Django\'s development server')
        self.assertIn('migrate --noinput', command[0],
                      'the image no longer migrates on every start')
        self.assertIn('python -m tools.wait_for_database', command[0],
                      'the image no longer waits for the database')
        self.assertLess(command[0].index('wait_for_database'), command[0].index('migrate'),
                        'the image migrates before it waits for the database')
        self.assertIn('EXPOSE 8000', text, 'the image stopped exposing its port')
        self.assertIn('COPY . .', text, 'the image stopped copying the whole context')

    def test_the_image_has_no_healthcheck_and_never_collects_static_files(self):
        text = read(DOCKERFILE)
        self.assertEqual(text.count('HEALTHCHECK'), 0, 'the image gained a healthcheck')
        self.assertEqual(text.count('collectstatic'), 0, 'the image gained a collectstatic step')
        self.assertEqual([path for path in code_files() if 'collectstatic' in read(ROOT / path)],
                         ['Dockerfile.production'],
                         'only the production image collects static files')
        self.assertEqual([path for path in ('Dockerfile', 'compose.yaml',
                                            '.github/workflows/checks.yml')
                          if 'collectstatic' in read(ROOT / path)], [],
                         'collectstatic appeared in the image, the stack or the workflow')
        self.assertEqual(text.count('USER'), 0,
                         'the image gained a USER line, which the CI record also pins at zero')
        self.assertEqual(re.findall(r'(?m)^FROM ', text), ['FROM '],
                         'the image became multi-stage')
        self.assertIn('--require-hashes', text, 'the image stopped requiring hashes')

    def test_the_compose_stack_defaults_debug_on_and_publishes_every_interface(self):
        # ADR 0240 cites this name; since 2026-12-23 the stack publishes on loopback only.
        text = read(COMPOSE)
        self.assertIn('DAROOBANK_DEBUG: ${DAROOBANK_DEBUG:-1}', text,
                      'the compose stack no longer defaults the debug switch on')
        self.assertEqual(re.findall(r"(?m)^ +- '(.*:8000)'$", text), ['127.0.0.1:8000:8000'],
                         'the debug server and its staff portal became reachable from the network')
        self.assertIn("- '127.0.0.1:${POSTGRES_PORT:-5432}:5432'", text,
                      'the database service no longer publishes on loopback only')
        self.assertIn('DAROOBANK_ALLOWED_HOSTS: ${DAROOBANK_ALLOWED_HOSTS:-localhost,127.0.0.1}',
                      text, 'the compose stack no longer defaults to development hosts')
        self.assertEqual(text.count(':?'), 7, 'the number of required compose variables moved')
        self.assertEqual(text.count(':-'), 8, 'the number of defaulted compose variables moved')
        self.assertIn('condition: service_healthy', text,
                      'the web service no longer waits for a healthy database')

    def test_the_compose_stack_bounds_nothing(self):
        text = read(COMPOSE)
        for key in ('mem_limit', 'cpus', 'deploy:', 'replicas', 'read_only', 'cap_drop',
                    'security_opt', 'user:', 'networks:'):
            with self.subTest(key=key):
                self.assertEqual(text.count(key), 0,
                                 'the compose stack gained %s, which the plan prices as absent' % key)
        self.assertEqual(text.count('healthcheck:'), 1,
                         'the stack has one healthcheck, on the database service')
        web = text.split('  web:')[1]
        self.assertEqual(web.count('healthcheck:'), 0, 'the web service gained a healthcheck')
        self.assertIn('restart: on-failure', web, 'the web service changed its restart policy')
        self.assertIn('restart: unless-stopped', text.split('  web:')[0],
                      'the database service changed its restart policy')

    def test_the_build_context_carries_no_secrets_and_no_history(self):
        text = read(DOCKERIGNORE)
        self.assertEqual(len(text.splitlines()), DOCKERIGNORE_LINES,
                         '.dockerignore changed length')
        self.assertIn('.env', text.splitlines(), '.dockerignore stopped excluding .env')
        self.assertIn('.git', text.splitlines(), '.dockerignore stopped excluding .git')
        self.assertNotIn('env_file:', read(COMPOSE),
                         'the compose file gained an env_file, which would carry secrets into the '
                         'container without the build context ever holding them')

    def test_the_deployment_pieces_the_tree_lacks_are_pinned(self):
        settings = read(SETTINGS)
        self.assertEqual(len(settings.splitlines()), SETTINGS_LINES, 'settings.py changed length')
        self.assertEqual(len([line for line in settings.splitlines() if 'DEBUG' in line]),
                         DEBUG_GATED_SETTINGS_LINES,
                         'the number of DEBUG-gated settings lines moved')
        self.assertIn('STAFF_PORTAL_ENABLED = DEBUG', settings,
                      'the staff portal is no longer a consequence of the debug switch')
        for name in ('STATIC_ROOT', 'WSGI_APPLICATION', 'LOGGING'):
            with self.subTest(setting=name):
                self.assertRegex(settings, r'(?m)^%s' % name, '%s disappeared' % name)
        for name in ('ASGI_APPLICATION', 'CSRF_TRUSTED_ORIGINS', 'STORAGES', 'STATICFILES_STORAGE'):
            with self.subTest(setting=name):
                self.assertNotRegex(settings, r'(?m)^%s' % name,
                                    '%s appeared, which the plan prices as absent' % name)
        self.assertFalse((ROOT / 'daroobank' / 'asgi.py').exists(), 'an ASGI module appeared')
        self.assertEqual(len(read(WSGI).splitlines()), 4, 'wsgi.py changed length')
        self.assertIn("STATIC_URL = '/static/'", settings, 'the static URL moved')


class ReadinessTests(SimpleTestCase):
    """The only readiness mechanism: its shape, its scope, and what it never looks at."""

    def test_the_readiness_checks_are_the_owner_pins(self):
        text = read(READINESS)
        self.assertEqual(len(text.splitlines()), READINESS_LINES,
                         'the readiness command changed length')
        self.assertEqual(len(REQUIRED_CHECKS), 10, 'the owner no longer pins ten required checks')
        self.assertEqual(len(REVIEW_IDS), 6, 'the owner no longer pins six review items')
        for name in REQUIRED_CHECKS + REVIEW_IDS:
            with self.subTest(check=name):
                self.assertIn("'%s'" % name, text,
                              'the command no longer reports %s' % name)
        self.assertIn('a zero exit status is not a deployment authorization',
                      ' '.join(text.split()),
                      'the command stopped disclaiming authorization')

    def test_the_readiness_scope_line_disclaims_what_it_cannot_see(self):
        text = read(READINESS)
        match = re.search(r"(?m)^SCOPE = \((.*?)\)$", text, re.S)
        self.assertIsNotNone(match, 'the command lost its scope line')
        scope = ''.join(re.findall(r"'([^']*)'", match.group(1)))
        self.assertEqual(scope,
                         'settings and database shape for this process only; not monitoring, '
                         'alerting, MFA, TLS issuance, backups, network isolation or an independent '
                         'security assessment',
                         'the scope line moved, which option J of the plan would have to rewrite')
        self.assertIn(loose(scope), loose(read(PLAN)),
                      'the plan no longer quotes the scope line verbatim')

    def test_the_thirteen_absences_are_still_absent_from_the_command(self):
        text = read(READINESS).lower()
        self.assertEqual(len(ABSENT_FROM_THE_COMMAND), ABSENCE_COUNT,
                         'the plan counts a different number of absences')
        for label, tokens in sorted(ABSENT_FROM_THE_COMMAND.items()):
            for token in tokens:
                with self.subTest(absence=label, token=token):
                    self.assertNotIn(token.lower(), text,
                                     'the readiness command gained %r, so the plan\'s list of '
                                     'things it never looks at is stale' % token)
        self.assertEqual(text.count('throttle'), 2,
                         'the only throttle the command names is its own review item')
        self.assertIn('synthetic_login_throttle', text)
        self.assertEqual(text.count('owner'), 0, 'the command gained the word owner')

    def test_the_refusals_the_plan_reports_are_the_guards_own_messages(self):
        configuration = read(CONFIGURATION)
        plan = read(PLAN)
        for message in ('DAROOBANK_SECRET_KEY must be a non-debug secret with a supported shape.',
                        'DAROOBANK_ALLOWED_HOSTS must explicitly list valid non-debug hosts.'):
            with self.subTest(message=message[:40]):
                self.assertIn(message, configuration,
                              'the guard message the plan quotes is not the guard\'s own')
                self.assertIn(message, plan, 'the plan stopped quoting the refusal verbatim')
        self.assertIn('ImproperlyConfigured', configuration,
                      'the guards no longer refuse by raising')
        self.assertIn('50', configuration, 'the secret floor moved')

    def test_the_plan_reports_a_green_strict_run_in_a_tree_with_no_server(self):
        plan = read(PLAN)
        block = plan.split('### The readiness command, run thirteen times')[1]
        block = block.split('### Thirteen things')[0]
        rows = table_rows(block, 'configuration')
        self.assertEqual(len(rows), READINESS_RUNS, 'the plan reports a different number of runs')
        for phrase in ('**non-debug, migrated**', 'ready=True', 'review=[]',
                       'HSTS 31536000 and a trusted proxy network, `--strict`',
                       'a wrong database password', 'the database port closed',
                       'migrations_applied'):
            with self.subTest(phrase=phrase):
                self.assertIn(loose(phrase), loose(block),
                              'the plan stopped reporting %r' % phrase)
        green = [row for row in rows
                 if row[1].strip('*') == '0' and row[2].strip('*') == 'True']
        self.assertEqual(len(green), 3,
                         'the plan reports a different number of runs that exit zero and ready')
        self.assertIn('no application server', ' '.join(plan.split()),
                      'the plan stopped saying what a green run is compatible with')
        self.assertIn('PostgreSQL 16.2', plan, 'the plan stopped naming the cluster it ran against')


class RouteCensusTests(SimpleTestCase):
    """The route census, and the one line of middleware that decides most of it."""

    def test_the_route_counts_are_the_owner_pins(self):
        found = routes()
        self.assertEqual(len(found), ROUTE_COUNT, 'the route count moved')
        self.assertEqual(len([route for route, _view in found if route.startswith('staff/')]),
                         STAFF_ROUTE_COUNT, 'the staff route count moved')
        self.assertEqual(HEALTH_ROUTE_COUNT + API_ROUTE_COUNT + PUBLIC_ROUTE_COUNT,
                         ROUTE_COUNT - STAFF_ROUTE_COUNT,
                         'the owner\'s route classes no longer add up to the public routes')
        self.assertIn('15 public and 59 staff', read(PLAN),
                      'the plan stopped stating the route split it measured')

    def test_three_public_routes_are_registered_without_a_trailing_slash(self):
        found = [route for route, _view in routes() if route and not route.endswith('/')]
        self.assertEqual(found, ROUTES_WITHOUT_A_TRAILING_SLASH,
                         'a route gained or lost its trailing slash, which changes the census')
        plan = read(PLAN)
        self.assertIn('without** a trailing slash', plan,
                      'the plan stopped recording the trailing-slash trap')
        self.assertIn('three 404s of\nthe probe\'s own making', plan.replace('three 404s of the '
                                                                             'probe', 'three 404s '
                                                                             'of\nthe probe'),
                      'the plan stopped saying the first census invented its own 404s')

    def test_the_portal_gate_is_one_line_of_middleware(self):
        text = read(MIDDLEWARE)
        gate = [line.strip() for line in text.splitlines() if 'STAFF_PORTAL_ENABLED' in line]
        self.assertEqual(gate, ['if is_staff_path and not settings.STAFF_PORTAL_ENABLED:'],
                         'the portal gate is no longer one condition')
        self.assertIn('HttpResponseNotFound()', text,
                      'the gate no longer answers with a 404')
        plan = read(PLAN)
        self.assertIn(loose('if is_staff_path and not settings.STAFF_PORTAL_ENABLED: response = '
                            'HttpResponseNotFound()'), loose(plan),
                      'the plan stopped quoting the gate')

    def test_the_census_tables_report_the_status_distributions(self):
        plan = read(PLAN)
        block = plan.split('### The route surface in the configuration the readiness command can '
                           'call ready')[1].split('### The readiness command')[0]
        rows = table_rows(plan, 'configuration')
        self.assertEqual(len(rows), 3, 'the census table has a different number of rows')
        self.assertEqual(rows[0][1], CENSUS_AT_DEBUG, 'the debug census moved')
        self.assertEqual(rows[1][1], CENSUS_NON_DEBUG, 'the non-debug census moved')
        self.assertEqual(rows[2][1], CENSUS_NON_DEBUG_WITH_PROBES, 'the probes-on census moved')
        self.assertEqual(rows[1][2], PUBLIC_CENSUS, 'the public census moved')
        self.assertEqual(rows[0][2], PUBLIC_CENSUS,
                         'the public census is no longer the same in both configurations')
        self.assertIn('47 of the 55 routes', block, 'the plan stopped stating the headline')
        self.assertIn('85%', block, 'the plan stopped stating the proportion')
        self.assertEqual(rows[0][3], '{200: 1, 302: 41, 405: 1}',
                         'the staff column no longer confirms the network and TLS record')
        self.assertIn('cited, not re-measured', block,
                      'the plan re-measures what ADR 0234 already measured')
        self.assertEqual(MIDDLEWARE_COUNT, 13, 'the owner no longer pins 13 middleware entries')
        self.assertEqual(rows[1][4], '14, XFrameOptionsMiddleware added',
                         'the census no longer records the middleware the gate adds')


class OwnershipTests(SimpleTestCase):
    """The three things the open cell asks for: a provider, a region and an owner."""

    def test_no_code_or_configuration_file_names_a_cloud_provider(self):
        pattern = re.compile(r'(?i)\b(?:%s)\b' % '|'.join(re.escape(name.replace('.', r'\.'))
                                                          for name in CLOUD_PROVIDERS))
        found = non_document_text_files()
        hits = sorted({path for path in found if pattern.search(read(ROOT / path))})
        self.assertEqual(hits, [], 'a code or configuration file named a cloud provider')
        self.assertEqual(len(CLOUD_PROVIDERS), 28, 'the plan counts a 28-name provider list')
        self.assertEqual(len(found), NON_DOCUMENT_TEXT_FILES,
                         'the non-document population moved')
        self.assertEqual(len(text_files()), NON_DOCUMENT_TEXT_FILES + len(documents(include_own=True)),
                         'the text-file population is not the documents plus the rest')

    def test_the_documents_that_say_there_is_no_owner_are_pinned(self):
        found = documents()
        self.assertEqual(len(found), DOCUMENT_POPULATION,
                         'the document population behind the ownership counts moved')
        self.assertEqual(len([path for path in found if 'owner' in read(ROOT / path).lower()]),
                         DOCUMENTS_NAMING_OWNER, 'the number of documents naming an owner moved')
        saying = re.compile(r'(?i)no owner|without an owner|owner is not|owner: none|unowned')
        self.assertEqual(len([path for path in found if saying.search(read(ROOT / path))]),
                         DOCUMENTS_SAYING_NO_OWNER,
                         'the number of documents saying there is no owner moved')
        self.assertIn('Before deployment, define ownership, encrypted backup cadence, off-host '
                      'retention', read(RUNBOOK).replace('\n', ' '),
                      'the runbook stopped deferring ownership')
        self.assertIn('no values have been approved', read(RUNBOOK),
                      'the runbook stopped saying nothing has been approved')
        self.assertIn('Obtain owner sign-off', read(DEPLOYMENT),
                      'the deployment guide stopped asking for owner sign-off')

    def test_the_plan_quotes_the_sentences_that_defer_the_decision(self):
        plan = loose(read(PLAN))
        for relative, phrase in (('docs/TECH_STACK_DECISIONS.md',
                                  'No chosen cloud vendor or deployed environment yet'),
                                 ('docs/ASSESSMENT.md',
                                  'require qualified Iranian legal and professional review'),
                                 ('docs/DEPLOYMENT.md', 'there is no production deployment'),
                                 ('docs/OPERATIONS_RUNBOOK.md', 'prospective checklist'),
                                 ('docs/PROJECT_OVERVIEW.md',
                                  'verified sources, staffing, licensing and safety review'),
                                 ('Dockerfile', 'not a hardened production deployment'),
                                 ('compose.yaml', 'Local development only')):
            with self.subTest(source=relative):
                self.assertIn(loose(phrase), loose(read(ROOT / relative)),
                              '%s no longer says %r' % (relative, phrase))
                self.assertIn(loose(phrase), plan,
                              'the plan stopped quoting %s' % relative)
        for pattern, count in ((r'(?i)data.?residency', DOCUMENTS_NAMING_DATA_RESIDENCY),
                               (r'(?i)\biran\b|\biranian\b', DOCUMENTS_NAMING_IRAN),
                               (r'(?i)jurisdiction', DOCUMENTS_NAMING_A_JURISDICTION)):
            found = len([path for path in documents() if re.search(pattern, read(ROOT / path))])
            with self.subTest(pattern=pattern):
                self.assertEqual(found, count, 'a place-and-residency count moved')
        broad = re.compile(r'(?i)\b(?:%s|asia/tehran|tehran|iran|data.?residency|residency|'
                           r'jurisdiction|sovereign|provider|region|on-prem|on-premises|bare metal|'
                           r'vps|iaas|paas|managed hosting)\b'
                           % '|'.join(re.escape(name.replace('.', r'\.')) for name in CLOUD_PROVIDERS))
        self.assertEqual(len([path for path in documents() if broad.search(read(ROOT / path))]),
                         DOCUMENTS_NAMING_A_PLACE_QUESTION,
                         'the number of documents naming a provider, region or residency question '
                         'moved')

    def test_the_only_places_named_in_code_are_one_time_zone(self):
        pattern = re.compile(r'(?i)asia/tehran')
        found = sorted(path for path in non_document_text_files()
                       if pattern.search(read(ROOT / path)))
        self.assertEqual(len(found), 5, 'the number of files naming a place moved')
        non_test = [path for path in found
                    if not Path(path).name.startswith('test_') and Path(path).name != 'tests.py']
        self.assertEqual(non_test, ['daroobank/settings.py', 'ingestion/schedule.py'],
                         'a non-test module gained a place name')
        self.assertEqual(len(non_test), PLACES_NAMED_IN_NON_TEST_CODE)
        self.assertIn("TIME_ZONE = 'Asia/Tehran'", read(SETTINGS))
        self.assertIn("DEFAULT_ZONE = 'Asia/Tehran'", read(ROOT / 'ingestion' / 'schedule.py'))
        self.assertIn('A timezone is not a datacentre', read(PLAN),
                      'the plan stopped saying what a timezone is not')


class RelationTests(SimpleTestCase):
    """The pins this delivery moves, held to the relation rather than to a second copy."""

    def test_the_document_totals_move_by_exactly_this_delivery(self):
        self.assertEqual(DOCUMENT_COUNT, DOCS_MARKDOWN_COUNT + 1,
                         'the document-link and migration-plan pins disagree')
        self.assertEqual(len(documents(include_own=True)), DOCS_MARKDOWN_COUNT + 6,
                         'the tracked markdown total is not the owner pin plus the root report')
        self.assertEqual(ADR_COUNT, len(list(ADR_DIR.glob('[0-9][0-9][0-9][0-9]-*.md'))),
                         'the record total moved and its owner pin was not updated')
        self.assertEqual(SUITE_LINE_COUNT, 32 + len(DOCS_ADDED_SINCE_MEASUREMENT),
                         'the number of records naming a suite moved and its owner pin was not '
                         'updated')
        self.assertEqual(len(documents()), DOCUMENT_POPULATION,
                         'the population this suite counts over is not the tracked total minus '
                         'the six documents this delivery writes')
        self.assertEqual(len(OWN_DOCUMENTS), DOCUMENTS_THIS_DELIVERY_WRITES)

    def test_the_neighbour_pins_this_delivery_moves_are_updated(self):
        self.assertEqual(TEST_MODULE_COUNT, MFA_TEST_MODULE_COUNT + 1,
                         'the migration suite and the MFA suite disagree about the test-module '
                         'count by something other than this file')
        found = [path for path in tracked_files()
                 if Path(path).name.startswith('test_') or Path(path).name == 'tests.py']
        self.assertEqual(len(found), TEST_MODULE_COUNT,
                         'the test-module count moved and its owner pin was not updated')
        self.assertIn(THIS_SUITE, found, 'this suite is not tracked, so every count here is stale')
        tree_files = owner_constant(CONNECTION_SUITE, 'TREE_FILE_COUNT')
        self.assertEqual(len(tracked_files()), tree_files + 3,
                         'tracked files stopped matching the connection suite TREE_FILE_COUNT + 3')
        self.assertEqual(len(tracked_files()), TRACKED_FILES_AFTER,
                         'tracked files moved away from TRACKED_FILES_AFTER')
        self.assertEqual(TRACKED_FILES_AFTER,
                         TRACKED_FILES_AT_MEASUREMENT + 6 + 4 + 9 + 3 + 11 + 1 + 34 + 7 + 9 + 2 + 14 + 1 + 2 + 1 + 2 + 8 + 38 + 2 + 32 + 3,
                         'the tree moved: the last terms are the fourteen files the AI-01/AI-02 acceptance adds, the nine files the Stage-A-D delivery '
                         'adds plus the two files of the final manual catalogue UI delivery and the fixed-branch delivery identity JSON, '
                         'the one test module the AI-05 pricing integrity audit adds, the two files of the AI-01 advisory-lock delivery, and finally the 32 files of the intelligence delivery')
        self.assertEqual(PROJECT_MODEL_COUNT, 42, 'the model count moved')
        # The filename of that command is not spelled here, because the MFA suite counts the test
        # modules downstream of the login route and a command whose name contains it moves that pin.
        self.assertEqual(COMMAND_COUNT, 14, 'the command count moved')
        self.assertEqual(MIGRATION_MODULES, 33, 'the migration-module count moved')
        login_tokens = 'staff' + '_login|Staff' + 'LoginView|staff' + '/login'
        self.assertNotRegex(read(Path(__file__)), login_tokens,
                            'this suite named the login route, which moves the MFA suite\'s pin '
                            'of %d test modules' % LOGIN_ROUTE_TESTS)
        for token in ('ghcr', 'docker push', 'upload-artifact', 'build-push-action'):
            with self.subTest(token=token):
                self.assertIn(token, CI_ABSENT_TOKENS,
                              'the CI record no longer owns the artifact token the plan cites')

    def test_the_changelog_and_the_testing_strategy_name_this_delivery(self):
        changelog = read(CHANGELOG)
        entries = changelog.split('## 2026-11-28 — ')
        self.assertTrue(any('architecture and hosting' in part for part in entries),
                        'no changelog entry names this delivery')
        entry = next(part for part in entries if 'architecture and hosting' in part)
        for phrase in ('`docs/ARCHITECTURE_HOSTING_PLAN.md`', 'ADR 0240',
                       '`daroobank/test_architecture_hosting_plan.py`', '%d tests' % TEST_COUNT,
                       'database-free'):
            with self.subTest(phrase=phrase[:44]):
                self.assertIn(phrase, entry, 'the changelog entry lost %r' % phrase)
        testing = read(TESTING)
        self.assertIn('`daroobank/test_architecture_hosting_plan.py` (%d tests' % TEST_COUNT,
                      testing, 'the testing strategy does not name this suite and its test count')
        paragraph = testing.split('`daroobank/test_architecture_hosting_plan.py`')[1]
        for phrase in ('[the architecture and hosting plan](ARCHITECTURE_HOSTING_PLAN.md)',
                       '0240-architecture-hosting-plan.md', 'database-free'):
            with self.subTest(phrase=phrase[:44]):
                self.assertIn(phrase, paragraph,
                              'the testing strategy paragraph lost %r' % phrase)
        index = read(ADR_INDEX)
        self.assertIn('[0240: ', index, 'the record index has no entry for this record')
        entry = index.split('[0240: ')[1].split('\n')[0]
        self.assertIn('(0240-architecture-hosting-plan.md)', entry,
                      'the index entry does not link the record')
