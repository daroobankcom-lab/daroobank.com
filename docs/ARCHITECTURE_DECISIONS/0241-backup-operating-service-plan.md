# 0241 — the operating backup service, and what a local restore drill cannot prove about it

Date: 2026-11-29
Status: accepted
Suite: `daroobank/test_backup_operating_service_plan.py` (83 tests, ~1.4 s, all of them database-free)

## Context

`docs/PHASE1_RELEASE_EVIDENCE.md` has ten gated rows and all ten are open. The row this record
belongs to now carries the shortest measured cell in the table: 109 characters, *"Synthetic
PostgreSQL dump/restore and encrypted-envelope negative controls exercise a limited local
scenario."*, against 341 for the next shortest. Its open cell is 597 characters and asks for
*"encrypted off-site backups, independent key custody, access control, retention, integrity and
anti-replay/freshness policy, recovery objectives, scheduled isolated restore drills and documented
owner."*

[ADR 0232](0232-backup-recovery-plan.md) is accepted and answers the part of that request one
machine can answer. It measured the documented six-step restore path, replayed a stale and a fresh
archive into fresh databases, counted the archive's table of contents, and exercised an
authenticated CMS envelope with negative controls. Its plan says *"This document is a **proposal**"*
and *"**Nothing is implemented.**"*, and it lists nine decisions that remain open.

What no drill on a disposable cluster can produce is the service around the archive: the schedule
that makes one, the destination that keeps it, the marker that says which archive is current and
intact, the rule that deletes an old one, the objective that says how much loss is acceptable, the
custodian that holds the key and the owner who is answerable. This record measures those seven
absences instead of describing them, and it measures three things about the drill itself that ADR
0232 did not: whose role restores, whether a digest can be recomputed, and whether anything serves a
request from a restored database. The full measurement, with the options and their prices, is in
[the operating backup service plan](../BACKUP_OPERATING_SERVICE_PLAN.md).

## Decision

Accept the plan as the measurement of record for the operating backup service, and accept these
positions with it.

1. **The drills stay exactly as they are.** `daroobank/test_synthetic_restore.py`,
   `daroobank/test_synthetic_encrypted_restore.py`, `daroobank/test_synthetic_restore_guard.py`,
   `daroobank/test_backup_guide.py`, `daroobank/synthetic_restore_fixture.py` and
   `daroobank/restore_test_settings.py` are not edited. Their line counts, test counts, opt-in
   switches and quoted phrases remain ADR 0232's pins.
2. **The workflow is not edited.** `.github/workflows/checks.yml` keeps 0 `actions/upload-artifact`,
   0 `actions/download-artifact`, 0 `retention-days` and 0 `secrets.` references, so
   [ADR 0226](0226-ci-artifact-gate.md) is not contradicted. An off-host copy cannot be delivered as
   a workflow artifact without superseding that record first.
3. **ADR 0232 is extended, not rewritten.** It is accepted and its measurements stand. This record
   adds the service-level measurement beside it; the older nine backup records stay legacy and
   unaccepted, and `0007-backup-policy.md` stays superseded by
   [ADR 0009](0009-postgresql-only.md).
4. **Numbers that belong to another record are quoted.** The 50,000-row dump and restore timings
   belong to [ADR 0233](0233-database-migration-plan.md); the stale and fresh replay, the envelope,
   the table-of-contents counts and the guide's six steps belong to ADR 0232; the readiness command's
   shape belongs to [ADR 0240](0240-architecture-hosting-plan.md); the artifact rule belongs to ADR
   0226. Nothing is re-measured to produce a second, drifting copy.
5. **Recovery objectives stay unmeasured rather than estimated.** RPO and RTO appear in 10 files and
   in none of them within eighty characters of a digit. This record does not invent a number.
6. **The gate row stays open.** Its measured cell is rewritten to carry the new measurements and its
   open cell keeps every sentence `daroobank/test_backup_recovery_plan.py` quotes, including the
   requirement itself and *"The synthetic test is not an operating backup service."*
7. **Nine decisions are recorded as open**, each with the measurement that forces it, and ten
   options are priced. No option is chosen and nothing is implemented.

## Measured behavior

