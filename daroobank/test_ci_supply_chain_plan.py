"""What the CI and supply-chain plan pins: the workflow as it is, and the price of a gate.

`docs/CI_SUPPLY_CHAIN_PLAN.md` measures a pipeline that verifies its dependencies and produces no
artifact, and prices the options from keeping it that way to signing and gating a release. This
suite holds that plan and its record to the tree: the workflow inventory (read from
`daroobank/test_ci_artifact_gate.py`, which owns those constants, rather than copied), the locks
and their negative control, the build context of the only image the repository can build, the six
measured CI runs behind the budget, and the documents that carry the quotes — the evidence row's
open cell, the deployment guide's gate sentence, the changelog entry and the record index.

Parsing is textual, like the gate suite beside it: counts and regular expressions over the files
CI decides from, with no YAML library the exact runtime lock does not carry. What this suite
cannot tell is whether a gate exists outside this repository, and it does not claim that any
option it prices would work if it were chosen — none of them is implemented here.
"""
import ast
import re
import subprocess
from pathlib import Path

from django.test import SimpleTestCase

ROOT = Path(__file__).resolve().parent.parent
PLAN = ROOT / 'docs' / 'CI_SUPPLY_CHAIN_PLAN.md'
ADR = ROOT / 'docs' / 'ARCHITECTURE_DECISIONS' / '0244-ci-supply-chain-plan.md'
ADR_DIR = ROOT / 'docs' / 'ARCHITECTURE_DECISIONS'
ADR_INDEX = ADR_DIR / 'README.md'
CHANGELOG = ROOT / 'docs' / 'CHANGELOG.md'
EVIDENCE = ROOT / 'docs' / 'PHASE1_RELEASE_EVIDENCE.md'
DEPLOYMENT = ROOT / 'docs' / 'DEPLOYMENT.md'
TESTING = ROOT / 'docs' / 'TESTING_STRATEGY.md'
WORKFLOW = ROOT / '.github' / 'workflows' / 'checks.yml'
DOCKERFILE = ROOT / 'Dockerfile'
COMPOSE = ROOT / 'compose.yaml'
DOCKERIGNORE = ROOT / '.dockerignore'
REQUIREMENTS = ROOT / 'requirements.txt'
REQUIREMENTS_IN = ROOT / 'requirements.in'
REQUIREMENTS_BUILD = ROOT / 'requirements-build.txt'
PACKAGE_LOCK = ROOT / 'tests' / 'browser' / 'package-lock.json'

GATE_SUITE = 'daroobank/test_ci_artifact_gate.py'
LINKS_SUITE = 'daroobank/test_document_links.py'
MIGRATION_SUITE = 'daroobank/test_database_migration_plan.py'
CONNECTION_SUITE = 'daroobank/test_database_connection_plan.py'
GOVERNANCE_SUITE = 'daroobank/test_data_governance_plan.py'
MONITORING_SUITE = 'daroobank/test_monitoring_response_plan.py'
PRICE_SUITE = 'daroobank/test_price_observation_publication.py'

# Measured on this delivery: the plan and record as written, and the red checks the record lists.
PLAN_LINES = 347
ADR_TITLE = '# 0244 — price the immutable-artifact gate over a workflow that produces no artifact'
ADR_DATE = '2026-11-29'
CHANGELOG_HEADING = ('## 2026-11-29 — price the artifact gate over a workflow that produces no '
                     'artifact')
TESTING_LINE_PREFIX = '`daroobank/test_ci_supply_chain_plan.py`'

# The six CI runs the plan's budget table is built from: (run id, django seconds, conclusion).
CI_RUNS = (('46281764183', '712 s (11m52s)', 'success'),
           ('46301345818', '854 s (14m14s)', 'success'),
           ('46296342125', '707 s (11m47s)', 'success'),
           ('46259964569', '885 s (14m45s)', 'success'),
           ('46287558429', '742 s (12m22s)', 'success'),
           ('46280367934', '916 s (15m16s)', 'cancelled'))

