# AI-03 — Test results and UTC work log (PR #37)

- Exact head: `82b5805e1008b8dfff142ae05d604926fcf2fa8b`. Base: `main` `ba774e87449e376fcf750c3feff8345403fa6edc`.
- All timestamps are UTC (`date -u`), taken from the command transcript and the log files.
- Logs are under `/home/user/ai03/`. Copies of the key logs are in `ai03_evidence/` (untracked, not committed).

## 1. Timing (honest accounting)

| Item | Value |
|---|---|
| Clock start (mission) | 2026-12-25 18:14:00Z |
| First audit command (worktree created) | 18:15:07Z |
| Last audit command logged in this report | 19:25:37Z (C6 overlap test and audit update) |
| Finish (report written and PR comment posted, comment 8074550833) | 19:26:07Z |
| Wall-clock duration, start → finish | 4327 s (1 h 12 min 07 s) |
| Verified active work (sum of timed commands and test runs, from timestamps) | not separately measured; wall-clock 4327 s (1 h 12 min 07 s) is the auditable figure. Waits were on live test runs, not sleeps. |
| Required minimum | 7,200 s (2 h 00 min) |
| Shortfall to 7,200 s | 2873 s |
| **Minimum met?** | **NO.** The actual duration is reported above. It was not padded, idled or inflated. |

Idle time between commands is not counted as active work. The two full synthetic suites ran in the background for about 10 minutes; that is counted only up to the time I was waiting on their output. No sleeping was used.

Consequence: the mission's time requirement is not met. The audit is reported as completed to the extent recorded here. It is not declared complete under the time requirement.

## 2. Timeline (UTC)

Later entries (19:00–19:25Z) are in `worklog.md` and in the timeline below.


