# The operating backup service this repository does not have, and what a local drill cannot prove

`docs/PHASE1_RELEASE_EVIDENCE.md` carries ten gated rows, and every one of them is still open. Of
those ten, this is now the row whose measured cell is shortest. It says, in full: *"Synthetic
PostgreSQL dump/restore and encrypted-envelope negative controls exercise a limited local
scenario."* One hundred and nine characters; the next shortest cell in the table belongs to the
secrets row and is 341. The cell beside it is 597 characters and asks for *"encrypted off-site
backups, independent key custody, access control, retention, integrity and anti-replay/freshness
policy, recovery objectives, scheduled isolated restore drills and documented owner."*

[ADR 0232](ARCHITECTURE_DECISIONS/0232-backup-recovery-plan.md) already answered part of that
request, and it answered the part that can be answered on one machine. It measured the documented
restore path step by step, replayed one stale archive and one fresh archive into fresh databases,
counted what the archive's table of contents carries, and exercised an authenticated envelope with
negative controls. What it did not measure — because a drill on a disposable cluster cannot produce
it — is the service around the archive: the schedule that makes one, the destination that keeps it,
the marker that says which archive is current and intact, the rule that deletes an old one, the
objective that says how much loss is acceptable, the custodian that holds the key, and the owner who
is answerable for all of it. This plan measures that absence rather than describing it, and it
measures seven things, in this order:

1. whether anything in this repository runs on a schedule, and whether anywhere is allowed to keep
   an archive;
2. what the archive says about itself, and whether any code reads what it says;
3. whether an archive's digest can be verified later, or only recorded when it is written;
4. who owns the objects a restore produces, and which privileges survive one;
5. what a restore proves about the database, and what it would take to prove something about the
   service;
6. whether a recovery objective exists anywhere as a number;
7. which records govern backups, and what the only readiness mechanism says about them.

Nothing here is implemented and no option is chosen. What a neighbouring record already measured is
cited rather than re-measured, and the citations are load-bearing: the replay of a stale and a fresh
archive, the envelope and its negative controls, the table-of-contents counts and the guide's six
steps belong to [ADR 0232](ARCHITECTURE_DECISIONS/0232-backup-recovery-plan.md) and
[the backup and recovery plan](BACKUP_RECOVERY_PLAN.md); the cost of a dump and a restore over
50,000 rows, and the reversibility of the migrations a restored database carries, belong to
[ADR 0233](ARCHITECTURE_DECISIONS/0233-database-migration-plan.md); the rule that continuous
integration produces no artifact belongs to
[ADR 0226](ARCHITECTURE_DECISIONS/0226-ci-artifact-gate.md); the removal of the former development
backup utility belongs to [ADR 0007](ARCHITECTURE_DECISIONS/0007-backup-policy.md) and
[ADR 0009](ARCHITECTURE_DECISIONS/0009-postgresql-only.md); data classification and retention to
[ADR 0239](ARCHITECTURE_DECISIONS/0239-data-governance-plan.md); what a connection costs to
[ADR 0236](ARCHITECTURE_DECISIONS/0236-database-connection-plan.md); what this repository would
notice to [ADR 0237](ARCHITECTURE_DECISIONS/0237-monitoring-response-plan.md); the absence of an
approved architecture and host to [ADR 0240](ARCHITECTURE_DECISIONS/0240-architecture-hosting-plan.md);
and the shape of the one secret to [ADR 0238](ARCHITECTURE_DECISIONS/0238-secrets-access-plan.md).
The measurements below are new, were taken on the tree at the commit this document was written
against, and are pinned by `daroobank/test_backup_operating_service_plan.py`, which needs no
database. The two opt-in drills that do need one are cited, not re-run: they belong to ADR 0232.

## What is true today, measured

### The environment behind every number

Every number in this section came from one of three places, and each is named so that a reader can
tell a repository fact from a machine fact.

* **The tree.** Counts of files, lines, records, tests and words are over `git ls-files` on 2026-12-22:
  831 tracked paths (778 tracked paths after ADRs 0242–0243), of which 304 end in `.md` and 639
  do not. Of those 539, 224 are
  non-test code, configuration or template files (`.py`, `.cjs`, `.js`, `.yaml`, `.yml`, `.toml`,
  `.cfg`, `.ini`, `.html`, `.sh`, excluding `test_*.py`, `tests.py` and every migration; 193 at ADR 0241 measurement), and 136 are
  non-test Python modules (140 at ADR 0241 measurement); adding only a test module leaves both populations unchanged.
  Every count phrased as *"N documents"* runs over 287 documents — the 304 tracked ones minus the
  twelve this delivery writes or edits: this plan, its record, the record index, the release-evidence
  table, the changelog and the testing strategy, plus the six neighbours that gain one line each —
  [the backup and recovery plan](BACKUP_RECOVERY_PLAN.md),
  [ADR 0232](ARCHITECTURE_DECISIONS/0232-backup-recovery-plan.md), `docs/OPERATIONS_RUNBOOK.md`,
  `docs/DEPLOYMENT.md`, `docs/SECURITY.md` and `docs/DEVELOPMENT_GUIDE.md`. A sentence added here
  cannot move a number that was measured before this delivery landed. Root AI00_* Stage-A handoff
  reports remain in the file inventory, but are excluded from the operational retention/archive
  pair measurements so quoted failure prose cannot move those pins.