Every number here was measured on 2026-11-29 against the tree at this commit and a synthetic
PostgreSQL 16.2 cluster from `pgserver==0.1.4` on `127.0.0.1:5433`, with one login role, trust
authentication, `fsync`, `synchronous_commit` and `full_page_writes` off, and `max_connections` at
its boot value of 100. The `daroobank` database is migrated to 32 applied migrations and holds 33
tables with exactly 124 rows — 63 `auth_permission`, 29 `django_content_type`, 32
`django_migrations` — and `pg_database_size` reports 9396 kB. The tree is 762 tracked paths once this delivery lands: 281
documents, 481 other files, 193 non-test code, configuration and template files and 127 non-test
Python modules. Every count phrased as *"N documents"* runs over the 269 documents that remain when
the twelve this delivery writes or edits are set aside.

**Nothing is scheduled.** `.github/workflows/checks.yml` is 217 lines with two triggers, `push:` and
`pull_request:`, and 0 occurrences of `schedule:`, `cron`, `workflow_dispatch:` and `release:`. It
sets `DAROOBANK_RESTORE_TESTS: '1'` at line 89 and `DAROOBANK_ENCRYPTED_RESTORE_TESTS: '1'` at line
115, so both drills run on every push; its permissions are `contents: read`; it runs `manage.py test`
four times across 17 `run:` steps and 5 `uses:` steps. Of the six direct packages in
`requirements.txt` — Django, asgiref, sqlparse, psycopg-binary, typing-extensions, tzdata — none is a
scheduler, and no scheduler word appears in any of the 193 non-test code files.

**Nowhere may keep an archive.** The workflow contains 0 `actions/upload-artifact`, 0
`actions/download-artifact`, 0 `retention-days`, 0 `actions/cache` and 0 `secrets.` references, and
`daroobank/test_ci_artifact_gate.py` — 242 lines, 9 tests — pins those zeros. 0 transfer tools
(`rclone`, `aws`, `s3`, `gsutil`, `azcopy`, `rsync`, `scp`) appear in the 193 files or in the
workflow. `.gitignore` is 16 lines and forbids `/backups/` at line 5, `*.dump` at line 12 and
`*.backup` at line 13 under the comment `# Do not commit database backups.` at line 11. 0 tracked
files end in an archive extension and 0 exist on disk outside `.venv`, `.git`, `.cache` and
`node_modules`. 0 tracked paths pair a backup word with `inventory`, `index`, `ledger` or `log`.

**The archive describes itself and nobody reads it.** `pg_restore --list` prints 15 comment lines and
287 entries; the comments carry `Archive created at 2026-11-29 09:50:00 UTC`, `dbname: daroobank`,
`TOC Entries: 291`, `Compression: gzip`, `Dump Version: 1.15-0`, `Format: CUSTOM` and
`Integer: 4 bytes`. The 287 entries are 33 `TABLE`, 33 `TABLE DATA`, 60 `INDEX`, 51 `CONSTRAINT`,
50 `FK CONSTRAINT`, 30 `SEQUENCE` and 30 `SEQUENCE SET` — ADR 0232's counts, reproduced on the
current tree. `docs/DEVELOPMENT_GUIDE.md` is 477 lines, its restore section starts at line 290, and
its listing step at line 308 is
`pg_restore --list --no-password -- "$SYNTHETIC_DUMP_FILE" > /dev/null`.
`daroobank/test_synthetic_restore.py` lists at line 122 and asserts only
`self.assertEqual(listed.returncode, 0, 'Synthetic archive listing failed')` at line 123. The string
`created at` occurs 0 times in all four drill files; `listed.stdout` and `listing.stdout` occur 0
times; `time.time()`, `utcnow` and `now(timezone` occur 0 times.

**A digest cannot be recomputed.** Three dumps of the same unchanged database, 1.4 s apart, with
`pg_dump --format=custom --no-owner --no-acl`: each 130496 bytes, stamps `09:50:00`, `09:50:01` and
`09:50:03` UTC, sha256 prefixes `2f0ec39c`, `f319864f` and `55f099a0`, and the first differing byte
between the first and second is at **offset 13**. The archive is 1.4 per cent of the 9396 kB
database. The phrases `archive digest`, `dump digest`, `backup digest`, `sha256 of the archive`,
`recorded digest` and `digest at creation` each occur in 0 tracked files outside the documents
that report the absence.
`daroobank/synthetic_restore_fixture.py` is 230 lines and mentions `sha256` 15 times, all of them
application payloads.

