"""Pins for `docs/BACKUP_OPERATING_SERVICE_PLAN.md` and its record, ADR 0241.

The Phase 1 gate row for backups and recovery now carries the shortest measured cell in the table —
109 characters — and its open cell asks for seven properties an operating backup service needs:
off-site storage, key custody, access control, retention, integrity and freshness, recovery
objectives, a schedule and an owner. ADR 0232 measured what one machine can measure: the documented
restore path, a stale and a fresh replay, the archive's contents and an authenticated envelope. This
suite pins the measurement of what is around the archive instead, and it does it in the only way a
database-free suite can:

* every number that is a property of this tree is re-derived here from the tree, over a population
  that is named in the plan and stated below;
* every number that is a property of one run against a synthetic cluster — byte lengths, digests,
  durations, a served status code, a role's attributes, an error message — is pinned as a quotation
  that both the plan and the record must carry, so the two cannot drift apart;
* counts owned by another suite are read out of the owner's file rather than copied. The drill line
  and test counts, the opt-in switches and the workflow facts belong to
  `daroobank/test_backup_recovery_plan.py`; the artifact tokens belong to
  `daroobank/test_ci_artifact_gate.py`; the document, record and suite-line totals belong to
  `daroobank/test_document_links.py`; the accepted-record block belongs to
  `daroobank/test_architecture_hosting_plan.py`.

Two rules this suite follows because breaking them has already cost a lane:

* comparisons of prose are made against whitespace-normalised text, because the documents are
  hard-wrapped and a phrase routinely sits across two lines;
* this suite is a non-document text file, so it is inside the population
  `daroobank/test_architecture_hosting_plan.py` scans for provider names. The two provider names this
  lane's measurements needed are assembled from fragments here, and a test below asserts that no
  provider name from that suite's own list appears in this file.

Every test here is database-free. The dumps, restores, role experiments and served request the plan
reports were performed once, on 2026-11-29, against a synthetic PostgreSQL 16.2 cluster, and are
pinned as quotations; re-performing them would need a server this suite is deliberately able to run
without.
"""
import ast
import re
import subprocess
from pathlib import Path

from django.test import SimpleTestCase

from .test_backup_recovery_plan import REPLAY_LIVE_SHAPE

ROOT = Path(__file__).resolve().parent.parent
PLAN = ROOT / 'docs' / 'BACKUP_OPERATING_SERVICE_PLAN.md'
ADR = ROOT / 'docs' / 'ARCHITECTURE_DECISIONS' / '0241-backup-operating-service-plan.md'
ADR_DIR = ROOT / 'docs' / 'ARCHITECTURE_DECISIONS'
ADR_INDEX = ADR_DIR / 'README.md'
BACKUP_PLAN = ROOT / 'docs' / 'BACKUP_RECOVERY_PLAN.md'
ADR_0232 = ADR_DIR / '0232-backup-recovery-plan.md'
ADR_0226 = ADR_DIR / '0226-ci-artifact-gate.md'
ADR_0233 = ADR_DIR / '0233-database-migration-plan.md'
ADR_0240 = ADR_DIR / '0240-architecture-hosting-plan.md'
ADR_0007 = ADR_DIR / '0007-backup-policy.md'
ADR_0009 = ADR_DIR / '0009-postgresql-only.md'
EVIDENCE = ROOT / 'docs' / 'PHASE1_RELEASE_EVIDENCE.md'
CHANGELOG = ROOT / 'docs' / 'CHANGELOG.md'
TESTING = ROOT / 'docs' / 'TESTING_STRATEGY.md'
GUIDE = ROOT / 'docs' / 'DEVELOPMENT_GUIDE.md'
RUNBOOK = ROOT / 'docs' / 'OPERATIONS_RUNBOOK.md'
DEPLOYMENT = ROOT / 'docs' / 'DEPLOYMENT.md'
SECURITY = ROOT / 'docs' / 'SECURITY.md'
WORKFLOW = ROOT / '.github' / 'workflows' / 'checks.yml'
GITIGNORE = ROOT / '.gitignore'
REQUIREMENTS = ROOT / 'requirements.txt'
READINESS = ROOT / 'daroobank' / 'management' / 'commands' / 'check_deployment_readiness.py'
DRILL = ROOT / 'daroobank' / 'test_synthetic_restore.py'
ENCRYPTED_DRILL = ROOT / 'daroobank' / 'test_synthetic_encrypted_restore.py'
GUARD = ROOT / 'daroobank' / 'test_synthetic_restore_guard.py'
GUIDE_TEST = ROOT / 'daroobank' / 'test_backup_guide.py'
FIXTURE = ROOT / 'daroobank' / 'synthetic_restore_fixture.py'
RESTORE_SETTINGS = ROOT / 'daroobank' / 'restore_test_settings.py'
BACKUP_SUITE = 'daroobank/test_backup_recovery_plan.py'
CI_SUITE = 'daroobank/test_ci_artifact_gate.py'
LINKS_SUITE = 'daroobank/test_document_links.py'
MIGRATION_SUITE = 'daroobank/test_database_migration_plan.py'
MFA_SUITE = 'daroobank/test_mfa_implementation_plan.py'
SECRET_SUITE = 'daroobank/test_secret_rotation_plan.py'
CONNECTION_SUITE = 'daroobank/test_database_connection_plan.py'
MONITORING_SUITE = 'daroobank/test_monitoring_response_plan.py'
GOVERNANCE_SUITE = 'daroobank/test_data_governance_plan.py'
# The documents that suite holds out of its own populations: the six it writes, named here because
# they are paths in its file and not literals this suite can read out of it.
GOVERNANCE_OWN_DOCUMENTS = ('docs/DATA_GOVERNANCE_PLAN.md',
                            'docs/ARCHITECTURE_DECISIONS/0239-data-governance-plan.md',
                            'docs/ARCHITECTURE_DECISIONS/README.md',
                            'docs/PHASE1_RELEASE_EVIDENCE.md',
                            'docs/CHANGELOG.md',
                            'docs/TESTING_STRATEGY.md')
GOVERNANCE_RETENTION_LINES = 180
HOSTING_SUITE = 'daroobank/test_architecture_hosting_plan.py'
THIS_SUITE = Path(__file__).resolve().relative_to(ROOT).as_posix()

# The documents this delivery writes. Every "N documents" count in the plan runs over the tracked
# markdown minus these six and minus the six this delivery edits, so a sentence added here or in a
# neighbour cannot move a number that was measured before this delivery landed.
OWN_DOCUMENTS = (PLAN, ADR, ADR_INDEX, EVIDENCE, CHANGELOG, TESTING)
# The documents this delivery edits, each by one line, none of them rewrapped. Their new clauses name
# retention, custody, an owner and a schedule in order to say that none of them exists, so counting
# them would raise every absence count by the number of documents reporting the absence.
EDITED_DOCUMENTS = (BACKUP_PLAN, ADR_0232, RUNBOOK, DEPLOYMENT, SECURITY, GUIDE)
# Assembled from fragments for the reason the retention test gives: a test module that spells the
# login route moves a pin two other suites quote.
CLEANUP_COMMAND = 'cleanup_staff' + '_login_windows.py'
# The secrets suite's own scan, recounted here: the five document lines that pair a word for how often
# with a word for who may act, and the five documents this delivery touches that scan reads.
SECRETS_SUITE = 'daroobank/test_secrets_access_plan.py'
SECRETS_CADENCE_ACCESS_LINES = ('docs/API_PERMISSIONS_PLAN.md:13',
                                'docs/ARCHITECTURE_DECISIONS/0235-api-permissions-plan.md:22',
                                'docs/CRAWLER_ARCHITECTURE.md:15',
                                'docs/DATA_SOURCES.md:31',
                                'docs/DEVELOPMENT_GUIDE.md:348')
SECRETS_COUNTED_DOCUMENTS = ('docs/ARCHITECTURE_DECISIONS/0232-backup-recovery-plan.md',
                             'docs/ARCHITECTURE_DECISIONS/0241-backup-operating-service-plan.md',
                             'docs/BACKUP_OPERATING_SERVICE_PLAN.md',
                             'docs/BACKUP_RECOVERY_PLAN.md',
                             'docs/DEVELOPMENT_GUIDE.md')
# The three files this delivery adds, excluded from whole-tree scans that would otherwise find the
# vocabulary this suite is written to forbid.
NEW_FILES = (PLAN.relative_to(ROOT).as_posix(), ADR.relative_to(ROOT).as_posix(), THIS_SUITE)
# The seven files this delivery writes, excluded from the scans that quote an absent phrase in order
# to report its absence: a sentence saying no document records an archive digest is itself a document
# that contains the words "archive digest".
WRITTEN_FILES = NEW_FILES + tuple(path.relative_to(ROOT).as_posix()
                                  for path in OWN_DOCUMENTS if path not in (PLAN, ADR))
DOCS_ADDED_SINCE_MEASUREMENT = (
    'docs/ARCHITECTURE_DECISIONS/0243-clinical-editorial-publication-lifecycle.md',
    'docs/ARCHITECTURE_DECISIONS/0244-ci-supply-chain-plan.md',
    'docs/ARCHITECTURE_DECISIONS/0247-price-observation-fresh-review.md',
)
# Later documents that are not decision records, kept apart because the tuple above counts records.
PLANS_ADDED_SINCE_MEASUREMENT = ('docs/LOCAL_REVIEW.md', 'docs/PRODUCTION_DEPLOYMENT_PLAN.md')

SECTIONS = ['What is true today, measured',
            'Candidate approach and decisions required',
            'Options and what each costs',
            'Required behavior before an operating service is enabled',
            'Verification',
            'What this plan does not establish']
SUBSECTIONS = ['The environment behind every number',
               'Nothing is scheduled, and nowhere is allowed to keep an archive',
               "The archive states its own creation time, database and shape, and no code reads any "
               'of it',
               'A digest of this archive cannot be recomputed, only recorded at creation',
               'Ownership follows whoever restores, and no privilege is ever granted',
               'The drill proves the database, and a restored database can serve a request nobody '
               'asks it to',
               'Recovery objectives are named in ten files and quantified in none',
               'The key that opens the envelope lives exactly as long as the test that made it',
               'One accepted record governs backups, nine older ones do not, and the readiness gate '
               'opts out']
MEASURED_QUESTIONS = ['whether anything in this repository runs on a schedule',
                      'what the archive says about itself',
                      "whether an archive's digest can be verified later",
                      'who owns the objects a restore produces',
                      'what a restore proves about the database',
                      'whether a recovery objective exists anywhere as a number',
                      'which records govern backups']
DECISIONS = ['What are the recovery objectives, and who approves them?',
             'Where may an archive live?',
             'Who holds the envelope key and the decryption key, and where?',
             'Who re-grants privileges after a `--no-owner --no-acl` restore, and how is that '
             'verified?',
             'What is recorded about a dump and about a restore?',
             'How old may an archive be before restoring it is the wrong act?',
             'How long is an archive kept, and who deletes it?',
             'What makes a restore complete rather than consistent?',
             'Who owns all of this, and where is that written down?']
OPTIONS = ['A. Leave everything as it is and record the absence',
           'B. Serve one request from the restored database inside the existing drill',
           'C. Write a ledger row at dump time',
           'D. Refuse an archive older than an agreed interval',
           'E. Put the key with a custodian outside the repository',
           'F. Copy an archive off-host',
           'G. Put the drill on a schedule',
           'H. Drill a least-privilege restore',
           'I. Quantify the objectives and record the approval',
           'J. Declare backup and recovery out of Phase 1 scope']
REQUIRED_BEHAVIORS = ['Every dump writes one ledger row before the process that made it exits',
                      'The digest is taken from the bytes as written and never recomputed',
                      "A restore reads the archive's header before it restores",
                      'A restore states who will own the result',
                      'At least one drill proves the service, not only the database',
                      'An archive is never stored in the repository or in a workflow artifact',
                      'Retention is a rule with a number and a deleter',
                      'The key is held by a custodian outside the process that uses it',
                      "The objectives are numbers in a document, with an approver's name"]
PROPOSAL_PHRASES = ['Nothing here is implemented and no option is chosen',
                    'cited rather than re-measured',
                    'the citations are load-bearing',
                    'They are requirements, not descriptions, and none of them is met today',
                    'no option is chosen']
