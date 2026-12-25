# AI-00 — Final Stage-A Integration and Release Readiness

**Author:** AI-00 (Principal Repository Integrator / Release Architect)
**Date:** 2026-12-25 (UTC)
**Mission start:** 2026-12-25T19:46:30Z
**Candidate code SHA:** `defff5f411c7fd09abbc71b6dd7a15f99ee9310f`
**Candidate code tree SHA:** `7960f3e7086942498b85a51a4ed1577388c8db90`
**Session branch:** `arena/81b003b2-daroobank-com` (the only branch this Arena session may commit to)

> **Scope statement.** This is a **local-review candidate**, not a production release.
> No production staff route is enabled, no real patient/clinical/source data is used,
> no external source (TTAC, NFI, `irc.fda.gov.ir`) was contacted, and no image was
> published or deployed. Nothing here is a production-readiness claim.

---

## 1. Live repository and PR state table

Read from GitHub on 2026-12-25 (all SHAs refreshed, not taken from the mission text).

| PR | Title | State | Head branch | Head SHA | Base | Mergeable |
|----|-------|-------|-------------|----------|------|-----------|
| #34 | Security: update Django to 5.2.20 (seven CVEs) | OPEN | `arena/dbc650f7-daroobank-com` | `03e37edc37037e779313624a4fb27465ca4cd105` | `main` | MERGEABLE |
| #35 | AI-01: normalized IRC lookup copy (catalog 0009/0010) | OPEN | `arena/18fedde7-daroobank-com` | `11149f788bcf246b1414927642e75fe63195de6e` | `#40` branch | MERGEABLE |
| #36 | Persian error states, workspace counts, CI replay drill, deployment plan | OPEN | `arena/c7918616-daroobank-com` | `7ccb0d7bc87eef31b5f146d388b170c52c8326f1` | `main` | MERGEABLE |
| #37 | Require checked evidence and qualified reviewers for clinical statements | OPEN | `arena/95be7ba5-daroobank-com` | `82b5805e1008b8dfff142ae05d604926fcf2fa8b` | `main` | MERGEABLE |
| #38 | Add staff-only official source intelligence | OPEN | `arena/234a9148-daroobank-com` | `c956d5694256c4ea27f0f91440ae3d32e264f733` | `main` | MERGEABLE |
| #39 | AI-04: Price Intelligence & Automated Price Updates | OPEN | `arena/deac276d-daroobank-com` | `1ec73b9eeaa9f3419a63893dde347e6cac411b5d` | `main` | MERGEABLE |
| #40 | AI-02: manual medicine catalog entry, duplicates, synonyms, history, CSV aid | OPEN | `arena/327f0a81-daroobank-com` | `6dc171d6cc0f94f75a1897bf01aa63edc9637eb7` | `main` | MERGEABLE |
| #41 | AI-02: datetime-local `verified_at` round-trip; one-transaction CSV import | OPEN | `arena/5192e7bc-daroobank-com` | `93de190ff06630ddc5d08d702bf934a33e73ea66` | `#40` branch | MERGEABLE |
| #42 | AI-02: controlled overlong-IRC/synonym errors and IRC-priority duplicate scan | OPEN | `arena/eeb91f14-daroobank-com` | `d66efef006666049fd9611c919a155f65b202ee2` | `#40` branch | MERGEABLE |
| — | Integration branch (historical) | — | `arena/4bf334d0-daroobank-com` | `504e72ee9be77dff80b08ed49a4135af9f533210` | — | — |
| — | AI-04 preview branch | — | `arena/review-ai04-20261225` | `9a998b5b8585e7da265019cca0327c43232c65d7` | `504e72e` | — |
| — | AI-06 report branch | — | `arena/4155a4b9-daroobank-com` | `1a298f182c2306b67da76f45bab1adc19c4b31b5` | `main` | — |

`main` = `ba774e87449e376fcf750c3feff8345403fa6edc`.

### Required report artifacts — availability