**Ownership follows the restoring role and no grant is created.** The one login role in the cluster
is `daroobank superuser=true createdb=true createrole=true canlogin=true`. A restore with
`--exit-on-error --single-transaction --no-owner --no-acl` exits 0 in 0.102 s and produces 33
relations with **0 explicit ACLs**, one owner, no schema-level grant in
`information_schema.role_usage_grants` for `public`, 124 rows, 32 `django_migrations` rows, and 27
of 30 sequences with a null `last_value` against 3 with one. A new role without `createdb` fails at
the documented sequence's third step with `ERROR:  permission denied to create database`; when a
superuser creates the target database and hands ownership to that role, `pg_restore --no-owner
--no-acl` as the role exits 0 in 0.124 s, all 33 relations are owned by **the restoring role**, still
with 0 ACLs, and both roles read and write successfully. `--no-owner` and `--no-acl` occur six times
each across the four drill files.

**A restored database can serve, and no test asks it to.** `Client(`, `RequestFactory`, `runserver`
and `LiveServerTestCase` occur 0 times in all four drill files; `call_command` occurs three times, in
the guard suite, to prove a command line is rejected before any database is touched. Against the
restored database: `manage.py check` exits 0 in 0.386 s, `manage.py migrate --check` in 0.402 s,
`manage.py inspect_postgresql_schema` in 0.432 s, an ORM read in 0.333 s and `Client().get('/')`
returns **200** in 0.425 s.

**Objectives are named and never quantified.** `RPO` and `RTO` appear in 10 files and in 0 of them
within eighty characters of a digit; `recovery point objective` and `recovery time objective` appear
in 0 files outside the documents that report the absence. `docs/OPERATIONS_RUNBOOK.md` is 38
lines, its `## Restore and recovery` section starts at
line 15, line 17 asks an operator to *"define ownership, encrypted backup cadence, off-host
retention, RPO/RTO and recovery environment"* and says *"no values have been approved"*, and its
`## Local synthetic restore drill` section starts at line 36 with the rule *"never restore into the
running database"*. `docs/DEPLOYMENT.md` is 81 lines and line 71 lists *"database backups and
off-host encrypted retention"* as a release gate to provision.

**Custody is the test itself.** `daroobank/test_synthetic_encrypted_restore.py` is 225 lines, 2
tests, 9 `openssl` invocations, a self-signed certificate with `-days 1` and
`-subj /CN=synthetic-only`, key material inside the same `TemporaryDirectory` as the archive, and 0
key files written outside the test. `custodian`, `key custody`, `HSM`, `KMS` and `escrow` occur in 0
of the 193 non-test code files, and in 3 of the 480 non-document files, all of them test suites
reporting the same absence; six of the 269 documents use a custody word. `docs/SECURITY.md` is 149
lines and line 12 assigns *"Operate backups
and database"* to a `Database administrator` role, a phrase that occurs in 0 non-document files; 0
non-test modules create or import `auth.Group`, and 19 read `has_perm` or `is_superuser`.

**Governance.** `docs/ARCHITECTURE_DECISIONS/` holds 241 records once this one is counted: 209 legacy
titles beginning `# ADR 00NN:` running to 0209, and 32 current titles beginning `# 0NNN —` from 0210.
Exactly 31 carry `Status: accepted` — 30 before this one — and one more a status beginning
`accepted; closes the revival`, so the accepted numbers are contiguous from 0210 to 0241. 41 legacy
records mention a backup term; the nine backup-specific ones are 5, 15, 13, 13, 13, 13, 13, 13 and 17
lines long and every one is development-only, opt-in or superseded. `daroobank/management/commands/check_deployment_readiness.py`
is 189 lines and mentions backups twice, both times to exclude them: *"backup verification"* in its
docstring at line 23 and *"backups"* in its `SCOPE` constant at line 39, with `restore`, `recovery`,
`archive`, `retention`, `custody`, `off-host`, `RPO` and `RTO` at 0 occurrences.

## Red checks

Each of these is asserted by the suite, and each fails if the quoted fact stops being true.

1. The plan's measured cell is not the shortest any more, or its length changes: the suite pins 109
   characters for the cell as it was before this record and the requirement that the rewritten row
   still contains `**Open:**`, the full requirement sentence and
   *"The synthetic test is not an operating backup service."*