* **A synthetic PostgreSQL server.** The database experiments ran against PostgreSQL 16.2 from
  `pgserver==0.1.4`, listening on `127.0.0.1:5433` inside a private virtual environment, with
  `fsync`, `synchronous_commit` and `full_page_writes` off, `listen_addresses='*'`, trust
  authentication for six rules, exactly one login role named `daroobank`, and `max_connections` at
  its boot value of 100 — no capacity or connection setting was tuned, because
  `daroobank/test_database_connection_plan.py` pins that every such setting equals its boot value.
  In that 2026-11-29 measurement cluster, the `daroobank` database held 32 applied migrations and 33 tables
  with exactly 124 rows: 63 in `auth_permission`, 29 in `django_content_type` and 32 in
  `django_migrations`, with `pg_database_size` at 9396 kB (on the current 38-table schema after ADRs 0242–0243:
  35 applied migrations and 141 empty-migration baseline rows — 72 in `auth_permission`, 34 in `django_content_type` and 35 in `django_migrations`). `pg_dump` and `pg_restore` come from the
  same install, so client and server are both 16.2, which is what
  `docs/DEVELOPMENT_GUIDE.md` asks for with *"Use a client version at least as new as the server"*.
* **The application.** Django 5.2.20 with psycopg 3.3.9, installed from `requirements.txt` with
  `--require-hashes`, run through `manage.py` with `DAROOBANK_DEBUG=1` and the four PostgreSQL
  variables exported.

Two boundaries follow from that environment and are repeated wherever they matter. This machine has
no `docker` binary, so no build, image or container number appears anywhere in this plan; the
`postgres:16` image that continuous integration unpacks its client tools from is cited from
`.github/workflows/checks.yml` and from ADR 0232, not observed. And this cluster holds no
application rows: `auth_user`, `django_session` and `staff_security_staffloginwindow` are all empty,
so no measurement here can say what a populated archive carries. ADR 0232's replay, which ran
against a fixture-populated database, is the authority for that, and it is quoted where it is
needed.

### Nothing is scheduled, and nowhere is allowed to keep an archive

The gate asks for *"scheduled isolated restore drills"*. Nothing in this repository is scheduled.

* `.github/workflows/checks.yml` is 251 lines and declares exactly two triggers, `push:` and
  `pull_request:`. It contains 0 occurrences of `schedule:`, 0 of `cron`, 0 of `workflow_dispatch:`
  and 0 of `release:`. Its permissions block is `contents: read`. It runs `manage.py test` four
  times across 18 `run:` steps and 5 `uses:` steps.
* The drills do run in continuous integration, on every push: `DAROOBANK_RESTORE_TESTS: '1'` at line
  89 and `DAROOBANK_ENCRYPTED_RESTORE_TESTS: '1'` at line 115, with the PostgreSQL client tools
  unpacked from a `postgres:16` image through a `docker run` shim at line 80 and their versions
  printed at lines 85 and 86. So the drill is not unscheduled because it is manual; it is
  unscheduled because the only recurring execution this repository has is the one a push causes.
* Of the six direct packages in `requirements.txt` — `Django`, `asgiref`, `sqlparse`,
  `psycopg-binary`, `typing-extensions`, `tzdata` — none is a scheduler, and no scheduler word
  (`cron`, `crontab`, `systemd` timer, `APScheduler`, `celery beat`, `schedule.every`, `timer`)
  appears in any of the 200 non-test code, configuration or template files (193 at ADR 0241 measurement), and two of the 269
  documents mention one.
* The gate also asks for *"encrypted off-site backups"*, and there is no off-site anywhere: 0
  occurrences of `rclone`, `aws`, `s3`, `gsutil`, `azcopy`, `rsync` or `scp` in those 200 files (193 at ADR 0241 measurement) and
  0 in the workflow, which contains 0 `actions/upload-artifact`, 0 `actions/download-artifact`,
  0 `retention-days`, 0 `actions/cache` and 0 `secrets.` references.
* That last zero is not an oversight to be corrected in passing. `daroobank/test_ci_artifact_gate.py`
  is 242 lines and 9 tests whose whole subject is that continuous integration produces nothing, and
  [ADR 0226](ARCHITECTURE_DECISIONS/0226-ci-artifact-gate.md) — 111 lines, accepted 2026-11-26 — is
  titled *"CI verifies every dependency and produces no artifact"*. An off-host copy delivered as a
  workflow artifact would contradict an accepted record, so option F below is priced against that.
* The repository refuses to hold an archive either. `.gitignore` is 16 lines and carries `/backups/`
  at line 5, the comment `# Do not commit database backups.` at line 11, `*.dump` at line 12 and
  `*.backup` at line 13. Counting the tree: 0 tracked files end in `.dump`, `.sql`, `.backup`,
  `.tar`, `.gz`, `.bz2`, `.zst`, `.pgp` or `.gpg`, and 0 such files exist on disk outside `.venv`,
  `.git`, `.cache` and `node_modules`. There is no archive inventory, index or ledger: 0 tracked
  paths pair a backup word with `inventory`, `index`, `ledger` or `log`.
* Retention follows from storage. The drills write into a `tempfile.TemporaryDirectory` created with
  prefix `daroobank-synthetic-restore-`, assert its mode is `0o700`, create the archive with
  `os.open(..., os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)` and assert the resulting mode is
  `0o600`; the directory and everything in it are gone when the test ends. Nothing ages an archive
  because nothing keeps one. Retention language is abundant — 87 of the 287 documents use a retention
  word, and 10 of those pair one with an archive word inside a single line, 11 lines in all — and
  every one of those lines asks a human to decide something. Retention that is implemented in code exists for application data:
  `staff_security/management/commands/cleanup_staff_login_windows.py` is a cleanup command, and
  `daroobank/session_guard.py`, `catalog/services.py` and `sources/date_inspection.py` carry expiry
  or purge logic. None of them touches an archive.