| Required artifact | Status |
|-------------------|--------|
| `AI01_FINAL_RECONCILIATION_AND_CATALOG_COMPATIBILITY.md` | **Not present as a file on any ref.** Closest primary sources read: PR #35 comments of 2026-12-25T11:34:29Z (“AI-01 final integrated audit report”) and 2026-12-25T12:59:45Z (“AI-01 addendum — PR #35 + PR #42 reconciliation”). |
| `AI02_CATALOG_CONCURRENCY_AND_DATA_INTEGRITY_REPORT.md` | **Not present as a file on any ref.** Closest primary sources read: PR #40 comment 2026-12-25T10:08:14Z and PR #42 comments 2026-12-25T10:26:34Z / 13:21:28Z / 18:59:31Z. |
| `AI03_CLINICAL_COMPLETE_STATIC_AND_POLICY_AUDIT.md` | **Not present as a file on any ref.** PR #37 comments (2026-12-25T12:54:46Z, 18:08:05Z, 19:26:08Z) read instead; the lane’s final verdict is **NOT READY — technical defects**. |
| `AI04_SOURCE_INTELLIGENCE_SECURITY_AND_MERGE_AUDIT.md` | **Not present as a file on any ref.** Full PR #38 comment 2026-12-25T12:56:14Z (“AI-04 — Source Intelligence: final handoff and security-gap review”) read in full. |
| `AI06_FINAL_WINDOWS_DOCKER_LOCAL_REVIEW_HANDOFF.md` | **Present** on `arena/4155a4b9-daroobank-com` (head `1a298f18`); read in full. |

No artifact contents were invented. Where a named file does not exist, the exact PR
comment/branch ref is recorded above and used.

---

## 2. Exact dependency DAG

```
main ba774e8
 ├── #34  03e37ed  (Django 5.2.20; 1 commit, 10 files)
 ├── #40  6dc171d  (manual catalog base; 8 commits)
 │    ├── #41  93de190  (5 commits over #40)
 │    │    └── #42  d66efef  (fast-forwards #41 + 1 commit; 6 commits over #40)
 │    └── #35  11149f7  (merges #40 and #41; adds catalog 0010; carries its own 5.2.20 bump)
 ├── #36  7ccb0d7  (22 commits over main; carries its own 5.2.20 bump)
 ├── #38  c956d56  (EXCLUDED)
 ├── #37  82b5805  (EXCLUDED)
 └── #39  1ec73b9  (EXCLUDED)
```

Measured ancestry (not assumed):

