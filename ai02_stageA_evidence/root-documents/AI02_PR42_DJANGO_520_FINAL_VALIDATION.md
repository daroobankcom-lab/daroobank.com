# AI-02 — PR #42 Final Validation on Django 5.2.20

Disposable-worktree, disposable-database validation of the manual medicine catalog stack
(PR #40 + PR #41 + PR #42) against the canonical Django 5.2.20 dependency state from PR #34.

**This report certifies PR #42 only. It is not a Stage-A certification.** No integrated
Stage-A SHA exists, and PR #36, #37, #38 and #39 are outside this validation (see §13).

| | |
|---|---|
| Repository | `daroobankcom-lab/daroobank.com` |
| Tested commit (PR #42 head) | `d66efef006666049fd9611c919a155f65b202ee2` |
| Head moved during validation? | No — refreshed before and after; unchanged |
| PR #42 state | OPEN, MERGEABLE, base `arena/327f0a81-daroobank-com` |
| Validation date | 2026-12-25 |
| Python | 3.11.2 |
| Django | **5.2.20** (`(5, 2, 20, 'final', 0)`), installed from PR #34's lock with `--require-hashes` |
| PostgreSQL | 16.2 (server and `pg_dump`/`pg_restore` both 16.2) |
| Verdict | **READY FOR INTEGRATION**, with the two conditions in §12 and owner decision B in §11 outstanding |

---

## 1. What was validated

The exact PR #42 tree, in an isolated disposable worktree (`/tmp/ai02/pr42`, detached at
`d66efef`) and a disposable PostgreSQL 16.2 cluster, using a disposable virtual environment
installed from the canonical Django 5.2.20 artifact lock. No repository branch, remote,
lockfile, migration or PR was modified. No existing worktree or stash was deleted.

Scope of PR #42 (inheriting #40 and #41): manual creation and editing, duplicate detection and
explicit acknowledgement, CSV preview/confirmation with atomic batch import, revision history,
Persian form validation, RTL staff UI, `verified_at` behaviour, publication controls,
permission checks with actor recheck, and session-scoped CSV confirmation locks.

## 2. Live refs refreshed

| PR | Head SHA (refreshed) | Expected | Match |
|---|---|---|---|
| #42 | `d66efef006666049fd9611c919a155f65b202ee2` | `d66efef…` | yes |
| #41 | `93de190ff06630ddc5d08d702bf934a33e73ea66` | `93de190…` | yes |
| #40 | `6dc171d6cc0f94f75a1897bf01aa63edc9637eb7` | `6dc171d…` | yes |
| #35 | `11149f788bcf246b1414927642e75fe63195de6e` | `11149f7…` | yes |
| #34 | `03e37edc37037e779313624a4fb27465ca4cd105` | `03e37ed…` | yes |

PR #42 did not move, so the procedure continued instead of stopping.

## 3. Canonical Django 5.2.20 dependency state

Taken from PR #34's own diff against its merge base — not chosen by hand:

```diff
-Django==5.2.19
+Django==5.2.20
     --hash=sha256:3b06f7a4843dea6bc14e33daf2044a40dc6df8c2105765ea03a29c64b61be0e0
     --hash=sha256:37a2895b4039ad388ffc8fb62603aba497b0c2fe884eb40ead3e8ad7a3ccad57
```

No other pin moves; `--require-hashes` is unchanged. Django 5.2.19 was never installed in the
validation environment, so it cannot have contaminated the results.

| Check | Result |
|---|---|
| `pip install --no-cache-dir --require-hashes -r requirements.txt` | success; both declared hashes verified by pip |
| Installed set | `Django==5.2.20`, `asgiref==3.13.0`, `sqlparse==0.6.1`, `psycopg==3.3.9`, `psycopg-binary==3.3.9`, `typing_extensions==4.16.0` |
| `pip check` | `No broken requirements found.` |
| `python -m tools.verify_runtime_lock` | `Direct runtime pins match the artifact lock.` |
| Negative hash control (CI step equivalent) | incorrect hash **rejected**, exit 1, expected `THESE PACKAGES DO NOT MATCH THE HASHES` marker present |
| Lock integrity | intact: one version line changed, both artifact hashes updated, no reformatting |

## 4. The one substantive finding: which tree was tested, and why it matters

PR #42 is stacked on `arena/327f0a81-daroobank-com` and does **not** contain PR #34. Applying
only PR #34's `requirements.in`/`requirements.txt` to the PR #42 tree therefore produces a tree
whose *code* is final but whose *dependency-pin assertions* still name 5.2.19. Both
configurations were measured so the difference is explicit rather than hidden.

### Configuration A — PR #42 tree + only PR #34's two requirements files (literal reading)

```
Ran 2175 tests in 1221.647s
FAILED (failures=8, skipped=10)
```

All eight failures are the same mechanical cause, and **none is a catalog, manual-entry,
duplicate, CSV, revision, permission or publication defect**:

| Failing test | File | Assertion |
|---|---|---|
| `test_no_backup_control_exists_while_the_plan_says_so` | `daroobank/test_backup_recovery_plan.py` | direct pins list literal |
| `test_both_lock_files_are_fully_hash_pinned` | `daroobank/test_ci_artifact_gate.py` | direct pins list literal |
| `test_the_locks_are_counted_as_measured` | `daroobank/test_ci_supply_chain_plan.py` | direct pins list literal |
| `test_a_dependency_is_a_gated_event_and_configuration_is_counted` | `daroobank/test_mfa_implementation_plan.py` | direct pins list literal |
| `test_no_factor_exists_while_the_plan_says_so` | `daroobank/test_mfa_implementation_plan.py` | direct pins list literal |
| `test_no_new_header_middleware_environment_or_dependency_exists` | `daroobank/test_network_tls_plan.py` | `assertIn('Django==5.2.19', …)` |
| `test_no_key_management_dependency_exists_and_configuration_is_counted` | `daroobank/test_secret_rotation_plan.py` | direct pins list literal |
| `test_no_rotation_control_exists_while_the_plan_says_so` | `daroobank/test_secret_rotation_plan.py` | direct pins list literal |

Every one of those six files is a file PR #34 updates. The failure text is exactly
`['Django==5.2.20', …] != ['Django==5.2.19', …]`.

### Configuration B — PR #42 + the complete PR #34 change (realistic integration shape)

A local `git merge` of `03e37ed` into the disposable PR #42 worktree applied **cleanly** and
touched exactly PR #34's ten files — no conflict, no hand-editing, no version choice:

```
daroobank/test_backup_recovery_plan.py     docs/CI_SUPPLY_CHAIN_PLAN.md
daroobank/test_ci_artifact_gate.py         requirements.in
daroobank/test_ci_supply_chain_plan.py     requirements.txt
daroobank/test_mfa_implementation_plan.py  .github/workflows/checks.yml
daroobank/test_network_tls_plan.py         daroobank/test_secret_rotation_plan.py
```

```
Ran 2175 tests in 1280.420s
OK (skipped=10)
```

Zero failures. **2,175 is the same total previously recorded on this stack**, and the ten skips
are the same opt-in suites (5 synthetic restore drill, 2 encrypted restore, 1 stale-archive
restore replay, 1 Chromium, 1 search benchmark).

Re-running the six affected suites alone on Configuration B gives `Ran 101 tests … OK
(skipped=1)`, confirming the eight failures were wholly the missing assertion updates.

**Conclusion:** the eight Configuration A failures are a merge-order artifact. PR #42 cannot go
green against Django 5.2.20 until PR #34's accompanying assertion updates are present — which
is what merging PR #34 first, or rebasing #42 onto it, achieves.

## 5. Checks, configuration and schema

| Check | Result |
|---|---|
| `manage.py check` | `System check identified no issues (0 silenced).` |
| `makemigrations --check --dry-run` | `No changes detected` |
| Fresh empty-database `migrate --noinput` | all migrations applied, `catalog` ending at `0009_manual_entry` |
| `migrate --check` | clean |
| `manage.py inspect_postgresql_schema` | `status: no_selected_issues`; 40 tables, 375 columns, 67 foreign keys, 0 missing columns, 0 missing foreign keys, 0 missing check constraints, 0 invalid indexes, 0 unvalidated constraints |

The 40 / 375 / 67 figures match the previously recorded schema inspection exactly.

## 6. Restore drills

`pg_dump`/`pg_restore` 16.2, version-matched to the 16.2 server, on `daroobank.restore_test_settings`
with a fresh randomly-named database per run:

| Suite | Result |
|---|---|
| `daroobank.test_synthetic_restore` (dump → new DB → restore → `check`/migrate → ORM graph verify) | `Ran 5 tests … OK` |
| `daroobank.test_synthetic_encrypted_restore` + `daroobank.test_synthetic_restore_guard` | `Ran 11 tests … OK` |

This reproduces PR #34's recorded 5 and 11 exactly. Both drills verify that a failed dump removes
the target it created and that a pre-existing target name is never dropped.

## 7. Browser tests (real Chromium)

Opt-in suite enabled with `DAROOBANK_BROWSER_TESTS=1`, `@sparticuz/chromium` 153 extracted from
the npm artifact (`npm ci` from the checked-in `tests/browser/package-lock.json`):

```
browser checks passed (Chromium 153.0.8010.0, widths 320/390/768/1440)
Ran 1 test in 140.185s
OK
```

The run exercises public and private staff workflows, RTL/Persian rendering, bounded oversized
content, stale-review conflicts and 21-version clinical history in a live server against the
isolated browser database. The many `axe … color-contrast … require manual review` lines are the
suite's informational manual-review notes, not failures; the run ends `OK`.

## 8. Dependency audit

`pip-audit==2.10.1 --strict --vulnerability-service pypi --progress-spinner off`, exactly as CI runs it:

| Target | Result |
|---|---|
| `requirements.txt` (5.2.20) | **No known vulnerabilities found**, exit 0 |
| `requirements-build.txt` | **No known vulnerabilities found**, exit 0 |
| Control: same direct pins with `Django==5.2.19` | **7 known vulnerabilities** in django (CVE-2026-124827, -132092, -115868, -125673, -119642, -127929, -132809), exit 1 |

The control confirms the recorded CI failure mode on `main`-derived branches: with 5.2.19 pinned,
the audit step fails on any branch. **PR #42's current red CI (`django` and `compose` in runs
51767999469 and 51767965231) is this dependency pin, not catalog code** — the same tree is green
once the 5.2.20 state is applied.