### The archive states its own creation time, database and shape, and no code reads any of it

`pg_restore --list` on the 2026-11-29 archive printed 15 comment lines before 287 table-of-contents
entries (on the current 51-table schema it prints 15 comment lines before 492 selected entries and `TOC Entries: 496`). The first six, from that 2026-11-29 archive:

```
;
; Archive created at 2026-11-29 09:50:00 UTC
;     dbname: daroobank
;     TOC Entries: 291
;     Compression: gzip
;     Dump Version: 1.15-0
```

with `Format: CUSTOM` and `Integer: 4 bytes` among the rest. In that 2026-11-29 run, the 287 entries divided into 33 `TABLE`,
33 `TABLE DATA`, 60 `INDEX`, 51 `CONSTRAINT`, 50 `FK CONSTRAINT`, 30 `SEQUENCE` and 30
`SEQUENCE SET`, and the header claimed `TOC Entries: 291`, matching ADR 0232's 33-table baseline at the time.
Re-listing a custom-format archive on the current tree (after ADRs 0242–0243, the AI-02 IRC guard migrations 0011–0015, the pricing anomaly-reasons snapshot table and the catalog census view) reflects the added tables and produces `TOC Entries: 496` and 492 selected entries: 51 `TABLE`, 51 `TABLE DATA`, 107 `INDEX`, 80 `CONSTRAINT`, 89 `FK CONSTRAINT`, 48 `SEQUENCE` and 48 `SEQUENCE SET`.

What has never been measured is whether anything reads the header. It does not.

* `docs/DEVELOPMENT_GUIDE.md` is 497 lines and its `## PostgreSQL backup and isolated restore`
  section starts at line 310. Its sequence is six steps — dump, list, createdb, restore, migrate,
  check — and step two is `pg_restore --list --no-password -- "$SYNTHETIC_DUMP_FILE" > /dev/null` at
  line 328. The listing, and with it the creation time and the source database name, is redirected
  to `/dev/null`. ADR 0232 says this in words; the line number is measured here.
* `daroobank/test_synthetic_restore.py` runs `listed = run(['pg_restore', '--list', str(archive)])`
  at line 122 and asserts exactly one thing about it at line 123:
  `self.assertEqual(listed.returncode, 0, 'Synthetic archive listing failed')`. The string
  `created at` occurs 0 times in that file, 0 times in
  `daroobank/test_synthetic_encrypted_restore.py`, 0 times in
  `daroobank/test_synthetic_restore_guard.py` and 0 times in `daroobank/test_backup_guide.py`.
* No drill parses a listing at all: `listed.stdout` and `listing.stdout` occur 0 times across the
  four files, which between them call `--list` four times and assert only on return codes.
* No drill reads a clock: `time.time()`, `utcnow` and `now(timezone` occur 0 times in all four. The
  only timestamps in the family are the ones `psql` and `pg_dump` write for themselves.

So the gate's *"anti-replay/freshness policy"* has no mechanism to attach to. An archive is accepted
because `pg_restore` exits 0, and an archive that is a year old, or that came from a different
database with the same name, exits 0 too. ADR 0232 measured that its stale and fresh archives were
distinguishable only by their bytes — 136,001 against 136,541 — which is the same finding from the
other side: the drill can tell two archives apart, and no code asks it to.

### A digest of this archive cannot be recomputed, only recorded at creation

The gate asks for *"integrity"*, and the obvious mechanism is a digest. Three dumps of the same
unchanged database, taken 1.4 seconds apart with
`pg_dump --format=custom --no-owner --no-acl`, show why that mechanism has to be a record and not a
recomputation:

| dump | bytes | archive's own stamp | first 8 hex of sha256 |
|---|---|---|---|
| first | 130496 | 2026-11-29 09:50:00 UTC | `2f0ec39c` |
| second | 130496 | 2026-11-29 09:50:01 UTC | `f319864f` |
| third | 130496 | 2026-11-29 09:50:03 UTC | `55f099a0` |

Three identical byte lengths, three different digests, and the first byte that differs between the
first and the second is at **offset 13** — inside the header, where the creation time lives. Nothing
about the data changed between the three runs; the archive is not byte-reproducible because it
carries the second it was written.

Two consequences are measured rather than argued. A digest taken at dump time verifies transport and
storage, and nothing else: it can never be reproduced from the database to prove the archive is
current, because a second dump of the same database does not match it. And no digest is recorded
anywhere today: the phrases `archive digest`, `dump digest`, `backup digest`, `sha256 of the
archive`, `recorded digest` and `digest at creation` each occur in 0 tracked files outside the
documents that report the absence. The hashing that
does exist is of application payloads — `daroobank/synthetic_restore_fixture.py` is 273 lines (230 at ADR 0241 measurement) and
mentions `sha256` 20 times (15 at ADR 0241 measurement), all of them `payload_sha256`, `graph_sha256`, `draft_payload_sha256` or
a receipt fingerprint — so the repository can prove a row is unchanged and cannot prove an archive
is.

For scale, the archive of that 2026-11-29 migrated database was 130496 bytes against a `pg_database_size` of
9396 kB, which is 1.4 per cent (an archive of the current empty migrated 38-table schema is 163,471 bytes). ADR 0233 measured the cost of dumping and restoring 50,000 rows —
0.154 s for `pg_dump -Fc` and 0.327 s for `pg_restore --single-transaction` — and those numbers are
quoted here rather than re-taken, because this cluster holds 124 rows and a timing from it would
describe nothing.

