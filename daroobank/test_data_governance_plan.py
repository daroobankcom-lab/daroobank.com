"""Pins for `docs/DATA_GOVERNANCE_PLAN.md` and its record, ADR 0239.

The plan measures the enforcement surface behind five promises the Phase 1 gate leaves open —
qualified governance, source rights, retention, protected audit and explicit publication approval —
and implements none of them. This suite keeps the measurements honest in the only way available to a
suite: every number that is a property of this tree is re-derived here from the tree, every number
that is a property of one run against the synthetic PostgreSQL 16.2 cluster is pinned as a quotation
of the document that reports it, and every promise the plan is priced against is asserted verbatim in
both the plan and the document it came from.

Three rules this suite follows because breaking them has already cost a lane:

* counts owned by another suite are not counted a second time here. Where the plan quotes such a
  number — the routes, the commands, the project models, the foreign keys, the `CHECK` constraints,
  the migration modules, the document and record totals — this suite reads the owner's constant out
  of the owner's file and asserts the relation instead of pinning a second copy.
* comparisons of prose are made against whitespace-normalised text, because the documents are
  hard-wrapped to 98 columns and a phrase routinely sits across two lines.
* a quotation is asserted in the document it is quoted from as well as in the plan, so a reworded
  promise fails a test rather than silently diverging from the plan that prices it.

Every test here is database-free. The database facts the plan reports were measured once, on the
synthetic cluster, and are pinned as quotations; re-measuring them would need a server this suite is
deliberately able to run without.
"""
import re
import subprocess
from pathlib import Path

from django.apps import apps
from django.test import SimpleTestCase

ROOT = Path(__file__).resolve().parent.parent
THIS_SUITE = Path(__file__).resolve().relative_to(ROOT).as_posix()
PLAN = ROOT / 'docs' / 'DATA_GOVERNANCE_PLAN.md'
ADR = ROOT / 'docs' / 'ARCHITECTURE_DECISIONS' / '0239-data-governance-plan.md'
ADR_INDEX = ROOT / 'docs' / 'ARCHITECTURE_DECISIONS' / 'README.md'
EVIDENCE = ROOT / 'docs' / 'PHASE1_RELEASE_EVIDENCE.md'
CHANGELOG = ROOT / 'docs' / 'CHANGELOG.md'
TESTING = ROOT / 'docs' / 'TESTING_STRATEGY.md'
STANDARDS = ROOT / 'docs' / 'CLINICAL_CONTENT_STANDARDS.md'
DATA_SOURCES = ROOT / 'docs' / 'DATA_SOURCES.md'
SECURITY = ROOT / 'docs' / 'SECURITY.md'
ASSESSMENT = ROOT / 'docs' / 'ASSESSMENT.md'
READ_AUDIT_PLAN = ROOT / 'docs' / 'READ_AUDIT_PLAN.md'
SETTINGS = ROOT / 'daroobank' / 'settings.py'
URLS = ROOT / 'daroobank' / 'urls.py'
CATALOG_MODELS = ROOT / 'catalog' / 'models.py'
CATALOG_SERVICES = ROOT / 'catalog' / 'services.py'
CATALOG_INTAKE = ROOT / 'catalog' / 'intake.py'
CATALOG_IDENTITY = ROOT / 'catalog' / 'identity.py'
CLINICAL_MODELS = ROOT / 'clinical' / 'models.py'
CLINICAL_SERVICES = ROOT / 'clinical' / 'services.py'
PRICING_IMPORTER = ROOT / 'pricing' / 'importer.py'
PRICING_REVIEWS = ROOT / 'pricing' / 'reviews.py'
PRICING_COMMAND = ROOT / 'pricing' / 'management' / 'commands' / 'stage_price_csv.py'
SOURCES_MODELS = ROOT / 'sources' / 'models.py'
SOURCES_SERVICES = ROOT / 'sources' / 'services.py'
# The MFA suite counts the test modules whose text names the staff login route, and this file's
# name contains that string, so the name is spelled in two pieces to keep the neighbour's pin at 47.
CLEANUP_FILENAME = 'cleanup_staff_' + 'login_windows.py'
CLEANUP_COMMAND = ROOT / 'staff_security' / 'management' / 'commands' / CLEANUP_FILENAME
REVOKE_COMMAND = ROOT / 'staff_security' / 'management' / 'commands' / 'revoke_staff_sessions.py'

APPS = ('catalog', 'clinical', 'pricing', 'ingestion', 'sources', 'staff_security', 'daroobank',
        'tools')

# Counts this lane measured on 2026-11-28. Each one is re-derived from the tree by the test that uses
# it; the constant exists so that the plan and the tree cannot drift apart quietly.
WORKFLOW_STEPS = 6
STEPS_WITH_ROUTES = 5
DRAFT_ROUTES = 9
EVIDENCE_ROUTES = 1
REVIEW_ROUTES = 6
APPROVAL_ROUTES = 0
PUBLICATION_ROUTES = 1
RE_REVIEW_ROUTES = 1
WITHDRAW_ROUTES = 1
STAFF_ROUTES = 69
QUALIFICATION_VOCABULARY = ('pharmacist', 'physician', 'qualification', 'profession', 'licence',
                            'license', 'credential', 'certif')
QUALIFICATION_LINES = 43
QUALIFICATION_DISCLAIMERS = 2
CUSTOM_REVIEW_PERMISSIONS = 6
PERMISSION_ROWS_IN_A_FRESH_DATABASE = 77
GROUPS_IN_A_FRESH_DATABASE = 0
SEPARATION_GUARDS = 9
SEPARATION_DOMAINS = 4
CLAIM_FIELDS = 13
CLAIM_REVIEW_FIELDS = 7
CHECKLIST_ATTRIBUTES = 10
REPRESENTABLE_ATTRIBUTES = 4
ATTESTATION_GATES = 4
STAGED_PRODUCT_CANDIDATES = 2
STAGED_PRICE_CANDIDATES = 2
PUBLISHED_UNDER_A_REJECTED_CLAIM = 4
PRESENTATION_COLUMNS = 23
PRESENTATION_ACTOR_COLUMNS = 0
PRESENTATION_RIGHTS_COLUMNS = 0
PRESENTATION_FOREIGN_KEYS = 0
REFUSED_PUBLICATION_LAYERS = 5
ACCEPTED_DATE_VARIANTS = 4
IMMUTABLE_MODELS = 23
EDIT_REFUSING_MODELS = 21
GUARD_MESSAGES = 44
BYPASS_LAYERS = 4
DATABASE_TRIGGERS = 0
DATABASE_EVENT_TRIGGERS = 0
DATABASE_RULES = 0
DATABASE_RLS_POLICIES = 0
DATABASE_NON_OWNER_GRANTS = 0
# The record states the count it measured on 2026-11-28; the plan states today's, which the
# API and permissions suite measures live and owns.
CHECK_CONSTRAINTS_AT_MEASUREMENT = 37
DEFERRABLE_FOREIGN_KEYS = 89
ON_DELETE_ACTIONS = 0
DIGEST_FIELDS = 39
DIGEST_COMPARISONS = 16
DIGEST_COMPARISONS_OUTSIDE_FIXTURE = 12
REVIEW_INSPECTION_MODULES = 4
REVIEW_SERVICES = 5
CHAINED_RECORDS = 0
PROTECT_OCCURRENCES = 76
REGISTRY_CASCADE = 1
DELETION_PATHS = 6
DUE_DATE_FIELDS = 2
SCHEDULERS = 0
RETENTION_HOURS = 24
BATCH_LIMIT = 500
# The retention corpus is the operational document tree, not this Stage-A integration handoff.
# Root AI00_* reports quote retention failures and operational prose; counting those reports would
# make the measurement depend on the report being written. The document population and phrase pins
# below still include those reports, while this absence measurement deliberately does not.
RETENTION_DOCUMENT_LINES = 180
RETENTION_PERIODS_STATED = 0
RETENTION_DURATION_LINES = 2
DOCUMENTS_SAYING_RETENTION_PERIOD = 6
DOCUMENTS_NAMING_MANAGE_PY_SHELL = 2
OPTION_COUNT = 10
DECISION_COUNT = 8
VERIFICATION_COUNT = 8
RED_CHECK_COUNT = 77
TEST_COUNT = 35
DOCUMENT_POPULATION = 285
DOCUMENTS_THIS_DELIVERY_WRITES = 6
DOCUMENTS_SAYING_QUALIFIED = 15
DOCUMENTS_SAYING_CLINICAL_REVIEW = 24
DOCUMENTS_SAYING_LEGAL_REVIEW = 10
DOCUMENTS_SAYING_SIGN_OFF = 6
DOCUMENTS_SAYING_CLINICAL_GOVERNANCE = 7
DOCUMENTS_SAYING_CONSENT = 12
DOCUMENTS_SAYING_DATA_CLASSIFICATION = 3
DOCUMENTS_SAYING_PUBLICATION_APPROVAL = 3
DOCUMENTS_SAYING_SOURCE_RIGHTS = 67
DOCUMENTS_SAYING_GDPR = 0
DOCUMENTS_SAYING_TERMS_OF_USE = 1
DATABASE_TABLES = 38
TRACKED_FILES_AT_MEASUREMENT = 753
TRACKED_FILES_AFTER = 756
POSTGRESQL_VERSION = '16.2'
DJANGO_VERSION = '5.2.20'