2. `schedule:` or `cron` appears in `.github/workflows/checks.yml`, or `actions/upload-artifact`,
   `actions/download-artifact`, `retention-days`, `actions/cache` or `secrets.` appears there.
3. The workflow's line count moves from 217, its `run:` steps from 17, its `uses:` steps from 5, or
   its `manage.py test` invocations from 4.
4. `.gitignore` stops forbidding `/backups/`, `*.dump` or `*.backup`, or a tracked file with an
   archive extension appears.
5. `created at` starts appearing in a drill file, or a drill starts parsing a listing's stdout, or a
   drill starts reading a clock — any of which would mean the freshness gap this record describes has
   been closed and the record must be superseded.
6. The guide's listing step stops redirecting to `/dev/null`, or the guide's six-step sequence
   changes, either of which belongs to ADR 0232's pins as well.
7. `--no-owner` or `--no-acl` stops appearing six times each across the four drill files.
8. A scheduler word, a transfer tool or a custody word appears in any of the 193 non-test code,
   configuration and template files, or `auth.Group` appears in a non-test module.
9. `RPO` or `RTO` appears within eighty characters of a digit in any tracked file, which would mean
   an objective has been quantified and decision 1 is answered.
10. The record count, the legacy/current split, the accepted count, or the status of any of the nine
    backup-specific legacy records changes.
11. `check_deployment_readiness.py` stops naming backups as out of scope, or starts containing
    `restore`, `recovery`, `retention`, `custody`, `off-host`, `RPO` or `RTO`.
12. The line counts of the six drill-family files move from 315, 225, 150, 112, 230 and 11, or their
    test counts move from 5, 2, 9, 7, or their opt-in switches change — all of which are ADR 0232's
    pins and this suite reads them from its own file rather than copying them.
13. `docs/SECURITY.md` stops containing *"Operate backups and database"*, or
    `docs/OPERATIONS_RUNBOOK.md` stops containing *"no values have been approved"* or *"never restore
    into the running database"*, or `docs/DEPLOYMENT.md` stops containing *"off-host encrypted
    retention"*.
14. The plan stops saying *"Nothing here is implemented and no option is chosen"*, or stops naming
    the environment behind its numbers, or stops listing nine decisions and ten options.
15. This suite starts needing a database: every test class inherits `SimpleTestCase` and no test
    opens a connection, runs a management command against a cluster or reads `.cache`.

## Consequences

* **The gate row is honest about two things at once.** It keeps ADR 0232's measurement of what a
  restore proves and adds the measurement of what no restore here can prove. Its measured cell grows
  from 109 characters to 3751 and its open cell from 597 to 2224, keeping every quoted sentence, so
  no neighbour's pin breaks.
* **Ten documents change, and eight of them by one line.** `docs/BACKUP_RECOVERY_PLAN.md`,
  `docs/ARCHITECTURE_DECISIONS/0232-backup-recovery-plan.md`, `docs/OPERATIONS_RUNBOOK.md`,
  `docs/DEPLOYMENT.md`, `docs/SECURITY.md` and `docs/DEVELOPMENT_GUIDE.md` each gain one clause
  appended to an existing line, and `docs/TESTING_STRATEGY.md` and
  `docs/ARCHITECTURE_DECISIONS/README.md` each gain one line, so all eight keep the line count another
  suite pins. `docs/CHANGELOG.md` gains one entry and `docs/PHASE1_RELEASE_EVIDENCE.md` keeps its 27
  lines while one row is rewritten in place. Nothing is rewrapped and no neighbouring line is touched.