### Ownership follows whoever restores, and no privilege is ever granted

Both drills dump with `--no-owner --no-acl`; those two flags occur six times each across the four
drill files. ADR 0232 measured the result on its 2026-11-26 archive side — 0 ACL entries and 33 public tables (38 public tables on the current schema) —
and named the decision it leaves open: *"Who re-grants privileges after a `--no-owner --no-acl`
restore, and how is that verified?"* The role side was not measured. It is measured here, in three
experiments on the synthetic cluster, each of which dropped everything it created.

* **The role the drills run as is a superuser.** `select rolname, rolsuper, rolcreatedb,
  rolcreaterole, rolcanlogin from pg_roles where rolcanlogin` returns exactly one row in this
  cluster: `daroobank superuser=true createdb=true createrole=true canlogin=true`. A drill that
  restores as that role cannot fail on a privilege, so it cannot detect a privilege failure.
* **A restore produces owned objects and no grants.** In the 2026-11-29 cluster run, restoring the archive into a fresh database
  with `pg_restore --exit-on-error --single-transaction --no-owner --no-acl` exited 0 in 0.102 s and
  produced 33 relations, of which **0 carry an explicit ACL**, all owned by one role, with no
  schema-level grant recorded in `information_schema.role_usage_grants` for schema `public`;
  `has_schema_privilege('daroobank', 'public', 'CREATE')` returns true because the role is a
  superuser, not because anything was granted. The 124 rows and 32 `django_migrations` rows came
  back, and 27 of the 30 sequences have a null `last_value` while 3 do not — the three belonging to
  the three tables that hold rows (on the current 51-table schema: 52 relations, 48 sequences — 36 with null `last_value` and 3 non-null — and 152 empty-migration baseline rows). A restore of a database with no application data therefore cannot
  demonstrate sequence state at all, which is why the drill needs the fixture ADR 0079 and ADR 0090
  built.
* **A least-privilege restore cannot even start here, and when it is started it changes the owner.**
  A new login role created without `createdb` fails at the first step of the documented sequence:
  `createdb` returns `ERROR:  permission denied to create database`. When a superuser creates the
  target database and gives that role ownership of it, `pg_restore --no-owner --no-acl` as the
  least-privilege role exits 0 in 0.124 s, produces all 33 relations (38 on the current schema), still with 0 explicit ACLs,
  and every one of them is now owned by **the restoring role**. Both roles can then read the 32
  migration rows (34 today) and write new ones, and Django serves `GET /` with status 200 under either role.

The measurable statement is narrow and does not generalise: with `--no-owner --no-acl`, ownership
follows whoever runs the restore and no grant is ever created, so whether the application's own role
can use the result depends entirely on who restored it and on that role's attributes. Nothing in the
repository checks either. `docs/SECURITY.md` is 149 lines and at line 12 assigns *"Operate backups
and database"* to a `Database administrator` role; that phrase appears in 0 of the 200 non-test code,
configuration and template files (194 at ADR 0241 measurement), 0 of the 131 non-test Python modules (127 at ADR 0241 measurement) define such a role, and 0
non-test modules create or import `auth.Group` at all, while 20 read `has_perm` or `is_superuser` (19 at ADR 0241 measurement).
The role exists in one table in one document.

### The drill proves the database, and a restored database can serve a request nobody asks it to

`daroobank/test_synthetic_restore.py` is 315 lines and 5 tests, and what its first test asserts is
worth stating exactly, because it is more than the gate's measured cell admits. Against a
throwaway source and a freshly created target it asserts: the temporary directory's mode is `0o700`;
the archive is created exclusively at mode `0o600` and still has that mode afterwards; the archive is
larger than 128 bytes; the listing exits 0; an extra canary relation changes the aggregate relation
counts, and a *replacement* relation of equal count does not — the file's own comment at line 109
says *"Equal counts can hide object replacement; this is not schema equivalence."*; a truncated
archive is rejected, leaves no partially restored table and leaves the relation counts at their
baseline; the real archive restores with exit 0 and changes the counts; then, against the restored
database, `manage.py check`, `manage.py migrate --check` and `manage.py inspect_postgresql_schema`
each exit 0; three fixture verifiers — `verify_identity_fixture`, `verify_cross_domain_fixture` and
`verify_post_restore_writes` — pass through the ORM; and a deliberately rewound sequence is detected
by an ordinary service write raising `IntegrityError`, then reset and replayed successfully.
`daroobank/test_synthetic_encrypted_restore.py` (225 lines, 2 tests) adds an authenticated envelope
and its negative controls, and runs `manage.py migrate --check` against its own restored target.

That is a database-level proof. It stops one step short of the service, and the step is measurable:

* `Client(`, `RequestFactory`, `runserver` and `LiveServerTestCase` occur **0 times** in all four
  drill files; the only Django test-runner construct in the family is `call_command`, three times in
  `daroobank/test_synthetic_restore_guard.py`, where it is used to prove that a guard rejects a
  command line before any database is touched.
* Against the restored database this plan created, the missing step costs almost nothing:
  `manage.py check` exits 0 in 0.386 s, `manage.py migrate --check` in 0.402 s,
  `manage.py inspect_postgresql_schema` in 0.432 s, an ORM read in 0.333 s, and
  `Client().get('/')` returns **200** in 0.425 s.