## 9. Required behaviours, each measured

An independent probe (outside the repository test suite, on real PostgreSQL) re-measured the
three defects PR #42 claims to fix and the write safeguards. Repo tests were run in parallel as
corroboration; the two agree.

| # | Behaviour | Result | Evidence |
|---|---|---|---|
| 1 | Overlong **normalized IRC** on create | model still rejects the derived column (`ValidationError` on `irc_normalized`); service converts it to a controlled Persian `ManualEntryError`; **0 rows, 0 revisions written** | probe + `test_create_rejects_overlong_normalized_irc_without_writing` |
| 1b | Overlong normalized IRC on update | controlled `ManualEntryError`; stored record byte-identical; history still 1 row | probe + `test_update_rejects_overlong_normalized_irc_without_writing` |
| 1c | Overlong normalized IRC in CSV | row **skipped and reported**, the valid row in the same batch still imports (1 created, 1 skipped); no 500, batch not aborted | probe + `test_csv_import_skips_overlong_normalized_irc_row` |
| 1d | Overlong normalized IRC via staff form | HTTP 200 with the Persian error (`… بیش از ۸۰ نویسه …`), nothing written | probe + `test_overlong_normalized_irc_post_is_a_controlled_form_error` |
| 2 | Overlong **normalized synonym** | 100 raw chars normalize to 300 > 200 → rejected at validation before any write; create leaves 0 rows/0 synonyms, update keeps the prior term list | probe + `test_create_rejects_synonym_whose_normalization_exceeds_its_column`, `test_update_rejects_overlong_normalized_synonym_without_writing` |
| 3 | **Exact IRC priority** inside the 50-candidate scan | 55 earlier name-substring records: pre-#42 single combined query returned 50 candidates and **missed** the exact IRC (defect reproduced); PR #42's two-stage scan returns 50 candidates including it and reports `kind='irc'` | probe + `test_exact_irc_duplicate_is_found_beyond_the_name_candidate_bound` |
| 4 | CSV **preview** writes zero records | preview HTTP 200, `ProductPresentation` count 0 | probe |
| 5 | CSV **confirmation is atomic** | confirmation HTTP 200 creates exactly 1 unpublished record; mid-batch failure rolls back the whole batch | probe + `test_csv_import_rolls_back_all_rows_on_an_unexpected_write_failure` |
| 6 | Duplicates skipped/blocked **without overwriting** | create blocked with `DuplicateAcknowledgementRequired`; CSV row skipped as `kind='irc'`; original row keeps its name, stays unpublished and unverified | probe + `test_second_session_importing_the_same_irc_reports_a_duplicate` |
| 7 | Persian errors and **RTL** | rendered staff pages carry `dir="rtl"` and Persian strings; history labels render `ایجاد — ` / `ویرایش — ` (no English leakage) | probe + `test_detail_history_renders_persian_action_labels`, `test_manual_pages_are_rtl_persian_with_controlled_datetime_errors` |
| 8 | **Revision history immutability** | after an update the `create` row is unchanged (pk, action, changes, reason, editor, timestamp); a direct `save()` on a stored revision raises `ValidationError` | probe + `test_revision_rows_are_immutable_once_written` |
| 9 | **Permission revocation during an in-flight write** | confirm parked at the service recheck, `add_productpresentation` removed, resumed → HTTP 403, 0 records, 0 revisions | `test_import_confirm_rechecks_permission_after_waiting_and_writes_nothing` (full suite) |
| 10 | Publication / verification safeguards | publish without `verified_at` is refused and writes nothing; nothing created by manual entry or CSV is published or verified by default | probe + `test_publish_requires_verified_at` |