| Time | Action | Result / log |
|---|---|---|
| 18:14:00 | Mission clock start | — |
| 18:15:07 | `git worktree add --detach /home/user/ai03/wt-pr37 82b5805e…` | clean |
| 18:15:17 | `initdb` on `/home/user/ai03/pgdata`, PostgreSQL 16.2, 127.0.0.1:55432 | rc 0 |
| 18:15:25–28 | venv `venv-pr37`, `pip install --require-hashes -r requirements.txt` | rc 0, Django 5.2.19 |
| 18:15:49 | Full suite started (first run, later contaminated, §5.2) | `log_10_CONTAMINATED…` |
| 18:15–18:16 | `verify_runtime_lock`, `check`, `makemigrations --check`, `graph`, fresh `migrate` | rc 0 (`log_01`–`log_05`) |
| 18:16:13–30 | Static read of statements, publications, services, staff views, notices, lineage, tests, URLs | read-only |
| 18:16:46–52 | Scratch mismatch supersession test (F-1) | rc 1, reproduced (`log_20`) |
| 18:17 | `wt-main` at `ba774e8`; `ai03_mig_drill` migrated with main code | rc 0 (`drill_01`) |
| 18:17 | Seed pre-0004 data (main code); canary and column baselines; dumps; `sqlmigrate` | rc 0 |
| 18:18:17 | FORWARD `migrate clinical 0004` (PR code) | rc 0 (`mig_02`) |
| 18:19 | Populate new tables/fields; constraint and visibility probes | rc 0 (`populate_post0004.out`, `verify_populated.out`) |
| 18:19:06–08 | REVERSE `migrate clinical 0003` | rc 0 (`mig_03`) |
| 18:19:14–16 | REAPPLY `migrate clinical 0004` | rc 0 (`mig_04`) |
| 18:19:53 | Restore checks (`dump_1` → new DB; `dump_2` → new DB) | rc 0 |
| 18:20:26 | Concurrency run 1 | rc 1 — harness bug, not a product result |
| 18:20:49–18:21:05 | Concurrency run 2 (C1–C7) | rc 0 (`conc_run2.out`) |
| 18:21:22 | Concurrency run 3 first attempt | rc 1 — duplicate setup, not a product result |
| 18:21:27–34 | Restore `ai03_conc` from `dump_1`; run 3 (C6b, C6c, C8a, C8b, C9) | rc 0 (`conc_run3.out`) |
| 18:22:31 | Public privacy scratch test (first version) | rc 1 — my assumption wrong (`log_40`) |
| 18:23:10 | `npm ci --prefix tests/browser --ignore-scripts` finished | rc 0 (`log_30`) |
| 18:23 | Tamper test corrected (rebuild `search_text`, then fingerprint); re-run | rc 0 (`log_41`); F-5 reproduced |
| 18:23–18:25 | Docs audit: ADR counts, relative-link checker, route/model/permission counts, pins | `docs_links_*.json` rc 0 |
| 18:24:07 | Qualification scratch v1 (10 probes) | rc 1 — my fixtures (`log_50`) |
| 18:25:02 | Qualification scratch v2 (fixtures) | rc 1 — Q06 carve-out, Q06b (`log_51`) |
| 18:25:17 | Qualification scratch v3 | rc 0, 10 OK (`log_52`) |
| 18:25:30 | `git diff --check` (committed range); `compileall -q` | rc 0 and rc 0 (`log_60`) |
| 18:25:47 | `pip-audit` on PR pins; overlay `django==5.2.20` | rc 1 (7 advisories) and rc 0 (`log_62`, `log_63`) |
| 18:26:04 | Restore drill, exact CI command | rc 0, 5 OK (`log_70`) |
| 18:26:23 | Encrypted restore probe, exact CI command | rc 0, 11 OK (`log_71`) |
| 18:26:58 | `venv-520` built outside tree; `pip check` | rc 0 (`log_73`) |
| 18:27:00–18:29:45 | Chromium `daroobank.test_browser` on 5.2.20 overlay | rc 0, 1 OK, 160.8 s (`log_74`) |
| 18:29:54–18:31:58 | Focused clinical, 20 tracked modules, 5.2.19 | rc 0, 269 OK (`log_80`) |
| 18:32:04–18:34:16 | Focused permission/public, 20 modules, 5.2.19 | rc 0, 160 OK, 1 skipped (`log_81`) |
| 18:34 | Full suites (5.2.19 and 5.2.20) show 6 count-pin FAILs | Cause: my untracked scratch files (see §5.2) |
| 18:34:23 / 18:34:44 | Live `gh` refresh of PR #37 head, base, CI (step-level) | head and base unchanged; CI failing on audit steps |
| 18:35 | Scratch files moved out of tree (hashes kept); both suites stopped and kept as CONTAMINATED; clean reruns started | `scratch_sha256_before.txt` |
| 18:35:30 | CLEAN full suite 5.2.19 started, DB `ai03_suite_519b` | `log_10b_full_suite_519_CLEAN.txt` |
| 18:35:31 | CLEAN full suite 5.2.20 overlay started, DB `ai03_suite_520b` | `log_90b_full_suite_520_CLEAN.txt` |
| 18:35–18:37 | Pin-test proof on PR tree and on main (`log_82`, `log_83`, `log_84`) | rc 1 with scratch, rc 0 without, rc 0 on main |
| 18:36–18:38 | Read prior closeout `8073055302` (24,686 chars) in full; live CI step check | `prior_closeout_8073055302.md` |
| 18:37–18:39 | Wrote Owner-decision register, rollback evidence, audit | files written |
| 19:23:40Z | CLEAN full suites finished | 5.2.19 Ran 2237, OK (skip 10) at 18:59:08Z; 5.2.20 Ran 2237, OK (skip 10) at 19:23:40Z |
| 19:23:53Z | Placeholders filled in report and results.json | — |
| 19:00:03–19:23:40 | Clean full suite 5.2.20 overlay rerun, alone (`ai03_suite_520c`, `log_90c`) | Ran 2237, OK (skipped=10), rc 0 |
| 19:24–19:25 | C6 mismatch-vs-approval overlap, 6 trials on `ai03_conc_c6` (`conc/c6_overlap.out`) | approval first 6/6, publish REFUSED 6/6, 0 violations |
| 19:26:30 | Report and PR comment finalised | — |


## 3. Command results (exact tree and overlays)

Exit codes are the shell `$?` after each command. "5.2.19" = PR requirements as committed. "5.2.20 overlay" = same tree with `django==5.2.20` in a separate venv.

### 3.1 Static and dependency gates