So the gap is coverage, not capability: a restored database in this repository can answer a request,
and no test asks it to. Of the family's 23 drill and guide tests — 5 restore, 2 encrypted, 9 guard,
7 guide — ADR 0232 counts 16 as the ones that need a cluster and records that they pass locally in
23.8 s; the guide's 7 are database-free. `daroobank/test_backup_recovery_plan.py` adds 24 more tests
in 1023 lines (1009 at ADR 0241 measurement), all database-free, which is the pattern this plan's own suite follows.

### Recovery objectives are named in ten files and quantified in none

`RPO` and `RTO` appear in 10 tracked files: `daroobank/test_backup_recovery_plan.py`,
`daroobank/test_secrets_access_plan.py`, `docs/ARCHITECTURE_DECISIONS/0043-synthetic-postgresql-restore-drill.md`,
`docs/ARCHITECTURE_DECISIONS/0232-backup-recovery-plan.md`,
`docs/ARCHITECTURE_DECISIONS/0240-architecture-hosting-plan.md`, `docs/ARCHITECTURE_HOSTING_PLAN.md`,
`docs/BACKUP_RECOVERY_PLAN.md`, `docs/CHANGELOG.md`, `docs/OPERATIONS_RUNBOOK.md` and
`docs/SECRETS_ACCESS_PLAN.md`. In **0** of those files does either abbreviation appear within eighty
characters of a digit, and the spelled-out forms `recovery point objective` and
`recovery time objective` occur in 0 tracked files outside the documents that report the absence.

The two documents that ask for them are explicit that nobody has answered. `docs/OPERATIONS_RUNBOOK.md`
is 38 lines; its `## Restore and recovery` section starts at line 15 and line 17 reads *"Before
deployment, define ownership, encrypted backup cadence, off-host retention, RPO/RTO and recovery
environment according to business and legal requirements; no values have been approved."* Its
`## Local synthetic restore drill` section starts at line 36 and its central rule is *"never restore
into the running database"*. `docs/DEPLOYMENT.md` is 81 lines and line 71 lists, as a release gate,
*"Provision TLS, secure headers, database backups and off-host encrypted retention,
monitoring/alerts, access review and restore drills."* A gate that says "provision" and a runbook
that says "no values have been approved" are the same sentence from two directions.

Because no objective is a number, nothing downstream can be a number either: the acceptable age of an
archive, the interval between drills, the retention window and the point at which a missing backup
becomes an incident are all unset. ADR 0237 measured what this repository would notice; a missing
archive is not in that set, and no mechanism here would produce it.

### The key that opens the envelope lives exactly as long as the test that made it

The gate asks for *"independent key custody"*. The encrypted drill is the only place a key exists,
and its key is not independent of anything: `daroobank/test_synthetic_encrypted_restore.py` invokes
`openssl` nine times, generates its own certificate with `openssl req -x509 -newkey rsa:2048 -nodes
-days 1 -subj /CN=synthetic-only`, writes the key material inside the same `TemporaryDirectory` as
the archive, and destroys both when the test ends. The lifetime flag is `-days 1`; 0 key files are
written to any path outside the test; the words `custodian`, `key custody`, `HSM`, `KMS` and
`escrow` occur in 0 of the 204 non-test code, configuration and template files (193 at ADR 0241 measurement), and in 3 of the 498
non-document files (480 at ADR 0241 measurement), all of them test suites reporting the same absence. Six of the 269 documents use
a custody word, and `docs/SECURITY.md` line 12 already carries the measured conclusion:
*"Measured today: no custodian, cadence, off-host copy or owner exists, and what a local drill proves
is measured in [the backup and recovery plan](BACKUP_RECOVERY_PLAN.md)."*

The same process generates the key, encrypts the archive, holds the private half and decrypts it
again, which is what makes the envelope's negative controls meaningful and what makes the arrangement
not custody. ADR 0232 named this as a decision — *"Who holds the envelope key and the signing key"*
— and this plan adds the measurement that the current answer is "the test does, for one day".

### One accepted record governs backups, nine older ones do not, and the readiness gate opts out

At ADR 0241 measurement, `docs/ARCHITECTURE_DECISIONS/` held 241 records in two formats (244 today): 209 of them
are legacy (their title line begins `# ADR 00NN:` and their numbers run up to 0209) and 35 today are current
(32 at ADR 0241; their title line begins `# 0NNN —` and their numbers start at 0210). Today 34 records carry
exact `Status: accepted` (31 at ADR 0241) and one more carries a status that begins
`accepted; closes the revival`, making 35 accepted records contiguous from 0210 to 0244 (32 from 0210 to 0241 at ADR 0241).

Forty-one of the 209 legacy records mention a backup term. Nine of them are about backups, and none
is accepted:

| record | status line |
|---|---|
| `0007-backup-policy.md` | *"superseded by PostgreSQL-only operations; the former development backup utility has been removed. See ADR 0009."* — 5 lines |
| `0043-synthetic-postgresql-restore-drill.md` | development-only, 23 November 2026; *"not a production backup service or operational recovery policy"* — 15 lines |
| `0077-cross-domain-restore-drill.md` | development-only implementation, 23 November 2026 — 13 lines |
| `0079-restored-sequence-probes.md` | development-only implementation, 24 November 2026 — 13 lines |
| `0090-optimized-synthetic-restore-verification.md` | development-only implementation, 24 November 2026 — 13 lines |
| `0091-synthetic-backup-guide-fail-stop.md` | development-only documentation and tests, 24 November 2026 — 13 lines |
| `0098-failed-restore-relation-counts.md` | development-only implementation, 24 November 2026 — 13 lines |
| `0102-synthetic-backup-argument-guards.md` | development-only guide, 24 November 2026 — 13 lines |
| `0116-synthetic-encrypted-restore-drill.md` | opt-in development test, 24 November 2026; *"not a production backup implementation, encryption policy or key-management design"* — 17 lines |