Focused corroboration runs:

| Group | Result |
|---|---|
| `catalog` app | `Ran 446 tests … OK (skipped=1)` |
| `catalog.test_manual_entry` + `daroobank.test_staff_inflight_manual_writes` + `daroobank.test_staff_inflight_revocation` + `daroobank.test_populated_rollback_drill` | `Ran 54 tests … OK` |
| The seven PR #42 regression tests | all present, all `ok` |

## 10. Cross-session duplicate creation — re-measured

Two independent database sessions, same normalized IRC, measured directly (not through the test
suite). Every variant was repeated; sequential control in the same harness.

| Case | Method | Result |
|---|---|---|
| A. Deterministic service window | barrier placed after the duplicate check, before either write | **both writes committed: 2 rows, 2 revisions, no error** |
| B. Natural race, unpatched | two threads released simultaneously into `create_presentation`, 20 trials | **20/20 produced two rows** (no attempt produced one) |
| C. Two independent staff sessions confirming the same IRC CSV, 10 trials | separate sessions, session-scoped advisory locks | **10/10 produced two rows**, both confirmations reported success, no skip |
| D. Sequential control | second write 1 ms after the first commits | **correctly blocked** (`DuplicateAcknowledgementRequired`), 1 row |

The schema explains it: `catalog_productpresentation.irc_normalized` carries only two **non-unique**
btree indexes (`…_cab593a9` and its `varchar_pattern_ops` sibling) and the table has **no unique or
exclusion constraint**. `create_presentation` performs `blocking_duplicates()` and then inserts in
the same transaction with no lock, so both sessions observe the pre-write state and both commit.
The existing session-scoped lock only serializes *confirmations of one session*, which is what its
docstring claims; it does not serialize different sessions.