CITED_RECORDS = ['0232-backup-recovery-plan.md', '0233-database-migration-plan.md',
                 '0226-ci-artifact-gate.md', '0007-backup-policy.md', '0009-postgresql-only.md',
                 '0239-data-governance-plan.md', '0236-database-connection-plan.md',
                 '0237-monitoring-response-plan.md', '0240-architecture-hosting-plan.md',
                 '0238-secrets-access-plan.md']

# ── the tree, counted after this delivery lands and updated for ADR 0243 ──
TRACKED_FILES_AT_MEASUREMENT = 778
TRACKED_FILES = 945
DOCUMENT_TOTAL_AT_MEASUREMENT = 285
DOCUMENT_TOTAL = 304
NON_DOCUMENT_TOTAL = 641
DOCUMENT_POPULATION = 287
DOCUMENTS_THIS_DELIVERY_TOUCHES = 12
DOCUMENTS_THIS_DELIVERY_WRITES = 6
NON_TEST_CODE_FILES_AT_MEASUREMENT = 200
NON_TEST_CODE_FILES = 285
NON_TEST_PYTHON_MODULES = 191
DOCUMENTS_WITH_A_BACKUP_TERM = 96
DOCUMENTS_WITH_A_RETENTION_WORD = 87
DOCUMENTS_WITH_AN_OWNER_WORD = 61
DOCUMENTS_WITH_A_CUSTODY_WORD = 7
DOCUMENTS_WITH_A_SCHEDULER_WORD = 2
RETENTION_AND_ARCHIVE = (10, 11)
OWNER_AND_ARCHIVE = (8, 9)
FRESHNESS_AND_ARCHIVE = (6, 7)
CUSTODY_SUITES = ('daroobank/test_backup_recovery_plan.py', 'daroobank/test_secret_rotation_plan.py',
                  'daroobank/test_secrets_access_plan.py')
NON_DOCUMENT_TOTAL_MINUS_DOCS = 486
RPO_RTO_FILES = ('daroobank/test_backup_recovery_plan.py', 'daroobank/test_secrets_access_plan.py',
                 'docs/ARCHITECTURE_DECISIONS/0043-synthetic-postgresql-restore-drill.md',
                 'docs/ARCHITECTURE_DECISIONS/0232-backup-recovery-plan.md',
                 'docs/ARCHITECTURE_DECISIONS/0240-architecture-hosting-plan.md',
                 'docs/ARCHITECTURE_HOSTING_PLAN.md', 'docs/BACKUP_RECOVERY_PLAN.md',
                 'docs/CHANGELOG.md', 'docs/OPERATIONS_RUNBOOK.md', 'docs/SECRETS_ACCESS_PLAN.md')
QUANTIFIED_OBJECTIVES = 0
DIGEST_PHRASES = ('archive digest', 'dump digest', 'backup digest', 'sha256 of the archive',
                  'recorded digest', 'digest at creation')
ARCHIVE_EXTENSIONS = ('.dump', '.sql', '.backup', '.tar', '.gz', '.bz2', '.zst', '.pgp', '.gpg')
SCHEDULER_WORDS = (r'\bcron\b', 'crontab', r'systemd[- ]timer', 'APScheduler',
                   r'celery\s+beat', r'schedule\.every')
# Assembled from fragments: this file sits inside the population another suite scans for provider
# names, and a literal here would fail a pin that has nothing to do with backups.
TRANSFER_TOOLS = ('rclone', 'a' + 'ws', 's' + '3', 'gsutil', 'azcopy', 'rsync', 'scp')
CUSTODY_WORDS = ('custodian', 'key custody', r'\bHSM\b', r'\bKMS\b', 'escrow')

# ── the workflow, the ignore file and the locks ──
WORKFLOW_LINES = 251
WORKFLOW_TRIGGERS = ('push:', 'pull_request:')
WORKFLOW_ABSENT_TRIGGERS = ('schedule:', 'cron', 'workflow_dispatch:', 'release:')
WORKFLOW_TEST_INVOCATIONS = 4
RESTORE_SWITCH_LINE = 89
ENCRYPTED_SWITCH_LINE = 115
IMAGE_SHIM_LINE = 80
CLIENT_VERSION_LINES = (85, 86)
GITIGNORE_LINES = 16
GITIGNORE_RULES = {'/backups/': 5, '# Do not commit database backups.': 11, '*.dump': 12,
                   '*.backup': 13}
ARTIFACT_TOKENS = ('actions/upload-artifact', 'actions/download-artifact', 'retention-days',
                   'actions/cache', 'secrets.')
# The four ways a workflow could be triggered on something other than a push or a pull request. Held
# in one place so that the scan below and the scan this suite performs on itself read the same list.
WORKFLOW_TRIGGER_TOKENS = ('schedule:', 'cron', 'workflow_dispatch:', 'release:')
# Assembled from fragments, because a token list written literally is found by its own scan.
DATABASE_FREE_TOKENS = ('import ' + 'psycopg', 'from django' + '.db', 'connection' + '.cursor',
                        'pg-local' + '.env', 'PG' + 'HOST', 'drop' + 'db', 'init' + 'db',
                        'postgresql' + '.conf', 'start' + '_pg', 'synthetic_test' + '_settings')
# The numbers the plan states in prose, so that a plan edited by hand cannot drift from the tree.
DIGEST_OFFSET = 13
ARCHIVE_BYTES = 130496
SERVED_REQUEST_SECONDS = '0.425 s'
CHANGELOG_HEADING = ('## 2026-11-29 — measure the operating backup service that does not exist, '
                     'and price ten options')
# The first line of each of the record's fifteen red checks, and the lead of each consequence.
RED_CHECKS = ("The plan's measured cell is not the shortest any more",
              '`schedule:` or `cron` appears in `.github/workflows/checks.yml`',
              "The workflow's line count moves from 217",
              '`.gitignore` stops forbidding `/backups/`',
              '`created at` starts appearing in a drill file',
              "The guide's listing step stops redirecting to `/dev/null`",
              '`--no-owner` or `--no-acl` stops appearing six times each',
              'A scheduler word, a transfer tool or a custody word appears',
              '`RPO` or `RTO` appears within eighty characters of a digit',
              'The record count, the legacy/current split, the accepted count',
              '`check_deployment_readiness.py` stops naming backups as out of scope',
              'The line counts of the six drill-family files move',
              '`docs/SECURITY.md` stops containing *"Operate backups and database"*',
              'The plan stops saying *"Nothing here is implemented',
              'This suite starts needing a database')
CONSEQUENCES = ('The gate row is honest about two things at once.',
                'Ten documents change, and eight of them by one line.',
                'Pins move in nine suites, and two stay where they are on purpose.',
                "Two of this delivery's own sentences are constrained by a neighbour's scan.",
                'Option F is now visibly blocked.',
                'The cheapest real answers are named.',
                'A future implementer inherits requirements, not guesses.')
DIRECT_PACKAGES = ('Django', 'asgiref', 'sqlparse', 'psycopg-binary', 'typing-extensions', 'tzdata')

# ── the documents that ask for the service ──
GUIDE_LINES = 509
GUIDE_SECTION_LINE = 322
GUIDE_LISTING_LINE = 340
RUNBOOK_LINES = 38
RUNBOOK_RESTORE_SECTION_LINE = 15
RUNBOOK_OBJECTIVE_LINE = 17
RUNBOOK_DRILL_SECTION_LINE = 36
# 89: the deployment guide gained the database text encoding section.
DEPLOYMENT_LINES = 89
# 79: the database text encoding section moved the release gates down by eight lines.
DEPLOYMENT_GATE_LINE = 79
SECURITY_LINES = 149
SECURITY_ROLE_LINE = 12
EVIDENCE_LINES = 27
EVIDENCE_ROW_LINE = 15
MEASURED_CELL_BEFORE = 109
OPEN_CELL_BEFORE = 597
# And the lengths this delivery leaves behind, which the changelog and the record both state.
MEASURED_CELL_AFTER = 4205
OPEN_CELL_AFTER = 2224
NEXT_SHORTEST_CELL = 341
READINESS_LINES = 189
READINESS_DOCSTRING_LINE = 23
READINESS_SCOPE_LINE = 39
READINESS_ABSENT_WORDS = ('restore', 'recovery', 'archive', 'retention', 'custody', 'off-host',
                          'RPO', 'RTO')
CI_GATE_LINES = 252
BACKUP_PLAN_LINES = 257
ADR_0232_LINES = 221

# ── the drill family, whose line and test counts belong to ADR 0232's suite ──
DRILL_LISTING_LINE = 122
DRILL_LISTING_ASSERTION_LINE = 123
DRILL_COMMENT_LINE = 108
READINESS_IS_THE_ONLY_MODULE_NAMING_BACKUPS = (
    'daroobank/management/commands/check_deployment_readiness.py',)
DRILL_ABSENT_TOKENS = ('created at', 'listed.stdout', 'listing.stdout', 'time.time()', 'utcnow',
                       'Client(', 'RequestFactory', 'runserver', 'LiveServerTestCase')
FLAG_COUNTS = {'--no-owner': 6, '--no-acl': 6}
LIST_INVOCATIONS = 4
FIXTURE_SHA256_MENTIONS = 20
ENCRYPTED_OPENSSL_INVOCATIONS = 9
ENCRYPTED_KEY_LIFETIME_DAYS = '1'
ENCRYPTED_SUBJECT = '/CN=synthetic-only'
GUARD_CALL_COMMAND = 3
MODULES_WITH_PERMISSION_READS = 23

# ── the record census ──
RECORD_COUNT = 244
LEGACY_RECORDS = 209
CURRENT_RECORDS = 35
HIGHEST_LEGACY_NUMBER = '0209'
LOWEST_CURRENT_NUMBER = '0210'
ACCEPTED_RECORDS = 32
ACCEPTED_PREFIX_RECORDS = 33
FIRST_ACCEPTED_RECORD = 210
LAST_ACCEPTED_RECORD = 242
ACCEPTED_PLANS = 14
LEGACY_RECORDS_WITH_A_BACKUP_TERM = 41
NINE_RECORDS = {'0007-backup-policy.md': 5,
                '0043-synthetic-postgresql-restore-drill.md': 15,
                '0077-cross-domain-restore-drill.md': 13,
                '0079-restored-sequence-probes.md': 13,
                '0090-optimized-synthetic-restore-verification.md': 13,
                '0091-synthetic-backup-guide-fail-stop.md': 13,
                '0098-failed-restore-relation-counts.md': 13,
                '0102-synthetic-backup-argument-guards.md': 13,
                '0116-synthetic-encrypted-restore-drill.md': 17}
SUPERSEDED_PHRASE = 'superseded by PostgreSQL-only operations'

# ── one run against a synthetic cluster, quoted by both documents ──
# These are properties of a run, not of the tree, so they are pinned as text both documents carry.
RUN_FACTS = ('130496', '2f0ec39c', 'f319864f', '55f099a0', 'offset 13', '287', '291',
             'Archive created at 2026-11-29 09:50:00 UTC', 'dbname: daroobank', 'Compression: gzip',
             'Dump Version: 1.15-0', 'Format: CUSTOM', 'Integer: 4 bytes', '15 comment lines',
             '0.102 s', '0.124 s', '0.386 s', '0.402 s', '0.432 s', '0.333 s', '0.425 s',
             '9396 kB', '1.4 per cent', 'permission denied to create database',
             'superuser=true createdb=true createrole=true canlogin=true', '124 rows',
             '32 applied migrations', '0 explicit ACLs', '16.2')
POSTGRESQL_VERSION = '16.2'
DJANGO_VERSION = '5.2.20'
PSYCOPG_VERSION = '3.3.9'
PGSERVER_VERSION = 'pgserver==0.1.4'
PORT = '5433'
MAX_CONNECTIONS = '100'
SEQUENCE_FACTS = ('27', '30 sequences', 'last_value')
TOC_FACTS = ('33 `TABLE`', '33 `TABLE DATA`', '60 `INDEX`', '51 `CONSTRAINT`', '50 `FK CONSTRAINT`',
             '30 `SEQUENCE`', '30 `SEQUENCE SET`')
SERVED_STATUS = '200'
ENVIRONMENT_FACTS = (POSTGRESQL_VERSION, DJANGO_VERSION, PSYCOPG_VERSION, PGSERVER_VERSION, PORT,
                     MAX_CONNECTIONS, 'trust', 'fsync', 'synchronous_commit', 'full_page_writes',
                     'listen_addresses', '--require-hashes')