# Local re-runs of the workflow's own controls, 2026-11-29 (UTC timestamps as recorded).
AUDIT_FACTS = ('21:19Z', 'exit code 1', 'THESE PACKAGES DO NOT MATCH THE HASHES',
               'ERROR: THESE PACKAGES DO NOT MATCH THE HASHES FROM THE REQUIREMENTS FILE.',
               '21:20:10Z', 'checked 7 releases', 'checked 2 releases',
               'does not establish authenticity or safety', '21:20:18Z',
               'No known vulnerabilities found', 'found 0 vulnerabilities',
               'fail the entire audit if dependency collection fails on any dependency')

# The evidence row's open cell, quoted verbatim, and the deployment gate sentence.
OPEN_CELL_QUOTES = (
    'independent review, immutable production artifacts and image digests, OS/transitive '
    'dependency review, staging/release gates and rollback',
    'CI produces no artifact at all: nothing is uploaded, tagged, pushed, described by an SBOM or '
    'signed, no step exports a value a later gate could read, no job waits on another or runs in a '
    'protected environment',
    'all five base-image references (`postgres:16` three times, `python:3.11-slim` twice) are '
    'mutable tags rather than digests, so the same commit can build a different image',
    'CI builds a development image and an undeployed production image, and destroys both inside '
    'the run',
    'CI success is not a security certification.',
    'Pin and scan dependencies and base images, generate SBOM where practical, run '
    'tests/migrations on staging and validate rollback compatibility.',
)

# The first line of each red check the record lists, in order.
RED_CHECK_LEADS = (
    'A `schedule:` key joins the triggers',
    'One action ref goes back to a tag',
    'A job gains an `environment:`',
    'A job gains a `needs:` edge',
    'An eleventh `::error::` annotation appears',
    'A step writes `GITHUB_OUTPUT`',
    'The service image becomes digest-pinned',
    'The runtime lock gains a package line',
    'The runtime lock loses a hash line',
    'The Dockerfile gains a `USER`',
    'The compose web service gains an `image:` name',
    'The `.env` exclusion leaves `.dockerignore`',
    'The plan stops stating the 854-second job',
    'The record is renumbered',
    'The changelog entry gains a second `**Changes:**`',
    'The record leaves the index',
    'The evidence row loses a requirement phrase',
    'The `django` timeout stops reading 30',
    'The restore drill\'s guarded exit becomes `exit 0`',
)

# The .dockerignore patterns, in order, as measured: 4 environment, 2 exceptions, 13 exclusions.
DOCKERIGNORE_PATTERNS = (
    '.env', '.env.*', '**/.env', '**/.env.*', '!.env.example', '!**/.env.example',
    '.git', '.venv', '.cache', 'backups', 'node_modules', '**/node_modules',
    '__pycache__', '*.pyc', 'staticfiles', '*.dump', '**/*.dump', '*.backup', '**/*.backup',
)

STEP = re.compile(r'^      - (?:name|uses|run|if):', re.M)
USES = re.compile(r'^      - uses: ([^\s@]+)@([0-9a-f]{40})( # v[\d.]+)?\s*$')
ANY_USES = re.compile(r'^      - uses: (\S+)', re.M)
PACKAGE = re.compile(r'^([A-Za-z0-9_.\-]+(?:\[[^\]]+\])?)==([^\s;\\]+)(;[^\n\\]*)?')
HASH_LINE = re.compile(r'^    --hash=sha256:[0-9a-f]{64}')


def read(path):
    return path.read_text(encoding='utf-8')


def flat(text):
    """Lowercase everything, backticks and emphasis included, and collapse the line breaks."""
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


def owner_path(relative_path, name):
    """Read a `ROOT / 'a' / 'b'` path constant out of the suite that owns it."""
    tree = ast.parse(read(ROOT / relative_path))

    def resolve(node):
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            return resolve(node.left) / resolve(node.right)
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return Path(node.value)
        if isinstance(node, ast.Name) and node.id == 'ROOT':
            return ROOT
        raise ValueError('not a path expression')

    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == name:
                    try:
                        return resolve(node.value)
                    except ValueError:
                        raise AssertionError('%s no longer pins a path constant %s'
                                             % (relative_path, name)) from None
    raise AssertionError('%s no longer pins a path constant %s' % (relative_path, name))


def packages(text):
    return [(match.group(1), match.group(2), (match.group(3) or '').strip())
            for match in (PACKAGE.match(line) for line in text.splitlines()) if match]


