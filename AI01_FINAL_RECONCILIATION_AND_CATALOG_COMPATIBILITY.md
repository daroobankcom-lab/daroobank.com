# AI-01 Final Reconciliation and Catalog Compatibility Audit

**Repository:** `daroobankcom-lab/daroobank.com`
**Audit window (evidence commands):** 2026-12-26T00:48:08Z – 2026-12-26T01:14:26Z (≈26 minutes of active work; hard limit 110 minutes, stopped well inside it). This report was authored and committed immediately after the last evidence command.
**Working method:** clean disposable clone at `/tmp/ai01-work` (detached HEADs only); the shared checkout was fast-forwarded to the finished candidate only after all tests passed, on this session's uniquely named review branch `arena/c0126a95-daroobank-com`. No existing PR branch, `main`, or the shared integration branch was altered. No PR was merged. No `reset --hard`, `clean -fd`, force-push, rebase, or history rewrite was used. No clinical, pricing, or source-intelligence code was authored or changed by this audit (see §4.4).

---

## Verdict: `CONDITIONALLY READY FOR INTEGRATION`

The candidate is **mechanically correct and loss-free** (clean DAG, three conflicts resolved as pure unions, full suite green on the exact tree, migration graph linear, PR #34 fully contained). It is **not production-safe for unrestricted multi-session manual entry** while the cross-session IRC duplicate race (§8) remains unresolved — that race was reproduced **31/31 deterministic and 31/31 uninstrumented** on the exact candidate tree.

Conditions (details in §9–§10):
1. Owner decision on the IRC race remedy, or an explicit single-writer operational restriction for manual-entry creation, **before** enabling concurrent multi-operator entry beyond the current debug-only gate.
2. AI-00 must land this candidate (or its exact resolutions), **not** the standalone PR #40/#41/#42 heads — GitHub CI is red on those three heads as fetched (§2.3), green on #34/#35.
3. Owner confirmation whether the historical integration branch's non-catalog content (PR #33 docs, pricing-gate commits, recounts) is intended to land with this candidate, or whether Candidate A plus the three resolutions (§4) should be taken instead.
4. GitHub CI (including the compose job and browser suite that could not run in this sandbox, §7.3) must be re-run on the published candidate branch and be green before merge.

---

## 1. Live refs (fetched fresh; unchanged at re-fetch)

All six starting references were re-fetched from origin at audit start and again at the end. **Every live SHA is identical to the historical pin** — no ref moved during the audit.

| Ref | Branch | Commit SHA (live) | Tree SHA | Historical pin match |
|---|---|---|---|---|
| `main` | `main` | `ba774e87449e376fcf750c3feff8345403fa6edc` | `bfcd2f4887616ae720849a4448eb35e6bfd8493e` | exact |
| PR #34 | `arena/dbc650f7-daroobank-com` | `03e37edc37037e779313624a4fb27465ca4cd105` | `9a8e1c8b4ba2d679150568c1696703f5c3dfc466` | exact |
| PR #35 | `arena/18fedde7-daroobank-com` | `11149f788bcf246b1414927642e75fe63195de6e` | `b37d42cbe3aa62f58471362d1ecec37e9d8bf185` | exact |
| PR #40 | `arena/327f0a81-daroobank-com` | `6dc171d6cc0f94f75a1897bf01aa63edc9637eb7` | `00ceac0d1f083381af57c208a7369373774645fa` | exact |
| PR #41 | `arena/5192e7bc-daroobank-com` | `93de190ff06630ddc5d08d702bf934a33e73ea66` | `17098f0c5525bed81274afa4d5d7de5930b496a3` | exact |
| PR #42 | `arena/eeb91f14-daroobank-com` | `d66efef006666049fd9611c919a155f65b202ee2` | `ff1ab16c5cf4d40ba3838a129917778ff14ab7ae` | exact |
| Historical integration | `arena/4bf334d0-daroobank-com` | `504e72ee9be77dff80b08ed49a4135af9f533210` | `ec869fc14faf0c763f4130e6adedafc23eef75c1` | (no pin given; no open PR for this branch, verified via `gh pr list --head`) |

**Terminology used throughout:** a *tree SHA* identifies a directory snapshot; a *commit SHA* additionally identifies parents/message/author. They are never interchangeable below. Where a reported “merge tree” is quoted, it is a tree SHA, not a commit.

Open-PR metadata as fetched (bases are stacked): #34 → `main`; #40 → `main`; #41 → `arena/327f0a81-daroobank-com` (#40 head branch); #42 → `arena/327f0a81-daroobank-com`; #35 → `arena/327f0a81-daroobank-com`. All five report `MERGEABLE` against those bases.

## 2. Commit DAG reconstruction

### 2.1 The AI-02 chain is strictly linear: #40 ⊂ #41 ⊂ #42

- `main ba774e8` → **#40** (8 commits): `9d22681` (manual catalog entry) … `6dc171d` (guide recount). Head `6dc171d`.
- → **#41** (5 further commits on top of `6dc171d`): `789f6de` (datetime-local round-trip + CSV one transaction), `3d91e34`, `3905a93`, `469d4e4` (red-team hardening incl. cross-session coverage), `93de190`. Head `93de190`.
- → **#42** (**exactly one** further commit): `d66efef` “controlled overlong-IRC/synonym errors and IRC-priority duplicate scan”. Head `d66efef`.

Verified mechanically: `git merge-base --is-ancestor` — #40 is an ancestor of #41 and of #42; **#41 is an ancestor of #42**; `git log 93de190..d66efef` is the single commit `d66efef`. **#42 already contains all of #41's and #40's commits and changes. Merging/cherry-picking #41 separately into a tree that already has #42 would duplicate work and was not done.**

### 2.2 PR #35's own DAG (already an integration branch)

PR #35 head `11149f7` is a merge commit. Its AI-01 line from `main`: `d543058` (normalized IRC lookup copy, catalog 0010) → `a152d8b` → `404834f` (Django 5.2.20 bump, see §6) → merge `c617a44` (merges #40) → `a300a20` (schema/migration/census recounts) → merge `0604339` (#40 head `6dc171d`) → `8b524c2` (populated rollback 0010→0009 test) → merge `a9d9a92` (#41 partial `3d91e34`) → `3786300`, `30732ea` (fail-closed overlong presentation IRC) → merge `8a43eb7` (`3905a93`) → merge **`11149f7`** (second parent = #41 head `93de190`).

Consequences, verified with `merge-base --is-ancestor`:
- #40 and #41 heads **are already ancestors of #35**. The only AI-02 commit in the chain **not** in #35 is #42's sole commit `d66efef`: `git log pr35..pr42` = `d66efef` exactly.
- Merge-base(#35, #42) = `93de190` (#41 head). The #35+#42 merge is therefore a one-commit integration, not a re-integration of the whole AI-02 stack.
- Because #35 merged #40 three times and hist merged both #40 and an early #35, the histories are **criss-crossed**: `git merge-base` can return the older `6dc171d` for hist-vs-candidate pairs even though `a300a20` is a common ancestor. This is why the same files conflict on the hist side (add/add against an old base) while merging cleanly on the #35 side — background for §3–§4, not a defect in either branch.

### 2.3 Standalone CI status at fetch time (context, not relied upon)

GitHub check rollups as fetched: **#34 SUCCESS** (django+compose), **#35 SUCCESS** (django+compose), **#40 FAILURE**, **#41 FAILURE**, **#42 FAILURE** (all jobs). The failure reasons for #40/#41/#42 were not investigated beyond recording the status — the candidate-level evidence in §7 supersedes standalone-head status, but AI-00 must not assume those three heads are individually landable. (Their PR bases are the #40 branch, so their trees lack #35's 0010/recounts.)

### 2.4 Historical integration branch (`arena/4bf334d0`, head `504e72e`)

From `main` it merges PR #34 (`efd0686`), PR #33 (`44c6cf4`), PR #40 (`32e6176`), and an early state of PR #35 at `a300a20` (`888b69e` — i.e. 0010 + Django bump + recounts, **before** #35's later commits). Its own subsequent commits: `156e207`, `5669ce2` (“Harden manual catalog verification and CSV rollback”), `5f4cd24`, `35929b8`, `62c14a4`, `bbddc41`, `017fc20`, `1c9a746`, `504e72e`. It contains **neither** #41's later hardening **nor** #42's `d66efef`. It has no open PR.

## 3. Merge reproduction (independent)

### 3.1 Candidate A — #35 + #42 (the reported merge tree reproduced exactly)

- Virtual merge: `git merge-tree --write-tree <pr35> <pr42>` → exit 0, **tree `125acf13571d06f2d1002dab716a8a872046d3ca`** (a tree SHA, not a commit).
- Actual merge in the disposable clone (`git merge --no-commit pr42` on detached `11149f7`): **clean, zero conflicts** — `catalog/manual_entry.py` and `catalog/test_manual_entry.py` auto-merged; the staged result is exactly 3 files vs #35 (`duplicates.py`, `manual_entry.py` synonym guard only, `test_manual_entry.py`).
- Committed in the disposable clone as **Candidate A: commit `3bf690bfcba522d78fd546fc22e2fd2c31c77239`, tree `125acf13571d06f2d1002dab716a8a872046d3ca`** (tree matches the virtual merge-tree bit-for-bit; commit SHA differs because it is a different object class), parents `11149f7` (#35) + `d66efef` (#42).
- Why clean: #42's commit message states `manual_entry.py` becomes “identical to PR #35's except the synonym guard” — #42 independently ratified #35's `_save_presentation` (commits `3786300`/`30732ea`) on the AI-02 stack, so the only production-code delta at merge time is #42's normalized-synonym-length guard (4 lines) plus the IRC-priority duplicate scan in `duplicates.py`. The previously reported conflicts **do not occur on the #35↔#42 axis at the live heads**; they occur on the hist-integration axis (§4), which is where they were reconciled.

### 3.2 Candidate B — Candidate A + historical integration branch (the integration reconciliation)

- Virtual merge first: `git merge-tree --write-tree <pr35> <hist>` → exit 1 with **exactly three conflicted files** (`catalog/manual_entry.py`, `catalog/test_manual_entry.py`, `catalog/test_identity_migration.py`) — matching the three previously reported conflicts. (`<pr42> <hist>` conflicts in only two of them, because #42 never touched `test_identity_migration.py`.)
- Actual merge of hist (`504e72e`) into Candidate A in the disposable clone reproduced exactly those three conflicts and no others; `requirements.txt` auto-merged (see §4.4).
- Resolution committed as **Candidate B: commit `0d5be257cebd2bdee3e5a82df56a828ee2e2efe5`, tree `38c05acaa5820605bbbfff69b1d9db60b1f9eb66`**, parents `3bf690b` (Candidate A) + `504e72e` (hist). This commit is now the tip of this audit's review branch (the report commit sits on top of it).
- Cross-check: `git merge-tree --write-tree <candidateB> <pr34>` returns Candidate B's own tree with exit 0 — #34's commit is already an ancestor of B (via hist's merge `efd0686`) and merging it again is a no-op (§6).

Candidate B is the **integration candidate** for AI-00. Candidate A is preserved as its first parent and is independently testable (§7.1).

## 4. Conflict-by-conflict resolution (all three preserved both sides)

Resolution principle: **union, verified by diffing the resolved file against both parents.** Net authored delta of B vs Candidate A across the three files is +5 / +12 / +12 lines respectively — there are no deletions of either side's behavior anywhere in the resolution.

### 4.1 `catalog/manual_entry.py` — integration CHANGE-permission gate retained

- *Hist side (`5669ce2`):* in `create_presentation`, after `validate_entry_data`, if `verified_at is not None or published`, additionally `require_staff(actor, VIEW, ADD, CHANGE)` + `recheck_actor(actor, (VIEW, ADD, CHANGE), …)`. Rationale in hist's comment: creating a draft needs ADD; asserting verification/publication is an edit-level decision requiring CHANGE. Hist also added `@transaction.atomic` to `import_rows`.
- *Candidate side (#35/#41/#42):* `_save_presentation` translating the model's overlong-`irc_normalized` `ValidationError` to `ManualEntryError` at all four save sites; `import_rows` already wrapped in one transaction (`789f6de`) **and** reports `ManualEntryError`/mid-import duplicates as skipped rows (`30732ea`/`d66efef`); normalized-synonym length guard (`d66efef`).
- *Resolution:* the CHANGE gate auto-merged cleanly and is present verbatim; the sole conflict hunk was hist's bare `@transaction.atomic` line vs candidate's explanatory comment above the **same** decorator already present on both sides — resolved by keeping candidate's comment + decorator (no duplicate decorator). Final file blob `86f68496801435b0d8e045f9e7700b992893be66`: vs Candidate A it differs **only** by the 5-line gate; vs hist it retains `_save_presentation`, the synonym guard, and the richer `import_rows` skip handling. `import_rows` only ever creates unpublished/unverified rows, so the gate correctly does not trigger on the CSV path.
- *Behavior note for the owner (§9):* this gate is a real permission-model change relative to #40/#41/#42 alone — an add-only staff user can still create drafts but can no longer create an already-verified or published record. The owner account (holding all three permissions in the tests/guide model) is unaffected.

### 4.2 `catalog/test_manual_entry.py` — race/duplicate tests and add-only test retained

- *Hist side:* `test_add_only_staff_cannot_assert_verification_or_publish` (exercises §4.1's gate), plus the `patch` import and a CSV-rollback test that is **byte-identical** to the one #41 independently added.
- *Candidate side:* everything since `a300a20` — overlong-IRC/synonym tests (model, service, CSV, and view layers), exact-IRC-beyond-candidate-bound test (`d66efef`), `test_csv_import_reports_a_duplicate_that_lands_during_the_import`, `test_second_session_importing_the_same_irc_reports_a_duplicate` (the cross-session duplicate regression test; sequential sessions — see §8.3 for what it does and does not cover), concurrent-update and confirm-lock tests, Persian/RTL/datetime tests.
- *Resolution:* the only conflict hunk was candidate's duplicate-lands-during-import test sitting where hist had nothing (hist's add-only test and identical CSV-rollback test auto-merged). Resolved by keeping candidate's test; final blob `606c62a0aa7dc8a04f63beb6ac81af76a73a1010` contains **both** hist-only tests and all candidate tests. Verified in the focused run (§7.1): `test_add_only_staff_cannot_assert_verification_or_publish`, `test_second_session_importing_the_same_irc_reports_a_duplicate`, and all overlong-IRC tests pass on the reconciled tree.

### 4.3 `catalog/test_identity_migration.py` — both complementary rollback tests retained

Both sides independently added the same `IdentityPackageIRCMigrationTests` class (0008 → 0010 backfill) with `test_existing_packages_gain_the_normalized_copy_and_keep_the_raw_irc` identical, but **different, complementary** rollback tests:

- *Candidate (#35 `8b524c2`):* `test_populated_rollback_to_0009_keeps_raw_irc_and_reforward_restores_copy` — asserts via `_meta.get_field` raising `FieldDoesNotExist` that `irc_normalized` is gone at 0009, raw IRCs (leading zeros included) survive, **and** re-forwarding to 0010 re-derives the same normalized copy.
- *Hist:* `test_rollback_from_0010_to_0009_preserves_populated_packages_and_raw_irc` — asserts row count (3), raw IRC order/content preserved, and `not hasattr(package, 'irc_normalized')` at 0009.

*Resolution:* union — both test methods kept (final blob `38cdb349c1ba797ed505eec7451d31170ab21f3f`), with candidate's `FieldDoesNotExist` import. Both pass on the candidate (§7.1). Neither was weakened or dropped.

### 4.4 Auto-merged files audit (no silent loss)

- Only the three files above differ in Candidate B from **both** parents. Every other file in B is byte-identical to one parent.
- Eleven files were changed on both sides since the older common ancestors; in each case the B==hist outcome was verified to lose nothing: for ten of them Candidate A is unchanged since `a300a20` (the common ancestor both sides share through hist's `888b69e` merge) while hist made later recounts; the exceptions are `docs/DEVELOPMENT_GUIDE.md` (both sides added the same manual-entry section; hist's version additionally documents the CHANGE gate and the `/staff/catalog/manual/new/` route, which is the route B's resolver actually exposes — `daroobank/urls.py` hist line, route **name** `staff_catalog_manual_create` unchanged) and `requirements.txt` (§6 hash-order). B's guide and hist's pin-bearing tests are mutually consistent, as proven by the full-suite pass.
- Pricing/clinical files in B (`pricing/approvals.py`, `pricing/forms.py`, `pricing/staff_views.py`, `docs/CLINICAL_CONTENT_STANDARDS.md`, …) are **hist's blobs verbatim** — this audit authored no change to them; they are present only because hist is. §9 asks the owner to confirm that inclusion.

## 5. Migration graph and rollback evidence

Environment for all migration evidence: disposable PostgreSQL 16.2 cluster (pgserver-bundled binaries — no docker/PostgreSQL existed in the sandbox; see §7.3), Python 3.11.2, Django 5.2.20.

- **Linear chain:** `catalog/0009_manual_entry` depends on `0008_presentation_published_date_constraint` (+ swappable auth user); `catalog/0010_identitypackage_irc_normalized` depends on `0009_manual_entry`. `MigrationLoader` loads the full graph with no missing dependencies and no cycles (it raises on either), and reports **exactly one leaf per app**: auth `0012`, catalog **`0010_identitypackage_irc_normalized`**, clinical `0003`, contenttypes `0002`, ingestion `0002`, pricing `0003`, sessions `0001`, sources `0001`, staff_security `0002`.
- **`makemigrations --check --dry-run`: exit 0, “No changes detected.”** `manage.py check`: exit 0.
- **Existing migration blobs unchanged:** `0001`–`0008` blobs are identical across `main`, #40, #41, #42, #35, hist, A, and B. `0009_manual_entry` blob `d3c58cb535c4aa3d61f0a2d09665c23122f8a016` is identical in #40/#41/#42/#35/hist/A/B. `0010` blob `29a0f65cb43cb3c52d23450798765495bfacae1e` is identical in #35/hist/A/B. No migration was edited by this audit.
- **Upgrade / rollback / re-forward on disposable PostgreSQL:**
  - Full `migrate --noinput` from empty: exit 0.
  - Manual cycle on the disposable DB: `0010 → 0009 → 0010 → 0008 → 0010 → (all)`: every step OK.
  - Populated rollback (the §4.3 tests, on Candidate B): both rollback tests pass — raw IRCs survive 0010→0009 with rows present, the column is absent at 0009 under both assertion styles, and re-forward restores the normalized copy including the fail-closed `''` for the overlong ligature case.
  - `daroobank.test_populated_rollback_drill` + `test_migration_reversibility`: pass (§7.1).
- **Counts verified from the exact candidate (not copied):** `inspect_postgresql_schema` on B reports `status: no_selected_issues` with 40 expected tables, 376 expected columns, 67 expected foreign keys, 63 unique keys, 43 check constraints, 75 field indexes + 7 named indexes. Applied migrations on a fresh B database: **36 total = 21 project** (catalog 10, clinical 3, ingestion 2, pricing 3, sources 1, staff_security 2) **+ 15 Django** (auth 12, contenttypes 2, sessions 1), zero unapplied. These match B's own pins derived by its suites (`CURRENT_SCHEMA = 40 tables / 376 columns / 147 indexes / 188 constraints / 67 FKs` under those suites' counting definitions, `APPLIED_MIGRATIONS = 36`, `MIGRATION_COUNTS` catalog 10) — the full suite passing is what proves pin/tree agreement; no pin was edited by this audit.

## 6. PR #34 compatibility (complete change, not only requirements)

PR #34's complete change is one commit (`03e37ed`) touching **10 files**: `requirements.in`, `requirements.txt` (both Django 5.2.20 hashes), `.github/workflows/checks.yml` (bad-hash negative control), six pin-bearing test modules, and `docs/CI_SUPPLY_CHAIN_PLAN.md`.

Compatibility on Candidate B is threefold and was verified, not assumed:
1. **Ancestry:** PR #34's commit is an ancestor of B (via hist's merge of `arena/dbc650f7`). `git merge-tree B pr34` = B's tree, exit 0.
2. **Tree equality where it matters:** B's `requirements.txt` blob is **byte-identical to PR #34's** (`c1efa2e201b94a…`); `requirements.in` blob `292699b2…` is identical across #34/#35/hist/B. #35's own bump (`404834f`) had the same two 5.2.20 hashes in the opposite order — the auto-merge adopted PR #34's order; the hash **set** is identical, so this is a no-op semantically (this was the sole #35↔#34 tree conflict: `requirements.txt` only).
3. **Substance in all 10 files:** each of the 10 PR #34 files in B contains `Django==5.2.20` (supply-chain test twice: pin + negative-control string) and no direct `Django==5.2.19` pin remains in any of them.

Security gates on B (Python 3.11 venv, exact CI shape):
- `python -m tools.verify_runtime_lock` → exit 0 (“Direct runtime pins match the artifact lock.”)
- `pip install --require-hashes -r requirements.txt` → exit 0; installed Django **5.2.20** (asgiref 3.13.0, sqlparse 0.6.1, psycopg[binary] 3.3.9).
- `python -m pip check` → exit 0.
- `pip-audit==2.10.1 --strict --vulnerability-service pypi -r requirements.txt` → **exit 0, “No known vulnerabilities found.”**

## 7. Test evidence (exact candidate trees; log locations in the sandbox `/tmp/ai01-evidence/`)

Common environment unless noted: Python **3.11.2**, Django 5.2.20, PostgreSQL **16.2** (pgserver binaries, disposable cluster on 127.0.0.1:54329, trust auth, synthetic-only databases), `DAROOBANK_DEBUG=1`, synthetic settings `daroobank.synthetic_test_settings` (isolated runner creates a fresh randomly named test DB per run — the same isolation shape as CI). No Python 3.13 was used anywhere in this audit, so no 3.13-vs-3.11 distinction arises; the one environment delta vs CI is PostgreSQL 16.2 (pgserver wheel) vs CI's `postgres:16` service image — same major version, and every DB-touching suite below ran against it.

### 7.1 Results

| # | Scope (exact tree) | Command (via `python manage.py test … --noinput`) | Result | Log |
|---|---|---|---|---|
| 1 | **Candidate B** focused: `catalog.test_manual_entry`, `catalog.test_identity_migration`, `catalog.test_identity` | `--settings=daroobank.synthetic_test_settings -v 2` | **72 tests OK** (17.189s), exit 0 — incl. both §4.3 rollback tests, §4.1 add-only test, second-session duplicate test, all overlong-IRC tests | `test-focused1.log` |
| 2 | **Candidate A** focused: `catalog.test_manual_entry`, `catalog.test_identity_migration` | same settings, `-v 1` | **48 tests OK** (11.154s), exit 0 (proves the #35+#42 merge alone is sound) | `test-candidateA-focused.log` |
| 3 | Restore drill, Candidate B: `daroobank.test_synthetic_restore` | `--settings=daroobank.restore_test_settings`, `DAROOBANK_RESTORE_TESTS=1` | **5 tests OK** (17.230s), exit 0 (uses pgserver PG16 `pg_dump`/`pg_restore`) | `test-restore.log` |
| 4 | Encrypted restore, Candidate B: `test_synthetic_encrypted_restore` + `test_synthetic_restore_guard` | restore settings, `DAROOBANK_ENCRYPTED_RESTORE_TESTS=1` | **11 tests OK** (11.089s), exit 0 | `test-encrypted-restore.log` |
| 5 | Rollback/permission, Candidate B: `test_populated_rollback_drill`, `test_migration_reversibility`, `test_staff_inflight_manual_writes` | synthetic settings, `-v 1` | **17 tests OK** (66.671s), exit 0 | `test-focused2.log` |
| 6 | **Full suite, Candidate B (exact tree `38c05aca…`)** | `python manage.py test --settings=daroobank.synthetic_test_settings -v 1 --noinput` | **2193 tests OK, skipped=10** (1259.720s), **exit 0** | `test-full.log` |

Pre-test CI-shape gates on B also passed (§5–§6): `wait_for_database`, `migrate --noinput`, `check`, `makemigrations --check --dry-run`, `inspect_postgresql_schema` — all exit 0.

Skipped tests: the full run reports `skipped=10` at verbosity 1 (individual names are not emitted at that verbosity and are not claimed here). The opt-in suites among them were then run explicitly with their env gates (rows 3–4 above: 16 tests OK), so the restore/encrypted skips were converted into passes. The remaining skips are the suite's normal env-gated cases.

### 7.2 What the full-suite pass does and does not prove

It proves the exact Candidate B tree (catalog + hist's pricing/clinical/docs content + all pin suites) is internally consistent on PostgreSQL 16 / Python 3.11 / Django 5.2.20 — including every count pin, route/authorization inventory, and the three reconciled files. It does **not** prove the §8 race is handled (no existing test exercises true parallel creation — §8.3), and it does not substitute for the unexecuted suites below.

### 7.3 Unexecuted tests / limitations (explicit)

- **Browser suite** (`daroobank.test_browser`, Chromium via `tests/browser`, CI's `DAROOBANK_BROWSER_TESTS=1` step): **not executed** — no Chromium/node_modules provisioning was available in the sandbox within budget. AI-00 should confirm the GitHub run on the published branch covers it.
- **Compose job** (docker build/up/volume/audit steps in `checks.yml`): **not executed** — no docker in the sandbox.
- **GitHub CI on Candidate B itself:** not yet run at report time; this branch's push triggers the `django` job (including restore drill, encrypted probe, pip-audit, browser steps) — its result must be checked by AI-00 before merge (§9). Local evidence above is a faithful mirror of the `django` job's DB-backed steps, minus browser/compose.
- PostgreSQL minor version delta (16.2 pgserver vs CI `postgres:16` image) and Python patch delta (3.11.2 system vs CI setup-python 3.11.x): noted, no failures attributable to them were observed; no 3.13 result is claimed either way.
- Evidence logs live in the sandbox at `/tmp/ai01-evidence/*.log` (listed in §7.1) and are **not committed**; every command above is reproducible verbatim from a clean checkout of the candidate commit.

## 8. Cross-session IRC race — reproduced on the exact candidate

### 8.1 Mechanism (code-read, then proven)

`create_presentation` (`catalog/manual_entry.py`) runs `blocking_duplicates(cleaned)` — a read of committed rows via `catalog/duplicates.py:find_duplicates` — and only then inserts, inside `@transaction.atomic` at PostgreSQL READ COMMITTED. `ProductPresentation.irc_normalized` is `db_index=True` but **not unique** (deliberately: the flow supports explicit owner-acknowledged duplicates, `acknowledge_duplicates=True`, which legitimately create a second row with the same IRC). Two concurrent transactions can therefore both observe “no duplicate” and both insert; no constraint, lock, or serializable retry intervenes. (`update_presentation` locks the existing row with `select_for_update`, so same-row edits serialize — the exposure is create-vs-create, and create-vs-import-confirm across different sessions; the per-session import confirm lock does not span sessions.)

### 8.2 Reproduction on Candidate B (disposable DB, production code path)

Script: `/tmp/ai01-evidence/race_repro.py` (run against Candidate B code with a synthetic owner holding view/add/change; per-trial unique IRC; cleanup by raw SQL on the disposable DB only, since revisions are PROTECT-FK'd). Two trial shapes, 31 trials each:

- **Type A (deterministic interleaving):** `blocking_duplicates` wrapped so both threads complete the real check (both see no duplicate) before a barrier releases either to insert. Result: **31/31 trials created 2 rows + 2 revisions for the same normalized IRC** (`rows_with_irc=2` every trial).
- **Type B (uninstrumented):** barrier immediately before `create_presentation`, no patching of application code. Result: **31/31 trials created 2 rows + 2 revisions.**
- **Sequential control:** second create after the first commits correctly raises `DuplicateAcknowledgementRequired` (1 row) — the sequential guard works; only the concurrent interleaving defeats it.

This independently confirms AI-02's previously reported **31/31** figure, on the reconciled tree, in both instrumented and uninstrumented form. Full trial log: `/tmp/ai01-evidence/race-repro.log` (exit 0).

### 8.3 Why existing tests don't catch it

`test_second_session_importing_the_same_irc_reports_a_duplicate` (§4.2) is **sequential** (first session fully commits before the second starts) and passes. The mock-based duplicate-lands-during-import test simulates the interleaving at the import-row level, where `create_presentation`'s own re-check then catches it. Neither exercises two truly concurrent `create_presentation` transactions — hence a green suite coexists with a reproducible race. No test was added for this in the candidate (per instructions: no constraint/lock/permission change without an owner decision).

### 8.4 Operational restriction and available remedies (owner decision required — §9)

- **Interim restriction (no code change):** manual-entry creation must be single-writer — one active operator/session creating records at a time (which matches today's debug-only, owner-operated posture in the guide). Under that restriction the sequential guard is sound.
- **Remedy options for the owner to choose:** (a) PostgreSQL advisory transaction lock keyed by normalized IRC spanning check+insert in create (and IRC-changing update) — preserves acknowledged-duplicate semantics; (b) SERIALIZABLE isolation with a retry loop around check+insert; (c) a partial unique constraint on `irc_normalized` — **would break the acknowledged-duplicate flow** and any legitimate shared-IRC packages, so it implies a product decision, not just a migration; (d) accept-and-monitor (periodic duplicate-IRC report for the owner). This audit recommends (a) as least invasive, but **implements none of them**.

## 9. Owner decisions still required

1. **IRC race remedy** (§8.4 a–d) and whether acknowledged duplicates must remain possible; until decided, the single-writer restriction stands for any environment beyond synthetic/dev.
2. **Permission-model confirmation:** the hist CHANGE gate (§4.1) — add-only staff may create drafts but not verified/published records. Confirm this is the intended permanent model (it narrows #40/#41/#42 behavior).
3. **Landing composition:** Candidate B carries hist's non-catalog content verbatim (PR #33 docs, pricing publication-gate commits `bbddc41`/`5f4cd24`, route/authorization recounts, manual templates). Confirm it lands together, or direct AI-00 to land Candidate A + the three §4 resolutions instead (A alone lacks the CHANGE gate).
4. **Merge sequencing:** do not merge #40/#41/#42 standalone (CI red at their heads, §2.3). Recommended: land via this candidate branch (its DAG already contains #34 and the full #40⊂#41⊂#42⊂#35 chain in order), then close #34/#35/#40/#41/#42 as superseded-by-candidate — subject to AI-00/owner process. No owner approval is claimed anywhere in this report.
5. **Production activation** of the manual-entry surface remains gated by the repository's existing release conditions (debug-only portal, MFA decision, deployment readiness — per the guide section both sides share); this audit neither grants nor evaluates those beyond noting the race interacts with any future multi-operator enablement.

## 10. Handoff for AI-00 (concise)

- **Candidate:** branch `arena/c0126a95-daroobank-com`, commit **`0d5be257cebd2bdee3e5a82df56a828ee2e2efe5`**, tree **`38c05acaa5820605bbbfff69b1d9db60b1f9eb66`** (this report is committed on top of it). Sub-candidate A: commit `3bf690bfcba522d78fd546fc22e2fd2c31c77239`, tree `125acf13571d06f2d1002dab716a8a872046d3ca` (= independently reproduced virtual merge-tree of #35+#42).
- **DAG in one line:** `main ba774e8` → #40 `6dc171d` → #41 `93de190` → #42 `d66efef`; #35 `11149f7` already contains #40/#41 and adds 0010 + Django 5.2.20; B = merge(A = #35+#42, hist `504e72e` which already contains #34 `03e37ed`). Never re-apply #41 on top of #42 — it is contained.
- **Evidence headline:** full suite **2193 OK (skipped=10), exit 0** on B; focused catalog/migration 72 OK on B / 48 OK on A; restore 5 + encrypted 11 OK; rollback drill/reversibility/inflight 17 OK; `pip-audit --strict` clean; migrations linear, blobs untouched, populated rollback+re-forward proven by both retained tests.
- **Blocker to production-safety (not to integration):** cross-session IRC create race, **31/31 + 31/31 reproduced** (§8). Keep single-writer operation until the owner picks a remedy (§9.1).
- **Before merging:** confirm GitHub CI on this branch is green incl. browser + compose jobs (unexecuted locally, §7.3); confirm §9.2–9.3 decisions; then land B (or A+resolutions per §9.3) and close the stacked PRs per owner process. Do not cherry-pick `d66efef` onto #40/#41-era trees expecting green standalone CI.
- **Manifest:** `git diff ba774e8…0d5be25` (83 files, +2936/−498 vs `main`) SHA-256 `7d9ced0c4b69d541d094d989cde2ae1fc302de5971baf96b21911a6807479886`; resolution-only diff (A→B, the 3 catalog files vs A: +5/+12/+12 lines; full A→B diff incl. hist content 44 files) — 3-file diff SHA-256 `5dc3ce862e0df98a97dc132bed1e94536ae8940e935a28663d044faae1a94dac`.

## 11. Limitations and unexecuted items (consolidated)

- Browser (Chromium) suite and compose/docker job unexecuted in-sandbox (§7.3); GitHub CI on the candidate is the required substitute.
- Standalone-cause of #40/#41/#42 CI failures not diagnosed (status recorded only).
- Race reproduction used synthetic data/owner on a disposable DB; Type A is a deterministic-interleaving proof, Type B is uninstrumented — both 31/31. No production data was touched; no `.env`/secret values were read or exposed (DB credentials were synthetic loopback-only).
- Sandbox PostgreSQL was pgserver-bundled 16.2; CI uses the `postgres:16` image — minor-version delta noted in §7.
- This audit makes **no** clinical, pricing, source-intelligence, or deployment-readiness judgment; hist's versions of those areas were carried byte-identically and only exercised through the existing suite.

---

*End of report. Verdict restated: **CONDITIONALLY READY FOR INTEGRATION** — mechanically clean and loss-free on the exact candidate tree; **not** production-safe for unrestricted concurrent manual entry while the §8 race remains without an owner-chosen remedy or the single-writer restriction.*