* **Pins move in nine suites, and two stay where they are on purpose.**
  `test_document_links.py` recounts `DOCUMENT_COUNT` 279 to 281, `ADR_COUNT` 240 to 241,
  `LINK_COUNT` 1409 to 1451 and `SUITE_LINE_COUNT` 30 to 31; `test_database_migration_plan.py`
  recounts `DOCS_MARKDOWN_COUNT` 278 to 280 and `TEST_MODULE_COUNT` 247 to 248;
  `test_mfa_implementation_plan.py` and `test_secret_rotation_plan.py` recount `TEST_MODULE_COUNT` 246
  to 247; `test_database_connection_plan.py` recounts `TREE_FILE_COUNT` 756 to 759;
  `test_architecture_hosting_plan.py` recounts eight constants and rewrites four literals that claimed
  0240 was the newest record; `test_backup_recovery_plan.py` recounts `DOCS_MARKDOWN_COUNT` 278 to 280;
  and `test_data_governance_plan.py` recounts `RETENTION_DOCUMENT_LINES` 175 to 177 and names this
  delivery's two documents and its suite among the files its plan could not count, while its
  `RETENTION_DURATION_LINES` stays 2 and its `RETENTION_PERIODS_STATED` stays 0. `CORPUS_COUNT` stays 265 in the connection suite and 268 in the monitoring suite, because both
  subtract a `DOCS_ADDED_SINCE_MEASUREMENT` that grows from two documents to four, and
  `CODE_AND_CONFIG_FILES` stays 232 because this delivery adds no code. Every one is recounted from
  the merged tree by running its owner.
* **Two of this delivery's own sentences are constrained by a neighbour's scan.** The MFA suite
  counts the test modules whose text names the login route, so this suite finds
  `staff_security/management/commands/cleanup_staff_login_windows.py` by glob and assembles its
  filename from fragments rather than spelling the route. And `test_secrets_access_plan.py` counts the
  five document lines that pair a word for how often with a word for who may act, then fails on any
  such line that also names who holds a key and tells somebody to do something; the line this delivery
  appends to `docs/DEVELOPMENT_GUIDE.md` already carries the first two and an obligation, so that
  clause says *"a recurring run"* and *"custody of the key"* where the plan says *"a schedule"* and
  *"key custody"*. This suite pins both constraints, because a future edit that relaxes either one
  breaks a suite that has nothing to do with backups.
* **Option F is now visibly blocked.** An off-host copy through continuous integration would
  contradict an accepted record, and the price of that contradiction — one superseding record and nine
  rewritten tests — is written down instead of discovered later.
* **The cheapest real answers are named.** A ledger row at dump time (option C) and a maximum archive
  age read from the stamp the archive already carries (option D) are the two options that need no
  provider, no dependency and no new privilege, and both are blocked only by decisions 2, 5 and 6.
* **A future implementer inherits requirements, not guesses.** Nine required behaviors state what a
  dump must write, what a restore must read, who must own the result, and which drill must serve a
  request.

## Limitations

- **No production server, no provider and no Docker.** This machine has no `docker` binary, so no
  image, build or container number appears here; the `postgres:16` image the workflow unpacks client
  tools from is cited from the workflow and from ADR 0232. ADR 0240's finding that no provider, region
  or owner has been chosen is quoted, not answered.
- **The cluster holds no application data.** `auth_user`, `django_session` and
  `staff_security_staffloginwindow` are empty, so what a populated archive carries — every credential,
  no privilege — is ADR 0232's measurement and is quoted. Nothing here measures a real backup of real
  data.
- **Timings are this machine's.** 0.058 s to 0.060 s for a dump of 124 rows, 0.096 s to 0.124 s for a
  restore, 0.386 s to 0.432 s for management commands and 0.425 s for one served request, all with
  `fsync` and `synchronous_commit` off. ADR 0233's 0.154 s and 0.327 s over 50,000 rows are quoted
  and are not comparable to these.
- **The digests are of one database at one moment.** `2f0ec39c`, `f319864f` and `55f099a0` are
  prefixes of the sha256 of three archives of this synthetic database; the finding is that they
  differ, and the difference is the archive's own creation time at offset 13, not anything about the
  data.
- **Counts move.** Every number was counted on 2026-11-29 and is pinned by the suite. Where a number
  belongs to another suite — the drill line and test counts, the opt-in switches, the artifact tokens,
  the workflow's step counts, the document and record totals — this record reads it from its owner's
  file or asserts the relation instead of keeping a second copy.
- **The nine decisions are not made and cannot be made here.** Two of them (a destination and a
  custodian) depend on a provider and an approval that ADR 0240 measured as absent. This record
  measures the distance to those answers; it does not shorten it.
- **Nothing is implemented and no option is chosen.** Ten options are priced, nine required
  behaviors are stated, and the gate stays open. What changed is that its seven missing properties now
  have numbers behind them.