class PlanDocumentTests(SimpleTestCase):
    def test_the_plan_is_pinned_to_its_measured_length(self):
        text = read(PLAN)
        self.assertEqual(len(text.splitlines()), PLAN_LINES, 'the plan length moved')
        self.assertTrue(text.startswith('# The CI and supply-chain plan:'), 'the plan lost its title')
        self.assertIn('This document is a **proposal**', text)
        self.assertIn('**Nothing is implemented.**', text)
        self.assertIn('[ADR 0244](ARCHITECTURE_DECISIONS/0244-ci-supply-chain-plan.md)', text)

    def test_the_plan_states_the_measured_run(self):
        text = read(PLAN)
        for fact in ('`46301345818`', '854 s (14m14s)', '62 s', 'synthetic suite 650 s',
                     'Chromium tests 110 s', 'stack build and health 31 s', '14 files into the '
                     'workspace', 'artifacts API reports a\n  `total_count` of 0'):
            with self.subTest(fact=fact[:44]):
                self.assertIn(flat(fact), flat(text), 'the plan lost a measured run fact')

    def test_the_plan_states_the_ci_budget(self):
        text = read(PLAN)
        for run_id, duration, conclusion in CI_RUNS:
            with self.subTest(run=run_id):
                self.assertIn(run_id, text, 'the budget table lost a run')
                self.assertIn(duration, text, 'the budget table lost a duration')
                self.assertIn(conclusion, text, 'the budget table lost a conclusion')
        for fact in ('707–885 s', '900 s) cap', '178 s', '±2.5 minutes', '916 s',
                     'No run of this branch was cancelled',
                     "line 113 pins the pair as `['30', '30', '20', '30']`",
                     'each `timeout-minutes: 15`'):
            with self.subTest(fact=fact[:44]):
                self.assertIn(fact, text, 'the plan lost a budget fact')

    def test_the_plan_states_the_local_audit_results(self):
        text = read(PLAN)
        for fact in AUDIT_FACTS:
            with self.subTest(fact=fact[:44]):
                self.assertIn(fact, text, 'the plan lost a local audit result')

    def test_the_plan_states_the_absent_surface_and_the_build_context(self):
        text = read(PLAN)
        for fact in ('0 Dependabot', 'holds exactly 1 file', 'environments API reports '
                     '`total_count: 0`', '22 lines with 19 patterns', '10 lines, one stage, '
                     'three layers', '0 `USER` directives', '0 `HEALTHCHECK`',
                     'line 13 (service container)', 'line 80 (`pg_dump`/`pg_restore` shim)',
                     'this sandbox cannot reach', '0 steps fail open', '`|| true` appears '
                     'exactly 1 time', '`set +e` appears exactly 2 times'):
            with self.subTest(fact=fact[:44]):
                self.assertIn(flat(fact), flat(text), 'the plan lost an absence fact')


class RecordTests(SimpleTestCase):
    def test_the_record_is_numbered_and_dated(self):
        lines = read(ADR).splitlines()
        self.assertEqual(lines[0], ADR_TITLE, 'the record title or number moved')
        self.assertIn('Date: ' + ADR_DATE, lines[:6])
        self.assertIn('Status: accepted', lines[:6])
        suite_lines = [line for line in lines if line.startswith('Suite: ')]
        self.assertEqual(len(suite_lines), 1, 'the record needs exactly one Suite line')
        self.assertIn(TESTING_LINE_PREFIX, suite_lines[0])
        test_count = len(re.findall(r'(?m)^    def test_', read(Path(__file__))))
        self.assertIn('(%d tests' % test_count, suite_lines[0],
                      'the Suite line does not state this suite\'s test count')
        self.assertIn('no database', suite_lines[0])
        self.assertIn('[the CI and supply-chain plan](../CI_SUPPLY_CHAIN_PLAN.md)', read(ADR))

    def test_the_record_lists_its_red_checks_in_order(self):
        section = read(ADR).partition('## Red checks')[2].split('\n## ', 1)[0]
        leads = re.findall(r'(?m)^(\d+)\. (.+)$', section)
        self.assertEqual(len(leads), len(RED_CHECK_LEADS), 'the red-check count moved')
        for (number, lead), expected in zip(leads, RED_CHECK_LEADS):
            with self.subTest(number=number):
                self.assertTrue(lead.startswith(expected),
                                'red check %s no longer starts %r' % (number, expected))