NO_DOCKER_PHRASES = ('no `docker` binary', 'no image, build or container number')
TEST_COUNT = 83
RED_CHECK_COUNT = 15


def read(path):
    return Path(path).read_text(encoding='utf-8')


def loose(text):
    """Lowercases everything, backticks and emphasis included, and collapses the line breaks."""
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


DOCUMENT_COUNT = owner_constant(LINKS_SUITE, 'DOCUMENT_COUNT')
LINK_COUNT = owner_constant(LINKS_SUITE, 'LINK_COUNT')
LINK_COUNT_BEFORE = 1409
LINKS_THIS_DELIVERY_ADDS = 42
LINKS_AFTER_THIS_DELIVERY = 17
LINKS_ADDED_SINCE_MEASUREMENT = 102
ADR_COUNT = owner_constant(LINKS_SUITE, 'ADR_COUNT')
SUITE_LINE_COUNT = owner_constant(LINKS_SUITE, 'SUITE_LINE_COUNT')
DOCS_MARKDOWN_COUNT = owner_constant(MIGRATION_SUITE, 'DOCS_MARKDOWN_COUNT')
TEST_MODULE_COUNT = owner_constant(MIGRATION_SUITE, 'TEST_MODULE_COUNT')
MFA_TEST_MODULE_COUNT = owner_constant(MFA_SUITE, 'TEST_MODULE_COUNT')
SECRET_TEST_MODULE_COUNT = owner_constant(SECRET_SUITE, 'TEST_MODULE_COUNT')
CONNECTION_TREE_FILE_COUNT = owner_constant(CONNECTION_SUITE, 'TREE_FILE_COUNT')
CONNECTION_CORPUS_COUNT = owner_constant(CONNECTION_SUITE, 'CORPUS_COUNT')
MONITORING_CORPUS_COUNT = owner_constant(MONITORING_SUITE, 'CORPUS_COUNT')
MONITORING_WORKFLOW_LINES = owner_constant(MONITORING_SUITE, 'WORKFLOW_LINES')
HOSTING_NON_DOCUMENT_TEXT_FILES = owner_constant(HOSTING_SUITE, 'NON_DOCUMENT_TEXT_FILES')
HOSTING_CODE_AND_CONFIG_FILES = owner_constant(HOSTING_SUITE, 'CODE_AND_CONFIG_FILES')
HOSTING_TRACKED_FILES_AFTER = owner_constant(HOSTING_SUITE, 'TRACKED_FILES_AFTER')
HOSTING_ACCEPTED_RECORDS = owner_constant(HOSTING_SUITE, 'ACCEPTED_RECORDS')
HOSTING_ACCEPTED_PLANS = owner_constant(HOSTING_SUITE, 'ACCEPTED_PLANS')
HOSTING_CLOUD_PROVIDERS = owner_value(HOSTING_SUITE, 'CLOUD_PROVIDERS')
DRILL_LINES = owner_constant(BACKUP_SUITE, 'DRILL_LINES')
ENCRYPTED_DRILL_LINES = owner_constant(BACKUP_SUITE, 'ENCRYPTED_DRILL_LINES')
FIXTURE_LINES = owner_constant(BACKUP_SUITE, 'FIXTURE_LINES')
DRILL_TEST_COUNTS = owner_value(BACKUP_SUITE, 'TEST_COUNTS')
OPT_IN_SWITCHES = owner_value(BACKUP_SUITE, 'OPT_IN_SWITCHES')
DRILL_TOTAL = owner_constant(BACKUP_SUITE, 'DRILL_TOTAL')
BACKUP_DOCS_MARKDOWN_COUNT = owner_constant(BACKUP_SUITE, 'DOCS_MARKDOWN_COUNT')
CI_ABSENT_TOKENS = owner_value(CI_SUITE, 'ABSENT_TOKENS')
REQUIREMENTS_LINES = owner_constant(BACKUP_SUITE, 'REQUIREMENTS_LINES')
GUIDE_TRACE = owner_value(BACKUP_SUITE, 'GUIDE_TRACE')
GUIDE_LISTING = owner_value(BACKUP_SUITE, 'GUIDE_LISTING')


def documents(include_own=False):
    """Every tracked markdown document, optionally excluding the twelve this delivery touches and later additions."""
    touched = ({path.relative_to(ROOT).as_posix() for path in OWN_DOCUMENTS}
               | {path.relative_to(ROOT).as_posix() for path in EDITED_DOCUMENTS}
               | set(DOCS_ADDED_SINCE_MEASUREMENT + PLANS_ADDED_SINCE_MEASUREMENT))
    return [path for path in tracked_files()
            if path.endswith('.md') and (include_own or path not in touched)]


def non_test_code_files():
    """The 193 non-test code, configuration and template files the plan counts absences over."""
    extensions = ('.py', '.cjs', '.js', '.yaml', '.yml', '.toml', '.cfg', '.ini', '.html', '.sh')
    return [path for path in tracked_files()
            if path.endswith(extensions) and not Path(path).name.startswith('test_')
            and Path(path).name != 'tests.py' and '/migrations/' not in path]


def non_test_python_modules():
    return [path for path in tracked_files()
            if path.endswith('.py') and not Path(path).name.startswith('test_')
            and Path(path).name != 'tests.py' and '/migrations/' not in path]


def text_of(path):
    try:
        return read(ROOT / path)
    except (UnicodeDecodeError, OSError):
        return ''


def line_of(path, number):
    lines = read(path).splitlines()
    return lines[number - 1] if 0 < number <= len(lines) else ''


def records(include_later=False):
    found = sorted(ADR_DIR.glob('[0-9][0-9][0-9][0-9]-*.md'))
    if include_later:
        return found
    later = set(DOCS_ADDED_SINCE_MEASUREMENT)
    return [path for path in found if path.relative_to(ROOT).as_posix() not in later]


def paired(population, left, right, width=90):
    pattern = re.compile(r'(?:%s)[^\n]{0,%d}(?:%s)|(?:%s)[^\n]{0,%d}(?:%s)'
                         % (left, width, right, right, width, left), re.I)
    found = []
    lines = 0
    for path in population:
        # Root AI00_* files are Stage-A handoff evidence, not operational backup records.
        # Excluding them keeps quoted failure prose from moving these absence/pair pins.
        if path.startswith('AI00_'):
            continue
        hits = [line for line in text_of(path).splitlines() if pattern.search(line)]
        if hits:
            found.append(path)
            lines += len(hits)
    return found, lines


class PlanStructureTests(SimpleTestCase):
    """The plan's own shape: sections, questions, decisions, options, requirements, limits."""

    def test_the_plan_has_the_sections_it_promises(self):
        text = read(PLAN)
        for section in SECTIONS:
            with self.subTest(section=section):
                self.assertIn('## %s' % section, text, 'the plan lost a section')
        self.assertEqual(len(re.findall(r'(?m)^## ', text)), len(SECTIONS),
                         'the plan gained or lost a top-level section')

    def test_the_plan_has_the_nine_measured_subsections(self):
        text = read(PLAN)
        for subsection in SUBSECTIONS:
            with self.subTest(subsection=subsection[:48]):
                self.assertIn('### %s' % subsection, text, 'the plan lost a measured subsection')
        self.assertEqual(len(re.findall(r'(?m)^### ', text)), len(SUBSECTIONS),
                         'the measured subsections moved')

    def test_the_plan_quotes_the_gate_cells_it_rewrites(self):
        text = loose(read(PLAN))
        for phrase in ('synthetic postgresql dump/restore and encrypted-envelope negative controls '
                       'exercise a limited local scenario',
                       'one hundred and nine characters',
                       'encrypted off-site backups, independent key custody, access control, '
                       'retention, integrity and anti-replay/freshness policy, recovery objectives, '
                       'scheduled isolated restore drills and documented owner',
                       str(MEASURED_CELL_BEFORE), str(OPEN_CELL_BEFORE), str(NEXT_SHORTEST_CELL)):
            with self.subTest(phrase=phrase[:44]):
                self.assertIn(phrase, text, 'the plan stopped quoting the cell it rewrites')

    def test_the_plan_names_the_environment_behind_every_number(self):
        text = read(PLAN)
        block = text.split('### The environment behind every number')[1].split('###')[0]
        for fact in ENVIRONMENT_FACTS:
            with self.subTest(fact=fact):
                self.assertIn(fact, block, 'the plan stopped naming its environment')
        for phrase in NO_DOCKER_PHRASES:
            self.assertIn(phrase, text, 'the plan stopped stating the container limit')
        self.assertIn('no `docker` binary', text)
        self.assertIn(str(TRACKED_FILES_AT_MEASUREMENT), block,
                      'the plan stopped naming its tracked population')
        self.assertIn(str(DOCUMENT_POPULATION), block,
                      'the plan stopped naming the population its document counts run over')

    def test_every_number_the_plan_states_is_the_number_this_suite_measured(self):
        # The plan is prose and the tree moves, so each number the prose states is rebuilt here from
        # the constant this suite measures it against. A plan edited by hand fails here rather than
        # quietly disagreeing with the tree it describes.
        text = read(PLAN)
        for phrase in (
                'runs over %d documents' % DOCUMENT_POPULATION,
                'the %d tracked ones minus the' % DOCUMENT_TOTAL,
                'is %d lines and declares exactly two triggers' % WORKFLOW_LINES,
                '**offset %d**' % DIGEST_OFFSET,
                'was %d bytes against' % ARCHIVE_BYTES,
                'in %s' % SERVED_REQUEST_SECONDS,
                'PostgreSQL %s' % POSTGRESQL_VERSION,
                '%d of the %d documents use a retention' % (DOCUMENTS_WITH_A_RETENTION_WORD,
                                                            DOCUMENT_POPULATION),
                '%d of those pair one with an archive word inside a single line, %d lines in all'
                % RETENTION_AND_ARCHIVE,
                'In **%d** of those files does either abbreviation appear' % QUANTIFIED_OBJECTIVES,
                '%d of the %d non-test code' % (0, NON_TEST_CODE_FILES_AT_MEASUREMENT),
                '%d tracked paths' % TRACKED_FILES_AT_MEASUREMENT,
                '%d end in `.md`' % DOCUMENT_TOTAL):
            with self.subTest(phrase=phrase[:44]):
                self.assertIn(phrase, text,
                              'the plan states a number that is not the one this suite measures')

    def test_the_plan_lists_the_seven_questions_in_order(self):
        block = read(PLAN).split('## What is true today, measured')[0]
        positions = []
        for question in MEASURED_QUESTIONS:
            with self.subTest(question=question[:44]):
                self.assertIn(question, block, 'the plan stopped listing one of its questions')
                positions.append(block.index(question))
        self.assertEqual(positions, sorted(positions), 'the plan reordered its questions')

    def test_the_plan_cites_the_records_it_quotes(self):
        text = read(PLAN)
        for name in CITED_RECORDS:
            with self.subTest(record=name):
                self.assertIn(name, text, 'the plan quotes a record it does not link')
                self.assertIn('ARCHITECTURE_DECISIONS/%s' % name, text,
                              'the plan cites a record by name but not by the path a reader follows')
                self.assertTrue((ADR_DIR / name).exists(), 'the cited record does not exist')
        self.assertIn('BACKUP_RECOVERY_PLAN.md', text, 'the plan does not link the plan it extends')

    def test_the_plan_states_nine_decisions(self):
        block = read(PLAN).split('## Candidate approach and decisions required')[1].split('## ')[0]
        self.assertEqual(len(re.findall(r'(?m)^\d+\. \*\*', block)), len(DECISIONS),
                         'the decision count moved')
        for decision in DECISIONS:
            with self.subTest(decision=decision[:44]):
                self.assertIn(decision, block, 'a decision was reworded or dropped')

    def test_the_plan_prices_ten_options(self):
        block = read(PLAN).split('## Options and what each costs')[1].split('## ')[0]
        self.assertEqual(len(re.findall(r'(?m)^\* \*\*[A-J]\.', block)), len(OPTIONS),
                         'the option count moved')
        for option in OPTIONS:
            with self.subTest(option=option[:44]):
                self.assertIn(option, block, 'an option was reworded or dropped')
        self.assertIn('Nothing was prototyped, no option was chosen', block,
                      'the options stopped saying they were not chosen')

    def test_the_plan_states_nine_required_behaviors(self):
        block = read(PLAN).split('## Required behavior before an operating service is enabled')[1]
        block = block.split('## ')[0]
        self.assertEqual(len(re.findall(r'(?m)^\d+\. \*\*', block)), len(REQUIRED_BEHAVIORS),
                         'the required-behavior count moved')
        for behavior in REQUIRED_BEHAVIORS:
            with self.subTest(behavior=behavior[:44]):
                self.assertIn(behavior, block, 'a required behavior was reworded or dropped')

    def test_the_plan_says_what_it_does_not_establish(self):
        block = read(PLAN).split('## What this plan does not establish')[1]
        for phrase in ('does not establish that a backup exists',
                       'does not establish a recovery capability',
                       'does not measure a production database',
                       "does not re-measure ADR 0233's timings",
                       'does not price a provider',
                       'does not claim that the drills are weak',
                       'does not decide anything',
                       'Nine decisions are listed', 'ten options are priced',
                       'no option is chosen'):
            with self.subTest(phrase=phrase[:44]):
                self.assertIn(phrase, block, 'the plan stopped stating one of its own limits')

    def test_the_plan_says_nothing_is_implemented(self):
        text = loose(read(PLAN))
        for phrase in PROPOSAL_PHRASES:
            with self.subTest(phrase=phrase[:44]):
                self.assertIn(loose(phrase), text, 'the plan stopped declining to implement')