This matches the earlier evidence qualitatively but is **worse in magnitude than previously
recorded**: the truly parallel case is not intermittent here — it reproduced in 31 of 31 trials
across cases A–C. It is unchanged behaviour, not a regression introduced by PR #42, and it is the
subject of owner decision B (§11). No lock, constraint or policy was added: that requires owner
approval.

## 11. Owner decisions — unresolved, deliberately not decided here

### A. Must add-only staff be draft-only, with `change` required for verification and publication?

Unresolved. Current code path: `create_presentation` requires `view` + `add` and does not require
`change`; publication additionally requires a non-`None` `verified_at`, which manual entry never
sets by default, and the CSV importer ignores publication columns in the uploaded file.
Consequences to weigh: requiring `change` for `verified_at`/`published` creates a clean
two-role split (data entry vs. verification) but adds a permission to every current editor;
leaving it as is keeps one permission granting both entry and verification authority.

### B. How should two independent sessions be prevented from creating the same IRC simultaneously?

Unresolved. Measured options and consequences:

| Option | Effect | Consequence / cost |
|---|---|---|
| Global advisory lock around the duplicate check + write | serializes all manual creates and batch imports | removes the window measured in §10 for all writers; throughput becomes single-file for catalog writes; a long CSV batch blocks every other editor; needs a timeout policy for the staff UI |
| Partial unique index on non-empty `irc_normalized` | the database refuses the second row | strongest guarantee, survives any code path; requires a **data audit first** (existing duplicates must be reconciled or the index cannot be built), a migration, and a decided product answer for what the second writer sees (currently a reported skip rather than an error) |
| Documented current behaviour | none | two rows with the same IRC can exist; duplicates remain reportable and never overwrite, but a reviewer must find them manually; acceptable only if stated as a known limitation of a review-only build |