class WorkflowInventoryTests(SimpleTestCase):
    def test_the_workflow_inventory_is_pinned(self):
        text = read(WORKFLOW)
        self.assertEqual(len(text.splitlines()), 251, 'the workflow line count moved')
        self.assertEqual(re.search(r'^name: (.*)$', text, re.M).group(1), 'Development checks')
        triggers = text.split('\npermissions:')[0].partition('\non:\n')[2]
        self.assertEqual(tuple(re.findall(r'^  ([\w-]+):', triggers, re.M)),
                         owner_value(GATE_SUITE, 'TRIGGERS'))
        self.assertEqual(tuple(re.findall(r'^  ([a-z][\w-]*):\n    runs-on:', text, re.M)),
                         owner_value(GATE_SUITE, 'JOBS'))
        self.assertEqual(re.findall(r'^    timeout-minutes: (\d+)$', text, re.M), ['30', '30', '20', '30'],
                         'the CI budget pin moved')
        self.assertEqual(len(STEP.findall(text)), owner_constant(GATE_SUITE, 'STEP_COUNT'))
        self.assertEqual(len(re.findall(r'^        run: ', text, re.M)),
                         owner_constant(GATE_SUITE, 'RUN_STEP_COUNT'))
        self.assertEqual(len(ANY_USES.findall(text)), owner_constant(GATE_SUITE, 'USES_COUNT'))
        self.assertEqual(re.search(r'^permissions:\n((?:  [^\n]*\n)+)', text, re.M).group(1),
                         '  contents: read\n')
        self.assertEqual(text.count('::error::'), owner_constant(GATE_SUITE, 'ERROR_ANNOTATIONS'))
        self.assertEqual(text.count('RUNNER_TEMP'),
                         owner_constant(GATE_SUITE, 'RUNNER_TEMP_REFERENCES'))
        self.assertEqual(text.count('GITHUB_PATH'), 1)
        self.assertEqual(text.count('GITHUB_OUTPUT'), 0)
        self.assertEqual(text.count('GITHUB_ENV'), 0)
        self.assertEqual(text.count('if: always()'), 1)

    def test_every_action_reference_is_a_pinned_sha(self):
        text = read(WORKFLOW)
        refs = [line for line in text.splitlines() if ANY_USES.match(line)]
        self.assertEqual(len(refs), owner_constant(GATE_SUITE, 'USES_COUNT'))
        pinned = []
        for line in refs:
            match = USES.match(line)
            self.assertIsNotNone(match, 'an action is not SHA-pinned: ' + line)
            self.assertEqual(len(match.group(2)), 40)
            self.assertTrue(match.group(3), 'an action pin lost its version comment: ' + line)
            pinned.append(match.group(1))
        self.assertEqual(tuple(sorted(set(pinned))),
                         owner_value(GATE_SUITE, 'DISTINCT_ACTIONS'))
        self.assertEqual(text.count('persist-credentials: false'), 4)

    def test_no_job_is_gated_or_protected(self):
        text = read(WORKFLOW)
        self.assertEqual(text.count('needs:'), 0, 'a job gained a dependency edge')
        self.assertEqual(text.count('environment:'), 0, 'a job entered a protected environment')
        self.assertEqual(len(re.findall(r'^    permissions:', text, re.M)), 0,
                         'a job widened the workflow permissions')

    def test_nothing_in_ci_gains_absent_machinery(self):
        tokens = owner_value(GATE_SUITE, 'ABSENT_TOKENS')
        ci_files = [WORKFLOW, DOCKERFILE, COMPOSE, *sorted((ROOT / 'tools').glob('*.py'))]
        for path in ci_files:
            text = read(path).lower()
            for token in tokens:
                with self.subTest(file=path.name, token=token):
                    self.assertNotIn(token.lower(), text,
                                     'CI gained something the plan measures as absent')

    def test_the_base_images_are_mutable_tags_at_measured_lines(self):
        workflow_lines = read(WORKFLOW).splitlines()
        self.assertEqual(workflow_lines[12].strip(), 'image: postgres:16',
                         'the service image reference moved off line 13')
        self.assertIn('postgres:16', workflow_lines[79], 'the shim reference moved off line 80')
        compose_lines = read(COMPOSE).splitlines()
        self.assertEqual(compose_lines[5].strip(), 'image: postgres:16',
                         'the compose db image reference moved off line 6')
        self.assertEqual(read(DOCKERFILE).splitlines()[1], 'FROM python:3.11-slim',
                         'the Dockerfile FROM line moved')
        everything = read(WORKFLOW) + read(DOCKERFILE) + read(COMPOSE) \
            + read(ROOT / 'Dockerfile.production')
        self.assertEqual(everything.count('@sha256:'), 0, 'a base image became digest-pinned')
        for image, count in owner_value(GATE_SUITE, 'MUTABLE_IMAGES').items():
            with self.subTest(image=image):
                self.assertEqual(everything.count(image), count,
                                 'the number of references to %s moved' % image)

    def test_the_softeners_are_guarded(self):
        text = read(WORKFLOW)
        self.assertEqual(text.count('|| true'), 1, 'the guarded reporter lost or gained a softener')
        self.assertEqual(text.count('set +e'), 2, 'the guarded capture blocks moved')
        self.assertIn('exit "$result"', text, 'the restore drill no longer re-exits its status')
        self.assertIn('exit "$audit_status"', text, 'the image audit no longer re-exits its status')
        reporter = text.partition('|| true')[0].partition('- name:')[2]
        self.assertIn('exit 1', reporter, 'the synthetic-tests branch no longer fails closed')
        self.assertEqual(text.count('curl -fsS http://127.0.0.1:8000/'), 2,
                         'the health loop lost its unconditional re-check')