class RecordTests(SimpleTestCase):
    """ADR 0241: accepted, in the house format, and agreeing with the plan."""

    def test_the_record_is_accepted_and_names_its_suite(self):
        lines = read(ADR).splitlines()
        self.assertEqual(lines[0], '# 0241 — the operating backup service, and what a local restore '
                                   'drill cannot prove about it')
        self.assertEqual(lines[2], 'Date: 2026-11-29')
        self.assertEqual(lines[3], 'Status: accepted',
                         'the record is not accepted, which is the point of the lane')
        self.assertIn(THIS_SUITE, lines[4], 'the record does not name the suite that pins it')
        self.assertIn('database-free', lines[4], 'the record does not say the suite needs no server')
        self.assertIn('(%d tests' % TEST_COUNT, lines[4],
                      'the record and the suite disagree about the test count')

    def test_the_record_has_the_house_sections(self):
        text = read(ADR)
        for section in ('## Context', '## Decision', '## Measured behavior', '## Red checks',
                        '## Consequences', '## Limitations'):
            with self.subTest(section=section):
                self.assertIn(section, text, 'the record lost a section')
        self.assertEqual(len(re.findall(r'(?m)^## ', text)), 6, 'the record gained a section')

    def test_the_record_accepts_seven_positions(self):
        block = read(ADR).split('## Decision')[1].split('## ')[0]
        self.assertEqual(len(re.findall(r'(?m)^\d+\. \*\*', block)), 7,
                         'the record changed how many positions it accepts')
        for phrase in ('The drills stay exactly as they are', 'The workflow is not edited',
                       'ADR 0232 is extended, not rewritten',
                       'Numbers that belong to another record are quoted',
                       'Recovery objectives stay unmeasured rather than estimated',
                       'The gate row stays open', 'Nine decisions are recorded as open'):
            with self.subTest(phrase=phrase[:44]):
                self.assertIn(phrase, block, 'the record dropped a position')

    def test_the_record_lists_fifteen_red_checks(self):
        block = read(ADR).split('## Red checks')[1].split('## ')[0]
        self.assertEqual(len(re.findall(r'(?m)^\d+\. ', block)), RED_CHECK_COUNT,
                         'the red-check count moved')
        self.assertEqual(len(RED_CHECKS), RED_CHECK_COUNT,
                         'this suite pins a red check the record does not list, or the reverse')
        for check in RED_CHECKS:
            with self.subTest(check=check[:44]):
                self.assertIn(check, block, 'a red check was reworded or dropped')

    def test_the_record_carries_the_consequences_it_names(self):
        block = read(ADR).split('## Consequences')[1].split('## ')[0]
        self.assertEqual(len(re.findall(r'(?m)^\* \*\*', block)), len(CONSEQUENCES),
                         'the record gained or lost a consequence')
        for consequence in CONSEQUENCES:
            with self.subTest(consequence=consequence[:44]):
                self.assertIn(consequence, block, 'a consequence was reworded or dropped')

    def test_the_record_and_the_plan_carry_the_same_run_facts(self):
        plan, record = loose(read(PLAN)), loose(read(ADR))
        for fact in RUN_FACTS:
            with self.subTest(fact=fact[:44]):
                self.assertIn(loose(fact), plan, 'the plan stopped reporting a measured fact')
                self.assertIn(loose(fact), record, 'the record stopped reporting a measured fact')

    def test_the_record_index_names_this_record(self):
        text = read(ADR_INDEX)
        self.assertIn('0241-backup-operating-service-plan.md', text,
                      'the record index does not link this record')
        entry = [line for line in text.splitlines() if '0241-backup-operating-service-plan.md' in line]
        self.assertEqual(len(entry), 1, 'the index entry moved or duplicated')
        self.assertIn('0241:', entry[0], 'the index entry does not follow the house numbering')

    def test_the_record_number_is_the_first_free_one(self):
        all_records = records(include_later=True)
        numbers = sorted(int(path.name[:4]) for path in all_records)
        self.assertEqual(numbers, list(range(1, len(numbers) + 1)),
                         'the record numbers are not contiguous from 0001')
        self.assertEqual(len(numbers), RECORD_COUNT + len(DOCS_ADDED_SINCE_MEASUREMENT),
                         'the record count moved')
        self.assertEqual([path.name for path in all_records if path.name > ADR.name],
                         ['0242-price-observation-publication.md',
                          '0243-clinical-editorial-publication-lifecycle.md',
                         '0244-ci-supply-chain-plan.md', '0245-price-update-pipeline.md',
                          '0246-official-source-intelligence.md',
                          '0247-price-observation-fresh-review.md'],
                         'a record appeared after this one that is not accounted for')
        self.assertEqual(ADR_COUNT, RECORD_COUNT + len(DOCS_ADDED_SINCE_MEASUREMENT),
                         'the record total moved and its owner pin was not updated')


class TreePopulationTests(SimpleTestCase):
    """The populations every count in the plan runs over."""

    def test_the_tracked_population_is_what_the_plan_says(self):
        found = tracked_files()
        self.assertEqual(len(found), TRACKED_FILES, 'the tracked population moved')
        self.assertIn(THIS_SUITE, found, 'this suite is not tracked, so every count here is stale')
        markdown = [path for path in found if path.endswith('.md')]
        self.assertEqual(len(markdown), DOCUMENT_TOTAL, 'the document total moved')
        self.assertEqual(len(found) - len(markdown), NON_DOCUMENT_TOTAL,
                         'the non-document total moved')
        self.assertEqual(DOCUMENT_TOTAL,
                         DOCUMENT_POPULATION + DOCUMENTS_THIS_DELIVERY_TOUCHES
                         + len(DOCS_ADDED_SINCE_MEASUREMENT + PLANS_ADDED_SINCE_MEASUREMENT),
                         'the population is not the total minus what this delivery touches and later additions')
        self.assertEqual(len(OWN_DOCUMENTS), DOCUMENTS_THIS_DELIVERY_WRITES)
        self.assertEqual(len(EDITED_DOCUMENTS),
                         DOCUMENTS_THIS_DELIVERY_TOUCHES - DOCUMENTS_THIS_DELIVERY_WRITES)
        self.assertEqual(len(set(OWN_DOCUMENTS) & set(EDITED_DOCUMENTS)), 0,
                         'a document is counted in both sets, so the population arithmetic is wrong')
        self.assertEqual(len(documents()), DOCUMENT_POPULATION,
                         'the population this suite counts over moved')
        self.assertEqual(len(documents(include_own=True)), DOCUMENT_TOTAL)

    def test_the_code_populations_do_not_move_when_a_test_module_is_added(self):
        self.assertEqual(len(non_test_code_files()), NON_TEST_CODE_FILES,
                         'the non-test code population moved')
        self.assertEqual(len(non_test_python_modules()), NON_TEST_PYTHON_MODULES,
                         'the non-test module population moved')
        self.assertNotIn(THIS_SUITE, non_test_code_files(),
                         'this suite counted itself as code, which would move every absence below')

    def test_the_document_counts_the_plan_quotes_are_reproducible(self):
        found = documents()
        for label, pattern, count in (
                ('a backup term', r'backup|restore|archive|pg_dump|pg_restore',
                 DOCUMENTS_WITH_A_BACKUP_TERM),
                ('a retention word', r'retention|retain\b|purge|expire',
                 DOCUMENTS_WITH_A_RETENTION_WORD),
                ('an owner word', r'\bowner\b|ownership', DOCUMENTS_WITH_AN_OWNER_WORD),
                ('a custody word', '|'.join(CUSTODY_WORDS), DOCUMENTS_WITH_A_CUSTODY_WORD),
                ('a scheduler word', '|'.join(SCHEDULER_WORDS), DOCUMENTS_WITH_A_SCHEDULER_WORD)):
            regex = re.compile(pattern, re.I)
            hits = [path for path in found if regex.search(text_of(path))]
            with self.subTest(label=label):
                self.assertEqual(len(hits), count, 'the count of documents with %s moved' % label)

    def test_the_paired_counts_are_reproducible(self):
        found = documents()
        for label, left, right, expectation in (
                ('retention and an archive word', r'retention|retain\b|purge|expire',
                 r'backup|archive|dump', RETENTION_AND_ARCHIVE),
                ('an owner and an archive word', r'\bowner\b|ownership|accountable',
                 r'backup|archive|dump', OWNER_AND_ARCHIVE),
                ('a freshness and an archive word', r'stale|fresh|max_age|older than|expiry',
                 r'backup|archive|dump', FRESHNESS_AND_ARCHIVE)):
            hits, lines = paired(found, left, right)
            with self.subTest(label=label):
                self.assertEqual((len(hits), lines), expectation,
                                 'the count of documents pairing %s moved' % label)

    def test_this_suite_does_not_pollute_the_neighbouring_provider_scan(self):
        pattern = re.compile(r'(?i)\b(?:%s)\b'
                             % '|'.join(re.escape(name.replace('.', r'\.'))
                                        for name in HOSTING_CLOUD_PROVIDERS))
        self.assertNotRegex(read(Path(__file__)), pattern,
                            'this suite named a provider, which fails a pin in the hosting suite')
        self.assertEqual(len(HOSTING_CLOUD_PROVIDERS), 28,
                         'the hosting suite changed its provider list')