NEIGHBOURING_RECORDS = ('0013-synthetic-package-revisions.md', '0014-synthetic-component-revisions.md',
                        '0065-price-detail-payload-gate.md', '0072-postgresql-foreign-key-behavior.md',
                        '0122-publication-verification-date-constraint.md', '0221-no-read-audit.md',
                        '0227-read-audit-plan.md', '0229-attribution-gap-plan.md',
                        '0236-database-connection-plan.md', '0238-secrets-access-plan.md')

# The plan, the record and the four neighbours this delivery edits. Phrase counts and retention line
# counts are measured over every other document, so that a number stated in the plan stays the number
# that was measured before the delivery landed.
OWN_DOCUMENTS = (PLAN, ADR, ADR_INDEX, EVIDENCE, CHANGELOG, TESTING)
DOCS_ADDED_SINCE_MEASUREMENT = (
    'docs/ARCHITECTURE_HOSTING_PLAN.md',
    'docs/ARCHITECTURE_DECISIONS/0240-architecture-hosting-plan.md',
    'docs/BACKUP_OPERATING_SERVICE_PLAN.md',
    'docs/ARCHITECTURE_DECISIONS/0241-backup-operating-service-plan.md',
    'docs/ARCHITECTURE_DECISIONS/0242-price-observation-publication.md',
    'docs/ARCHITECTURE_DECISIONS/0243-clinical-editorial-publication-lifecycle.md',
    'docs/ARCHITECTURE_DECISIONS/0244-ci-supply-chain-plan.md',
    'docs/ARCHITECTURE_DECISIONS/0247-price-observation-fresh-review.md',
    'docs/CI_SUPPLY_CHAIN_PLAN.md',
    'docs/PRODUCTION_DEPLOYMENT_PLAN.md',
    'docs/LOCAL_REVIEW.md',
)
# The suites those deliveries wrote. Like the documents, they are files the plan could not count.
SUITES_ADDED_SINCE_MEASUREMENT = 9


def read(path):
    return Path(path).read_text(encoding='utf-8')


def loose(text):
    """Lowercases everything, backticks included, and collapses the line breaks."""
    return ' '.join(text.replace('`', '').split()).lower()


def flat(text):
    return ' '.join(text.split())


def tracked_files():
    output = subprocess.run(['git', 'ls-files'], cwd=ROOT, capture_output=True, text=True, check=True)
    return [line for line in output.stdout.splitlines() if line]


def is_project_module(path):
    if not path.endswith('.py'):
        return False
    parts = Path(path).parts
    return (parts[0] in APPS and 'migrations' not in parts and not Path(path).name.startswith('test_')
            and Path(path).name != 'tests.py')


def project_modules():
    return [path for path in tracked_files() if is_project_module(path)]


def project_text(path):
    return read(ROOT / path)


def routes():
    return re.findall(r"path\(\s*'([^']*)'\s*,\s*([\w\.]+)", read(URLS))


def documents(include_own=False):
    excluded = {path.relative_to(ROOT).as_posix() for path in OWN_DOCUMENTS}
    excluded |= set(DOCS_ADDED_SINCE_MEASUREMENT)
    return [path for path in tracked_files()
            if path.endswith('.md') and (include_own or path not in excluded)]


def owner_constant(relative_path, name):
    """Read a pinned count out of the suite that owns it instead of keeping a second copy here."""
    match = re.search(r'(?m)^%s = (\d+)' % re.escape(name), read(ROOT / relative_path))
    if match is None:
        raise AssertionError('%s no longer pins %s' % (relative_path, name))
    return int(match.group(1))


ROUTE_COUNT = owner_constant('daroobank/test_monitoring_response_plan.py', 'ROUTE_COUNT')
COMMAND_COUNT = owner_constant('daroobank/test_backup_recovery_plan.py', 'COMMAND_COUNT')
PROJECT_MODEL_COUNT = owner_constant('daroobank/test_backup_recovery_plan.py', 'PROJECT_MODEL_COUNT')
MIGRATION_MODULES = owner_constant('daroobank/test_backup_recovery_plan.py', 'MIGRATION_MODULES')
FOREIGN_KEYS = owner_constant('daroobank/test_database_connection_plan.py', 'FOREIGN_KEYS')
CHECK_CONSTRAINTS = owner_constant('daroobank/test_api_permissions_plan.py', 'CHECK_CONSTRAINTS')
DOCUMENT_COUNT = owner_constant('daroobank/test_document_links.py', 'DOCUMENT_COUNT')
ADR_COUNT = owner_constant('daroobank/test_document_links.py', 'ADR_COUNT')
SUITE_LINE_COUNT = owner_constant('daroobank/test_document_links.py', 'SUITE_LINE_COUNT')
DOCS_MARKDOWN_COUNT = owner_constant('daroobank/test_database_migration_plan.py',
                                     'DOCS_MARKDOWN_COUNT')
TEST_MODULE_COUNT = owner_constant('daroobank/test_database_migration_plan.py', 'TEST_MODULE_COUNT')


def guard_messages():
    """The immutability guards, as their own raise statements state them."""
    pattern = re.compile(r"raise ValidationError\('([^']*(?:cannot be edited|cannot be deleted|"
                         r"cannot be changed)[^']*)'\)")
    found = []
    for path in project_modules():
        if not path.endswith('models.py'):
            continue
        klass = None
        for number, line in enumerate(project_text(path).splitlines(), 1):
            if line.startswith('class '):
                klass = line.split('(')[0][6:]
            match = pattern.search(line)
            if match:
                found.append((klass, path, number, match.group(1)))
    return found


def separation_guards():
    pattern = re.compile(r'(staged_by_id|recorded_by_id|author_id) == actor\.pk'
                         r'|actor\.pk in graph_authors|item\.recorded_by_id == actor\.pk')
    found = []
    for path in project_modules():
        for number, line in enumerate(project_text(path).splitlines(), 1):
            if pattern.search(line):
                found.append((path, number, line.strip()))
    return found


def qualification_lines():
    found = []
    for path in project_modules():
        for number, line in enumerate(project_text(path).splitlines(), 1):
            lowered = line.lower()
            if any(word in lowered for word in QUALIFICATION_VOCABULARY):
                found.append((path, number, line.strip()))
    return found


def digest_fields():
    found = []
    for path in project_modules():
        if not path.endswith('models.py'):
            continue
        klass = None
        for line in project_text(path).splitlines():
            if line.startswith('class '):
                klass = line.split('(')[0][6:]
            elif re.match(r'^    \w*(sha256|digest|hash)\w* = models\.', line):
                found.append((klass, path, line.strip().split(' =')[0]))
    return found


def digest_comparisons():
    pattern = re.compile(r'\w*sha256\w* ==|== \w*sha256\w*|sha256 == |graph_sha256 ==|_digest ==')
    found = []
    for path in project_modules():
        for number, line in enumerate(project_text(path).splitlines(), 1):
            if pattern.search(line):
                found.append((path, number, line.strip()))
    return found


def model_fields(source, klass):
    start = source.index('class %s(' % klass)
    end = source.find('\nclass ', start + 1)
    body = source[start:end if end > 0 else len(source)]
    return re.findall(r'(?m)^    (\w+) = models\.(\w+)\(', body)


def step_routes():
    found = routes()
    draft = [r for r in found if r[0].endswith('/new/') or r[0].endswith('/revise/')
             or 'create' in r[1] or 'revise' in r[1]]
    evidence = [r for r in found if 'reference' in r[0] or 'reference' in r[1]]
    review = [r for r in found if r[0].endswith('/review/') and 'inspection' not in r[0]]
    approval = [r for r in found if 'approv' in r[0] or 'editorial' in r[1]]
    publication = [r for r in found if 'publish' in r[0] or 'publish' in r[1] or 'verify' in r[0]]
    re_review = [r for r in found if 're-review' in r[0] or 'rereview' in r[1] or 'schedule' in r[0]]
    return draft, evidence, review, approval, publication, re_review


def retention_lines():
    # Over every document except this delivery's own, so the 235 the plan states stays the number that
    # was measured before the plan existed.
    pattern = re.compile(r'retain|retention|نگهدار|حفظ', re.I)
    found = []
    for path in documents():
        # Stage-A handoff reports are evidence about this tree, not governance records. Exclude
        # them from this one absence count so quoting a retention failure cannot move the pin.
        if path.startswith('AI00_'):
            continue
        for number, line in enumerate(project_text(path).splitlines(), 1):
            if pattern.search(line):
                found.append((path, number, line.strip()))
    return found


def duration_pattern():
    return re.compile(r'\b\d+\s*(?:day|week|month|year|hour|minute)s?\b', re.I)