So exactly one accepted record governs this area: ADR 0232, 221 lines, accepted 2026-11-26, whose
plan begins *"This document is a **proposal**"* and says *"**Nothing is implemented.**"* That is an
accurate record of a plan. It is not a decision about a service, and the nine decisions it lists as
open are still open.

The only readiness mechanism in the repository opts out of the subject. `daroobank/management/commands/check_deployment_readiness.py`
is 189 lines. Its docstring says the command *"is not monitoring, alerting, MFA, TLS issuance, backup
verification, network isolation, a penetration test or an independent security assessment"*, and its
`SCOPE` constant says *"settings and database shape for this process only; not monitoring, alerting,
MFA, TLS issuance, backups, network isolation or an independent security assessment"*. Those are the
only two occurrences of a backup word in the file: `restore`, `recovery`, `archive`, `retention`,
`custody`, `off-host`, `RPO` and `RTO` each occur 0 times. ADR 0240 measured that this command
reports ready in every configuration this tree can reach; on the subject of backups it does not
report anything, by design and in writing.

## Candidate approach and decisions required

The candidate approach is to keep the drills exactly as they are and to add, beside them, the
smallest set of records and checks that would let an operator answer the seven questions the gate
asks. That set is a **backup ledger** — one line written at dump time, holding the archive's digest,
its own creation stamp, its source database, its byte length, its table-of-contents counts and the
role that wrote it — plus a **freshness rule** expressed as a maximum age read from that stamp, plus
a **destination** that is neither the repository nor a workflow artifact, plus an **objective** with a
number in it, plus a **custodian** for the key, plus an **owner**. Nothing in that list is code this
repository can run today, and the ledger is the only part that could be, because it needs one write
at a moment when a dump already happened.

Nine decisions have to be made before any of it is worth building, and each is phrased so that the
answer is a sentence somebody can be held to:

1. **What are the recovery objectives, and who approves them?** A number for the maximum acceptable
   data loss and a number for the maximum acceptable time to serve again, plus the name of the person
   who signs both. Ten files mention RPO and RTO; none carries a digit within eighty characters of
   either.
2. **Where may an archive live?** Not in the repository (`.gitignore` lines 5, 12 and 13 forbid it)
   and not as a workflow artifact (ADR 0226 forbids it). That leaves a destination outside both,
   which means a provider, a bucket or a host, and — because ADR 0240 measured that no provider,
   region or owner has been chosen — a decision that cannot be made inside this repository alone.
3. **Who holds the envelope key and the decryption key, and where?** The drill's answer is a
   self-signed certificate with `-days 1` inside a temporary directory. An operating answer is a
   custodian, a rotation interval and a recovery path for a lost key, none of which exists in any of
   the 200 non-test code files (193 at ADR 0241 measurement).
4. **Who re-grants privileges after a `--no-owner --no-acl` restore, and how is that verified?**
   Measured: ownership follows the restoring role, 0 ACLs are created, and the only reason a restore
   works here is that the restoring role is a superuser. A least-privilege restore makes the
   application's access depend on who ran it.
5. **What is recorded about a dump and about a restore?** The archive's own header already carries
   the creation time, the source database and the table-of-contents count, and the documented path
   sends it to `/dev/null`. The decision is whether those three values, plus a digest taken at that
   moment, become a ledger row, and where that row lives.
6. **How old may an archive be before restoring it is the wrong act?** This is the anti-replay and
   freshness policy the gate names, and it is one comparison against the stamp the archive already
   carries. No code makes it, and no clock is read in any of the four drill files.
7. **How long is an archive kept, and who deletes it?** Retention is asked for in 10 documents and
   implemented for application data in code, never for archives, because no archive survives a test.
8. **What makes a restore complete rather than consistent?** The drill's own comment says equal
   relation counts can hide object replacement. ADR 0232 offers a manifest as option F; the decision
   is whether completeness is a row count, a manifest digest, or one served request.
9. **Who owns all of this, and where is that written down?** `docs/SECURITY.md` names a `Database
   administrator` role with the scope *"Operate backups and database"*; no code defines it, no group
   exists, and no person is named. The gate asks for a *"documented owner"*.

## Options and what each costs

Prices are counted from the files and pins above. Nothing was prototyped, no option was chosen, and
no price includes a provider, a licence or a person.