class LockAndAuditTests(SimpleTestCase):
    def test_the_locks_are_counted_as_measured(self):
        self.assertEqual(len(read(REQUIREMENTS_IN).splitlines()), 4)
        direct = [line for line in read(REQUIREMENTS_IN).splitlines()
                  if line.strip() and not line.startswith('#')]
        self.assertEqual(direct, ['Django==5.2.20', 'asgiref==3.13.0', 'sqlparse==0.6.1',
                                  'psycopg[binary]==3.3.9'])
        runtime = read(REQUIREMENTS)
        self.assertEqual(len(runtime.splitlines()), 94)
        self.assertEqual(len(packages(runtime)), 7)
        self.assertEqual(len([line for line in runtime.splitlines() if HASH_LINE.match(line)]), 78)
        self.assertEqual(len([marker for _n, _v, marker in packages(runtime) if marker]), 3)
        build = read(REQUIREMENTS_BUILD)
        self.assertEqual(len(build.splitlines()), 9)
        self.assertEqual(len(packages(build)), 2)
        self.assertEqual(len([line for line in build.splitlines() if HASH_LINE.match(line)]), 4)
        lock = read(PACKAGE_LOCK)
        self.assertEqual(len(lock.splitlines()), 298)
        self.assertEqual(lock.count('"sha512-'), 22)
        self.assertEqual(len(list((ROOT / 'tools').glob('*.py'))), 6)
        self.assertEqual(sorted(str(p.relative_to(ROOT)) for p in ROOT.joinpath('.github')
                                .rglob('*') if p.is_file()), ['.github/workflows/checks.yml'])
        self.assertFalse(ROOT.joinpath('.github', 'dependabot.yml').exists())
        self.assertFalse(ROOT.joinpath('.github', 'renovate.json').exists())

    def test_the_install_order_and_the_negative_control_are_pinned(self):
        text = read(WORKFLOW)
        self.assertLess(text.index('python -m tools.verify_runtime_lock'),
                        text.index('pip install --require-hashes'))
        self.assertIn('- name: Reject an incorrect artifact hash', text)
        self.assertIn('THESE PACKAGES DO NOT MATCH THE HASHES', text)
        self.assertIn(r"printf 'Django==5.2.20 --hash=sha256:%064d\n' 0", text)
        self.assertEqual(text.count('--require-hashes'), 2)
        self.assertEqual(text.count("pip install 'pip-audit==2.10.1'"), 2)
        self.assertEqual(text.count('pip-audit==2.10.1'), 2)
        self.assertEqual(text.count('--strict'), 2)
        self.assertEqual(text.count('npm audit'), 1)
        self.assertEqual(text.count('check_lock_metadata'), 0,
                         'the workflow gained a lock-metadata check it does not run')
        for line in text.splitlines():
            if "pip install 'pip-audit==2.10.1'" in line:
                self.assertNotIn('--require-hashes', line,
                                 'the auditor install became hash-pinned; update the plan')