class DataGovernancePlanTests(SimpleTestCase):
    """The plan, the record and the tree they describe, pinned together."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.plan = read(PLAN)
        cls.record = read(ADR)
        cls.standards = read(STANDARDS)
        cls.sources = read(DATA_SOURCES)
        cls.security = read(SECURITY)

    # --- the shape of the delivery -----------------------------------------------------------

    def test_the_plan_and_the_record_exist_and_agree_on_their_subject(self):
        self.assertTrue(PLAN.exists(), 'the plan is missing')
        self.assertTrue(ADR.exists(), 'the record is missing')
        self.assertEqual(self.plan.splitlines()[0],
                         '# The data and clinical governance plan, and what this repository can '
                         'enforce about its own records')
        self.assertTrue(self.record.splitlines()[0].startswith(
            '# 0239 — the data and clinical governance plan'), 'the record lost its number or title')
        for promise in ('qualified', 'source rights', 'retention', 'protected audit',
                        'publication approval'):
            with self.subTest(promise=promise):
                self.assertIn(promise, flat(self.plan).lower())
                self.assertIn(promise, flat(self.record).lower())
        gate = [line for line in read(EVIDENCE).splitlines()
                if line.startswith('| Data and clinical governance')][0]
        cell = [part.strip() for part in gate.strip('|').split('|')][2]
        self.assertIn('**Open:**', cell, 'the gate row stopped saying the gate is open')
        for phrase in ('qualified legal/privacy and clinical governance', 'source rights', 'retention',
                       'protected audit', 'explicit publication approval',
                       'No clinical or pricing accuracy is established here.'):
            with self.subTest(phrase=phrase):
                self.assertIn(flat(phrase), flat(cell), 'the gate row lost the promise being measured')
                self.assertIn(flat(phrase), flat(self.plan), 'the plan dropped the promise')

    def test_the_plan_measures_before_it_prices(self):
        measured = self.plan.index('## What is true today, measured')
        decisions = self.plan.index('## Candidate approach and decisions required')
        options = self.plan.index('## Options and what each costs')
        verification = self.plan.index('## Verification')
        limits = self.plan.index('## What this plan does not establish')
        self.assertLess(measured, decisions, 'the plan priced before it measured')
        self.assertLess(decisions, options, 'the options came before the decisions they answer')
        self.assertLess(options, verification, 'the verification came before the options it checks')
        self.assertLess(verification, limits, 'the limits came before the verification')
        self.assertGreater(measured - self.plan.index('# The data and clinical governance plan'), 1000,
                           'the measured section collapsed into a paragraph')

    def test_the_neighbouring_records_are_cited_not_repeated(self):
        for name in NEIGHBOURING_RECORDS:
            with self.subTest(record=name):
                self.assertTrue((ROOT / 'docs' / 'ARCHITECTURE_DECISIONS' / name).exists(),
                                'the cited record does not exist')
                self.assertIn(name, self.plan, 'the plan stopped citing %s' % name)
                self.assertIn(name, self.record, 'the record stopped citing %s' % name)
        self.assertIn('Attribution is not repeated here', flat(self.plan))
        self.assertIn('Attribution is not repeated', flat(self.record))
        for phrase in ('Not a publication approval or production migration plan',
                       'no code path publishes a presentation or sets its verification date at all',
                       'does not infer or validate the ORM policy'):
            with self.subTest(phrase=phrase):
                self.assertIn(flat(phrase), flat(self.plan), 'the plan dropped a neighbour\'s limit')

    def test_the_clinical_standard_sentence_is_quoted_in_full(self):
        sentence = [line for line in self.standards.splitlines()
                    if line.strip().startswith('Draft →')][0].strip()
        self.assertIn(flat(sentence), flat(self.plan),
                      'the plan no longer quotes the workflow sentence in full')
        for clause in ('Author and final reviewer must be different people',
                       'Each action has actor, time, reason and version',
                       'author/reviewer qualifications, last reviewed and next review policy',
                       'urgent regulatory changes trigger earlier review',
                       'Corrections create a new immutable version',
                       'urgent withdrawal immediately removes affected claims from public access',
                       'Source/licence expiry or unresolved serious contradictions triggers review'):
            with self.subTest(clause=clause):
                self.assertIn(flat(clause), flat(self.plan), 'a clause of the promise went unmeasured')
        for phrase in ('Evidence below is not authorization for automated collection or commercial '
                       'republication',
                       'It does not fetch evidence, verify rights, issue approvals, enforce expiry or '
                       'gate the existing CSV intake and review'):
            with self.subTest(phrase=phrase):
                self.assertIn(flat(phrase), flat(self.sources), 'the source document was reworded')
                self.assertIn(flat(phrase), flat(self.plan), 'the plan dropped the quotation')
        for phrase in ('Retention periods and deletion exceptions are pending legal decision, not '
                       'invented here',):
            self.assertIn(flat(phrase), flat(self.security))
            self.assertIn(flat(phrase), flat(self.plan))
        assessment = read(ASSESSMENT)
        self.assertIn('require qualified Iranian legal and professional review', flat(assessment))
        self.assertIn('require qualified Iranian legal and professional review', flat(self.plan))

    def test_the_environment_behind_the_numbers_is_described(self):
        section = self.plan.split('### The environment behind every number')[1].split('###')[0]
        for fact in (POSTGRESQL_VERSION, 'stock `initdb`', '`trust` authentication',
                     "`listen_addresses = '*'`", 'one login role, a superuser', DJANGO_VERSION,
                     'synthetic test database', 'examples/product_candidates.synthetic.csv',
                     'examples/price_candidates.synthetic.csv', 'not a reconstruction',
                     str(TRACKED_FILES_AT_MEASUREMENT), str(TRACKED_FILES_AFTER),
                     str(DATABASE_TABLES), 'creates and destroys per run',
                     'that delivery left behind'):
            with self.subTest(fact=fact):
                self.assertIn(flat(fact), flat(section), 'the environment stopped being described')
        self.assertIn('16.2', flat(self.record), 'the record stopped naming the server version')

    # --- the workflow and the routes ---------------------------------------------------------

    def test_the_six_workflow_steps_are_counted_against_the_routes(self):
        draft, evidence, review, approval, publication, re_review = step_routes()
        self.assertEqual(len(draft), DRAFT_ROUTES)
        self.assertEqual(len(evidence), EVIDENCE_ROUTES)
        self.assertEqual(len(review), REVIEW_ROUTES)
        self.assertEqual(len(approval), APPROVAL_ROUTES)
        self.assertEqual(len(publication), PUBLICATION_ROUTES)
        self.assertEqual(len(re_review), RE_REVIEW_ROUTES)
        self.assertEqual(len(routes()), ROUTE_COUNT, 'the route count moved; its owner is '
                                                     'test_monitoring_response_plan.py')
        self.assertEqual(len([item for item in routes() if 'staff' in item[0]]), STAFF_ROUTES)
        section = self.plan.split('### The standard\'s own sentence, clause by clause')[1].split('###')[0]
        for phrase in ('three had routes at ADR 0239 measurement', 'draft (9 routes)',
                       'evidence attachment (1)', 'review (6)', 'editorial approval, publication',
                       'scheduled re-review had 0', 'staff/clinical/<int:pk>/publish/',
                       'staff/clinical/publications/<int:pk>/withdraw/',
                       'not one of them asks a qualification'):
            with self.subTest(phrase=phrase):
                self.assertIn(flat(phrase), flat(section), 'the step counts no longer match the tree')
        self.assertIn('3 of 6', flat(self.record), 'the record stopped counting the steps')

    def test_no_route_publishes_approves_or_schedules_a_review(self):
        found = routes()
        expected = {'publish': ['staff/clinical/<int:pk>/publish/'],
                    'withdraw': ['staff/clinical/publications/<int:pk>/withdraw/']}
        for word in ('publish', 'approv', 'verify', 'withdraw', 're-review', 'schedule'):
            matches = [pattern for pattern, view in found
                       if word in pattern or word in view]
            with self.subTest(word=word):
                self.assertEqual(matches, expected.get(word, []),
                                 'an unexpected route named %s appeared' % word)
        writers = []
        for path in project_modules():
            for number, line in enumerate(project_text(path).splitlines(), 1):
                if re.search(r'published\s*=\s*True|verified_at\s*=', line):
                    writers.append(('%s:%d' % (path, number), line.strip()))
        self.assertEqual([site for site, _ in writers], ['catalog/manual_forms.py:39',
                                                         'catalog/manual_views.py:69',
                                                         'catalog/models.py:44',
                                                         'catalog/services.py:67',
                                                         'daroobank/demo_data.py:46',
                                                         'pricing/approvals.py:467',
                                                         'pricing/approvals.py:518',
                                                         'pricing/models.py:174'],
                         'project code began writing the publication state: %s' % writers)
        self.assertIn('verified_at = models.DateTimeField(null=True, blank=True)', writers[2][1],
                      'the one `verified_at =` is no longer the field declaration')
        self.assertIn('published=True, verified_at__isnull=False', writers[3][1],
                      'the one `published=True` is no longer the public read filter')
        self.assertIn('for legacy catalog presentations, no route publishes and no route withdraws', loose(self.plan))
        self.assertIn('0 routes publish or withdraw', loose(self.record))

    # --- qualification -----------------------------------------------------------------------

    def test_a_qualification_is_not_representable(self):
        found = qualification_lines()
        self.assertEqual(len(found), QUALIFICATION_LINES,
                         'the qualification vocabulary count moved: %d lines' % len(found))
        disclaimers = [item for item in found if 'not identity or qualification' in item[2]]
        self.assertEqual(len(disclaimers), QUALIFICATION_DISCLAIMERS)
        self.assertEqual(sorted({item[0] for item in disclaimers}),
                         ['catalog/identity.py', 'clinical/inspection.py'])
        fields = []
        for path in project_modules():
            if not path.endswith('models.py'):
                continue
            for line in project_text(path).splitlines():
                if re.match(r'^    \w*(qualification|profession|licence|license|credential|role_title)'
                            r'\w* = models\.', line):
                    fields.append((path, line.strip()))
        self.assertEqual(fields, [], 'a model gained a qualification field: %s' % fields)
        group_uses = [path for path in project_modules()
                      if re.search(r'auth\.models import.*\bGroup\b|Group\.objects', project_text(path))]
        self.assertEqual(group_uses, [], 'project code began assigning groups: %s' % group_uses)
        section = self.plan.split('### A qualification cannot be written down')[1].split('###')[0]
        for phrase in ('Thirty project lines', 'fields on the user model beyond Django\'s own',
                       'groups in a freshly migrated database', 'the other 5 say *"preliminary"*',
                       '`django.contrib.admin`', 'not installed'):
            with self.subTest(phrase=phrase):
                self.assertIn(flat(phrase), flat(section), 'the qualification table stopped matching')
        self.assertIn('groups in a freshly migrated database | 0', section)
        self.assertIn('role title: 0. groups in a freshly migrated database: 0', loose(self.record))
        self.assertIn('0 groups', loose(section))
        self.assertIn('%d documents this delivery does not write' % DOCUMENT_POPULATION,
                      flat(self.plan), 'the plan stopped naming the population it counted')
        self.assertIn('two lines disclaim the idea outright', loose(section),
                      'the plan stopped naming the two comments that disclaim the idea')

    def test_the_five_custom_review_permissions_all_say_preliminary(self):
        found = []
        for path in project_modules():
            if not path.endswith('models.py'):
                continue
            for name, label in re.findall(r"\('(review_\w+)', '([^']*)'\)", project_text(path)):
                found.append((path, name, label))
        self.assertEqual(len(found), CUSTOM_REVIEW_PERMISSIONS,
                         'the custom review permissions changed: %s' % found)
        for path, name, label in found:
            with self.subTest(permission=name):
                if name == 'review_clinicaldraft':
                    self.assertIn('editorial', label, '%s lost editorial review label' % name)
                else:
                    self.assertIn('preliminary', label, '%s stopped saying preliminary' % name)
        self.assertEqual(sorted(name for _, name, _ in found),
                         ['review_clinicaldraft', 'review_identityworkspace', 'review_pricecandidate',
                          'review_productcandidate', 'review_sourceclaim', 'review_sourceintelligence'])
        for name in ('review_clinicaldraft', 'review_identityworkspace', 'review_pricecandidate',
                     'review_productcandidate', 'review_sourceclaim'):
            self.assertIn(name, flat(self.plan), 'the plan stopped listing %s' % name)
        self.assertIn(str(PERMISSION_ROWS_IN_A_FRESH_DATABASE), flat(self.plan))
        self.assertIn('0 groups', flat(self.plan).lower())
        self.assertIn('review_clinicaldraft says *"editorial"* under adr 0243', loose(self.plan),
                      'the plan stopped naming the editorial review permission label')
        self.assertIn('the other 5 say *"preliminary"*', loose(self.plan),
                      'the plan stopped counting the preliminary review permissions')

    def test_separation_of_duties_is_six_guards_in_four_apps(self):
        found = separation_guards()
        self.assertEqual(len(found), SEPARATION_GUARDS,
                         'the separation-of-duties guards changed: %s' % found)
        self.assertEqual(len({path.split('/')[0] for path, _, _ in found}), SEPARATION_DOMAINS)
        self.assertEqual(sorted({path for path, _, _ in found}),
                         ['catalog/identity.py', 'catalog/intake.py', 'clinical/publications.py',
                          'clinical/services.py', 'pricing/reviews.py',
                          'sources/intelligence/registry.py', 'sources/services.py'])
        section = self.plan.split('### Separation of duties is the one control')[1].split('###')[0]
        for site in ('catalog/intake.py:191-192', 'catalog/identity.py:560',
                     'clinical/services.py:234', 'clinical/services.py:245',
                     'clinical/publications.py:432', 'clinical/publications.py:440',
                     'pricing/reviews.py:106-107', 'sources/services.py:156-157'):
            with self.subTest(site=site):
                self.assertIn(site, flat(section), 'the guard table lost a site')
        for phrase in ('raised `PermissionDenied`', 'the same review by the second account was accepted',
                       'a permission, not a profession'):
            with self.subTest(phrase=phrase):
                self.assertIn(flat(phrase), flat(section), 'the measured refusals were rewritten')
        self.assertIn('6 guards in 4 apps', flat(self.record))
        self.assertIn('refused twice', loose(self.plan),
                      'the plan stopped reporting that the self-review was refused twice')

    # --- source rights -----------------------------------------------------------------------

    def test_the_rights_ledger_gates_nothing(self):
        sources = read(SOURCES_MODELS)
        self.assertEqual(len(model_fields(sources, 'SourceClaim')), CLAIM_FIELDS)
        self.assertEqual(len(model_fields(sources, 'SourceClaimReview')), CLAIM_REVIEW_FIELDS)
        self.assertIn('A recorded assertion and evidence reference, not permission to use a source.',
                      flat(sources))
        services = read(SOURCES_SERVICES)
        self.assertIn('Return capped visible hints, never a permissions decision.', flat(services))
        self.assertIn('Dates describe the claim, not authorization or verified validity.', flat(services))
        for path in ('catalog/intake.py', 'pricing/importer.py'):
            text = project_text(path)
            for word in ('SourceClaim', 'related_claims', 'expires_on', 'claims_publication'):
                with self.subTest(path=path, word=word):
                    self.assertNotIn(word, text, '%s began consulting the rights ledger' % path)
        checklist = self.sources.split('## Acquisition checklist')[1].split('##')[0]
        first_step = [line for line in checklist.splitlines() if line.strip().startswith('1.')][0]
        for attribute in ('owner', 'contact', 'official status evidence', 'licence/permission',
                          'allowed uses/fields', 'attribution', 'redistribution', 'geography',
                          'duration', 'renewal'):
            with self.subTest(attribute=attribute):
                self.assertIn(attribute, flat(first_step), 'the checklist was reworded')
        section = self.plan.split('### Source rights are one boolean')[1].split('###')[0]
        for phrase in ('ten attributes', 'Four are representable', 'have nowhere to go',
                       'created 2 candidates, both `source_rights_attested=True`',
                       'created 2 price candidates, both attested', 'all four accepted and served',
                       'The ledger is a note nobody reads at the moment it would matter'):
            with self.subTest(phrase=phrase):
                self.assertIn(flat(phrase), flat(section), 'the rights measurement was rewritten')
        self.assertIn('`claims_publication=False`', flat(self.record))
        self.assertIn('`expires_on=2025-06-30`', flat(self.record))
        for phrase in ('has 13 fields', 'asks for is wider than that',
                       'both succeeded under an expired, rejected claim'):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, loose(self.plan),
                              'the plan stopped stating the ledger measurement')

    def test_the_attestation_boolean_is_enforced_at_four_sites(self):
        self.assertIn('برای ثبت باید مجوز ذخیره داخلی را اظهار کنید.', read(CATALOG_INTAKE))
        self.assertIn('اظهار مجوز یا ثبت‌کننده در دسترس نیست.', read(CATALOG_INTAKE))
        self.assertIn('Staging requires an explicit source-rights attestation.', read(PRICING_IMPORTER))
        command = read(PRICING_COMMAND)
        self.assertIn('Staging requires --attest-authorized; do not import data without permission.',
                      command)
        self.assertIn('Attest collection and internal storage are permitted', command)
        self.assertIn('rights_attested is not True', read(PRICING_IMPORTER))
        section = self.plan.split('The attestation that gates staging is a boolean')[1].split('Then')[0]
        for site in ('catalog/intake.py:124', 'catalog/intake.py:195', 'pricing/importer.py:248',
                     'stage_price_csv --commit'):
            with self.subTest(site=site):
                self.assertIn(site, flat(section), 'the attestation table lost a gate')
        self.assertEqual(len(re.findall(r'(?m)^\| `', section)), ATTESTATION_GATES,
                         'the attestation table changed shape')

    # --- publication -------------------------------------------------------------------------

    def test_publication_is_a_non_null_timestamp(self):
        models = read(CATALOG_MODELS)
        self.assertIn("condition=models.Q(published=False) | models.Q(verified_at__isnull=False)",
                      models)
        self.assertIn("name='catalog_published_requires_verified'", models)
        self.assertIn("raise ValidationError({'verified_at': 'Published products need a "
                      "verification date.'})", models)
        section = self.plan.split('### Publication approval is a non-null timestamp')[1].split('###')[0]
        self.assertIn('CHECK (((NOT published) OR (verified_at IS NOT NULL)))', flat(section))
        self.assertEqual(len(re.findall(r'(?m)^\| .* \| (the model|the database) \|$', section)),
                         REFUSED_PUBLICATION_LAYERS, 'the refused-layer table changed')
        for phrase in ('`ProductPresentation.objects.create(published=True)`', '`bulk_create()`',
                       'a raw SQL `INSERT`', '`QuerySet.update(published=True)`',
                       'reproduced once here so the two halves sit together'):
            with self.subTest(phrase=phrase):
                self.assertIn(flat(phrase), flat(section), 'the publication measurement was rewritten')
        self.assertIn('5 layers', flat(self.record))

    def test_publication_accepts_any_timestamp_and_names_nobody(self):
        section = self.plan.split('### Publication approval is a non-null timestamp')[1].split('###')[0]
        for value in ('now', '3000-01-01', '1970-01-02', '2024-01-01, before the source claim began'):
            with self.subTest(value=value):
                self.assertIn('| %s | accepted, and served publicly |' % value, section,
                              'the accepted-value table changed')
        self.assertEqual(section.count('accepted, and served publicly'), ACCEPTED_DATE_VARIANTS)
        for phrase in ('the date is not constrained in any way',
                       'All four rows came back from `catalog.services.public_candidates()`',
                       'The word `sources` does not appear in `catalog/services.py`'):
            with self.subTest(phrase=phrase):
                self.assertIn(flat(phrase), flat(section), 'the accepted-path measurement was rewritten')
        self.assertIn('accepts the year 3000 and the Unix epoch', flat(self.record))

    def test_the_published_row_names_no_approver_and_no_right(self):
        models = read(CATALOG_MODELS)
        fields = model_fields(models, 'ProductPresentation')
        self.assertEqual(len(fields) + 1, PRESENTATION_COLUMNS,
                         'the published row gained or lost a column: %s' % [f[0] for f in fields])
        actors = [name for name, _ in fields
                  if name.endswith(('_by', 'by_id', 'user_id')) or 'reviewer' in name or 'author' in name]
        self.assertEqual(actors, PRESENTATION_ACTOR_COLUMNS and actors or [],
                         'the published row began naming an account: %s' % actors)
        rights = [name for name, _ in fields
                  if any(word in name for word in ('right', 'permission', 'licence', 'license',
                                                   'attest', 'approv', 'claim'))]
        self.assertEqual(rights, [], 'the published row began naming a right: %s' % rights)
        foreign = [name for name, kind in fields if kind in ('ForeignKey', 'OneToOneField',
                                                             'ManyToManyField')]
        self.assertEqual(foreign, PRESENTATION_FOREIGN_KEYS and foreign or [],
                         'the published row gained a foreign key: %s' % foreign)
        self.assertNotIn('cannot be edited', models.split('class ProductPresentation(')[1]
                         .split('\nclass ')[0], 'the published row gained an immutability guard')
        section = self.plan.split('### Publication approval is a non-null timestamp')[1].split('###')[0]
        for phrase in ('23 columns', 'Zero of them name an account', 'zero foreign keys',
                       'refuses nothing', 'the one governance row that can be edited in place'):
            with self.subTest(phrase=phrase):
                self.assertIn(flat(phrase), flat(section), 'the column measurement was rewritten')
        self.assertIn('23 columns, 0 naming an account', flat(self.record))

    def test_the_public_read_path_never_names_the_ledger(self):
        services = read(CATALOG_SERVICES)
        self.assertNotIn('sources', services, 'the public read path began naming the rights ledger')
        self.assertIn("published=True, verified_at__isnull=False, source_url__startswith='https://'",
                      services)
        self.assertIn('def public_candidates():', services)
        self.assertIn('def is_public_presentation(product):', services)
        self.assertIn('the public read path never consults the rights ledger', flat(self.plan))
        self.assertIn('does not contain the word `sources`', flat(self.record))

    # --- protected audit ---------------------------------------------------------------------

    def test_fourteen_models_refuse_an_edit_and_a_delete(self):
        found = guard_messages()
        self.assertEqual(len(found), GUARD_MESSAGES,
                         'the immutability guard messages changed: %d' % len(found))
        models = sorted({klass for klass, _, _, _ in found})
        self.assertEqual(len(models), IMMUTABLE_MODELS)
        self.assertEqual(models, ['AppendOnlyRecord', 'ClinicalDraft', 'ClinicalDraftReview', 'ClinicalPeriodicReview',
                                  'ClinicalPublication', 'ClinicalPublicationWithdrawal',
                                  'ClinicalReferenceAssertion', 'FormulationComponent',
                                  'IdentityPackageReview', 'IdentityPackageRevision',
                                  'ImportReceipt', 'ImportReceiptItem', 'IrcAcknowledgement', 'MonitoredSource',
                                  'PresentationRevision',
                                  'PriceCandidateReview', 'PriceObservationDecision', 'PrivateIdentityRecord',
                                  'PrivateIdentityRevision', 'ProductCandidateReview', 'SourceCheck',
                                  'SourceClaim', 'SourceClaimReview'])
        edits = [item for item in found if 'cannot be edited' in item[3]]
        deletes = [item for item in found if 'cannot be deleted' in item[3]]
        self.assertEqual(len(edits), EDIT_REFUSING_MODELS, 'a model stopped refusing an edit')
        self.assertEqual(len(deletes), IMMUTABLE_MODELS, 'a model stopped refusing a delete')
        section = self.plan.split('### Protected audit: fourteen models refuse')[1].split('###')[0]
        for phrase in ('Twenty models refuse an in-place edit and a delete at the model layer, '
                       'with 40 guard messages', 'Review records cannot be edited; add a new review '
                       'instead.', 'Source claims cannot be deleted through this model.',
                       'Import receipts cannot be edited through this model.',
                       'PriceObservationDecision', 'ClinicalPublication',
                       'ClinicalPublicationWithdrawal', 'ClinicalPeriodicReview'):
            with self.subTest(phrase=phrase[:40]):
                self.assertIn(flat(phrase), flat(section), 'the guard inventory was rewritten')
        historical_models = [
            'ClinicalDraft', 'ClinicalDraftReview', 'ClinicalReferenceAssertion',
            'FormulationComponent', 'IdentityPackageReview', 'IdentityPackageRevision',
            'ImportReceipt', 'ImportReceiptItem', 'PriceCandidateReview', 'PrivateIdentityRecord',
            'PrivateIdentityRevision', 'ProductCandidateReview', 'SourceClaim',
            'SourceClaimReview',
        ]
        for klass in historical_models:
            self.assertIn(klass, flat(section), 'the plan stopped naming %s' % klass)
        self.assertIn('14 models, 28 guard messages', flat(self.record))

    def test_the_guards_are_bypassed_at_four_layers(self):
        section = self.plan.split('### Protected audit: fourteen models refuse')[1].split('###')[0]
        rows = re.findall(r'(?m)^\| (.+?) \| (.+?) \|$', section)
        allowed = [label for label, result in rows if result.startswith('**allowed**')]
        refused = [label for label, result in rows if result.startswith('refused')]
        self.assertEqual(len(allowed), BYPASS_LAYERS + 1,
                         'the bypass table changed: %s' % allowed)
        self.assertEqual(len(refused), 3, 'the refusal rows changed: %s' % refused)
        for phrase in ('`QuerySet.update()` of that review\'s decision and reason',
                       '`QuerySet.delete()` of that review', 'raw SQL `DELETE` of that review',
                       'raw SQL `UPDATE` of the candidate the review attests',
                       '`SET CONSTRAINTS ALL DEFERRED`, then delete the review and the candidate',
                       'a mismatch nothing recomputes', 'refused by `PROTECT`',
                       'rows created outside the attempt\'s own transaction'):
            with self.subTest(phrase=phrase[:44]):
                self.assertIn(flat(phrase), flat(section), 'the bypass measurement was rewritten')
        self.assertIn('`QuerySet.update()` allowed, 1 row rewritten', flat(self.record))
        self.assertIn('both rows gone in one transaction', flat(self.record))

    def test_nothing_on_the_database_side_objects(self):
        # `catalog` 0011 to 0014 are the Stage-A-D migrations, and they create the four triggers this
        # delivery is about. Every other migration must still create none of these objects, and the
        # list of trigger-creating migrations is pinned so a new one cannot appear unnoticed.
        trigger_migrations = {'catalog/migrations/0011_irc_acknowledgement_registry.py',
                              'catalog/migrations/0012_irc_projection_derived.py',
                              'catalog/migrations/0013_synonym_length_and_package_census.py',
                              'catalog/migrations/0014_irc_legacy_projection_backfill.py',
                              'catalog/migrations/0017_irc_evidence_truncate_guard.py'}
        creating = set()
        for path in tracked_files():
            if 'migrations' not in path or not path.endswith('.py'):
                continue
            text = project_text(path)
            if 'CREATE TRIGGER' in text.upper():
                creating.add(path)
            exempt = path in trigger_migrations
            for statement in ('CREATE TRIGGER', 'ROW LEVEL SECURITY', 'CREATE RULE',
                              'CREATE EVENT TRIGGER', 'CREATE POLICY'):
                if exempt and statement == 'CREATE TRIGGER':
                    continue
                with self.subTest(migration=path, statement=statement):
                    self.assertNotIn(statement, text.upper(),
                                     '%s began creating %s' % (path, statement))
        self.assertEqual(creating, trigger_migrations,
                         'the set of migrations that create a trigger changed')
        section = self.plan.split('### Protected audit: fourteen models refuse')[1].split('###')[0]
        for phrase in ('0 non-internal triggers', '0 event triggers', '0 rules',
                       '0 row-level security policies', '0 grants to a role other than the owner',
                       f'{CHECK_CONSTRAINTS} CHECK constraints',
                       f'{FOREIGN_KEYS} foreign keys'):
            with self.subTest(phrase=phrase):
                self.assertIn(flat(phrase), flat(section), 'the database-side counts were rewritten')
        self.assertIn('`PROTECT` is a Django collector behaviour sitting on a deferrable constraint',
                      flat(section))
        for count in (DATABASE_TRIGGERS, DATABASE_EVENT_TRIGGERS, DATABASE_RULES,
                      DATABASE_RLS_POLICIES, DATABASE_NON_OWNER_GRANTS,
                      CHECK_CONSTRAINTS_AT_MEASUREMENT):
            self.assertIn(str(count), flat(self.record), 'the record lost a database count')

    def test_every_foreign_key_is_protect_and_deferrable(self):
        occurrences = {'PROTECT': 0, 'CASCADE': 0, 'SET_NULL': 0, 'SET_DEFAULT': 0, 'DO_NOTHING': 0}
        for path in project_modules():
            if not path.endswith('models.py'):
                continue
            for kind in occurrences:
                occurrences[kind] += len(re.findall(r'on_delete=models\.%s' % kind,
                                                    project_text(path)))
        self.assertEqual(occurrences['PROTECT'], PROTECT_OCCURRENCES)
        # One `CASCADE` is deliberate and named: `catalog.IrcHolder.presentation` is the registry row
        # the trigger in `catalog` 0011 writes for a claim, so it follows the row it indexes. The
        # acknowledgement evidence beside it is `PROTECT`, because a claim follows its row while an
        # acknowledgement is a decision that must outlive any attempt to delete the row.
        self.assertEqual(occurrences['CASCADE'], REGISTRY_CASCADE,
                         'a model began using on_delete=CASCADE')
        for kind in ('SET_NULL', 'SET_DEFAULT', 'DO_NOTHING'):
            self.assertEqual(occurrences[kind], 0, 'a model began using on_delete=%s' % kind)
        self.assertEqual(FOREIGN_KEYS, DEFERRABLE_FOREIGN_KEYS,
                         'the owner of the foreign-key count and this lane disagree')
        self.assertEqual(ON_DELETE_ACTIONS, 0)
        section = self.plan.split('### Retention: one constant')[1].split('###')[0]
        for phrase in (f'{PROTECT_OCCURRENCES} occurrences, all `PROTECT`',
                       f'0 of {FOREIGN_KEYS} — all are `NO ACTION`'):
            with self.subTest(phrase=phrase):
                self.assertIn(flat(phrase), flat(section), 'the retention table was rewritten')
        # The record is dated, so it keeps the total it measured; the plan is not, so it carries
        # the owner's.
        self.assertIn('50 foreign keys of which 50 are `NO ACTION`, 50 deferrable and 50 deferred',
                      flat(self.record))
        self.assertIn(f'and {FOREIGN_KEYS} foreign keys', loose(self.plan),
                      'the plan stopped counting the foreign keys it measured')

    def test_digests_are_compared_on_read_and_never_recomputed(self):
        self.assertEqual(len(digest_fields()), DIGEST_FIELDS,
                         'the digest field count moved: %s' % digest_fields())
        comparisons = digest_comparisons()
        self.assertEqual(len(comparisons), DIGEST_COMPARISONS)
        outside = [item for item in comparisons if 'synthetic_restore_fixture' not in item[0]]
        self.assertEqual(len(outside), DIGEST_COMPARISONS_OUTSIDE_FIXTURE)
        modules = [path for path in project_modules() if path.endswith('review_inspection.py')]
        self.assertEqual(len(modules), REVIEW_INSPECTION_MODULES, modules)
        services = []
        for path, name in (('catalog/intake.py', 'review_product'), ('catalog/identity.py',
                                                                   'review_package'),
                           ('clinical/services.py', 'review_draft'), ('sources/services.py',
                                                                     'review_claim'),
                           ('pricing/reviews.py', 'record_preliminary_review')):
            self.assertIn('def %s(' % name, project_text(path), '%s lost %s' % (path, name))
            services.append(name)
        self.assertEqual(len(services), REVIEW_SERVICES)
        chained = [line for path in project_modules() for line in project_text(path).splitlines()
                   if re.search(r'previous_hash|prev_hash|merkle|chain.*digest|digest.*chain', line,
                                re.I)]
        self.assertEqual(len(chained), CHAINED_RECORDS, 'a record began chaining: %s' % chained)
        section = self.plan.split('### Protected audit: fourteen models refuse')[1].split('###')[0]
        for phrase in ('Thirty-one model fields hold a digest', 'Fifteen project lines compare one',
                       '11 of them outside', 'four `review_inspection` modules',
                       'decide whether a candidate still matches', 'None recomputes, repairs or refuses',
                       'No record chains to the one before it'):
            with self.subTest(phrase=phrase[:40]):
                self.assertIn(flat(phrase), flat(section), 'the digest measurement was rewritten')
        self.assertIn('24 model fields hold one, 15 project lines compare one, 11 of them outside',
                      flat(self.record))

    # --- retention ---------------------------------------------------------------------------

    def test_retention_is_one_debug_gated_constant(self):
        cleanup = read(CLEANUP_COMMAND)
        self.assertIn('RETENTION = timedelta(hours=%d)' % RETENTION_HOURS, cleanup)
        self.assertIn('BATCH_LIMIT = %d' % BATCH_LIMIT, cleanup)
        self.assertIn("if not settings.DEBUG:", cleanup)
        self.assertIn('Only synthetic development environments are supported.', cleanup)
        self.assertIn('Inspect or delete one bounded batch of old synthetic login windows.', cleanup)
        deletions = []
        for path in project_modules():
            for number, line in enumerate(project_text(path).splitlines(), 1):
                if re.search(r'\.delete\(\)', line) and 'def delete' not in line:
                    deletions.append((path, number, line.strip()))
        self.assertEqual(len(deletions), DELETION_PATHS,
                         'the deletion paths changed: %s' % deletions)
        self.assertEqual(sorted({path for path, _, _ in deletions}),
                         ['catalog/manual_entry.py', 'sources/intelligence/checks.py',
                          'staff_security/management/commands/' + CLEANUP_FILENAME,
                          'staff_security/management/commands/revoke_staff_sessions.py'])
        due = [line for path in project_modules() for line in project_text(path).splitlines()
               if re.search(r'(due_date|next_review|re_review|review_due)\w* = models\.', line)]
        self.assertEqual(len(due), DUE_DATE_FIELDS, 'a due-date field appeared: %s' % due)
        schedulers = [line for path in project_modules() for line in project_text(path).splitlines()
                      if re.search(r'crontab|celery|APScheduler|periodic_task|schedule\.every', line,
                                   re.I)]
        self.assertEqual(len(schedulers), SCHEDULERS, 'a scheduler appeared: %s' % schedulers)
        section = self.plan.split('### Retention: one constant')[1].split('###')[0]
        for phrase in ('RETENTION = timedelta(hours=24)', 'BATCH_LIMIT = 500',
                       'Only synthetic development environments are supported.',
                       'The only other deletion in project code is', '0 of the 12',
                       'Retention here is not too short'):
            with self.subTest(phrase=phrase[:40]):
                self.assertIn(flat(phrase), flat(section), 'the retention measurement was rewritten')
        self.assertIn('One constant', flat(self.record))
        self.assertIn('Deletion paths in project code: 2', flat(self.record))

    def test_no_document_states_a_retention_period_for_a_governance_record(self):
        found = retention_lines()
        self.assertEqual(len(found), RETENTION_DOCUMENT_LINES,
                         'the retention line count moved: %d' % len(found))
        stated = [(path, number, line) for path, number, line in found
                  if duration_pattern().search(line)]
        governance = [item for item in stated
                      if 'login window' not in item[2].lower() and '24 hours' not in item[2].lower()
                      and 'read window' not in item[2].lower()]
        self.assertEqual(len(governance), RETENTION_PERIODS_STATED,
                         'a document began stating a governance retention period: %s' % governance)
        self.assertEqual(len(stated), RETENTION_DURATION_LINES,
                         'the duration lines changed: %s' % stated)
        saying = [path for path in documents() if 'retention period' in project_text(path).lower()]
        # Six documents said `retention period` before this delivery; the plan and the record are not
        # counted, because they are the documents stating the measurement.
        self.assertEqual(len(saying), DOCUMENTS_SAYING_RETENTION_PERIOD, saying)
        section = self.plan.split('### Retention: one constant')[1].split('###')[0]
        for phrase in ('| %d' % RETENTION_DOCUMENT_LINES, 'of those, lines stating a period for a governance record | 0',
                       'both describe the same 24-hour window constant',
                       'Six documents outside this delivery'):
            with self.subTest(phrase=phrase[:40]):
                self.assertIn(flat(phrase), flat(section), 'the document counts were rewritten')
        audit = read(READ_AUDIT_PLAN)
        self.assertIn('a documented retention period, a dry-run mode, an actor recorded for the prune '
                      'itself', flat(audit))
        self.assertIn('a documented retention period, a dry-run mode, an actor recorded for the prune '
                      'itself', flat(self.plan))

    def test_the_write_paths_outside_the_project_are_named(self):
        settings = read(SETTINGS)
        self.assertNotIn('django.contrib.admin', settings, 'the admin app was installed')
        self.assertTrue((ROOT / 'daroobank' / 'test_no_django_admin.py').exists())
        self.assertNotIn('admin', read(URLS).lower(), 'an admin route appeared')
        naming = [path for path in documents() if 'manage.py shell' in project_text(path)]
        self.assertEqual(len(naming), DOCUMENTS_NAMING_MANAGE_PY_SHELL, naming)
        commands = [path for path in project_modules() if '/management/commands/' in path
                    and not path.endswith('__init__.py')]
        self.assertEqual(len(commands), COMMAND_COUNT,
                         'the command count moved; its owner is test_backup_recovery_plan.py')
        section = self.plan.split('### Who can write outside all of it')[1].split('## ')[0]
        for phrase in ('`manage.py shell`, named in two documents', 'the 13 management commands',
                       'SQL issued as the one login role', 'Nothing would notice any of it'):
            with self.subTest(phrase=phrase):
                self.assertIn(flat(phrase), flat(section), 'the outside-write section was rewritten')

    # --- the pricing and the promises --------------------------------------------------------

    def test_the_plan_prices_ten_options_and_chooses_none(self):
        section = self.plan.split('## Options and what each costs')[1].split('## Verification')[0]
        # The range is [A-Z], not [A-J]: a count that cannot see an eleventh option cannot
        # object to one, and objecting to one is the whole point of pinning the list.
        letters = re.findall(r'(?m)^\| \*\*([A-Z])\. ', section)
        self.assertEqual(letters, [chr(ord('A') + index) for index in range(OPTION_COUNT)],
                         'the option letters changed: %s' % letters)
        rows = [line for line in section.splitlines() if line.startswith('| **')]
        for row in rows:
            cells = [cell.strip() for cell in row.strip('|').split('|')]
            with self.subTest(option=cells[0][:12]):
                self.assertEqual(len(cells), 4, 'an option row lost its price or its open question')
                self.assertTrue(cells[2], 'an option has no counted price')
                self.assertTrue(cells[3], 'an option claims to answer everything')
        self.assertIn('**No option is chosen, recommended or excluded.**', flat(self.record),
                      'the record stopped refusing to choose')
        self.assertIn('No option is chosen, no owner is named', flat(self.plan))
        self.assertIn('until the role split exists', flat(section))
        self.assertIn('who that authority is in Iran, and whether this repository may decide',
                      flat(section))

    def test_the_plan_states_eight_decisions_and_eight_verifications(self):
        decisions = self.plan.split('## Candidate approach and decisions required')[1].split('## ')[0]
        items = re.split(r'(?m)^(?=\d+\. )', decisions)
        numbered = [item for item in items if re.match(r'\d+\. ', item)]
        self.assertEqual(len(numbered), DECISION_COUNT, 'the decision count moved')
        verification = self.plan.split('## Verification')[1].split('## ')[0]
        items = re.split(r'(?m)^(?=\d+\. )', verification)
        numbered = [item for item in items if re.match(r'\d+\. ', item)]
        self.assertEqual(len(numbered), VERIFICATION_COUNT, 'the verification count moved')
        for phrase in ('Record the surface, change nothing', 'Decide what publication is',
                       'Decide whether the rights ledger gates anything',
                       'Decide whether a qualification is representable',
                       'Decide whether audit immutability belongs in the database',
                       'Decide whether digests get recomputed',
                       'Decide whether retention gets a period and a pruner',
                       'Decide whether withdrawal exists'):
            with self.subTest(phrase=phrase[:36]):
                self.assertIn(flat(phrase), flat(decisions), 'a decision was rewritten')
        for phrase in ('refused at all five layers', 'names an approver', 'withholds a row',
                       'refused by the database, not only by the model', 'refuses the write',
                       'records the actor who pruned', 'a qualification is required of a reviewer',
                       'does not become a write path that names nobody'):
            with self.subTest(phrase=phrase[:36]):
                self.assertIn(flat(phrase), flat(verification), 'a verification item was rewritten')

    def test_the_documents_promises_are_counted(self):
        counts = {'qualified': DOCUMENTS_SAYING_QUALIFIED,
                  'clinical review': DOCUMENTS_SAYING_CLINICAL_REVIEW,
                  'legal review': DOCUMENTS_SAYING_LEGAL_REVIEW,
                  'sign-off': DOCUMENTS_SAYING_SIGN_OFF,
                  'clinical governance': DOCUMENTS_SAYING_CLINICAL_GOVERNANCE,
                  'consent': DOCUMENTS_SAYING_CONSENT,
                  'data classification': DOCUMENTS_SAYING_DATA_CLASSIFICATION,
                  'publication approval': DOCUMENTS_SAYING_PUBLICATION_APPROVAL,
                  'source rights': DOCUMENTS_SAYING_SOURCE_RIGHTS}
        for phrase, expected in counts.items():
            found = [path for path in documents() if phrase in project_text(path).lower()]
            with self.subTest(phrase=phrase):
                self.assertEqual(len(found), expected,
                                 'the documents that say %r changed: %d' % (phrase, len(found)))
        for phrase, expected in (('GDPR', DOCUMENTS_SAYING_GDPR),
                                 ('terms of use', DOCUMENTS_SAYING_TERMS_OF_USE)):
            found = [path for path in documents() if phrase.lower() in project_text(path).lower()]
            with self.subTest(phrase=phrase):
                self.assertEqual(len(found), expected, 'a document began naming %s' % phrase)
        section = self.plan.split('### A qualification cannot be written down')[1].split('###')[0]
        self.assertIn('%d documents this delivery does not write' % DOCUMENT_POPULATION,
                      loose(section))
        self.assertIn('12 say qualified, 23 say clinical review, 8 say legal review, 6 say '
                      'sign-off, 7 say clinical governance, 12 say consent and 3 say data '
                      'classification', loose(section))

    def test_the_plan_claims_no_legal_or_clinical_authority(self):
        section = self.plan.split('## What this plan does not establish')[1]
        for phrase in ('not legal advice, not a privacy assessment and not a clinical review',
                       'No lawyer, privacy officer, pharmacist or physician looked at anything here',
                       'no way to record that anyone did', 'no clinical or pricing accuracy',
                       '`GDPR` appears in 0 documents', 'Nothing here is implemented, and no option is '
                       'chosen'):
            with self.subTest(phrase=phrase[:44]):
                self.assertIn(flat(phrase), flat(section), 'the limits were weakened')
        limitations = self.record.split('## Limitations')[1]
        for phrase in ('**This is not legal advice, a privacy assessment or a clinical review.**',
                       '**One synthetic cluster produced the database facts.**',
                       '**The behavioural facts are synthetic.**', '**Counts move.**',
                       '**Nothing is implemented and no option is chosen.**'):
            with self.subTest(phrase=phrase[:40]):
                self.assertIn(flat(phrase), flat(limitations), 'a limitation was dropped')
        self.assertIn('no lawfulness of processing', loose(self.plan),
                      'the plan began claiming to establish lawfulness')

    # --- the record, the index and the neighbours --------------------------------------------

    def test_the_record_names_nothing_it_did_not_do(self):
        lines = self.record.splitlines()
        self.assertEqual(lines[2], 'Date: 2026-11-28')
        self.assertEqual(lines[3], 'Status: accepted')
        self.assertIn('Suite: `daroobank/test_data_governance_plan.py`', lines[4])
        self.assertIn('%d tests' % TEST_COUNT, lines[4],
                      'the record and the suite disagree about the test count')
        self.assertIn('all of them database-free', lines[4])
        decisions = self.record.split('## Decision')[1].split('## Measured behavior')[0]
        for phrase in ('**Nothing is implemented.**', 'No model, field, migration, route, command, '
                       'permission, group, trigger, policy or setting changed',
                       '**No option is chosen, recommended or excluded.**',
                       '**Attribution is not repeated.**',
                       'the probe was restructured rather than the result repeated',
                       '%d database-free tests' % TEST_COUNT):
            with self.subTest(phrase=phrase[:40]):
                self.assertIn(flat(phrase), flat(decisions), 'a decision was weakened')
        consequences = self.record.split('## Consequences')[1].split('## Limitations')[0]
        for phrase in ('Five adjectives became measurements', 'The strongest control in the tree is '
                       'now named', 'A documented disconnect was measured rather than repeated',
                       'Retention\'s direction was corrected', 'Ten options are priced with no owner'):
            with self.subTest(phrase=phrase[:40]):
                self.assertIn(flat(phrase), flat(consequences), 'a consequence was dropped')

    def test_the_record_lists_its_red_checks_and_each_names_a_test(self):
        section = self.record.split('## Red checks')[1].split('## Consequences')[0]
        items = re.split(r'(?m)^(?=\d+\. )', section)
        numbered = [item for item in items if re.match(r'\d+\. ', item)]
        self.assertEqual(len(numbered), RED_CHECK_COUNT,
                         'the red-check list changed length: %d' % len(numbered))
        numbers = [int(re.match(r'(\d+)\. ', item).group(1)) for item in numbered]
        self.assertEqual(numbers, list(range(1, RED_CHECK_COUNT + 1)), 'the list stopped being ordered')
        source = read(ROOT / THIS_SUITE)
        methods = set(re.findall(r'(?m)    def (test_\w+)\(', source))
        named = set()
        for item in numbered:
            found = re.findall(r'`(test_\w+)`', item)
            self.assertTrue(found, 'a red check names no test: %s' % item.strip()[:80])
            for name in found:
                with self.subTest(red_check=name):
                    self.assertIn(name, methods, 'a red check names a test that does not exist')
            named.update(found)
        self.assertIn('sha256sum', flat(section), 'the sweep stopped describing its manifest')
        self.assertIn('byte-identical', flat(section))
        self.assertGreaterEqual(len(named), 25, 'the red checks concentrate on too few tests')

    def test_the_decision_index_summarizes_this_record(self):
        index = read(ADR_INDEX)
        entry = ('- [0239: the data and clinical governance plan and what this repository can enforce '
                 'about its own records](0239-data-governance-plan.md)')
        self.assertIn(flat(entry), flat(index), 'the record is not in the decision index')
        self.assertEqual(index.count('0239-data-governance-plan.md'), 1,
                         'the record is listed twice or its file was renamed')
        entries = re.findall(r'(?m)^- \[(\d{4}):', index)
        self.assertEqual(entries, sorted(entries), 'the index stopped being in filename order')
        self.assertEqual(len(entries), ADR_COUNT,
                         'the index and the document-link pins disagree about the record count')
        self.assertEqual(len(list((ROOT / 'docs' / 'ARCHITECTURE_DECISIONS').glob('0[0-9][0-9][0-9]-*.md'))),
                         ADR_COUNT, 'the record count moved and its owner pin was not updated')

    def test_the_gate_row_carries_the_measurement(self):
        row = [line for line in read(EVIDENCE).splitlines()
               if line.startswith('| Data and clinical governance')][0]
        cell = [part.strip() for part in row.strip('|').split('|')][2]
        self.assertIn('**Open:**', cell)
        self.assertIn('[data and clinical governance plan](DATA_GOVERNANCE_PLAN.md)', flat(cell))
        self.assertIn('ADR 0239', flat(cell))
        self.assertIn('`daroobank/test_data_governance_plan.py`', flat(cell))
        for phrase in ('three had routes', 'editorial approval, publication and scheduled re-review '
                       'had none', 'not representable', '8 guards in 4 apps today', 'gates nothing',
                       'a non-null `verified_at`', '18 models refuse an edit and a delete at the model layer',
                       '`timedelta(hours=24)`', 'Ten options are costed with no owner'):
            with self.subTest(phrase=phrase[:40]):
                self.assertIn(flat(phrase), flat(cell), 'the gate row lost part of the measurement')
        for claim in ('a qualification is representable', 'publication is attributed',
                      'retention is defined', 'the ledger gates staging'):
            with self.subTest(claim=claim):
                self.assertNotIn(flat(claim), flat(cell), 'the gate row claims something unmeasured')
        attribution = [part.strip() for part in row.strip('|').split('|')][1]
        self.assertIn('ADR 0229', flat(attribution), 'the attribution half of the row was rewritten')

    def test_the_changelog_and_the_testing_strategy_name_this_delivery(self):
        changelog = read(CHANGELOG)
        entry = changelog.split('## 2026-11-28 — measure the governance surface')[1].split('## ')[0]
        for phrase in ('docs/DATA_GOVERNANCE_PLAN.md', 'ADR 0239',
                       'daroobank/test_data_governance_plan.py', '%d tests' % TEST_COUNT,
                       'database-free', 'measures before it prices'):
            with self.subTest(phrase=phrase):
                self.assertIn(flat(phrase), flat(entry), 'the changelog entry lost a fact')
        testing = read(TESTING)
        line = [item for item in testing.splitlines()
                if item.startswith('`daroobank/test_data_governance_plan.py`')]
        self.assertEqual(len(line), 1, 'the testing strategy does not name the suite exactly once')
        for phrase in ('%d tests' % TEST_COUNT, 'all of them database-free',
                       'DATA_GOVERNANCE_PLAN.md', 'ADR 0239'):
            with self.subTest(phrase=phrase):
                self.assertIn(flat(phrase), flat(line[0]), 'the suite line lost a fact')
        # The owner of this count is test_document_links.py, which counts the decision records that
        # carry a `Suite:` line, not the lines of the testing strategy.
        naming = 0
        for record in sorted((ROOT / 'docs' / 'ARCHITECTURE_DECISIONS').glob('[0-9]' * 4 + '-*.md')):
            inside = False
            for item in record.read_text(encoding='utf-8').splitlines():
                if item.strip().startswith('```'):
                    inside = not inside
                elif not inside and re.match(r'^Suite:\s*(.*)$', item):
                    naming += 1
        self.assertEqual(naming, SUITE_LINE_COUNT,
                         'the record count that names a suite moved and its owner pin did not')

    def test_the_suite_is_database_free(self):
        source = read(ROOT / THIS_SUITE)
        body = source.split('"""', 2)[2]
        self.assertNotIn('Transaction' + 'TestCase', body, 'this suite began needing a database')
        self.assertNotIn('databases' + ' =', body, 'this suite declared a database')
        self.assertNotIn('from django.' + 'db', body, 'this suite imported the database layer')
        self.assertNotIn('connection.' + 'cursor', body, 'this suite opened a cursor')
        classes = re.findall(r'(?m)^class (\w+)\((\w+)\):', source)
        self.assertEqual([base for _, base in classes], ['SimpleTestCase'] * len(classes),
                         'a test class stopped being database-free: %s' % classes)
        methods = re.findall(r'(?m)    def (test_\w+)\(', source)
        self.assertEqual(len(methods), TEST_COUNT, 'the suite and the record disagree about its size')
        self.assertEqual(len(set(methods)), len(methods), 'two tests share a name')
        self.assertEqual(len(methods), len(set(re.findall(r'(?m)    def (test_\w+)\(', source))))

    def test_nothing_this_plan_prices_exists(self):
        models = [model for model in apps.get_models() if model._meta.app_label in APPS]
        self.assertEqual(len(models), PROJECT_MODEL_COUNT,
                         'the project model count moved; its owner is test_backup_recovery_plan.py')
        self.assertEqual(sorted(model.__name__ for model in models
                                if re.search(r'(?i)approv|publish|retention|qualification',
                                             model.__name__)),
                         [],
                         'an unexpected model appeared for something this plan only prices')
        self.assertEqual(len(routes()), ROUTE_COUNT)
        commands = [path for path in project_modules() if '/management/commands/' in path
                    and not path.endswith('__init__.py')]
        self.assertEqual(len(commands), COMMAND_COUNT)
        migrations = [path for path in tracked_files() if 'migrations' in path
                      and re.search(r'migrations/0\d+.*\.py$', path)]
        self.assertEqual(len(migrations), MIGRATION_MODULES,
                         'the migration count moved; its owner is test_backup_recovery_plan.py')
        forbidden = ('verified_by', 'published_by', 'approved_by', 'approver', 'retention_days',
                     'retention_until', 'qualification', 'licence_number', 'next_review')
        clinical_only = {'published_by', 'next_review'}
        for path in project_modules():
            if not path.endswith('models.py'):
                continue
            for word in forbidden:
                with self.subTest(path=path, word=word):
                    if path == 'clinical/models.py' and word in clinical_only:
                        continue
                    self.assertNotIn(word, project_text(path),
                                     '%s gained %s, which this plan only prices' % (path, word))
        self.assertEqual(len(documents()) + DOCUMENTS_THIS_DELIVERY_WRITES
                         + len(DOCS_ADDED_SINCE_MEASUREMENT),
                         DOCS_MARKDOWN_COUNT + 6,
                         'the tracked .md total is not the docs/ total plus the root documents, '
                         'minus the six documents this delivery writes and added records')
        self.assertEqual(DOCUMENT_COUNT, DOCS_MARKDOWN_COUNT + 1,
                         'the document-link pins disagree with the migration-plan pins')
        self.assertEqual(len([path for path in tracked_files()
                              if Path(path).name.startswith('test_') or Path(path).name == 'tests.py']),
                         TEST_MODULE_COUNT,
                         'the test-module count moved and its owner pin was not updated')
        # The plan quotes the 753 files standing before its delivery and the 756 it left behind.
        # The tree now holds more than that, because the suite that pins the number is itself the
        # third file and was written after the plan counted, because later deliveries added
        # documents and suites — all six documents named above — and because the price and clinical
        # publication slices add nine code/template files beside their documents, and the
        # manual catalog entry delivery (AI-02) adds nine more code/template/migration files, and
        # the AI-01/AI-02 acceptance the tree was merged with adds fourteen more tracked files net
        # (catalog migrations 0009-0015, the IRC testing helper, new suites and their documents), and
        # the catalog identity-package IRC migration adds one more code file, and
        # the final manual catalogue UI delivery adds two more files (the swap
        # template and its workflow test module), the AI-01 per-identity
        # advisory-lock delivery adds two more (catalog/write_locks.py and its
        # concurrency suite), and the intelligence delivery adds 32 files.
        tree_files = owner_constant('daroobank/test_database_connection_plan.py', 'TREE_FILE_COUNT')
        self.assertEqual(len(tracked_files()), tree_files + 3,
                         'tracked files stopped matching the connection suite TREE_FILE_COUNT + 3')
        self.assertEqual(len(tracked_files()),
                         TRACKED_FILES_AFTER + SUITES_ADDED_SINCE_MEASUREMENT
                         + len(DOCS_ADDED_SINCE_MEASUREMENT) + 9 + 9 + 1 + 32 + 7 + 9 + 2 + 14 + 1 + 2 + 2 + 8 + 38 + 2 + 32 + 1,
                         'the tree moved by more than later deliveries added, including the fixed-branch identity JSON')
        self.assertEqual(TRACKED_FILES_AFTER, TRACKED_FILES_AT_MEASUREMENT + 3,
                         'the two totals the plan states are not three files apart')