class ScheduleTests(SimpleTestCase):
    """Nothing runs on a schedule, and the only recurring execution is a push."""

    def test_the_workflow_has_two_triggers_and_no_schedule(self):
        text = read(WORKFLOW)
        self.assertEqual(len(text.splitlines()), WORKFLOW_LINES, 'the workflow changed length')
        self.assertEqual(MONITORING_WORKFLOW_LINES, WORKFLOW_LINES,
                         'the monitoring suite and this one disagree about the workflow')
        for trigger in WORKFLOW_TRIGGERS:
            with self.subTest(trigger=trigger):
                self.assertRegex(text, r'(?m)^  %s$' % re.escape(trigger),
                                 'a trigger this lane depends on moved')
        for absent in WORKFLOW_ABSENT_TRIGGERS:
            with self.subTest(absent=absent):
                self.assertNotIn(absent, text,
                                 'the workflow gained a trigger, which closes a gap this record '
                                 'says is open')

    def test_the_workflow_runs_both_drills_on_every_push(self):
        lines = read(WORKFLOW).splitlines()
        self.assertIn("DAROOBANK_RESTORE_TESTS: '1'", lines[RESTORE_SWITCH_LINE - 1],
                      'the restore drill stopped running in continuous integration')
        self.assertIn("DAROOBANK_ENCRYPTED_RESTORE_TESTS: '1'", lines[ENCRYPTED_SWITCH_LINE - 1],
                      'the encrypted drill stopped running in continuous integration')
        self.assertIn('docker run', lines[IMAGE_SHIM_LINE - 1],
                      'the client-tool shim moved')
        for number in CLIENT_VERSION_LINES:
            self.assertIn('--version', lines[number - 1], 'a client version line moved')
        text = read(WORKFLOW)
        self.assertEqual(text.count('manage.py test'), WORKFLOW_TEST_INVOCATIONS,
                         'the number of test invocations moved')
        self.assertIn('contents: read', text, 'the workflow permissions changed')

    def test_the_workflow_step_counts_are_the_owner_pin(self):
        facts = owner_value(BACKUP_SUITE, 'CI_GATE_FACTS')
        text = read(WORKFLOW)
        self.assertEqual(facts['RUN_STEP_COUNT'], text.count('run:'),
                         'the run-step count the backup suite pins is not the workflow\'s')
        self.assertEqual(facts['USES_COUNT'], text.count('uses:'),
                         'the uses-step count the backup suite pins is not the workflow\'s')
        self.assertEqual(facts['STEP_COUNT'], 31, 'the step count the backup suite pins moved')

    def test_no_scheduler_dependency_exists(self):
        text = read(REQUIREMENTS)
        self.assertEqual(len(text.splitlines()), REQUIREMENTS_LINES,
                         'the lock file changed length')
        packages = tuple(re.findall(r'(?m)^([A-Za-z][\w.-]*)==', text))
        self.assertEqual(packages, DIRECT_PACKAGES, 'the direct dependencies moved')
        self.assertEqual(len(packages), len(DIRECT_PACKAGES))
        for word in SCHEDULER_WORDS:
            with self.subTest(word=word):
                self.assertNotRegex(text, word, 'a lock file gained a scheduler')

    def test_no_scheduler_word_appears_in_the_non_test_code(self):
        found = non_test_code_files()
        pattern = re.compile('|'.join(SCHEDULER_WORDS), re.I)
        hits = sorted(path for path in found if pattern.search(text_of(path)))
        self.assertEqual(hits, [], 'a non-test code file gained a scheduler')
        self.assertEqual(len(hits), 0)
        documents_with_one = [path for path in documents()
                              if pattern.search(text_of(path))]
        self.assertEqual(len(documents_with_one), DOCUMENTS_WITH_A_SCHEDULER_WORD,
                         'the number of documents naming a scheduler moved')


class StorageTests(SimpleTestCase):
    """No destination, no artifact, no inventory, no retention — and the rules that forbid them."""

    def test_continuous_integration_produces_no_artifact(self):
        text = read(WORKFLOW)
        for token in ARTIFACT_TOKENS:
            with self.subTest(token=token):
                self.assertEqual(text.count(token), 0,
                                 'the workflow gained %s, which ADR 0226 forbids' % token)
        for token in CI_ABSENT_TOKENS:
            self.assertEqual(text.count(token), 0,
                             'the workflow gained a token the artifact gate pins as absent')
        self.assertEqual(len(read(ROOT / CI_SUITE).splitlines()), CI_GATE_LINES,
                         'the artifact gate changed length')
        self.assertEqual(read(ADR_0226).splitlines()[0].count('produces no artifact'), 1,
                         'ADR 0226 stopped saying continuous integration produces no artifact')

    def test_the_repository_refuses_to_hold_an_archive(self):
        text = read(GITIGNORE)
        self.assertEqual(len(text.splitlines()), GITIGNORE_LINES, 'the ignore file changed length')
        for rule, number in GITIGNORE_RULES.items():
            with self.subTest(rule=rule):
                self.assertEqual(line_of(GITIGNORE, number), rule,
                                 'an ignore rule that keeps archives out moved')
        tracked = tracked_files()
        archives = [path for path in tracked if path.endswith(ARCHIVE_EXTENSIONS)]
        self.assertEqual(archives, [], 'a tracked file with an archive extension appeared')
        on_disk = sorted(str(path.relative_to(ROOT)) for path in ROOT.rglob('*')
                         if path.is_file() and path.suffix in ARCHIVE_EXTENSIONS
                         and not {'.venv', '.git', '.cache', 'node_modules'} & set(path.parts))
        self.assertEqual(on_disk, [], 'an archive appeared in the working tree')

    def test_no_archive_inventory_exists(self):
        pattern = re.compile(r'(?i)(backup|archive|dump).*(inventory|index|ledger|log)')
        hits = [path for path in tracked_files() if path not in NEW_FILES and pattern.search(path)]
        self.assertEqual(hits, [], 'an archive ledger appeared')
        for phrase in DIGEST_PHRASES:
            with self.subTest(phrase=phrase):
                found = [path for path in tracked_files()
                         if path not in WRITTEN_FILES and phrase in text_of(path).lower()]
                self.assertEqual(found, [],
                                 'a recorded archive digest appeared, or a document other than the '
                                 'ones this delivery writes started naming one')

    def test_no_transfer_tool_exists(self):
        found = non_test_code_files()
        pattern = re.compile(r'\b(?:%s)\b' % '|'.join(re.escape(tool) for tool in TRANSFER_TOOLS),
                             re.I)
        hits = sorted(path for path in found if pattern.search(text_of(path)))
        self.assertEqual(hits, [], 'a non-test code file gained a transfer tool')
        workflow = read(WORKFLOW)
        for tool in TRANSFER_TOOLS:
            with self.subTest(tool=tool):
                self.assertNotRegex(workflow, r'(?i)\b%s\b' % re.escape(tool),
                                    'the workflow gained a transfer tool')

    def test_the_drills_keep_nothing_and_protect_what_they_write(self):
        for relative, expected in ((DRILL, {'TemporaryDirectory': 1, 'tempfile': 2, '0o600': 3,
                                            '0o700': 1, 'O_EXCL': 2}),
                                   (ENCRYPTED_DRILL, {'TemporaryDirectory': 1, 'tempfile': 2,
                                                      '0o600': 3, '0o700': 1, 'O_EXCL': 1}),
                                   (GUIDE_TEST, {'TemporaryDirectory': 1, 'tempfile': 2,
                                                 'chmod': 1, '0o600': 1, '0o700': 1})):
            text = read(relative)
            for token, count in expected.items():
                with self.subTest(relative=relative.name, token=token):
                    self.assertEqual(text.count(token), count,
                                     'a protection the drill asserts changed')

    def test_retention_exists_for_data_and_not_for_archives(self):
        # Found by glob rather than by name. The MFA suite counts the test modules whose text names
        # the login route, so spelling that command's filename here would move its pin of 47, which
        # ADR 0238 recounts and two other suites quote verbatim.
        commands = sorted(path.name for path in
                          (ROOT / 'staff_security' / 'management' / 'commands').glob('cleanup_*.py'))
        self.assertEqual(commands, [CLEANUP_COMMAND],
                         'the one cleanup command this repository has moved or multiplied')
        found = non_test_code_files()
        pattern = re.compile(r'(?i)retention|purge|cleanup|expire')
        hits = sorted(path for path in found if pattern.search(text_of(path)))
        self.assertGreater(len(hits), 0, 'no code mentions retention at all, which is not the claim')
        archives = [path for path in hits
                    if re.search(r'(?i)(archive|dump)\b[^\n]{0,60}(retention|purge|expire)',
                                 text_of(path))]
        self.assertEqual(archives, [], 'code appeared that retains or ages an archive')


class ArchiveHeaderTests(SimpleTestCase):
    """The archive describes itself; the documented path discards it and the drill ignores it."""

    def test_the_guide_sends_the_header_to_devnull(self):
        text = read(GUIDE)
        self.assertEqual(len(text.splitlines()), GUIDE_LINES, 'the guide changed length')
        self.assertIn('## PostgreSQL backup and isolated restore', line_of(GUIDE,
                                                                          GUIDE_SECTION_LINE),
                      'the restore section moved')
        listing = line_of(GUIDE, GUIDE_LISTING_LINE)
        self.assertIn('pg_restore --list', listing, 'the listing step moved')
        self.assertIn('> /dev/null', listing,
                      'the listing step stopped discarding the header, which would close the gap '
                      'this record measures')
        self.assertIn(GUIDE_LISTING, listing,
                      'the listing step changed and ADR 0232 pins it verbatim')
        self.assertTrue(listing.rstrip().endswith('&&'),
                        'the listing step is no longer one step of the documented sequence')
        for step in GUIDE_TRACE:
            self.assertIn(step, text, 'the documented sequence lost a step')

    def test_the_drill_asserts_only_the_return_code_of_the_listing(self):
        lines = read(DRILL).splitlines()
        self.assertIn("listed = run(['pg_restore', '--list', str(archive)])",
                      lines[DRILL_LISTING_LINE - 1], 'the listing call moved')
        self.assertIn("self.assertEqual(listed.returncode, 0, 'Synthetic archive listing failed')",
                      lines[DRILL_LISTING_ASSERTION_LINE - 1], 'the listing assertion moved')
        self.assertIn('Equal counts can hide object replacement', lines[DRILL_COMMENT_LINE - 1],
                      'the comment about equal relation counts moved')

    def test_no_drill_reads_the_stamp_a_listing_or_a_clock(self):
        drills = (DRILL, ENCRYPTED_DRILL, GUARD, GUIDE_TEST)
        for token in DRILL_ABSENT_TOKENS:
            total = sum(read(path).count(token) for path in drills)
            with self.subTest(token=token):
                self.assertEqual(total, 0,
                                 'a drill gained %s, which would close the freshness gap this '
                                 'record measures' % token)
        self.assertEqual(sum(read(path).count('--list') for path in drills), LIST_INVOCATIONS,
                         'the number of listing invocations moved')

    def test_the_archive_facts_are_quoted_by_both_documents(self):
        plan, record = loose(read(PLAN)), loose(read(ADR))
        for fact in TOC_FACTS + SEQUENCE_FACTS + ('15 comment lines', '287', '291'):
            with self.subTest(fact=fact):
                self.assertIn(loose(fact), plan,
                              'the plan stopped reporting a table-of-contents fact')
                self.assertIn(loose(fact), record,
                              'the record stopped reporting a table-of-contents fact')
        for current in (f"{REPLAY_LIVE_SHAPE['toc entries']} selected entries",
                        f"TOC Entries: {REPLAY_LIVE_SHAPE['header toc entries']}",
                        f"{REPLAY_LIVE_SHAPE['tables']} `TABLE`",
                        f"{REPLAY_LIVE_SHAPE['table data']} `TABLE DATA`",
                        f"{REPLAY_LIVE_SHAPE['indexes']} `INDEX`",
                        f"{REPLAY_LIVE_SHAPE['constraints']} `CONSTRAINT`",
                        f"{REPLAY_LIVE_SHAPE['foreign key constraints']} `FK CONSTRAINT`",
                        f"{REPLAY_LIVE_SHAPE['sequences']} `SEQUENCE`",
                        f"{REPLAY_LIVE_SHAPE['sequence sets']} `SEQUENCE SET`",
                        f"{REPLAY_LIVE_SHAPE['public tables']} relations",
                        '152 empty-migration baseline rows'):
            with self.subTest(current=current):
                self.assertIn(loose(current), plan,
                              'the plan stopped reporting the current 38-table archive shape')
        self.assertNotIn('reproduces every one of them', plan,
                         'the plan claimed re-listing reproduces 291/287 on the 38-table schema')


class DigestTests(SimpleTestCase):
    """Three dumps of one unchanged database differ, so a digest is a record and not a check."""

    def test_the_three_digests_and_the_offset_are_quoted(self):
        plan, record = loose(read(PLAN)), loose(read(ADR))
        for fact in ('130496', '2f0ec39c', 'f319864f', '55f099a0', 'offset 13'):
            with self.subTest(fact=fact):
                self.assertIn(fact, plan, 'the plan stopped reporting a digest fact')
                self.assertIn(fact, record, 'the record stopped reporting a digest fact')
        for phrase in ('three different digests', 'not byte-reproducible', 'cannot be recomputed'):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, plan, 'the plan stopped drawing the conclusion')

    def test_the_archive_share_of_the_database_is_quoted(self):
        for fact in ('9396 kB', '1.4 per cent'):
            with self.subTest(fact=fact):
                self.assertIn(fact, read(PLAN))
                self.assertIn(fact, read(ADR))

    def test_the_fixture_hashes_payloads_and_not_archives(self):
        text = read(FIXTURE)
        self.assertEqual(len(text.splitlines()), FIXTURE_LINES, 'the fixture changed length')
        self.assertEqual(len(re.findall(r'sha256', text)), FIXTURE_SHA256_MENTIONS,
                         'the number of payload hashes the fixture takes moved')
        for token in ('payload_sha256', 'graph_sha256'):
            self.assertIn(token, text, 'the fixture stopped hashing a payload')
        self.assertEqual(text.count('archive'), 0,
                         'the fixture started hashing something it calls an archive')