class ImageTests(SimpleTestCase):
    def test_the_only_buildable_image_is_development_only(self):
        dockerfile = read(DOCKERFILE)
        compose = read(COMPOSE)
        workflow = read(WORKFLOW)
        self.assertEqual(len(dockerfile.splitlines()), 10)
        self.assertEqual(dockerfile.splitlines()[0],
                         '# Development image; not a hardened production deployment.')
        self.assertEqual(dockerfile.count('USER'), 0, 'the development image gained a user')
        self.assertEqual(dockerfile.count('HEALTHCHECK'), 0)
        self.assertIn('runserver', dockerfile)
        self.assertEqual(re.findall(r'^FROM (\S+)$', dockerfile, re.M), ['python:3.11-slim'])
        self.assertEqual(re.findall(r'^    build: (\S+)$', compose, re.M), ['.'])
        self.assertEqual(re.findall(r'^  image: (\S+)$', compose, re.M), [],
                         'the built image gained a name')
        self.assertEqual(re.findall(r'^\s+image: (\S+)$', compose, re.M), ['postgres:16'])
        self.assertEqual(workflow.count('docker compose up --build -d --wait'), 1)
        self.assertEqual(workflow.count('docker compose down -v'), 1)
        self.assertIn('if: always()', workflow)

    def test_the_build_context_is_excluded_as_measured(self):
        lines = read(DOCKERIGNORE).splitlines()
        self.assertEqual(len(lines), 22, 'the dockerignore line count moved')
        patterns = tuple(line for line in lines if line and not line.startswith('#'))
        self.assertEqual(patterns, DOCKERIGNORE_PATTERNS, 'the dockerignore patterns moved')
        self.assertEqual(patterns.index('!.env.example'), 4)
        self.assertEqual(patterns.index('.git'), 6,
                         'the exclusion groups must follow the template exceptions')
        self.assertIn('# Keep excluded directories last so template exceptions cannot reinclude '
                      'them.', lines)


class DocumentTests(SimpleTestCase):
    def test_the_changelog_entry_has_one_changes_paragraph_directly_under_it(self):
        lines = read(CHANGELOG).splitlines()
        headings = [index for index, line in enumerate(lines) if line.startswith('## ')]
        mine = CHANGELOG_HEADING
        self.assertIn(mine, [lines[index] for index in headings], 'the entry lost its heading')
        # The clinical delivery sits under the intelligence entry, which sits under the newest
        # entry; this entry sits directly beneath the clinical one.
        self.assertEqual(headings[3], lines.index(mine),
                         'the entry must sit directly under the clinical entry')
        at = lines.index(mine)
        following = next((index for index in headings if index > at), len(lines))
        body = lines[at + 1:following]
        self.assertEqual(sum(1 for line in body if line.startswith('**Changes:**')), 1)
        self.assertTrue(body[1].startswith('**Changes:**'),
                        'the Changes paragraph must sit directly under the heading')

    def test_the_record_is_listed_in_the_index(self):
        index = read(ADR_INDEX)
        entry = [line for line in index.splitlines() if line.startswith('- [0244:')]
        self.assertEqual(len(entry), 1, 'the index has no unique entry for this record')
        self.assertIn('0244-ci-supply-chain-plan.md', entry[0])
        numbers = [int(match.group(1)) for match in
                   re.finditer(r'(?m)^- \[(\d{4}):', index)]
        self.assertEqual(numbers, sorted(numbers), 'the index is not in number order')
        price_adr = owner_path(PRICE_SUITE, 'ADR')
        self.assertTrue(price_adr.is_file(), 'the price record constant no longer points at a file')
        self.assertIn(price_adr.name, index,
                      'the record this suite reads as an owner left the index')

    def test_the_open_cell_quotes_and_the_deployment_gate_are_pinned(self):
        row = [line for line in read(EVIDENCE).splitlines()
               if line.startswith('| CI and supply chain |')]
        self.assertEqual(len(row), 1, 'the CI and supply-chain row moved or vanished')
        gates = read(DEPLOYMENT).partition('## Release gates')[2].partition('\n## ')[0]
        plan = read(PLAN)
        for quote in OPEN_CELL_QUOTES[:5]:
            with self.subTest(quote=quote[:44]):
                self.assertIn(flat(quote), flat(row[0]), 'the evidence row lost a requirement')
                self.assertIn(flat(quote), flat(plan), 'the plan lost a requirement quote')
        gate_quote = OPEN_CELL_QUOTES[5]
        self.assertIn(flat(gate_quote), flat(gates),
                      'the deployment guide lost the release-gate sentence')
        self.assertIn(flat(gate_quote), flat(plan),
                      'the plan lost the release-gate sentence')

    def test_the_testing_strategy_names_this_suite(self):
        lines = [line for line in read(TESTING).splitlines()
                 if line.startswith(TESTING_LINE_PREFIX)]
        self.assertEqual(len(lines), 1, 'the testing strategy does not name the suite exactly once')
        test_count = len(re.findall(r'(?m)^    def test_', read(Path(__file__))))
        for phrase in ('%d tests' % test_count, 'CI_SUPPLY_CHAIN_PLAN.md', 'ADR 0244',
                       'no database'):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, lines[0], 'the suite line lost a fact: ' + phrase)