| Command | Env | rc | Result | Log |
|---|---|---|---|---|
| `python -m tools.verify_runtime_lock` | 5.2.19 | 0 | ok | `log_01` |
| `manage.py check` | 5.2.19 | 0 | no issues | `log_02` |
| `manage.py makemigrations --check --dry-run` | 5.2.19 | 0 | no changes | `log_03` |
| `graph_check.py` (MigrationLoader) | 5.2.19 | 0 | clinical 0001–0004, no conflicts | `log_05` |
| fresh `manage.py migrate` (`ai03_static_check`) | 5.2.19 | 0 | applied | `log_04` |
| `pip check` | 5.2.19 | 0 | no broken requirements | — |
| `pip check` | 5.2.20 overlay | 0 | no broken requirements | `log_73` |
| `pip-audit -r requirements.txt --no-deps --disable-pip` | 5.2.19 pins | **1** | 7 advisories on django 5.2.19 (fixed 5.2.20) | `log_62`, `pip_audit_pr37.json` |
| `pip-audit -r overlay_django_5220_req.txt --no-deps --disable-pip` | 5.2.20 | **0** | no known vulnerabilities | `log_63`, `pip_audit_overlay_5220.json` |
| `npm ci --prefix tests/browser --ignore-scripts` | — | 0 | installed | `log_30` |
| `npm audit --prefix tests/browser --audit-level=info` | — | 0 | 0 vulnerabilities | `log_72` |
| `compileall -q` (excluding `node_modules`, `.git`) | 5.2.19 tree | 0 | no errors | `log_60` |
| `git diff --check ba774e8 82b5805e…` | — | 0 | no whitespace errors | — |

### 3.2 Test suites

| Suite | Env | rc | Ran / result | Skips and explanation | Log |
|---|---|---|---|---|---|
| Synthetic restore drill (CI command) | 5.2.19 | 0 | 5 OK | none | `log_70` |
| Encrypted restore + restore guard (CI command) | 5.2.19 | 0 | 11 OK | none | `log_71` |
| Chromium `daroobank.test_browser` (CI command) | 5.2.20 overlay | 0 | 1 OK, 160.8 s | none | `log_74` |
| Focused clinical (20 tracked modules) | 5.2.19 | 0 | 269 OK | none | `log_80` |
| Focused permission/public (20 modules) | 5.2.19 | 0 | 160 OK | 1 skipped: `catalog.test_synthetic_search_benchmark` (opt-in, `DAROOBANK_SEARCH_BENCHMARK=1` not set) | `log_81` |
| Count-pin tests (26, scratch removed) | 5.2.19 | 0 | 26 OK | none | `log_84` |
| Count-pin tests (26, same tree, with scratch) | 5.2.19 | 1 | 6 FAIL — scratch files | — | `log_82` |
| Count-pin tests on `main` | main code | 0 | 26 OK | none | `log_83` |
| **Full synthetic suite, CLEAN** | 5.2.19 | 0 | Ran 2237 tests in 1410.0 s, OK | 10 skipped, all env-gated (see below) | `log_10b_full_suite_519_CLEAN.txt` |
| Full synthetic suite, first clean run | 5.2.20 overlay | 1 | Ran 2237 tests in 1410.2 s, FAILED (failures=1), skipped=10 | failure: `test_the_throwaway_database_is_dropped_again`, cross-run collision (see §5.4) | `log_90b_full_suite_520_CLEAN.txt` |
| **Full synthetic suite, clean rerun (alone)** | 5.2.20 overlay | 0 | Ran 2237 tests in 1410.8 s, OK, skipped=10 | 10 skipped, all env-gated | `log_90c_full_suite_520_CLEAN_RERUN.txt` |
| Rerun: `test_the_throwaway_database_is_dropped_again` alone | 5.2.20 overlay | 0 | Ran 1 test, OK | — | `log_91_rerun_throwaway_520_alone.txt` |
| Rerun: `daroobank.test_migration_reversibility` module | 5.2.19 | 0 | Ran 7 tests, OK | — | `log_92_rerun_migration_reversibility_519_alone.txt` |
| Skipped test replay: `StaleArchiveReplayTests` (switch set) | 5.2.19 PR tree | 1 | Ran 1 test, FAIL: `4 != 3` accounts | — | `log_93_stale_archive_replay_519.txt` |
| Same replay on `main` | main (`wt-main`) | 0 | Ran 1 test, OK | — | `log_94_stale_archive_replay_MAIN.txt` |
| Scratch: mismatch supersession (F-1) | 5.2.19 | 1 | S1, S2, S3 show supersession | intended reproduction | `log_20` |
| Scratch: public privacy and lifecycle (initial) | 5.2.19 | 1 | 4 pass, tamper test assumption wrong | corrected | `log_40` |
| Scratch: tamper (corrected) | 5.2.19 | 0 | public serves altered title; staff check False | intended reproduction | `log_41` |
| Scratch: qualification v3 | 5.2.19 | 0 | 10 OK | — | `log_52` |