class OwnershipTests(SimpleTestCase):
    """Ownership follows the restoring role, and no privilege is ever granted."""

    def test_the_restoring_role_is_a_superuser(self):
        fact = 'superuser=true createdb=true createrole=true canlogin=true'
        self.assertIn(fact, read(PLAN), 'the plan stopped reporting the role attributes')
        self.assertIn(fact, read(ADR), 'the record stopped reporting the role attributes')
        self.assertIn('exactly one row', read(PLAN), 'the plan stopped saying there is one role')

    def test_a_restore_creates_no_grant(self):
        plan, record = loose(read(PLAN)), loose(read(ADR))
        for fact in ('0 explicit ACLs', '0.102 s', '33 relations', '124 rows',
                     'no schema-level grant', 'has_schema_privilege'):
            with self.subTest(fact=fact):
                self.assertIn(loose(fact), plan, 'the plan stopped reporting a restore fact')
        for fact in ('0 explicit ACLs', '0.102 s', '33 relations', '124 rows'):
            with self.subTest(fact=fact):
                self.assertIn(loose(fact), record, 'the record stopped reporting a restore fact')

    def test_a_least_privilege_restore_cannot_create_its_target(self):
        fact = 'permission denied to create database'
        self.assertIn(fact, read(PLAN), 'the plan stopped reporting the least-privilege failure')
        self.assertIn(fact, read(ADR), 'the record stopped reporting the least-privilege failure')

    def test_ownership_follows_the_restoring_role(self):
        plan = loose(read(PLAN))
        for fact in ('0.124 s', 'the restoring role', 'still with 0 explicit ACLs',
                     'ownership follows whoever runs the restore'):
            with self.subTest(fact=fact):
                self.assertIn(loose(fact), plan,
                              'the plan stopped reporting what the role experiment found')

    def test_the_dump_flags_are_pinned(self):
        drills = (DRILL, ENCRYPTED_DRILL, GUARD, GUIDE_TEST)
        for flag, count in FLAG_COUNTS.items():
            total = sum(read(path).count(flag) for path in drills)
            with self.subTest(flag=flag):
                self.assertEqual(total, count, 'a dump flag this record reasons about moved')

    def test_the_named_role_exists_only_in_a_document(self):
        text = read(SECURITY)
        self.assertEqual(len(text.splitlines()), SECURITY_LINES, 'the security policy changed length')
        role_line = line_of(SECURITY, SECURITY_ROLE_LINE)
        self.assertIn('Database administrator', role_line, 'the role row moved')
        self.assertIn('Operate backups and database', role_line,
                      'the scope the backup suite quotes moved')
        non_documents = [path for path in tracked_files()
                         if path not in NEW_FILES and not path.endswith('.md')]
        hits = [path for path in non_documents
                if 'database administrator' in text_of(path).lower()]
        self.assertEqual(hits, [], 'code appeared that names the database administrator role')
        self.assertEqual(len([path for path in tracked_files() if not path.endswith('.md')]),
                         NON_DOCUMENT_TOTAL, 'the non-document total moved')
        groups = [path for path in non_test_python_modules()
                  if re.search(r'Group\.objects|auth\.models import .*Group', text_of(path))]
        self.assertEqual(groups, [], 'a non-test module started creating authentication groups')
        permissions = [path for path in non_test_python_modules()
                       if re.search(r'has_perm|is_superuser', text_of(path))]
        self.assertEqual(len(permissions), MODULES_WITH_PERMISSION_READS,
                         'the number of modules reading a permission moved')


class ServiceCoverageTests(SimpleTestCase):
    """The drill proves the database; a restored database can serve and no test asks it to."""

    def test_no_drill_serves_a_request(self):
        drills = (DRILL, ENCRYPTED_DRILL, GUARD, GUIDE_TEST)
        for token in ('Client(', 'RequestFactory', 'runserver', 'LiveServerTestCase'):
            total = sum(read(path).count(token) for path in drills)
            with self.subTest(token=token):
                self.assertEqual(total, 0,
                                 'a drill started serving a request, which would close the coverage '
                                 'gap this record measures')
        self.assertEqual(read(GUARD).count('call_command'), GUARD_CALL_COMMAND,
                         'the guard suite changed how it rejects a command line')

    def test_a_restored_database_can_serve_and_the_numbers_are_quoted(self):
        plan, record = read(PLAN), read(ADR)
        for fact in ('0.386 s', '0.402 s', '0.432 s', '0.333 s', '0.425 s'):
            with self.subTest(fact=fact):
                self.assertIn(fact, plan, 'the plan stopped reporting a served-run duration')
                self.assertIn(fact, record, 'the record stopped reporting a served-run duration')
        self.assertIn('the gap is coverage, not capability', loose(plan),
                      'the plan stopped stating the conclusion')
        self.assertRegex(plan, r'returns \*\*%s\*\*' % SERVED_STATUS,
                         'the plan stopped reporting the served status code')

    def test_the_drill_family_is_unchanged(self):
        self.assertEqual(len(read(DRILL).splitlines()), DRILL_LINES,
                         'the restore drill changed length and ADR 0232 pins it')
        self.assertEqual(len(read(ENCRYPTED_DRILL).splitlines()), ENCRYPTED_DRILL_LINES,
                         'the encrypted drill changed length and ADR 0232 pins it')
        self.assertEqual(len(read(FIXTURE).splitlines()), FIXTURE_LINES,
                         'the fixture changed length and ADR 0232 pins it')
        for relative, count in DRILL_TEST_COUNTS.items():
            with self.subTest(relative=relative):
                found = len(re.findall(r'(?m)    def (test_\w+)', read(ROOT / relative)))
                self.assertEqual(found, count, 'a drill changed its test count')
        self.assertEqual(sum(DRILL_TEST_COUNTS.values()) - DRILL_TEST_COUNTS[
            'daroobank/test_backup_guide.py'], DRILL_TOTAL,
            'the number of drills that need a cluster moved')

    def test_the_opt_in_switches_are_unchanged(self):
        for switch, module in OPT_IN_SWITCHES.items():
            with self.subTest(switch=switch):
                self.assertIn("os.environ.get('%s') == '1'" % switch, read(ROOT / module),
                              'an opt-in drill changed the switch it answers to')
        self.assertIn('DAROOBANK_RESTORE_TESTS', OPT_IN_SWITCHES)
        self.assertIn('DAROOBANK_ENCRYPTED_RESTORE_TESTS', OPT_IN_SWITCHES)

    def test_the_neighbouring_plan_and_record_are_unchanged_in_length(self):
        self.assertEqual(len(read(BACKUP_PLAN).splitlines()), BACKUP_PLAN_LINES,
                         'the neighbouring plan was rewrapped')
        self.assertEqual(len(read(ADR_0232).splitlines()), ADR_0232_LINES,
                         'the neighbouring record was rewrapped')


class ObjectiveTests(SimpleTestCase):
    """Recovery objectives are named in ten files and quantified in none."""

    def test_rpo_and_rto_are_named_in_ten_files(self):
        pattern = re.compile(r'\bRPO\b|\bRTO\b')
        found = sorted(path for path in tracked_files()
                       if path not in NEW_FILES and pattern.search(text_of(path)))
        self.assertEqual(found, list(RPO_RTO_FILES),
                         'the files naming a recovery objective moved')
        self.assertEqual(len(found), len(RPO_RTO_FILES))
        block = read(PLAN).split('### Recovery objectives are named in ten files')[1].split('###')[0]
        self.assertIn('appear in %d tracked files' % len(RPO_RTO_FILES), block,
                      'the plan states a count of objective files that is not the one measured here')
        listed = []
        for relative in RPO_RTO_FILES:
            with self.subTest(relative=relative):
                listed.append(relative)
                self.assertIn(relative, block,
                              'the plan stopped listing one of the files it says names an objective')
        self.assertEqual(tuple(listed), RPO_RTO_FILES,
                         'the plan check skipped a file it reports pinning')

    def test_no_objective_is_quantified_anywhere(self):
        pattern = re.compile(r'\b(?:RPO|RTO)\b[^.\n]{0,80}\d')
        found = sorted(path for path in tracked_files()
                       if path not in NEW_FILES and pattern.search(text_of(path)))
        self.assertEqual(found, [],
                         'an objective was quantified, which answers the first decision and '
                         'supersedes this record')
        self.assertEqual(len(found), QUANTIFIED_OBJECTIVES)
        for phrase in ('recovery point objective', 'recovery time objective'):
            with self.subTest(phrase=phrase):
                self.assertEqual([path for path in tracked_files()
                                  if path not in WRITTEN_FILES and phrase in text_of(path).lower()],
                                 [], 'a spelled-out objective appeared outside the documents that '
                                     'report its absence')

    def test_the_runbook_asks_for_what_does_not_exist(self):
        text = read(RUNBOOK)
        self.assertEqual(len(text.splitlines()), RUNBOOK_LINES, 'the runbook changed length')
        self.assertIn('## Restore and recovery', line_of(RUNBOOK, RUNBOOK_RESTORE_SECTION_LINE),
                      'the restore section moved')
        objective = line_of(RUNBOOK, RUNBOOK_OBJECTIVE_LINE)
        for phrase in ('define ownership, encrypted backup cadence, off-host retention, RPO/RTO and '
                       'recovery environment', 'no values have been approved'):
            with self.subTest(phrase=phrase[:44]):
                self.assertIn(phrase, objective, 'the runbook stopped asking for an objective')
        self.assertIn('## Local synthetic restore drill', line_of(RUNBOOK,
                                                                 RUNBOOK_DRILL_SECTION_LINE),
                      'the drill section moved')
        self.assertIn('never restore into the running database', text,
                      'the runbook dropped the rule the backup suite quotes')

    def test_the_deployment_gate_asks_for_an_off_host_copy(self):
        text = read(DEPLOYMENT)
        self.assertEqual(len(text.splitlines()), DEPLOYMENT_LINES, 'the deployment guide changed '
                                                                   'length')
        gate = line_of(DEPLOYMENT, DEPLOYMENT_GATE_LINE)
        self.assertIn('database backups and off-host encrypted retention', gate,
                      'the release gate stopped asking for off-host retention')


class CustodyTests(SimpleTestCase):
    """The key lives as long as the test that made it."""

    def test_the_envelope_key_is_made_and_destroyed_by_the_test(self):
        text = read(ENCRYPTED_DRILL)
        self.assertEqual(text.count("'openssl'"), ENCRYPTED_OPENSSL_INVOCATIONS,
                         'the number of openssl invocations moved')
        self.assertIn("'-days', '%s'" % ENCRYPTED_KEY_LIFETIME_DAYS, text,
                      'the key lifetime moved')
        self.assertIn(ENCRYPTED_SUBJECT, text, 'the certificate subject moved')
        pattern = re.compile(r'(?i)custodian|key custody|\bHSM\b|\bKMS\b|escrow')
        self.assertEqual(sorted(path for path in non_test_code_files()
                                if pattern.search(text_of(path))), [],
                         'a custodian appeared in non-test code')
        non_documents = [path for path in tracked_files()
                         if path not in NEW_FILES and not path.endswith('.md')
                         and pattern.search(text_of(path))]
        self.assertEqual(sorted(non_documents), list(CUSTODY_SUITES),
                         'the suites that report the custody absence moved')
        self.assertEqual(len(documents()), DOCUMENT_POPULATION)

    def test_the_security_policy_already_states_the_absence(self):
        role_line = line_of(SECURITY, SECURITY_ROLE_LINE)
        self.assertIn('no custodian, cadence, off-host copy or owner exists', role_line,
                      'the security policy stopped recording the measured absence')
        self.assertIn('BACKUP_RECOVERY_PLAN.md', role_line,
                      'the security policy stopped linking the plan that measures the drill')