class PinReadingTests(SimpleTestCase):
    def test_the_pin_constants_are_read_from_their_owners(self):
        # The counts this delivery moves belong to other suites; read them, do not copy them.
        from daroobank import test_document_links as links
        from daroobank import test_database_migration_plan as migration
        from daroobank import test_database_connection_plan as connection
        self.assertEqual(len(links.documents()), links.DOCUMENT_COUNT)
        self.assertEqual(len([record for record in sorted(links.ADR_DIR.glob(
            '[0-9][0-9][0-9][0-9]-*.md'))]), links.ADR_COUNT)
        live_links = sum(len(links.all_links(path.read_text(encoding='utf-8')))
                         for path in links.documents())
        self.assertEqual(live_links, links.LINK_COUNT)
        suite_lines = [record for record in sorted(links.ADR_DIR.glob(
            '[0-9][0-9][0-9][0-9]-*.md')) if re.search(r'(?m)^Suite:',
                                                       record.read_text(encoding='utf-8'))]
        self.assertEqual(len(suite_lines), links.SUITE_LINE_COUNT)
        test_modules = [path for path in migration.python_modules()
                        if migration.is_test_module(path)]
        self.assertEqual(len(test_modules), migration.TEST_MODULE_COUNT)
        self.assertEqual(len(connection.tree_files()), connection.TREE_FILE_COUNT)
        # The governance, monitoring and connection corpora must both exclude this delivery.
        from daroobank import test_data_governance_plan as governance
        for module in ('test_data_governance_plan.py', 'test_monitoring_response_plan.py',
                       'test_database_connection_plan.py'):
            source = read(ROOT / 'daroobank' / module)
            block = source.split('DOCS_ADDED_SINCE_MEASUREMENT = (', 1)[1].split(')', 1)[0]
            self.assertIn('CI_SUPPLY_CHAIN_PLAN.md', block,
                          module + ' does not exclude the new plan')
            self.assertIn('0244-ci-supply-chain-plan.md', block,
                          module + ' does not exclude the new record')
        joined = ' '.join(str(item) for item in governance.DOCS_ADDED_SINCE_MEASUREMENT)
        self.assertIn('CI_SUPPLY_CHAIN_PLAN.md', joined)
        self.assertEqual(governance.SUITES_ADDED_SINCE_MEASUREMENT, 8,
                         'the governance suite count moved with this delivery')
        # The record number queue: 0243 is the clinical record, 0244 is this delivery,
        # and 0245 is the price-update pipeline record that followed it.
        numbers = [int(match.group(1)) for match in re.finditer(
            r'(?m)^- \[(\d{4}):', read(ADR_INDEX))]
        self.assertEqual(numbers, list(range(1, len(numbers) + 1)),
                         'the record numbers are not contiguous')
        self.assertEqual(numbers[-1], 246, 'the highest record is not the one this suite names')