`irc_normalized=''` (blank IRC) must stay outside any partial index, otherwise blank IRCs collide.

### C. Gates before production staff-workspace activation

Unresolved. Requires a named owner, an authorization review, an MFA decision and production
readiness evidence. None of those exists in this repository today: `STAFF_PORTAL_ENABLED` is
`DEBUG`-only, the session guard is documented as a partial mitigation rather than durable
revocation, and there is no MFA factor (the MFA suite asserts one is absent).

## 12. Compatibility with AI-01's `0010_identitypackage_irc_normalized`

**Compatible.** Verified on a dedicated disposable worktree built as PR #42 + PR #35's `models.py`
additions + `0010`:

| Check | Result |
|---|---|
| `catalog` migrations 0001–0009 byte-identical between `d66efef` and `11149f78` | 9/9 `IDENTICAL` |
| PR #42 tree migrates from empty, ending at `0009_manual_entry` | OK |
| AI-01's `0010` applied on top | `Applying catalog.0010_identitypackage_irc_normalized... OK` |
| `makemigrations --check --dry-run` on the combined tree | `No changes detected` |
| PR #35 identity + identity-migration suites | `Ran 25 tests … OK` |
| 0008 → 0010 backfill: `'۰۰۱۲۳'→'00123'`, `'ﬃ'×40 →''` (fail-closed, never truncated), `''→''` | OK |
| 0010 → 0009 populated rollback keeps raw IRC, re-forward restores the copy | OK |

PR #42 adds no migration and changes no model, so it cannot collide with `0010`. The one
asymmetry worth naming: PR #42's synonym normalized-length guard is **not** in PR #35, and PR #35's
`IdentityPackageDraft.save()` overlong-IRC guard is **not** in PR #42 — they are disjoint, additive
changes, so whichever merges second still needs its own copy. `manual_entry.py` is otherwise
identical between the two heads.

## 13. Out of scope — explicitly not certified

- **PR #36** (Windows/Docker local review), **PR #38** (Source Intelligence, issues still open),
  **PR #37** (Clinical, awaiting owner approval), **PR #39** (Pricing, awaiting owner decisions):
  not tested here.
- The **2,237-test result on Django 5.2.20 belongs to PR #37** and is not attributed to PR #42 here.
- **No Stage-A SHA is certified.** A green PR #42 on 5.2.20 is one input to Stage-A, not Stage-A.