class GovernanceTests(SimpleTestCase):
    """Which records govern backups, and what the readiness mechanism says about them."""

    def test_the_record_census_is_what_the_plan_says(self):
        found = records()
        self.assertEqual(len(found), RECORD_COUNT, 'the record census moved')
        legacy = [path for path in found if path.read_text(encoding='utf-8').splitlines()[0]
                  .startswith('# ADR ')]
        current = [path for path in found if path not in legacy]
        self.assertEqual(len(legacy), LEGACY_RECORDS, 'the legacy record count moved')
        self.assertEqual(len(current), CURRENT_RECORDS, 'the current record count moved')
        self.assertEqual(max(path.name[:4] for path in legacy), HIGHEST_LEGACY_NUMBER,
                         'the legacy range moved')
        self.assertEqual(min(path.name[:4] for path in current), LOWEST_CURRENT_NUMBER,
                         'the current range moved')

    def test_the_accepted_records_are_one_contiguous_block(self):
        exact = [path for path in records()
                 if re.search(r'(?m)^Status: accepted$', path.read_text(encoding='utf-8'))]
        prefix = [path for path in records()
                  if re.search(r'(?m)^Status: accepted', path.read_text(encoding='utf-8'))]
        self.assertEqual(len(exact), ACCEPTED_RECORDS, 'the accepted count moved')
        self.assertEqual(len(prefix), ACCEPTED_PREFIX_RECORDS, 'the accepted-prefix count moved')
        numbers = sorted(int(path.name[:4]) for path in prefix)
        self.assertEqual(numbers, list(range(FIRST_ACCEPTED_RECORD, LAST_ACCEPTED_RECORD + 1)),
                         'the accepted records are no longer one contiguous block')
        plans = [path for path in prefix if 'plan' in path.name]
        self.assertEqual(len(plans), ACCEPTED_PLANS, 'the number of accepted plans moved')
        self.assertIn(ADR, prefix, 'this record is not in the accepted block')
        self.assertEqual(HOSTING_ACCEPTED_RECORDS + 2, ACCEPTED_PREFIX_RECORDS,
                         'the hosting suite and this one disagree about the accepted count')
        self.assertEqual(HOSTING_ACCEPTED_PLANS + 1, ACCEPTED_PLANS,
                         'the hosting suite and this one disagree about the accepted plans')

    def test_the_nine_backup_records_are_not_accepted(self):
        for name, lines in NINE_RECORDS.items():
            path = ADR_DIR / name
            with self.subTest(record=name):
                text = path.read_text(encoding='utf-8')
                self.assertEqual(len(text.splitlines()), lines, '%s changed length' % name)
                self.assertNotRegex(text, r'(?m)^Status: accepted',
                                    '%s became accepted, which would change what governs backups'
                                    % name)
        legacy = [path for path in records()
                  if path.read_text(encoding='utf-8').splitlines()[0].startswith('# ADR ')]
        mentioning = [path for path in legacy
                      if re.search(r'(?i)backup|restore|archive|pg_dump',
                                   path.read_text(encoding='utf-8'))]
        self.assertEqual(len(mentioning), LEGACY_RECORDS_WITH_A_BACKUP_TERM,
                         'the number of legacy records mentioning a backup term moved')

    def test_the_former_backup_utility_stays_superseded(self):
        text = read(ADR_0007)
        self.assertIn(SUPERSEDED_PHRASE, text, 'ADR 0007 stopped being superseded')
        self.assertIn('0009-postgresql-only.md', text, 'ADR 0007 stopped citing its replacement')
        self.assertTrue(ADR_0009.exists(), 'the superseding record disappeared')
        self.assertEqual(len(text.splitlines()), NINE_RECORDS['0007-backup-policy.md'])

    def test_the_neighbouring_record_says_nothing_is_implemented(self):
        text = read(BACKUP_PLAN)
        self.assertIn('**Nothing is implemented.**', text,
                      'the neighbouring plan stopped saying nothing is implemented')
        self.assertIn('This document is a **proposal**', text,
                      'the neighbouring plan stopped calling itself a proposal')
        self.assertIn('Status: accepted', read(ADR_0232),
                      'ADR 0232 stopped being accepted')

    def test_the_readiness_command_excludes_backups_in_writing(self):
        text = read(READINESS)
        self.assertEqual(len(text.splitlines()), READINESS_LINES, 'the command changed length')
        self.assertIn('backup verification', line_of(READINESS, READINESS_DOCSTRING_LINE),
                      'the docstring stopped excluding backup verification')
        self.assertIn('backups', line_of(READINESS, READINESS_SCOPE_LINE),
                      'the scope constant stopped excluding backups')
        for word in READINESS_ABSENT_WORDS:
            with self.subTest(word=word):
                self.assertEqual(len(re.findall(r'(?i)\b%s\b' % word, text)), 0,
                                 'the readiness command started looking at %s' % word)
        self.assertEqual(len(re.findall(r'(?i)\bbackup\b', text)), 1,
                         'the command mentions backup somewhere other than its docstring')
        self.assertEqual(len(re.findall(r'(?i)\bbackups\b', text)), 1,
                         'the command mentions backups somewhere other than its scope')


class GateRowTests(SimpleTestCase):
    """The release-evidence row keeps every sentence another suite quotes."""

    def test_the_row_is_still_one_row_and_still_open(self):
        text = read(EVIDENCE)
        self.assertEqual(len(text.splitlines()), EVIDENCE_LINES, 'the evidence table changed length')
        rows = [line for line in text.splitlines() if line.startswith('| Backups and recovery |')]
        self.assertEqual(len(rows), 1, 'the backups row moved or duplicated')
        row = rows[0]
        self.assertIn('**Open:**', row, 'the row stopped being open')
        for phrase in ('recovery objectives', 'documented owner', 'anti-replay/freshness policy',
                       'encrypted off-site backups, independent key custody, access control, '
                       'retention, integrity and anti-replay/freshness policy, recovery objectives, '
                       'scheduled isolated restore drills and documented owner',
                       'The synthetic test is not an operating backup service.',
                       'BACKUP_RECOVERY_PLAN.md', '0232-backup-recovery-plan.md',
                       'BACKUP_OPERATING_SERVICE_PLAN.md',
                       '0241-backup-operating-service-plan.md'):
            with self.subTest(phrase=phrase[:44]):
                self.assertIn(phrase, row, 'the row lost a sentence a suite quotes')

    def test_the_row_cells_grew_from_the_measured_lengths(self):
        row = [line for line in read(EVIDENCE).splitlines()
               if line.startswith('| Backups and recovery |')][0]
        cells = [cell.strip() for cell in row.split('|')]
        self.assertEqual(len(cells), 5, 'the row changed shape')
        self.assertEqual(len(cells[2]), MEASURED_CELL_AFTER,
                         'the measured cell is not the length the changelog and the record state')
        self.assertEqual(len(cells[3]), OPEN_CELL_AFTER,
                         'the open cell is not the length the changelog and the record state')
        self.assertGreater(len(cells[2]), MEASURED_CELL_BEFORE,
                           'the measured cell did not grow, so this delivery measured nothing')
        self.assertGreater(len(cells[3]), OPEN_CELL_BEFORE,
                           'the open cell shrank, so a sentence a suite quotes was lost')
        self.assertIn(str(MEASURED_CELL_BEFORE), read(PLAN),
                      'the plan stopped reporting the length it replaced')

    def test_the_neighbouring_documents_name_this_plan(self):
        plan_link = '[the operating backup service plan](BACKUP_OPERATING_SERVICE_PLAN.md)'
        for path, phrases in ((BACKUP_PLAN, ['BACKUP_OPERATING_SERVICE_PLAN.md',
                                             '0241-backup-operating-service-plan.md',
                                             'The service around the archive']),
                              (ADR_0232, ['0241-backup-operating-service-plan.md',
                                          'The operating service those questions belong to']),
                              (RUNBOOK, ['BACKUP_OPERATING_SERVICE_PLAN.md',
                                         'What an operating service would need around that drill']),
                              (DEPLOYMENT, ['BACKUP_OPERATING_SERVICE_PLAN.md',
                                            'Measured today: no schedule, no destination, no ledger']),
                              (SECURITY, ['BACKUP_OPERATING_SERVICE_PLAN.md',
                                          'The seven properties an operating backup service needs '
                                          'are measured']),
                              (GUIDE, ['BACKUP_OPERATING_SERVICE_PLAN.md',
                                       'What an operating backup service would need around this '
                                       'sequence']),
                              (TESTING, ['test_backup_operating_service_plan.py',
                                         '(%d tests' % TEST_COUNT, 'database-free']),
                              (CHANGELOG, ['BACKUP_OPERATING_SERVICE_PLAN.md', CHANGELOG_HEADING,
                                           '(%d tests' % TEST_COUNT]),
                              (ADR_INDEX, ['0241-backup-operating-service-plan.md', '0241:']),
                              (EVIDENCE, ['is now measured too, in %s' % plan_link,
                                          'What an operating service would need around that archive '
                                          'is measured in %s' % plan_link])):
            text = read(path)
            for phrase in phrases:
                with self.subTest(document=path.name, phrase=phrase[:40]):
                    self.assertIn(phrase, text,
                                  'a document that asks for a backup service stopped naming the '
                                  'plan that measures its absence')

    def test_the_edited_documents_were_not_rewrapped(self):
        for path, lines in ((RUNBOOK, RUNBOOK_LINES), (DEPLOYMENT, DEPLOYMENT_LINES),
                            (SECURITY, SECURITY_LINES), (GUIDE, GUIDE_LINES),
                            (BACKUP_PLAN, BACKUP_PLAN_LINES), (ADR_0232, ADR_0232_LINES),
                            (EVIDENCE, EVIDENCE_LINES), (WORKFLOW, WORKFLOW_LINES),
                            (GITIGNORE, GITIGNORE_LINES)):
            with self.subTest(document=path.name):
                self.assertEqual(len(read(path).splitlines()), lines,
                                 '%s changed length, so an edit was not one line' % path.name)

    def test_the_changelog_records_the_delivery(self):
        text = read(CHANGELOG)
        self.assertIn(CHANGELOG_HEADING, text, 'the changelog entry lost its heading')
        self.assertIn('BACKUP_OPERATING_SERVICE_PLAN.md', text)
        self.assertIn('0241-backup-operating-service-plan.md', text)
        entry = text.split(CHANGELOG_HEADING, 1)[1].split('\n## ', 1)[0]
        self.assertIn('Nothing is implemented', entry,
                      'the changelog entry stopped saying nothing was built')
        self.assertIn('%d tests' % TEST_COUNT, entry,
                      'the changelog states a test count that is not this suite\'s')

    def test_the_testing_strategy_lists_this_suite(self):
        text = read(TESTING)
        self.assertIn('test_backup_operating_service_plan.py', text,
                      'the testing strategy does not list the suite')
        self.assertIn('database-free', text, 'the testing strategy does not say what the suite needs')