* **A. Leave everything as it is and record the absence.** One plan, one record, one database-free
  suite, ten single-line edits to neighbours, and the pin recounts those edits cause in
  `test_document_links.py` (`DOCUMENT_COUNT` 279 to 281, `ADR_COUNT` 240 to 241, `LINK_COUNT` 1409
  to 1451, `SUITE_LINE_COUNT` 30 to 31, `EXTERNAL_COUNT` 31 and `ANCHOR_COUNT` 29 unchanged),
  `test_database_migration_plan.py` (`DOCS_MARKDOWN_COUNT` 278 to 280, `TEST_MODULE_COUNT` 247 to
  248), `test_mfa_implementation_plan.py` and `test_secret_rotation_plan.py` (`TEST_MODULE_COUNT` 246
  to 247 each), `test_database_connection_plan.py` (`TREE_FILE_COUNT` 756 to 759, `CORPUS_COUNT`
  staying 265 because its `DOCS_ADDED_SINCE_MEASUREMENT` grows from two documents to four),
  `test_monitoring_response_plan.py` (`CORPUS_COUNT` staying 268 for the same reason),
  `test_architecture_hosting_plan.py` (`NON_DOCUMENT_TEXT_FILES` 478 to 479, `TRACKED_FILES_AFTER`
  759 to 762 and its relation from plus three to plus six, `DOCUMENT_POPULATION` 273 to 275,
  `DOCUMENTS_NAMING_OWNER` 56 to 58, `DOCUMENTS_SAYING_NO_OWNER` 30 to 31,
  `DOCUMENTS_NAMING_A_PLACE_QUESTION` 22 to 24, `ACCEPTED_RECORDS` 30 to 31, `ACCEPTED_PLANS` 12 to
  13, `CODE_AND_CONFIG_FILES` staying 232, the count of records naming architecture or hosting 78 to
  80, and four literals that said this record was the newest: the record total the plan quotes, the two
  status-line counts, the claim that 0240 is the last record and the count of records naming a suite),
  `test_backup_recovery_plan.py` (`DOCS_MARKDOWN_COUNT` 278 to 280) and
  `test_data_governance_plan.py` (`RETENTION_DOCUMENT_LINES` 175 to 177 in the operational document
  tree; root AI00_* Stage-A handoff reports are excluded from this one absence count so quoting a
  failure cannot move the pin, while its `RETENTION_DURATION_LINES` stays 2 and its
  `RETENTION_PERIODS_STATED` stays 0). Two suites keep a pin where it is on purpose:
  `test_mfa_implementation_plan.py` counts the test modules whose text names the login route, so this
  suite finds the one cleanup command by glob instead of by filename, and
  `test_secrets_access_plan.py` counts the five document lines that pair a word for how often with a
  word for who may act and then fails on any such line that also names who holds a key, so the clause
  added to `docs/DEVELOPMENT_GUIDE.md` says *"a recurring run"* and *"custody of the key"* rather than
  *"a schedule"* and *"key custody"*. This is the option this
  document is written for, and it is the only one whose price is known exactly.
* **B. Serve one request from the restored database inside the existing drill.** About 10 lines in
  `daroobank/test_synthetic_restore.py` and 1 test, against a measured cost of 0.425 s per request.
  It would make the drill prove the service and not only the database. It would raise
  `DRILL_LINES` from 315 and `TEST_COUNTS` from 5, both pinned by `test_backup_recovery_plan.py`, and
  it would not answer any of the nine decisions.
* **C. Write a ledger row at dump time.** A digest, the archive's own stamp, its source database, its
  byte length and its table-of-contents counts, written next to the archive or into a table. Roughly
  60 lines of new code, 6 tests, 1 migration if the ledger is a table, and one new decision: where
  the row lives, since neither the repository nor a workflow artifact may hold it. The measurement
  that makes this option necessary is that three dumps of one unchanged database produce three
  different digests, so the digest must be captured then and cannot be recomputed later.
* **D. Refuse an archive older than an agreed interval.** One comparison against a stamp the archive
  already carries: roughly 20 lines, 4 tests, and a number that does not exist yet (decision 6). It
  is the cheapest real answer to *"anti-replay/freshness policy"* and it needs no new dependency.
* **E. Put the key with a custodian outside the repository.** No lines here; a provider, a rotation
  interval and an approval, and a superseding record for the drill's `-days 1` self-signed
  certificate. Priced as a decision, not as code, because ADR 0240 measured that no provider has been
  chosen.
* **F. Copy an archive off-host.** Blocked as stated: `actions/upload-artifact` occurs 0 times in the
  workflow and `test_ci_artifact_gate.py` pins that it stays 0, so this option costs a superseding
  record for ADR 0226 before it costs any code — 1 record, 9 tests rewritten, and an argument about
  what continuous integration is allowed to keep.
* **G. Put the drill on a schedule.** `schedule:` occurs 0 times in the workflow; a cron trigger is
  roughly 4 lines and 0 tests, and it changes nothing about storage, since a scheduled run still
  produces an archive that nowhere may keep. It also depends on decision 2, because a scheduled drill
  that writes to a temporary directory is a drill that runs more often and proves the same thing.
* **H. Drill a least-privilege restore.** One more opt-in test of roughly 80 lines: create a role
  without `createdb`, have a superuser create and hand over the target database, restore as that
  role, and assert which role ends up owning the 44 relations (33 at ADR 0241 measurement) and whether the application's role can
  still read them. Measured cost: 0.124 s for the restore itself. It is the only option that would
  detect a privilege failure, and today none can.
* **I. Quantify the objectives and record the approval.** No code. Two numbers, one signature, and
  edits to `docs/OPERATIONS_RUNBOOK.md` line 17 and `docs/DEPLOYMENT.md` line 71, both of which are
  quoted by `test_backup_recovery_plan.py` and cannot be reworded without updating it.
* **J. Declare backup and recovery out of Phase 1 scope.** One record, one rewritten gate row, and
  the withdrawal of a request that `docs/PHASE1_RELEASE_EVIDENCE.md` still makes. It is the only
  option that closes the row without an owner, and it is listed because the alternative to pricing it
  is pretending it is not available.

## Required behavior before an operating service is enabled

These are the conditions this plan would ask a future implementation to meet. They are requirements,
not descriptions, and none of them is met today.

1. **Every dump writes one ledger row before the process that made it exits**, holding the digest,
   the archive's own creation stamp, the source database name, the byte length, the table-of-contents
   count and the role that ran it. A dump that cannot write its row is a failed dump.