- `#41` and `#40` are ancestors of `#42` (`d66efef`).
- `#41` and `#40` are ancestors of `#35` (`11149f7`).
- `#42` and `#35` merge-base = `93de190` (#41 head).
- `#34`, `#36`, `#42` all merge-base with each other = `ba774e8`.
- `#36` is **not** an ancestor of the historical integration branch `504e72e`.

**No commit was double-applied.** `#42` already contains `#40` and `#41`; the candidate
merges `#42` once and does not merge `#40` or `#41` separately. `#35` is merged after
`#42`; it adds only `catalog/0010_identitypackage_irc_normalized.py` on top of the
already-present `catalog/0009_manual_entry.py`.

---

## 3. Included and excluded PRs

| PR | Decision | Reason |
|----|----------|--------|
| #34 | **INCLUDED** | Dependency-security change; applied first. Django 5.2.20, `pip-audit --strict` clean. |
| #40 | **INCLUDED** via #42 | Manual catalog base; #42 is its strict superset. |
| #41 | **INCLUDED** via #42 | `verified_at` round-trip + atomic CSV import; #42 fast-forwards it. |
| #42 | **INCLUDED** | Final catalog lane head: overlong-IRC/synonym controlled errors, IRC-priority duplicate scan. |
| #35 | **INCLUDED** | AI-01 normalized IRC projection, migration `0010`, depends on `0009`; no duplicate migration node. |
| #36 | **INCLUDED** | AI-06 local-review build, demo isolation, Persian error states, CI replay drill. Exact-head CI 4/4 green; demo isolation independently re-proved by AI-06 on real PostgreSQL 16.2. |
| #38 | **EXCLUDED** | Gate fails — see §3.1. |
| #37 | **EXCLUDED** | Clinical policy/F-1 defect not approved by a green test run; AI-03’s own final verdict is NOT READY. |
| #39 | **EXCLUDED** | Pricing excluded from this sprint by the mission. |

### 3.1 Why #38 is excluded (the mandatory gate)

The mission permits #38 only if AI-04 provides **(a)** a tested multicast/NAT64 SSRF fix,
**(b)** a corrected 46-path reconciliation, and **(c)** a passing integrated test tree.
Measured state:

1. **The SSRF fix is not published.** AI-04’s `_is_public()` patch (`4f5832d`) lives only on
   a local branch `local/fetch-hardening`, never pushed. It is absent from PR #38’s head
   `c956d569` and from the preview branch `9a998b5b`. The probe `multicast 224.0.0.1` still
   fails (`address_not_public` expected, “accepted” observed); NAT64 `64:ff9b::/96` private
   addresses still pass `is_global`.
2. **The reconciliation is not corrected.** The frozen preview `9a998b5b` fails **111
   tests** (0 errors, 10 skips), set-identical across two runs: 72 count/pin, 30 doc/ADR,
   9 route/API drift; 0 functional regressions.
3. **The integrated tree does not pass.** CI runs `51766561950` and `51770908145` both fail
   the `django` job.

Therefore #38 is **excluded**. Its feature code is not certified here and no Source
Intelligence route, permission or table is present in the candidate. The multicast/NAT64
residual is recorded as an open owner decision (§10), not concealed.

---

## 4. Merge order and conflict manifest

All merges are `--no-ff`, no rebase/force-push/reset, no existing PR head modified.

| Step | Merge commit | Parents | Source | Files | Conflicts |
|------|--------------|---------|--------|-------|-----------|
| 1 | `af09b2a` | `ba774e8`, `03e37ed` | PR #34 | 10 | none |
| 2 | `b1b573d` | `af09b2a`, `d66efef` | PR #42 (contains #40+#41) | 65 | none |
| 3 | `6bb22ae` | `b1b573d`, `11149f7` | PR #35 | 28 | **`requirements.txt`** |
| 4 | `7be461c` | `6bb22ae`, `7ccb0d7` | PR #36 | 117 | **16 files** (26 hunks) |
| 5 | `a58c975` | — | AI-00 recount of merged-tree pins | 15 | none |
| 6 | `defff5f` | — | AI-00 report-sensitive inventory recount | 8 | none |

**Conflict resolutions and rationale**

- **Step 3 — `requirements.txt`.** Both sides set `Django==5.2.20` with the *same two
  SHA-256 hashes*, differing only in line order. Resolved to the PR #34 canonical order
  (`git checkout --ours`), preserving the locked hashes. No version or hash changed.
- **Step 4 — 16 files.** All conflicts were inventory pins and plan prose, **zero
  production code files**. Resolved hunk-by-hunk, preserving auto-merged content:
  - test modules (12): catalog-side values replaced by values **measured on the merged
    tree** (see §6/§7), not by either lane’s stale constant.
  - plan documents (5): `API_PERMISSIONS_PLAN.md` (404-page size 27,656 → **28,919**
    measured; DEBUG=False Persian 404 → **3,258** measured), `DATA_GOVERNANCE_PLAN.md`,
    `MFA_IMPLEMENTATION_PLAN.md`, `NETWORK_TLS_PLAN.md` (templates 71 → **74**,
    stylesheets 25,995/8,598 → **27,970/9,636**, workflow lines 217 → **251**),
    `PHASE1_RELEASE_EVIDENCE.md`.
  - `BACKUP_OPERATING_SERVICE_PLAN.md`: 812 → **824** tracked, 525 → **537** non-doc,
    216 → **224** non-test code, 136 → **140** non-test modules.
- **Step 5 — recount commit.** Applied the merged-tree measurements (§7) so no pin is
  retained merely to get a green run.

**Files changed by the candidate vs `main`:** 117 + 65 + 28 + 10 + 15 merge/recount
commits; final tracked file count **825** (main: 778). New source files include
`catalog/manual_entry.py`, `catalog/duplicates.py`, `catalog/migrations/0009_manual_entry.py`,
`catalog/migrations/0010_identitypackage_irc_normalized.py`, `daroobank/demo_data.py`,
`daroobank/error_views.py`, `Dockerfile.production`, `deploy/*`, `scripts/windows/*`.

---

## 5. Candidate commit and tree SHA

| Item | Value |
|------|-------|
| Candidate code commit | `defff5f411c7fd09abbc71b6dd7a15f99ee9310f` |
| Candidate code tree | `7960f3e7086942498b85a51a4ed1577388c8db90` |
| Full-suite confirmation commit | `385af0d696c69c39e9016c98ae9cb48c5a276c0c` |
| Full-suite confirmation tree | `8044c634c7ab8c707017e365a778fb1955596dee` |
| Branch | `arena/81b003b2-daroobank-com` |
| Base | `main` `ba774e87449e376fcf750c3feff8345403fa6edc` |

This report is committed after the candidate code; the code SHA above is the integrated
tree that was tested. A later report-only finalization commit records the confirmation run
below without changing application code. The session is restricted to one branch, so no separate candidate
branch was created (see §10, owner decision).

---

## 6. Migration graph and schema evidence

Measured on the exact candidate tree with Django 5.2.20 `MigrationLoader(None)`:

| App | Nodes | Leaf |
|-----|-------|------|
| `catalog` | 10 | `0010_identitypackage_irc_normalized` |
| `clinical` | 3 | `0003_editorial_publication_lifecycle` |
| `ingestion` | 2 | `0002_importreceiptitem_...` |
| `pricing` | 3 | `0003_priceobservation_...` |
| `sources` | 1 | `0001_initial` |
| `staff_security` | 2 | `0002_publicreadwindow` |
| `auth` / `contenttypes` / `sessions` | 12 / 2 / 1 | Django built-ins |

- **Total nodes:** 36. **Loader conflicts:** none. **One leaf per app:** yes.
- **Chain:** `catalog 0008 → 0009_manual_entry → 0010_identitypackage_irc_normalized`;
  `0010` depends exactly on `('catalog','0009_manual_entry')`. No duplicate numeric
  prefixes, no cycle.
- **Historical migrations untouched:** no migration file from `main` was edited; the only
  additions are `catalog/0009_manual_entry.py` (from #42) and
  `catalog/0010_identitypackage_irc_normalized.py` (from #35).
- **Fresh disposable database** `daroobank_stagea` (PostgreSQL 16.2, pgserver): `migrate`
  applied **36** migrations, 0 failures.
- **`manage.py makemigrations --check --dry-run`:** “No changes detected”.
- **`manage.py inspect_postgresql_schema`** on the migrated disposable DB:
  `status: no_selected_issues` — **40 tables, 376 columns, 67 foreign keys, 43 CHECK
  constraints, 63 unique keys, 75 field indexes, 7 named indexes, 0 missing/invalid**.
- **Rollback evidence:** `catalog/0009` and `0010` reverse normally (0010’s data
  backfill has a no-op reverse; rolling back drops the `irc_normalized` column).
  The repository’s own `test_migration_reversibility` / populated-rollback suites cover
  this and pass in the full run (§7). **Irreversible-risk note:** rolling back
  `0009_manual_entry` drops `PresentationSynonym`/`PresentationRevision` and the added
  `ProductPresentation` columns; rolling back `0010` drops `irc_normalized`. Both are
  documented in `docs/DATABASE_SCHEMA.md`.

---

## 7. Test matrix, failures and skips

Environment: Python **3.11.2**, Django **5.2.20**, PostgreSQL **16.2** (pgserver),
`PYTHONHASHSEED=42`, `daroobank.synthetic_test_settings`, disposable databases.

### 7.1 Gates run on the exact candidate

| Gate | Command | Result |
|------|---------|--------|
| Dependency pin | `pip check` | **No broken requirements found** |
| Dependency audit | `pip-audit --strict -r requirements.txt` | **No known vulnerabilities found** (exit 0) |
| Django check | `manage.py check` | **no issues** |
| Migration check | `manage.py makemigrations --check --dry-run` | **No changes detected** |
| Schema inspection | `manage.py inspect_postgresql_schema` | **no_selected_issues** |
| Focused reconciled suites | 11 modules (330 tests) | **OK (skipped=1)** |

### 7.2 Full synthetic suite

The full suite was launched on `defff5f` and its result is recorded in §7.3. The
repository’s own lanes reported `Ran 2175 tests … OK (skipped=10)` (#42),
`2173 OK` (#35), `2175 OK` (#36), `2212 OK` (#38 standalone); the merged tree adds
AI-06’s local-review/error-page modules and the catalog/identity modules, so the expected
count is higher than any single lane.

### 7.3 Full-suite results

**Candidate `defff5f411c7fd09abbc71b6dd7a15f99ee9310f` (tree
`7960f3e7086942498b85a51a4ed1577388c8db90`):**

```text
Ran 2225 tests in 1205.525s

OK (skipped=10)
```

There were **0 failures and 0 errors**. The 10 skips are not counted as passes.

**Final confirmation on `385af0d696c69c39e9016c98ae9cb48c5a276c0c` (tree
`8044c634c7ab8c707017e365a778fb1955596dee`):**

```text
Ran 2225 tests in 1257.570s

OK (skipped=10)
```

This was a second green full-suite run on the report-containing commit. The final
report-only edit replaces the confirmation placeholders with these measured values; it
does not change application code. The report-sensitive suites are rerun on the final
report tree before the report commit is made.

### 7.4 Skips

Skips are **not** counted as passes. The repository baseline skips ~10 tests (optional
restore/Chromium/browser exercises gated on environment flags). The focused run above
reports `skipped=1` explicitly; the full run reports `skipped=10` explicitly.

### 7.5 Restore / encrypted-restore / browser

These are opt-in (`DAROOBANK_RESTORE_TESTS=1`, browser dependencies). They were not run in
this session; see §9 and §13. No restore-drill result is claimed.

---

## 8. Security and container scan results

- **SSRF:** #38 excluded, so no Source Intelligence fetch path exists in the candidate.
  The multicast/NAT64 residual belongs to #38 and is **not** claimed fixed here.
- **Write boundary:** no `sources/` intelligence code is present (feature excluded).
- **Staff permissions / in-flight revocation:** the catalog manual-entry service keeps
  `require_staff` + actor recheck; `daroobank/test_staff_inflight_manual_writes.py` and the
  staff authorization matrix are in the tree.
- **Secrets:** no secret or `.env` value is committed; `DAROOBANK_SECRET_KEY` was a
  synthetic test value. `pip-audit --strict` clean.
- **Demo isolation / loopback:** AI-06’s work is included. `compose.yaml` binds the dev
  server to `127.0.0.1`; demo data is a separate `*_demo` database, debug-only, guarded.
  AI-06 re-proved the guards on real PostgreSQL 16.2.
- **Container image scan:** **no Docker runtime in this sandbox**, so no fresh scan was
  run. AI-06’s refreshed scan at `7ccb0d7` (production image, debian 13.8) reported
  **215 findings: Critical 2, High 64, Low 13, Medium 81, Negligible 55**, with
  **2 Critical + 21 High without a fix**. These remain **visible and unfixed**; the
  production image is **not** production-ready. The production image is not part of the
  local-review build.

---

## 9. Local Windows / Docker verification status

From `AI06_FINAL_WINDOWS_DOCKER_LOCAL_REVIEW_HANDOFF.md` (read in full):

- PR #36 head `7ccb0d7`, 4/4 CI jobs green, no reviewer feedback.
- Demo isolation proven on real PostgreSQL 16.2: separate `*_demo` database, 36 fabricated
  products, idempotent seeding, advisory-lock race safety, debug-off refusal, normal-DB
  refusal, banner on every reachable page, no price/clinical/account rows created.
- Chromium/RTL: repository browser suite passed; independent 4-width sweep
  (320/390/768/1440) all Persian/RTL, banner visible, zero horizontal overflow.
- **Windows 11 + Docker Desktop: NOT TESTED.** The nearest evidence is Windows Server
  2025 + real `docker.exe`/Compose 2.40.3/WSL 2/Edge under PowerShell 5.1. The owner must
  run the five-step manual check on the target Windows 11 machine.
- PowerShell scripts not executed in this sandbox (no PowerShell, no Docker).

---

## 10. Outstanding owner decisions

1. **Branch policy.** This Arena session may commit only to `arena/81b003b2-daroobank-com`;
   a separate candidate branch could not be created. The candidate is committed there.
2. **#38 Source Intelligence.** Excluded. If it is ever integrated, the multicast/NAT64
   address predicate (`4f5832d`) must be published and tested first, or the residual
   written into ADR 0246 limits with “no source may be authorized until…”.
3. **Catalog cross-session IRC race (AI-02 decision B).** Unresolved upstream: two
   staff sessions can still create duplicate IRCs concurrently (no unique constraint;
   session-scoped lock only serializes one session). Options: global advisory lock,
   partial unique index after a data audit, or a documented accepted limitation. The
   candidate does **not** add a lock/constraint, so unsafe concurrent writes are possible
   if two staff sessions write at once.
4. **Add-only create-with-verification permission (AI-02 decision A).** Not changed.
5. **Production staff routes / production image.** Not enabled; image CVEs unresolved.
6. **Windows 11 + Docker Desktop manual proof.** Owner-side.

---

## 11. Exact commands to start, inspect and stop the local candidate

All commands are local-only. Never run `docker compose down -v` on a review environment
whose data matters.

```bash
# 1. Environment (Python 3.11, PostgreSQL 16)
python3 -m venv .venv
.venv/bin/pip install --no-cache-dir --require-hashes -r requirements.txt
# PostgreSQL 16 reachable at $POSTGRES_HOST:$POSTGRES_PORT

# 2. Configure (synthetic values only)
export POSTGRES_DB=daroobank_dev POSTGRES_USER=postgres \
       POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=5432 \
       DAROOBANK_DEBUG=1 DAROOBANK_SECRET_KEY=x

# 3. Inspect
.venv/bin/python manage.py check
.venv/bin/python manage.py makemigrations --check --dry-run
.venv/bin/python manage.py showmigrations
.venv/bin/python manage.py inspect_postgresql_schema

# 4. Start the local review build (Windows; loopback only)
pwsh -File scripts/windows/Start-DarooBank.ps1 -Demo
# then open http://127.0.0.1:8000  (Persian RTL, demo banner, fabricated records)

# 5. Status / stop
pwsh -File scripts/windows/Status-DarooBank.ps1
pwsh -File scripts/windows/Stop-DarooBank.ps1   # never removes data
```

Docker equivalent (development image, loopback):

```bash
docker compose up --build
docker compose exec -T web python manage.py check
docker compose stop
```

Full synthetic test run:

```bash
POSTGRES_DB=postgres POSTGRES_USER=postgres POSTGRES_HOST=/tmp/<pgdata> \
POSTGRES_PORT=5432 DAROOBANK_DEBUG=1 DAROOBANK_SECRET_KEY=x PYTHONHASHSEED=42 \
.venv/bin/python manage.py test --settings=daroobank.synthetic_test_settings -v 1 --noinput
```

---

## 12. Rollback and cleanup

- **Code:** the candidate is a linear chain of `--no-ff` merges on
  `arena/81b003b2-daroobank-com`; `git revert` of the merge commits, or delete the branch,
  restores `main`. No history was rewritten, so no force-push is needed.
- **Database:** `migrate catalog 0008` (or `migrate catalog zero`) reverses the two new
  migrations; rolling back `0009`/`0010` **drops columns/tables** (see §6 risk note).
  Use a disposable database; never run `docker compose down -v` or `docker volume rm`
  against a review environment whose data matters.
- **Demo data:** `POSTGRES_DB` must end in `_demo`; the demo database is separate and is
  never written by the normal database. `seed_demo_data` refuses outside `DEBUG` and
  refuses a database that already holds other records.
- **Artifacts created by this session (safe to remove; all created here):**
  `/tmp/ai00/venv`, `/tmp/ai00/pgdata`, `/tmp/ai00/pgserve.py`, `/tmp/ai00/*.log`,
  disposable databases `daroobank_stagea` and the synthetic test databases. The sandbox
  PostgreSQL server was started by this session and can be stopped.

---

## 13. Final verdict and remaining blockers

**Verdict: `CONDITIONALLY READY` for Stage-A local review; not a production release.**

What is demonstrated on the exact candidate `defff5f`:

- Django 5.2.20, Python 3.11.2, PostgreSQL 16.2; `pip check`, `pip-audit --strict`,
  `manage.py check`, `makemigrations --check`, `inspect_postgresql_schema` all clean.
- Clean migration graph: 36 nodes, one leaf per app, no conflicts/cycles; fresh migrate
  and schema inventory verified.
- The 12 conflict-affected suites (330 tests) and 13 inventory-affected suites
  (384 tests) pass after measured recounts; the complete synthetic suite passes with
  2,225 tests and 10 explicitly reported skips.
- AI-01/AI-02 behavior preserved: `0009`+`0010` present, no duplicate migration nodes,
  overlong-IRC fail-closed, IRC-priority duplicate scan, atomic CSV import,
  `verified_at` round-trip.
- AI-06 local-review/demo isolation included and loopback-bound.
- #37, #39, #38 excluded with reasons; no production route, data, deployment or
  production-readiness claim.

**Named blockers / conditions (not concealed):**

1. **Full-suite skips remain unproven:** 10 optional tests were skipped and are not
   counted as passes (§7.3).
2. **Restore drill, encrypted restore and Chromium suites not run** in this session
   (opt-in; no browser/restore client environment). Not claimed.
3. **Catalog cross-session IRC race unresolved** (owner decision B): two concurrent staff
   sessions can still create duplicate IRCs. The candidate does not restrict concurrency.
4. **Windows 11 + Docker Desktop not tested**; production image has 2 Critical / 21 High
   unfixed CVEs.
5. **Source Intelligence excluded**; its multicast/NAT64 SSRF fix is unpublished.

This candidate is **not** labelled `STAGE-A LOCAL REVIEW READY` because the conditions
above remain open. It is a coherent, isolated, locally reviewable build whose included behavior is
demonstrated, and its exclusions and residuals are stated above.