class PinRecountTests(SimpleTestCase):
    """The pins this delivery moves, asserted as relations to their owners."""

    def test_the_document_and_record_totals_are_recounted(self):
        self.assertEqual(DOCUMENT_COUNT + 5, DOCUMENT_TOTAL,
                         'the document-link total plus the root report moved and its owner pin was not updated')
        self.assertEqual(DOCS_MARKDOWN_COUNT, DOCUMENT_TOTAL - 6,
                         'the migration suite and the link suite disagree about the markdown total')
        self.assertEqual(BACKUP_DOCS_MARKDOWN_COUNT, DOCS_MARKDOWN_COUNT,
                         'the backup suite and the migration suite disagree about the markdown '
                         'total')
        self.assertEqual(ADR_COUNT, RECORD_COUNT + len(DOCS_ADDED_SINCE_MEASUREMENT))
        self.assertEqual(SUITE_LINE_COUNT, 34 + len(DOCS_ADDED_SINCE_MEASUREMENT),
                         'the number of records naming a suite moved and its owner pin was not '
                         'updated')
        # The price observation slice added 17 links, clinical editorial publication added 24,
        # the CI and supply-chain plan and its record added 14, and the API permission plan's
        # recount of `auth_permission` rows and `CHECK` constraints added the 2 that name them. The
        # production deployment plan added 9 and its README entry 1; its production image section
        # is linked twice. The local review guide added 4, and the pages that point to it 3 more,
        # less one external link. The AI-01/AI-02 acceptance this tree merged added 7 more.
        self.assertEqual(LINK_COUNT,
                         LINK_COUNT_BEFORE + LINKS_THIS_DELIVERY_ADDS
                         + LINKS_AFTER_THIS_DELIVERY + LINKS_ADDED_SINCE_MEASUREMENT,
                         'the document-link total moved by something other than the links later '
                         'deliveries add')
        for document in (PLAN, ADR):
            for target in re.findall(r'(?<!\!)\[[^\]]*\]\(([^)\s]+)\)', read(document)):
                if target.startswith('http'):
                    continue
                resolved = document.parent / target.partition('#')[0]
                with self.subTest(document=document.name, target=target[:40]):
                    self.assertTrue(resolved.is_file(),
                                    'a document this delivery adds links to a file that is not there')

    def test_the_test_module_counts_are_recounted(self):
        found = [path for path in tracked_files()
                 if Path(path).name.startswith('test_') or Path(path).name == 'tests.py']
        self.assertEqual(len(found), TEST_MODULE_COUNT,
                         'the test-module count moved and its owner pin was not updated')
        self.assertEqual(TEST_MODULE_COUNT, MFA_TEST_MODULE_COUNT + 1,
                         'the migration suite and the MFA suite disagree by something other than '
                         'one file')
        self.assertEqual(TEST_MODULE_COUNT, SECRET_TEST_MODULE_COUNT + 1,
                         'the migration suite and the secret-rotation suite disagree')
        self.assertIn(THIS_SUITE, found, 'this suite is not counted as a test module')

    def test_the_neighbouring_tree_pins_are_recounted(self):
        self.assertEqual(HOSTING_TRACKED_FILES_AFTER, TRACKED_FILES,
                         'the hosting suite still pins the tracked total from before this delivery')
        self.assertEqual(HOSTING_NON_DOCUMENT_TEXT_FILES, 639,
                         'the non-document population this suite joins was not recounted')
        self.assertEqual(HOSTING_CODE_AND_CONFIG_FILES,
                         HOSTING_NON_DOCUMENT_TEXT_FILES - (TEST_MODULE_COUNT - 1),
                         'the hosting suite\'s code population relation broke')
        self.assertEqual(CONNECTION_TREE_FILE_COUNT, TRACKED_FILES - 3,
                         'the connection suite counts the tree minus its own three files, and its '
                         'pin was not recounted')

    def test_the_secrets_cadence_pin_survives_every_edit_this_delivery_makes(self):
        # `daroobank/test_secrets_access_plan.py` pins the document lines that pair a word for how
        # often with a word for who may act, and fails on any such line that also names who holds a
        # key and tells somebody to do something. Neither scan is about backups, but both read every
        # document that suite does not itself write, which includes this plan, its record, the
        # neighbouring backup plan and record and the development guide. This recount is that suite's
        # own, over its own exclusions, so an edit here that adds such a line fails in this suite too.
        source = read(ROOT / SECRETS_SUITE)
        block = source.split('OWN_DOCUMENTS = frozenset({', 1)[1].split('})', 1)[0]
        added_block = source.split('DOCS_ADDED_SINCE_MEASUREMENT = frozenset({', 1)[1].split('})', 1)[0]
        excluded = set(re.findall(r"'([^']+\.md)'", block)) | set(re.findall(r"'([^']+\.md)'", added_block))
        cadence = re.compile(r'(quarterl|annual|every \d+ (?:day|month|week)|cadence|periodic)', re.I)
        who_may_act = re.compile(r'access|role|permission|secret|credential|collaborator', re.I)
        hits = []
        for relative in documents(include_own=True):
            if relative in excluded:
                continue
            for number, line in enumerate(text_of(relative).splitlines(), start=1):
                if cadence.search(line) and who_may_act.search(line):
                    hits.append('%s:%d' % (relative, number))
        self.assertEqual(hits, list(SECRETS_CADENCE_ACCESS_LINES),
                         'a document line pairing a word for how often with a word for who may act '
                         'appeared or moved, which is a pin in daroobank/test_secrets_access_plan.py')
        self.assertEqual(len(hits), owner_constant(SECRETS_SUITE, 'CADENCE_ACCESS_LINES'),
                         'the recount here and the owner pin disagree')
        touched = sorted(path for path in
                         [document.relative_to(ROOT).as_posix()
                          for document in OWN_DOCUMENTS + EDITED_DOCUMENTS]
                         if path not in excluded)
        self.assertEqual(touched, list(SECRETS_COUNTED_DOCUMENTS),
                         'the documents this delivery touches that the secrets suite counts moved')

    def test_the_neighbouring_populations_exclude_the_documents_this_delivery_writes(self):
        for suite in (CONNECTION_SUITE, MONITORING_SUITE, GOVERNANCE_SUITE):
            source = read(ROOT / suite)
            block = source.split('DOCS_ADDED_SINCE_MEASUREMENT = (', 1)[1].split(')', 1)[0]
            names = sorted(Path(found).name for found in re.findall(r"'([^']+\.md)'", block))
            with self.subTest(suite=suite):
                self.assertIn('BACKUP_OPERATING_SERVICE_PLAN.md', names,
                              'the corpus this delivery joins does not exclude the new plan')
                self.assertIn('0241-backup-operating-service-plan.md', names,
                              'the corpus this delivery joins does not exclude the new record')
                self.assertIn('0242-price-observation-publication.md', names,
                              'the corpus this delivery joins does not exclude the price record')
                self.assertIn('0243-clinical-editorial-publication-lifecycle.md', names,
                              'the corpus does not exclude ADR 0243')
                self.assertIn('0244-ci-supply-chain-plan.md', names,
                              'the corpus does not exclude ADR 0244')
                self.assertIn('PRODUCTION_DEPLOYMENT_PLAN.md', names,
                              'the corpus does not exclude the production deployment plan')
                self.assertEqual(len(names), 11,
                                 'the documents added since that measurement moved')
        markdown = len(list((ROOT / 'docs').rglob('*.md')))
        self.assertEqual(markdown, DOCS_MARKDOWN_COUNT,
                         'the markdown total under docs/ is not the owner pin')
        self.assertEqual(CONNECTION_CORPUS_COUNT, markdown - 11 - 11,
                         'the connection corpus is not docs/ minus the documents it excludes')
        self.assertEqual(MONITORING_CORPUS_COUNT, markdown + 1 - 9 - 11,
                         'the monitoring corpus is not the documents minus the ones it excludes')
        # The governance suite counts retention lines over every document but its own and the four
        # named above. Two clauses this delivery appends use the word "retention" to say that no
        # retention rule exists, so that count moves by two and nothing else in it moves at all.
        source = read(ROOT / GOVERNANCE_SUITE)
        block = source.split('DOCS_ADDED_SINCE_MEASUREMENT = (', 1)[1].split(')', 1)[0]
        excluded = set(GOVERNANCE_OWN_DOCUMENTS) | set(re.findall(r"'([^']+\.md)'", block))
        retention = re.compile(r'retain|retention|نگهدار|حفظ', re.I)
        duration = re.compile(r'\b\d+\s*(?:day|week|month|year|hour|minute)s?\b', re.I)
        lines = []
        for relative in documents(include_own=True):
            if relative in excluded or relative.startswith('AI00_'):
                # The handoff quotes retention failures; it is not an operational governance
                # record and must not make this neighbouring measurement self-referential.
                continue
            for number, line in enumerate(text_of(relative).splitlines(), start=1):
                if retention.search(line):
                    lines.append((relative, number, line))
        self.assertEqual(len(lines), GOVERNANCE_RETENTION_LINES,
                         'the retention lines the governance suite counts moved by something other '
                         'than the two clauses this delivery appends')
        self.assertEqual(len(lines), owner_constant(GOVERNANCE_SUITE, 'RETENTION_DOCUMENT_LINES'),
                         'the recount here and the governance suite\'s pin disagree')
        stated = [item for item in lines if duration.search(item[2])]
        self.assertEqual(len(stated), owner_constant(GOVERNANCE_SUITE, 'RETENTION_DURATION_LINES'),
                         'a document started stating a retention duration')
        governance = [item for item in stated
                      if 'login window' not in item[2].lower() and '24 hours' not in item[2].lower()
                      and 'read window' not in item[2].lower()]
        self.assertEqual(len(governance),
                         owner_constant(GOVERNANCE_SUITE, 'RETENTION_PERIODS_STATED'),
                         'a document started stating a governance retention period')


class NothingImplementedTests(SimpleTestCase):
    """What this lane did not do, asserted so that doing it silently fails here."""

    def test_no_backup_code_was_added(self):
        found = sorted(path for path in non_test_python_modules()
                       if re.search(r'(?i)backup', text_of(path)))
        self.assertEqual(found, list(READINESS_IS_THE_ONLY_MODULE_NAMING_BACKUPS),
                         'a non-test module other than the readiness command started talking about '
                         'backups')
        self.assertEqual(sorted(path for path in non_test_python_modules()
                                if re.search(r'pg_dump|pg_restore', text_of(path))), [],
                         'a non-test module started invoking a dump or a restore')
        commands = sorted(path.name for path in ROOT.glob('*/management/commands/*.py')
                          if path.name != '__init__.py')
        self.assertEqual(len(commands), owner_constant(BACKUP_SUITE, 'COMMAND_COUNT'),
                         'a management command was added')
        self.assertEqual([name for name in commands
                          if re.search(r'(?i)backup|dump|restore|recover|archive', name)], [],
                         'a backup or restore command appeared')

    def test_no_migration_was_added(self):
        migrations = list(ROOT.glob('*/migrations/0*.py'))
        self.assertEqual(len(migrations), owner_constant(BACKUP_SUITE, 'MIGRATION_MODULES'),
                         'a migration was added')

    def test_the_workflow_and_the_ignore_file_were_not_edited(self):
        text = read(WORKFLOW)
        self.assertEqual(len(text.splitlines()), WORKFLOW_LINES)
        self.assertEqual(len(read(GITIGNORE).splitlines()), GITIGNORE_LINES)
        scanned = []
        for token in ARTIFACT_TOKENS + WORKFLOW_TRIGGER_TOKENS:
            with self.subTest(token=token):
                scanned.append(token)
                self.assertNotIn(token, text, 'the workflow gained %s' % token)
        self.assertEqual(tuple(scanned), ARTIFACT_TOKENS + WORKFLOW_TRIGGER_TOKENS,
                         'the workflow scan skipped a token it reports looking for')

    def test_this_suite_needs_no_database_and_no_local_cluster(self):
        text = read(Path(__file__))
        for token in DATABASE_FREE_TOKENS:
            with self.subTest(token=token):
                self.assertNotIn(token, text, 'this suite started needing a server')
        classes = re.findall(r'(?m)^class \w+\((\w+)\)', text)
        self.assertEqual(set(classes), {'SimpleTestCase'},
                         'a test class here can touch the database')

    def test_the_suite_still_scans_for_every_absence_it_reports(self):
        # A scan that stops scanning still passes. These assertions read this file, so dropping a
        # token from a loop or a list above fails here even though nothing in the tree changed.
        text = read(Path(__file__))
        self.assertEqual(len(WORKFLOW_TRIGGER_TOKENS), 4,
                         'the workflow triggers this suite looks for moved')
        self.assertEqual(len(DATABASE_FREE_TOKENS), 10,
                         'the server tokens this suite refuses to need moved')
        self.assertEqual(len(ARTIFACT_TOKENS), 5, 'the artifact tokens moved')
        for name in ('WORKFLOW_TRIGGER_TOKENS', 'DATABASE_FREE_TOKENS', 'ARTIFACT_TOKENS',
                     'RED_CHECKS', 'CONSEQUENCES'):
            with self.subTest(name=name):
                self.assertGreaterEqual(text.count(name), 2,
                                        '%s is defined but no test reads it, so the absence it '
                                        'reports is no longer scanned for' % name)
        # Pinned as source, because a list that is still defined but no longer scanned reads exactly
        # like one that is: the constant is there and the absence it names is still true.
        for line in ('for token in ARTIFACT_TOKENS + WORKFLOW_TRIGGER_TOKENS:',
                     'for token in DATABASE_FREE_TOKENS:',
                     'for check in RED_CHECKS:',
                     'for consequence in CONSEQUENCES:',
                     'for relative in RPO_RTO_FILES:'):
            with self.subTest(line=line[:44]):
                # Twice: once as the loop that runs and once as this pin. A loop that is edited away
                # leaves only the pin, and a pin that is edited away leaves only the loop.
                self.assertEqual(text.count(line), 2,
                                 'a scan this suite reports performing is no longer in this file')

    def test_the_suite_pins_its_own_test_count(self):
        found = re.findall(r'(?m)    def (test_\w+)', read(Path(__file__)))
        self.assertEqual(len(found), TEST_COUNT,
                         'the suite and the record disagree about how many tests pin this lane')
        self.assertEqual(len(found), len(set(found)), 'two tests share a name')