## 14. Findings summary

| ID | Severity | Finding | Disposition |
|---|---|---|---|
| F1 | Informational | PR #42 does not include PR #34; the literal PR42+requirements combination fails 8 dependency-pin assertion tests. | Merge/land PR #34 with or before #42; no code change needed in #42. |
| F2 | Informational | PR #42's CI is red because the branch pins 5.2.19, whose 7 advisories fail `pip-audit --strict`. | Clears with the 5.2.20 dependency state; audit verified clean. |
| F3 | Known limitation, owner-gated | Two independent sessions can create the same IRC simultaneously; reproduced 31/31 trials, sequential case correctly blocked. | Owner decision B; no unilateral change made. |
| F4 | Note | `PresentationSynonym.term_normalized` guard exists only in PR #42; `IdentityPackageDraft.irc_normalized` guard exists only in PR #35. | Additive and disjoint; both needed after either merge order. |

No **critical defect** was found in the manual catalog implementation, so no new feature work and
no unsolicited fix was performed.

## 15. Verdict

**READY FOR INTEGRATION** for PR #42 — subject to two conditions:

1. PR #34's Django 5.2.20 change must land with or before it (configuration B). Without it the
   branch is internally inconsistent and 8 dependency-pin assertions fail.
2. Owner decision B must be recorded as an accepted limitation or resolved before any build where
   two staff sessions can write concurrently; §10 quantifies the exposure.

Not READY would apply if a catalog defect had been found — none was: on the properly combined tree
the full 2,175-test suite is green on Django 5.2.20, restores, encrypted restores, the restore
guard and real-Chromium tests all pass, `pip-audit` is clean on both lock files, and every one of
the ten required behaviours was re-measured independently.

**Stage-A remains uncertified.** PR #42 alone does not certify it.

---

## Appendix — reproducibility

Disposable environment used (nothing here is appended to the repository):

```bash
# isolated worktree at the exact head
git worktree add --detach /tmp/ai02/pr42 d66efef006666049fd9611c919a155f65b202ee2
git -C /tmp/ai02/pr42 merge --no-commit --no-ff 03e37edc37037e779313624a4fb27465ca4cd105   # config B

# disposable PostgreSQL 16.2 (PyPI-bundled binaries; no root package install)
initdb -D /tmp/ai02/pgdata -U ai02admin --auth=trust
pg_ctl -D /tmp/ai02/pgdata -o "-p 55432 -k /tmp/ai02/pgrun -c listen_addresses=127.0.0.1" start

# canonical dependency state, hash-verified
python3 -m venv /tmp/ai02/venv
/tmp/ai02/venv/bin/pip install --no-cache-dir --require-hashes -r requirements.txt

# checks
/tmp/ai02/venv/bin/python manage.py check
/tmp/ai02/venv/bin/python manage.py makemigrations --check --dry-run
/tmp/ai02/venv/bin/python manage.py migrate --noinput
/tmp/ai02/venv/bin/python manage.py inspect_postgresql_schema
/tmp/ai02/venv/bin/python -m tools.verify_runtime_lock

# suites
/tmp/ai02/venv/bin/python manage.py test --settings=daroobank.synthetic_test_settings --noinput
DAROOBANK_RESTORE_TESTS=1            … test daroobank.test_synthetic_restore --settings=daroobank.restore_test_settings
DAROOBANK_ENCRYPTED_RESTORE_TESTS=1  … test daroobank.test_synthetic_encrypted_restore daroobank.test_synthetic_restore_guard --settings=daroobank.restore_test_settings
DAROOBANK_BROWSER_TESTS=1            … test daroobank.test_browser --settings=daroobank.browser_test_settings

# audit (CI-equivalent)
pip-audit --strict --vulnerability-service pypi --progress-spinner off -r requirements.txt
```

Independent harnesses used for §9 and §10 were run outside the repository test suite against a
separate disposable database; they patch no application behaviour except the barrier used to
widen the duplicate-check-to-write window in cases A and C of §10.