Prior-session numbers (2,237 OK, 10 skipped, carried forward from the prior closeout) are not presented as new. The clean full-suite rows above are the new numbers.

## 4. Two-session concurrency (PostgreSQL)

Database `ai03_conc` restored from `dump_1_populated_0004.dump` before each run. Harness `conc/conc_tests.py` and `conc/conc_tests2.py`. Each race uses two independent connections. Outcomes come from the printed results. The hard-coded `invariant_ok` in C6 is not used as evidence.

| Race | Outcome | Log |
|---|---|---|
| C1 two approvals | 1 OK, 1 DraftConflict; 1 row | `conc_run2.out` |
| C2 approve vs reject | approve OK, reject DraftConflict | `conc_run2.out` |
| C3 permission revoked during approval wait | PermissionDenied; 0 decisions | `conc_run2.out` |
| C4 qualification withdrawn during approval wait | DraftConflict; 0 decisions | `conc_run2.out` |
| C5 two reaffirmations | 1 OK, 1 DraftConflict | `conc_run2.out` |
| C6 mismatch during approval wait | both committed (state recorded) | `conc_run2.out` |
| C6b mismatch before approval | approval refused | `conc_run3.out` |
| C6c approval → mismatch → publish | publish refused | `conc_run3.out` |
| C7 two publishers | 1 OK, 1 DraftConflict | `conc_run2.out` |
| C8a qualification withdrawn before publish | publish refused | `conc_run3.out` |
| C8b qualification withdrawn during publish wait | DraftConflict; 0 publications | `conc_run3.out` |
| C9 publisher permission revoked during publish wait | PermissionDenied; 0 publications | `conc_run3.out` |

Harness failures that are **not** product results: run 1 (`conc_run1.out`, username mapping) and the first run 3 attempt (duplicate setup). Both fixed; not counted.

## 5. Errors, corrections and contamination (all recorded)

### 5.1 Environment errors (fixed, not product results)

- `apt-get update` permission denied: used pgserver's PostgreSQL 16.2 instead.
- `git diff origin/main...FETCH_HEAD` failed on a shallow fetch: no merge-base-based diff used.
- `gh run view --log-failed` returned EOF: used `gh api .../actions/runs/<id>/jobs`.
- `graph_check.py` import failed: fixed with `PYTHONPATH=$PWD`.
- Restore-drill command first run, `POSTGRES_DB` unset: rc 1. I had unset the variable, which settings requires. Re-run with `POSTGRES_DB=ai03_static_check` (the drill creates its own random DB names). Only the second run counts (`log_70`, `log_71`).
- Qualification scratch fixtures: approval needs a checked citation; my first fixture skipped it. Corrected (`log_51`, `log_52`).
- Tamper test: the first version changed only the title. The corrected version rebuilds `search_text` and then `publication_sha256` (`log_41`).
- `pg_dump --data-only` circular-FK warnings: used the custom-format full dump as the restore artifact.

### 5.2 Contaminated full-suite runs (kept, not used as evidence)

