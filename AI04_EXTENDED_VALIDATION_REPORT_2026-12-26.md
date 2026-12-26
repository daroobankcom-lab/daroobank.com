# AI-04 extended validation report — 2026-12-26

Status: **INCOMPLETE**, and **not a readiness claim**. The SSRF patch is a **disposable, reconstructed candidate**, not applied to any branch. Nothing has been committed to main, PR #38, PR #36, `arena/review-ai04-20261225`, or any shared branch. No merge, no force push, no PR comment.

## 1. Mission status against the 7,200 s requirement

- Timer T0 = 2026-12-26T09:50:57Z (after a sandbox reset; the reset gap is not counted).
- Active-work total: see §9. The requirement is **not met**: even the wall-clock upper bound (4,335 s) is below 7,200 s. The mission is marked INCOMPLETE.

## 2. Candidate patch (v3)

| Item | Value |
|---|---|
| File | `AI04_multicast_nat64_fix_candidate_v3.diff` (repo root, untracked) |
| SHA-256 | `76a18018e7c956b978d9b3b33d03cc1fa92f24c91b7fecaf1c47ff1be503b6f5` |
| Lines | 305 |
| Scope | `sources/intelligence/fetch.py` and `sources/test_intelligence_lifecycle.py` only |
| Applies cleanly to | `c956d569` (PR #38 head) and `9a998b5` (review) |
| Supersedes | v2 (`19960991…a1e19`). v2 allowed `3fff::1` and `5f00::1`. |

v3 adds three special-use IPv6 blocks that Python 3.11 reports as global: `3fff::/20`, `5f00::/16`, `2001:20::/28`, plus a regression test `test_special_use_ipv6_blocks_python_reports_as_global_are_refused`.

Evidence:
- IPv6 probe (`/tmp/ai04d/ipv6_probe.py`): v3 0 mismatches; v2 2 mismatches.
- Focused `FetchTests` + `SsrfRegressionTests`:
  - PR #38 head + v3: **31/31 OK**.
  - PR #38 head with v3 tests, unpatched code (red proof): **92 failures + 3 errors**, EXIT 1.
  - AI-06 candidate (`c956d569` + v3 + AI-06 docs/scripts): **31/31 OK**.

Scope limits: mocked resolver and connection only. No real outbound requests. The 6to4, NAT64 and SIIT coverage is what the mocked tests cover; it is not an exhaustive audit of every special-use range.

## 3. Four-tree validation (separate trees, separate databases)

| Tree | Ref | Result | Meaning |
|---|---|---|---|
| A. PR #38 head, unpatched | `c956d569` | `Ran 2212 … OK (skipped=10)` EXIT 0 | Clean on its own tests. This is NOT the 111-failure tree. |
| B. PR #38 head + v3 | `c956d569` + v3 | `Ran 2232 … OK (skipped=10)` EXIT 0 | Patch adds 20 tests; all pass. |
| C. Review branch, unpatched (baseline) | `9a998b5` | `Ran 2246 … FAILED (failures=111, skipped=10)` EXIT 1 | Reproduces the recorded 111 baseline. **111 is an entry count; 105 unique test IDs** (3 IDs are listed twice in the log). |
| D. Review branch + v3 | `9a998b5` + v3 | `Ran 2266 … FAILED (failures=111, skipped=10)` EXIT 1 | The failing ID set is **identical** to tree C (105 unique IDs, `cmp` equal). The patch adds 20 passing tests and fixes none of the 111. No SSRF-named test fails. |
| E. Integration preview | `504e72ee` | `Ran 2164 … OK (skipped=10)` EXIT 0 | Clean on its own tests. It has no Source Intelligence package, so the SSRF tests cannot run there and the patch cannot apply. |
| F. Merged tree T3 (integration + PR #38, resolved) + v3 | `t3_merged` | `Ran 2266 … FAILED (failures=88, skipped=10)` EXIT 1 | **Not a validated integration.** 88 entries = **84 unique IDs** failing. |
| G. AI-06 candidate (PR #38 + v3 + AI-06 docs/scripts), full | `t4` | `Ran 2232 … FAILED (failures=28, skipped=10)` EXIT 1 | **24 unique IDs fail**, all absent from tree B (0 failures). The AI-06 docs/scripts break existing count pins and one document-link test. IDs: `AI04_evidence_2026-12-26/t4_ai06_failing_ids.txt`. Focused SSRF tests 31/31 (§2). |

Reading the table: the integration tree E passes its own tests, but it is not the tree where the SSRF work lives. Tree F (the merge) fails 84 IDs, so E passing does not validate the merge.

Note on tree A vs C: the 111 baseline failures are **not** on the PR #38 head. They are on the review branch `9a998b5`, which contains extra work beyond PR #38. Earlier notes that tied 111 to the PR #38 head were wrong.

## 4. Reconciling the 111 baseline by exact test ID

File: `AI04_111_RECONCILIATION_2026-12-26.csv` (124 rows: 105 baseline IDs and 19 IDs that fail only on the merged tree).

Results for the 105 baseline IDs on the merged tree F:
- **65 still fail** on F.
- **39 pass** on F.
- **1 is absent** from F.

The merged tree F has 84 failing IDs in total = 65 baseline IDs still failing + **19 new** IDs that pass on the review baseline (or are not in it) and fail on F.

**Important: "pass on F" is NOT "resolved".** The merged tree's numeric pins were resolved to PR #38 values as PROVISIONAL choices (§5), so those 39 passes depend on an unreviewed pin choice. None of the 105 baseline IDs has been fixed by the patch. The v3 patch adds no fix for any of them. No assertion was weakened in this work, but the test files in tree F differ from `c956d569` in 33 files, and this has not been audited hunk by hunk. Those 33 include integration-side changes as well as resolver changes.

The 19 new failures on F are count pins that do not match the merged code, for example `78 != 74` (template count), `65 != 58` (resolver routes), `1820 != 1624` (closed-header responses), and `7 != 6` (method groups). These are the unresolved numeric conflicts, not SSRF failures.

Failure categories (by test module, merged tree F, 84 IDs):
- Count/pin tests in `daroobank/test_*_plan.py`, `test_staff_*` and `test_*_inventory`: the large majority. These are measured-tree pins that change with every route or table change.
- Migration and rollback tests (`test_migration_reversibility`, `test_populated_rollback_drill`, `test_database_migration_plan`): pinned to the review-branch migration and table inventory.
- Documentation-text tests (for example `test_api_permissions_plan` asserting a quoted sentence): the resolved docs no longer match the pinned sentence.

No failure was reproduced as a real security regression of the SSRF code. The SSRF tests pass on every tree that contains the fetch module.

## 4a. AI-06 candidate: 24 new failing IDs (tree G)

Tree G = PR #38 head + v3 + the AI-06 docs and scripts (`docs/LOCAL_REVIEW.md`, `scripts/windows/*`, `check_stack.sh`). Tree B (same without AI-06) has 0 failures, so all 24 unique IDs in tree G are attributable to the AI-06 additions.

They are not caught by name. They fail on count and tree pins: `814 != 810` (tracked files vs connection suite `TREE_FILE_COUNT + 3`), `288 != 287` and `90 != 89` (document counts), `82 != 81` (retention-word count), `Lists differ: ['docs/LOCAL_REVIEW.md'] != []`, and `a link points at a file that does not exist` (`test_document_links`). IDs: `AI04_evidence_2026-12-26/t4_ai06_failing_ids.txt`.

Consequence: the AI-06 Windows/Docker follow-ups are NOT validated on their own, and including them would require updating those pins. That update is an owner-approved change, not something this work did.

## 5. Merge reconciliation (46 paths / 207 hunks)

- Reproduced with `git merge-tree --write-tree 504e72ee c956d569`: **46 paths**.
- Hunks reproduced by `/tmp/ai04d/hunks.py`: **207 hunks** (160 numeric, 47 textual, 23 files).
- Per-hunk classification: `/tmp/ai04d/out_hunks207.csv` (copy under the evidence folder). Counts: 160 PROVISIONAL-recount-required, 20 PROVISIONAL-docs-deferred, 13 PROVISIONAL, 14 resolved-by-rule (to be verified by the test run).
- The resolver was keyed per block. The first two attempts (`resolve_t3.py`, a path-wide rule, and an early version that doubled brackets) are superseded and were not used for the results.
- Numeric pins were **not** globally substituted. Each block was resolved from its own side, and every numeric choice is PROVISIONAL until a recount on the merged tree. The recount was not done in this session.

Result: the merged tree compiles and has no conflict markers, but it does **not** pass its own pins (84 failing IDs).

## 6. Migration evidence (merged tree F)

See `AI04_evidence_2026-12-26/MIGRATION_EVIDENCE_T3_MERGED_2026-12-26.md`.

- `makemigrations --check`: clean.
- Forward migrate, reverse `sources 0001`, re-forward: all rc=0.
- Reversing `sources.0002_source_intelligence` drops 8 tables (48 to 40). Re-forward restores the schema, **not the data**.
- The "21 vs 20 project migrations" count conflict remains PROVISIONAL and is not settled here.

## 7. `recheck_actor` audit (30 sites, 7 locked)

Tool: `/tmp/ai04d/audit_ast.py`. Output: `/tmp/ai04d/audit_pr38.json`, `audit_t3.json`, `audit_review.json`.

- **PR #38 head `c956d569`: 25 non-test sites, 7 with `lock=True`.** This matches the project's own pin in `daroobank/test_api_permissions_plan.py` (`assertEqual(len(recheck_sites), 25)` and `assertEqual(…lock…, 7)`).
- **Merged tree F and review `9a998b5`: 30 sites, 7 with `lock=True`.** The "30 sites" in the documentation counts the review or merged tree, not the PR #38 head.
- The locked sites on the PR #38 head are `checks.py:118`, `checks.py:483`, `findings.py:38`, `registry.py:130`, `registry.py:146`, `registry.py:198`, `services.py:113`.
- The earlier "7 locked by lock-before-recheck" count was a different metric (`select_for_update` appearing earlier in the function). That metric gives 7 on the PR #38 head and 8 on the merged tree. It is not the same as the project's `lock=True` definition.
- The 18 unlocked sites on the PR #38 head include `create_*`, `revise_*`, `register_source`, `configure_source`, `decide_authorization`, `start_check`, `decide_held`, `review_finding`.

Documentation correction (suggestion only; **no docs were changed**): the documentation's "30 sites" should state which tree it measures. On PR #38 head it is 25.

## 8. Write-surface audit (Source Intelligence package, PR #38 head)

- The AST scan found 32 write-like calls in `sources/intelligence/*` and `sources/services.py`, plus 95 non-test write-like calls across the project.
- **Append-only enforcement.** `AppendOnlyRecord` covers `SourceAuthorization`, `SourceFinding`, `SourceFindingReview`, and `SourceRegistryChange`. It blocks instance `save()` on existing rows and `delete()`. It does **not** block `QuerySet.update`, `bulk_update`, `delete` or raw SQL. The AST scan found **no queryset update or delete against these four models**. Queryset writes in the package target `SourceCheck` (`checks.py:339` update), `SourceCheckRow` (`checks.py:68`, `:141`, `:341` deletes), and `ExternalRecord` (`checks.py:451` `bulk_update`, `:454` update, `:474` `bulk_update`), none of which is append-only. The AST scan does not prove the absence of raw SQL writes.
- **Retention and deletion.** Staged check rows are deleted after an applied or superseded check (`checks.py:68`, `:341`), by design ("staging is not evidence"). `ExternalRecord` is mutable current state. Governance tests fail on the merged tree because no retention period is stated. This is an owner decision (§ register).
- **Views.** Six POST views in `staff_views.py` (`register`, `configure`, `authorize`, `run_check`, `decide_check`, `review`) reach a service that calls `recheck_actor`. `authorize` also has a dict-merge `initial.update(...)` that is not a database write (false positive).

## 9. Active time (from worklog)

- T0 = 2026-12-26T09:50:57Z. Last worklog entry = 2026-12-26T11:02:58Z (`wall_elapsed` 4,321 s). Final time when this report was finalised = 11:03:12Z (about 4,335 s since T0).
- Upper bound: even if every second since T0 counted as active work, the total is 4,335 s, below the 7,200 s requirement. The session is **INCOMPLETE** on that requirement regardless of how idle time is treated.
- A large share of that interval was waiting on full-suite runs (about 37 min for the review-branch baseline alone). That waiting is not counted as active work.
- Restart note: a sandbox reset occurred before this session. The reset gap is not counted.
- Worklog copy: `AI04_evidence_2026-12-26/worklog_extended_2026-12-26.log`. Lane summary: `AI04_evidence_2026-12-26/LANE_RESULTS_2026-12-26.txt`.

## 10. Not claimed

- No Stage A certification, no production readiness, no integration recommendation.
- The SSRF patch is not applied to any branch. It is a candidate to be reviewed.
- The 111 baseline failures are not resolved. The 84 failing IDs on the merged tree are not resolved.
- Source Intelligence stays excluded from Stage A until the patch is published, reviewed, and validated on the integrated tree.