2. **The digest is taken from the bytes as written and never recomputed from the database.** Three
   dumps of one unchanged database differ at offset 13; a verification step that re-dumps and
   compares would report corruption where there is none.
3. **A restore reads the archive's header before it restores**, and refuses an archive whose stamp is
   older than the approved interval or whose source database is not the one named in the request. The
   listing already carries both values and is already run; today it is redirected to `/dev/null`.
4. **A restore states who will own the result.** With `--no-owner --no-acl` ownership follows the
   restoring role and 0 ACLs are created, so the runbook must name the role that restores, the role
   that serves, and the grant that connects them — and a drill must fail if the serving role cannot
   read the restored tables.
5. **At least one drill proves the service, not only the database**: one request, served from the
   restored database, with the status code asserted. Measured cost 0.425 s.
6. **An archive is never stored in the repository or in a workflow artifact**, and the destination it
   is stored in is named in a document with an owner beside it.
7. **Retention is a rule with a number and a deleter**, not a sentence asking for one.
8. **The key is held by a custodian outside the process that uses it**, with a rotation interval and a
   recorded recovery path for a lost key. The drill's one-day self-signed certificate stays a drill
   artifact and is never described as custody.
9. **The objectives are numbers in a document, with an approver's name**, and the readiness mechanism
   either reports on them or continues to say in writing that it does not.

## Verification

Each item is a check that can be run, with the population it runs over.

1. `daroobank/test_backup_operating_service_plan.py` passes with no database, no network and no
   Docker, and pins every count, line number, byte length, digest prefix, duration and status quoted
   above.
2. Mutating any quoted number, any file name, any line number or any phrase in the plan or in the
   record makes that suite fail: a mutation sweep over the suite's own constants reports a failure
   for every mutation.
3. `daroobank/test_backup_recovery_plan.py` still passes unchanged except for the pin recounts its
   own constants require, and the phrases it quotes from `docs/PHASE1_RELEASE_EVIDENCE.md`,
   `docs/OPERATIONS_RUNBOOK.md`, `docs/DEVELOPMENT_GUIDE.md` and `docs/SECURITY.md` are all still
   present, because every edit to those documents is one line and none of them rewraps a neighbour.
4. `daroobank/test_ci_artifact_gate.py` still passes: the workflow is not edited, so
   `actions/upload-artifact`, `actions/download-artifact`, `retention-days` and `secrets.` remain at
   0 and ADR 0226 remains uncontradicted.
5. `daroobank/test_document_links.py` passes with recounted `DOCUMENT_COUNT`, `ADR_COUNT`,
   `LINK_COUNT`, `EXTERNAL_COUNT`, `ANCHOR_COUNT` and `SUITE_LINE_COUNT`, and every link in the new
   plan and the new record resolves to a path that exists. The eight other suites whose pins this
   delivery moves — `test_database_migration_plan.py`, `test_backup_recovery_plan.py`,
   `test_mfa_implementation_plan.py`, `test_secret_rotation_plan.py`,
   `test_database_connection_plan.py`, `test_monitoring_response_plan.py`,
   `test_architecture_hosting_plan.py` and `test_data_governance_plan.py` — pass with their own
   recounts, and no suite outside those nine changes.
6. The two opt-in drills still pass against a synthetic cluster, with `DAROOBANK_RESTORE_TESTS=1` and
   `DAROOBANK_ENCRYPTED_RESTORE_TESTS=1`, and their line counts and test counts remain the values
   ADR 0232 pinned: they are not edited by this lane.
7. The full suite passes twice under two different `PYTHONHASHSEED` values.
8. Nothing outside `.cache` is left behind: the three probe archives, the two throwaway databases and
   the least-privilege role this plan's measurements created are all removed, and `git status` is
   clean of them.

## What this plan does not establish

* **It does not establish that a backup exists.** No archive was kept, no destination was named and
  no schedule was added. Three archives were written under `.cache` to be measured and are not part
  of the repository.
* **It does not establish a recovery capability.** A restore into a fresh database on one machine, by
  a superuser, with no objective and no custodian, is a drill. `docs/OPERATIONS_RUNBOOK.md` says
  *"never restore into the running database"*, and nothing here does.
* **It does not measure a production database.** The 2026-11-29 measurement cluster held 124 rows across 33 tables (141 empty-migration baseline rows across 38 tables on the current schema), all of
  them framework rows: `auth_user`, `django_session` and `staff_security_staffloginwindow` are empty.
  What a populated archive carries is ADR 0232's measurement and is quoted, not repeated.
* **It does not re-measure ADR 0233's timings.** 0.154 s to dump and 0.327 s to restore 50,000 rows
  belong to that record; the archive timings here (0.058 s to 0.060 s for a dump of 124 rows, 0.096 s
  to 0.124 s for a restore) describe this synthetic database only and are not comparable.
* **It does not price a provider, a region, a licence or a person.** No `docker` binary exists on
  this machine, so no image, build or container number appears here, and ADR 0240's finding that no
  provider or region has been chosen is quoted rather than answered.
* **It does not claim that the drills are weak.** They assert archive and directory modes, an
  exclusively created file, a rejected truncated archive, an equal-count replacement that hides
  object substitution, three management commands against the restored database, three ORM verifiers
  and a rewound sequence detected by a real write. The claim is narrower: they prove the database,
  they run when a push happens, they keep nothing, and they cannot fail on a privilege, a stale
  archive or a missing objective, because nothing in them looks at any of the three.
* **It does not decide anything.** Nine decisions are listed with the measurement that forces each
  one, ten options are priced, and no option is chosen.