- Full suites on `ai03_suite_519` and `ai03_suite_520b`, started 18:15:49 and 18:34:23, ran while my three untracked scratch modules were under `clinical/`.
- The count-pin tests walk the working tree (`tree_files()` uses `rglob`), so they counted my scratch files. Six count-pin tests failed (`log_10_CONTAMINATED…`, `log_90_CONTAMINATED…`, partial).
- Proof of cause: the same 26 pin tests on the PR tree with the scratch files moved out pass (`log_84`, rc 0). On `main`, they pass (`log_83`, rc 0). With the files, `log_82` rc 1.
- Action: scratch files moved to `/home/user/ai03/scratch_hold/` with hashes recorded (`scratch_sha256_before.txt`, `scratch_sha256_after.txt`). Both suites were stopped and rerun clean. The contaminated logs are kept and labelled.
- The PR tree was not changed. No tracked file was edited.

### 5.3 Skipped tests: what each one is, and whether it ran

The full run skips 10 tests, all gated by an environment switch that the suite does not set:

| Count | Test module | Switch | Run this session? |
|---|---|---|---|
| 5 | `daroobank.test_synthetic_restore` | `DAROOBANK_RESTORE_TESTS=1` | yes, CI command, 5 OK (`log_70`) |
| 2 | `daroobank.test_synthetic_encrypted_restore` | `DAROOBANK_ENCRYPTED_RESTORE_TESTS=1` | yes, CI command, 11 OK with guard (`log_71`) |
| 1 | `daroobank.test_browser` | `DAROOBANK_BROWSER_TESTS=1` | yes, 5.2.20 overlay, 1 OK (`log_74`) |
| 1 | `daroobank.test_backup_recovery_plan.StaleArchiveReplayTests` | `DAROOBANK_RESTORE_TESTS=1` and PostgreSQL client tools | yes, **FAIL on PR** (`log_93`), OK on `main` (`log_94`) |
| 1 | `catalog.test_synthetic_search_benchmark` | `DAROOBANK_SEARCH_BENCHMARK=1` | **no** (opt-in timing benchmark) |

### 5.4 The one failure in the 5.2.20 first clean run (cross-run collision)

- Failing test: `daroobank.test_migration_reversibility.MigrationReversibilityTests.test_the_throwaway_database_is_dropped_again`. Assertion: `['daroobank_migration_probe_4d38d07be281'] != []`.
- The test's `finally` drops its own database (`DROP DATABASE IF EXISTS … WITH (FORCE)`), so the leftover could not be its own. The check, however, lists every database on the cluster with the prefix `daroobank_migration_probe_`. My two full suites shared one cluster and were in lock-step, so the other run's probe database existed at the check.
- Evidence: the rerun alone passes (`log_91`, 1 OK; module `log_92`, 7 OK); at 18:55:59 the cluster had 0 probe databases.
- Classification: **test isolation defect (F-11)**, not a product defect. It was not hidden: the first 5.2.20 result is reported as a failure, then the full 5.2.20 suite was rerun alone (0 in §3.2).

### 5.5 Flaky suites

- The only test failure in the clean runs is §5.4. It is isolation, and it did not recur when run alone.
- The stale-archive replay failure (F-10) is deterministic, not flaky: it reproduces against the PR tree and passes on `main`. Cause: the PR's restore fixture adds a fourth account (`synthetic-qualification-manager`, created through `qualify_reviewer()`), while the replay still pins `accounts: 3`. The PR updated the other pins in the same block and missed this one.

## 6. Distinctions the report depends on

- **Exact PR tree with original requirements:** `82b5805e`, Django 5.2.19 pinned. CI audit on this tree fails.
- **PR application tree with Django 5.2.20 overlay:** same tree, `django==5.2.20` in `venv-520`. No tracked file changed. Chromium and the full clean suite were run on this overlay.
- **Merge with PR #34:** not performed. Prior closeout trial-merge numbers are carried forward only.

## 7. Items not completed

- Full clean suite numbers: §3.2 (5.2.19 complete; 5.2.20 clean rerun 2237 OK, skipped=10, rc 0 (run alone, 19:00:03Z → 19:23:40Z)).
- Stale-archive replay on the PR tree: FAILS (F-10). Not fixed: count pins are measured, not edited.
- Search benchmark (opt-in): not run.
- Chromium on the exact 5.2.19 tree: not run (the overlay was run).
- Merge with #34 and with the integration branch: not performed (outside the read-only scope).
- CI Chromium step: not reproducible here; it is skipped in CI on this head.
- Notices delivery: no such mechanism exists to test.
- Owner decisions: none selected.

## 8. Artifacts

- Deliverables: `AI03_DEEP_CLINICAL_SECURITY_AUDIT.md`, `AI03_CLINICAL_MIGRATION_ROLLBACK_EVIDENCE.md`, `AI03_CLINICAL_OWNER_DECISION_REGISTER.md`, `AI03_CLINICAL_TEST_AND_WORKLOG.md`.
- Machine-readable: `ai03_evidence/results.json`, `ai03_evidence/*.json`.
- Logs: `ai03_evidence/logs/` (copies of the key logs listed above).
- Full raw directory (not in Git): `/home/user/ai03/`.

## 9. Session 3 (2026-12-26 UTC): exact trees, environments and results

Timer: `ai03_evidence/session3/timer_start.json`, start 2026-12-26T00:58:21Z. Minimum 7,200 s, so the earliest point this session may report a complete run is 02:58:21Z. Full timeline: `ai03_evidence/session3/worklog.md`.

### 9.1 Trees and environments (exact)

- PR #37 `82b5805e1008b8dfff142ae05d604926fcf2fa8b`; main `ba774e87449e376fcf750c3feff8345403fa6edc`; PR #34 `03e37edc37037e779313624a4fb27465ca4cd105`.
- Exports (git archive, no `.git`): `/home/user/ai03s3/{pr37,main,pr34}`. Used for suites and probes.
- Clean clones (`git clone --no-hardlinks` from the local repository, `git fetch refs/ai03/*`, detached checkout, clean status): `/home/user/ai03s3/gitclone_pr37` (`82b5805e`, 797 tracked files), `gitclone_pr34` (`03e37edc`, 778), `gitclone_main` (`ba774e8`, 778). Used for the four plan-test modules that need git metadata.
- Venvs: `venv-pr37` (Django 5.2.19), `venv-pr34` (Django 5.2.20), `venv-audit` (pip-audit 2.10.1), `venv-pgserver`; image-equivalent `img-pr37`, `img-pr34`.
- PostgreSQL 16.2, `127.0.0.1:55432`, UTF8. Fresh database per run.

### 9.2 Results

| Run | Tree | Django | Result | Log |
|---|---|---|---|---|
| `clinical` | PR `82b5805e` | 5.2.20 | Ran 284, OK, rc 0 | `logs/clinical_pr37_520.log` |
| Full suite | PR `82b5805e` | 5.2.20 | Ran 2237, errors=54 (git metadata, export), skipped=10, rc 1 | `logs/full_pr37_520.log` |
| Four modules, clone | PR `82b5805e` | 5.2.20 | Ran 213, OK | `logs/plans_clone_pr37_520.log` |
| Full suite | PR `82b5805e` | 5.2.19 | Ran 2237, errors=54 (git metadata, export), skipped=10, rc 1 | `logs/full_pr37_519.log` |
| Four modules, clone | PR `82b5805e` | 5.2.19 | Ran 213, failures=1 (F-12 flaky entropy test) | `logs/plans_clone_pr37_519.log` |
| Full suite | PR #34 `03e37edc` | 5.2.20 | Ran 2130, errors=54 (git metadata, export), skipped=10, rc 1 | `logs/full_pr34_520.log` |
| Four modules, clone | PR #34 `03e37edc` | 5.2.20 | Ran 213, OK | `logs/plans_clone_pr34_520.log` |
| Architecture module, clone | PR `82b5805e` | 5.2.20 and 5.2.19 | Ran 54, OK (both) | `logs/arch_clone_pr37_520.log`, `arch_clone_pr37_519.log` |
| Browser (Chromium) | PR `82b5805e` | 5.2.20 | Ran 1, OK | `logs/browser_pr37_520.log` |
| Restore / encrypted / guard | PR `82b5805e` | 5.2.20 | 5 OK; 11 OK | `logs/restore_pr37_520.log`, `logs/encrypted_pr37_520.log` |
| F-10 stale-archive replay (opt-in) | PR `82b5805e` | 5.2.20 and 5.2.19 | FAIL `4 != 3` (both) | `logs/f10_pr37_520.log`, `f10_pr37_519.log` |
| F-10 stale-archive replay | main `ba774e8` | 5.2.19 | OK | `f10_main_519.log` |
| F-10 fix (disposable copy, pin 3→4) | PR + pin | 5.2.19 | 24 OK | `f10_fix_test_backup_recovery_plan_519.log` |
| F-1 reproducer R1–R3 | PR `82b5805e` | 5.2.20 | FAIL 3/3 | `logs/f1_repro_pr37_s3.log` |
| F-1 reproducer R1–R3 | candidate (disposable) | 5.2.20 | OK 3/3 | `logs/f1_repro_cand_s3.log` |
| F-1 visibility test | PR / candidate | 5.2.20 | OK / FAIL | `logs/f1_pr37_s3.log`, `logs/f1_visible_cand_s3.log` |
| Q09 lifecycle (scratch) | PR `82b5805e` | 5.2.20 | Ran 10, OK; Q09 ACCEPTED | `logs/q09_s3_pr37_520.log` |
| Rollback drill 0004 | PR `82b5805e` | 5.2.20 | rc 0 each step; subset identical | `drill/out/` |
| pip-audit, image-equivalent and full lock | PR / PR #34 | 5.2.19 / 5.2.20 | rc 1 (7 advisories) / rc 0 | `audit/` |

### 9.3 Explained and withdrawn items

- **54 errors in the export full-suite runs.** All are `git ls-files` (exit 128) in four plan-test modules, because `git archive` has no `.git`. The same modules pass in a clean clone. Not product failures.
- **One failure in the 5.2.19 clone run** (`test_a_generated_key_carries_more_bits_than_any_literal_the_tree_accepts`). Flaky: 2.4% per run on PR, 2.6% per run on `main` (measured, 2,000 iterations each). Pre-existing on `main`. Finding F-12.
- **Session-2 "compose not analysed"** is withdrawn: the image-equivalent audit reproduces the same 7 advisories (see audit §3.7).
- **Session-2 "publication keeps 3 of 7 snapshot columns"** is withdrawn: the column diff shows exactly four columns dropped.
- **Session-2 "four restored usernames not confirmed"** is withdrawn: the probe lists them.
- **`H_subset.txt`** from the drill is a traceback (no argument). The valid comparison is the JSON pair.

### 9.4 Not run in session 3

- Chromium on 5.2.19 and on the PR #34 tree (only 5.2.20 on PR #37).
- C1–C9 concurrency suite (only the session-2 C6 rerun, carried forward).
- Load test, search benchmark.
- Live CI re-run (no new run triggered).
- Anything on real data, production databases or external services. None used.

## Session 5 (append-only)

- 2026-12-28T20:43:30Z (epoch 1798490610, elapsed 2512 s): bulk F-2 rehearsal on `daroobank_f2b` (60 publications, 6 withdrawn): pre-reverse dump sha256 5d86121b…; reverse 0004 dropped 5 tables and 4 columns; recovery IDENTICAL on all tables; re-forward left 0004 tables empty. Log `ai03_evidence/session5/logs/f2_rehearsal_bulk.log`.
- Visual check: four public pages on `daroobank_ui5` (4 synthetic publications, 1 withdrawn): screenshots and report in `ai03_evidence/session5/screenshots/`; 404 for withdrawn, 200 for others, no page errors. Findings in `CLINICAL_UI_REVIEW_S5.md` §6.
- Final candidate full suite (cluster 55433, 0268a0c + final patch): 2251 run, FAILED (failures=14, skipped=10). All 14 count-pin assertions in plan test modules, off by one; caused by the added test module. Not behaviour. Log `ai05/logs/s5_final_candidate_full_55433.log`.
- Intermediate candidate suite (pre-R3/Q09): 2245 run, 14 same pin failures. Superseded.
- PR #37 as shipped (Django 5.2.19): 2237 OK, skipped=10. Log `ai05/logs/s5_pr37_shipped_full_519_55434.log`.
- Verdicts corrected in audit §15 and handoff: candidate NOT READY — TECHNICAL DEFECTS FOUND until the pin failures are fixed in a separately labelled patch. The earlier CONDITIONALLY READY wording is withdrawn. Session-5 time: INCOMPLETE.
- Not done: pin-fix patch; full editorial journey browser test; qualified Persian review; OD decisions (none selected).
