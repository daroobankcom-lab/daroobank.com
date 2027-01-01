# AI-03 — Deep clinical security, data-integrity, migration and release audit of PR #37

- **PR:** #37 — Require checked evidence and qualified reviewers for clinical statements
- **Branch / head:** `arena/95be7ba5-daroobank-com` at **`82b5805e1008b8dfff142ae05d604926fcf2fa8b`** (verified live at the start of this audit and again at the end)
- **Base:** `main` at **`ba774e87449e376fcf750c3feff8345403fa6edc`** (unchanged)
- **Session branch:** `arena/18e29e7b-daroobank-com` (at `ba774e8`). Nothing committed or pushed.
- **Audit window (UTC):** start 2026-12-25 18:14:00 (clock start) · finish and duration: `AI03_CLINICAL_TEST_AND_WORKLOG.md` §1
- **Companion files:** `AI03_CLINICAL_MIGRATION_ROLLBACK_EVIDENCE.md`, `AI03_CLINICAL_OWNER_DECISION_REGISTER.md`, `AI03_CLINICAL_TEST_AND_WORKLOG.md`. Raw logs and JSON are in `/home/user/ai03/` (listed in §12).

## 0. Verdict

**NOT READY — TECHNICAL DEFECTS FOUND.**

Reasons, in order of weight:

0. **F-10 (reproduced on the PR tree, opt-in test):** the stale-archive replay fails (`4 != 3` accounts) because a PR fixture adds an account and the pin was not updated. It passes on `main`. Not CI-gated.
1. **F-1 (confirmed by scratch tests):** ADR 0245 §2 says "A recorded mismatch blocks approval, publication and reaffirmation." The code checks only the newest check per citation. A later confirmed check by another qualified reviewer lets approval, publication and reaffirmation succeed. This is a contradiction between the decision record and the implementation, in the safety-critical gate for clinical evidence.
2. **Q09 (confirmed by scratch test, needs owner ruling on intent):** an approval given before a qualification withdrawal becomes publishable again after re-recognition, with no new review.
3. **Live CI is red on `82b5805e`** at the dependency audit (Django 5.2.19 pin, 7 advisories fixed in 5.2.20). This is a known, documented blocker and is handled by PR #34 first (OD-14).

**Stage-A:** PR #37 remains **EXCLUDED** regardless of this verdict. The verdict does not approve the clinical policy, and passing tests are not policy approval. Fourteen owner decisions are open (`AI03_CLINICAL_OWNER_DECISION_REGISTER.md`).

Not claimed: production readiness. Not claimed: that the clinical policy values are right.

## 1. Scope, restrictions and what was not done

- **Done:** read-only inspection of the exact PR tree; new disposable PostgreSQL 16.2 databases only; scratch tests in an untracked worktree (not committed); a populated rollback drill on a new database; two-session concurrency tests; dependency audits; browser tests on the 5.2.20 overlay.
- **Not done:** no merge, retarget, push, rebase, force-push, history rewrite, `reset --hard`, `clean -fd`, worktree or stash deletion; no edits to clinical code, migrations, policy, count pins, `main`, the integration branch or other agents' branches; no edits to remote requirements; no real clinical data; no production or shared database; no external scraping; no selection of owner-decision options.
- **Dependency overlays:** the 5.2.20 overlay venv (`/home/user/ai03/venv-520`) was built outside the repository from the hashed PR requirements plus `django==5.2.20`. No tracked file was changed.
- **Scratch files:** three untracked test modules were written under `clinical/` in the worktree, to reproduce findings. They were removed from the tree during the clean full-suite runs (§9.3) and kept in `/home/user/ai03/scratch_hold/`. They are not part of PR #37.

## 2. Refresh and carried-forward evidence

- **Live refresh (this session):** `gh pr view 37` → OPEN, not draft, `MERGEABLE`, `mergeStateStatus=UNSTABLE`, base `main`, head `82b5805e…`. `gh api .../pulls/37` → base `ba774e8…`, head `82b5805e…`. Head and base unchanged since the prior closeout.
- **Live CI (step-level, re-verified this session):** runs `51675749383` (pull_request) and `51675742912` (push), both on `82b5805e…`, `Development checks`, conclusion `failure`.
  - `django` job: failed at `Audit resolved Python application dependencies`; `setup-node`, `Install browser test dependencies`, `Audit browser test dependencies` and `Run isolated synthetic Chromium tests` were **skipped**.
  - `compose` job: failed at `Audit Python packages installed in development image`; `Check volume survives normal shutdown` skipped.
  - Earlier CI steps that the prior closeout reported as passing (synthetic tests on PostgreSQL, restore drill, encrypted restore) are not re-read at step level here. Those are carried forward from the prior closeout and marked as such.
- **Prior closeout comment `8073055302` (read in full, 24,686 chars):** its local evidence (2,237 OK / 10 skipped on 5.2.19 and 5.2.20; restore 5; encrypted restore 11; Chromium OK; `pip-audit` 7 vs 0) is **carried forward and is not new evidence**. It is cited as such in §10.
- **New in this audit (run this session):** the items listed in the worklog with timestamps and exit codes. Where a number matches the prior closeout, the new run is the one cited.
- **Prior comment `8066810850`** (12:54 UTC) and the earlier AI-00 / count-request comments are unchanged and were not edited.

## 3. Component inventory (exact tree `82b5805e`)

| Component | Files (PR tree) | Role | New vs `main` |
|---|---|---|---|
| Models | `clinical/models.py` | `ClinicalDraft`, `ClinicalDraftReview`, `ClinicalPeriodicReview`, `ClinicalPublication`, `ClinicalPublicationWithdrawal`, `ClinicalReferenceAssertion` (main: 6 models) + `ClinicalStatement`, `ClinicalStatementCitation`, `ClinicalCitationCheck`, `ClinicalReviewerQualification`, `ClinicalReviewNotice` | +5 models (11 total) |
| Migrations | `clinical/migrations/0001`–`0004` | `0004_statement_evidence_and_governance`: 5 CreateModel, 16 AddField, 18 AddConstraint, 1 AddIndex, 0 RunPython/RunSQL | +1 (4 total; main has 3) |
| Services (writes) | `clinical/services.py`, `clinical/statements.py`, `clinical/qualifications.py`, `clinical/publications.py`, `clinical/notices.py`, `clinical/lineage.py`, `clinical/review_inspection.py`, `clinical/evidence.py` | draft create/review/publish/withdraw; statements; citations; checks; qualifications; notices; lineage | new modules and changes |
| Staff views | `clinical/staff_views.py`, `clinical/governance_staff_views.py` | 20 staff routes | +6 routes vs main (14) |
| Public views | `clinical/views.py`; routes in `daroobank/urls.py` | page `clinical/<pk>/`, API `api/v1/clinical/`, `api/v1/clinical/<pk>/`, search via `/search/` | unchanged count (3 public clinical routes) |
| Forms | `clinical/forms.py` | input validation | changed |
| Templates | `templates/clinical_monograph_detail.html`, `templates/clinical_sections.html`, `templates/staff/clinical_*.html` (20 staff templates) | staff and public pages | changed |
| Permissions | `clinical/models.py` `Meta.permissions` | 3 permissions (main: 2); new `manage_clinicalqualification` | +1 |
| Notices command | `clinical/management/commands/record_clinical_review_notices.py` | writes notice rows | new |
| Sources / search | `clinical/evidence.py`, `search` path | search text, source checks | changed |
| ADR / policy / docs | `docs/ARCHITECTURE_DECISIONS/0245-…md`, `docs/CLINICAL_POLICY_DECISIONS.md`, `docs/CLINICAL_CONTENT_STANDARDS.md`, `docs/DATABASE_SCHEMA.md`, `docs/API_DESIGN.md`, `docs/openapi.json`, `README.md` | decisions and specs | changed |
| Tests | `clinical/test_*.py` (20 modules, tracked), `daroobank/test_*.py` (count pins) | see worklog | changed |

Measured counts (`/home/user/ai03/count_routes.py`, `authz_inventory.py`): clinical routes **23 on PR (3 public, 20 staff)** vs **17 on main (3 public, 14 staff)**.

## 4. Authorization inventory

Full table: `authz_inventory_pr37.json`. Summary:

- **Every staff route** in `staff_views.py` and `governance_staff_views.py` is wrapped by `login_required(login_url='staff_login')` and a method restriction (`require_safe`, `require_POST`, or `require_http_methods`). No clinical view is `csrf_exempt` (`grep` over `clinical`, `daroobank`, `catalog`, `staff_security`).
- **Service layer:** every write calls `require_staff(actor, VIEW, <perm…>)` (`services.py:48`): active, staff and object permissions are checked on every call, not just at the view.
- **Permissions used:** `view_clinicaldraft`, `add_clinicaldraft`, `review_clinicaldraft`, `publish_clinicaldraft`, `manage_clinicalqualification`. Qualification changes need `manage_clinicalqualification`.
- **Middleware:** `StaffSessionGuardMiddleware` ends a staff session whose account state changed since login; `CsrfViewMiddleware` active; `PublicReadLimitMiddleware` before the session middleware.
- **Self-review rules (service):** `review_draft` refuses the draft author (`services.py`, `draft.author_id == actor.pk`), refuses evidence contributors (`services.py:248`, `evidence['contributor_ids']`), and on approval re-checks the reviewer's qualification after taking locks (`services.py:257–262`: `hold_entries` locks the approver's and the checkers' qualification entries; `require_qualification` runs after the locks). `hold_entries` is a **lock**, not a refusal. Checker eligibility is refused by `checker_problem` (current qualification of each confirming checker). The DB refuses self-recorded qualifications (`clinical_qual_not_self_recorded`, probe verified).
- **Lineage rule:** `lineage_contributor_ids` (`statements.py:168`) adds earlier writers to `contributor_ids`, but `statement_state` returns early with an empty set when the draft has no typed statements (`statements.py:200`), so the lineage check only applies when the revision carries statements (OD-07, §7.1).

Bypass analysis (route → service → DB):

| Path | Bypass possible? | Evidence |
|---|---|---|
| Direct form POST without CSRF | No; CSRF middleware, no exempt views | static |
| Staff POST by an account without permission | No; `require_staff` in each service | `log` C3, C9 (permission revoked mid-wait → PermissionDenied) |
| Staff account disabled mid-session | No; middleware ends the session | static |
| Author approves own draft | No (`PermissionDenied`) | Q05 |
| Self-recorded qualification | No (service PermissionDenied; DB constraint) | Q04 |
| Statement-less revision approved by earlier writer | **Yes, by documented carve-out** | Q06, ADR 0245 §6 (OD-07) |
| Approve after a mismatch on a citation with a later confirmed check | **Yes — F-1** | `log_20` |
| Plain SQL `UPDATE` of a published row | **Yes — F-3 (stated limit)** | `verify_populated.out` |
| Privileged DB writer recomputes unkeyed fingerprint and edits published text | **Yes — F-5 (stated limit)** | `log_41`, `scratch_public_privacy_results.json` |
| Expired qualification approval publishes | No (refused) | Q02, Q08 |
| Withdrawn qualification approval publishes | No (refused) | Q07 |
| Withdrawn then re-recognized approval publishes | **Yes — Q09 (owner ruling needed)** | `log_52` |

## 5. Data-flow map

```
staff browser ──POST──▶ login_required + method check ──▶ service (require_staff, lock draft)
     │                                                    │ SELECT … FOR UPDATE (draft, latest review,
     │                                                    │   statements, citations, checks)
     │                                                    ▼
     │                                          writes: draft / statement / citation / check /
     │                                          qualification / review / publication / notice
     │                                                    │  one transaction per action
     │                                                    ▼
     │                                          PostgreSQL (CHECK, UNIQUE, FK PROTECT)
     │                                                    │
public browser ─GET─▶ PublicReadLimit ─▶ monograph view ──┘  valid_publication(check_editorial_chain=False)
                                         │                 + frozen_evidence_matches
                                         └──▶ page / api / search (404 if invalid, past grace, withdrawn)
```

- **Transactions:** writes take the draft row lock first, then lock existing statements and citations in primary-key order (`evidence_state` / `statement_state`, `lock=True`). `write_conflict_boundary` maps serialization failures to `DraftConflict`.
- **Concurrency outcomes** (two independent PostgreSQL sessions, `conc/conc_tests.py`, `conc/conc_tests2.py`): see §8.
- **Public read:** serializes only the frozen snapshot. Staff IDs are not serialized (token-leak test: §7.2).
- **Staff read:** `valid_publication(check_editorial_chain=True)` compares the frozen snapshot with the approved draft and the qualification chain.

## 6. Invariant matrix (statement states and gates)

Sources: `clinical/models.py` constraints, `clinical/statements.py` (`publication_problem`, `checker_problem`, `valid_statement`, `statement_state`), `clinical/services.py`. "Enforced by" lists the strongest layer. Test evidence is the worklog ID.

| # | Invariant | Enforced by | Evidence | Result |
|---|---|---|---|---|
| I-1 | Section ∈ 7 valid values | DB `clinical_statement_valid_section` | drill schema | holds |
| I-2 | Gap (`not_assessed`, `unknown`) carries no body | DB `clinical_statement_status_body` | probe REJECTED | holds |
| I-3 | Claim (`incomplete_evidence`, `verified_*`) carries body | DB `clinical_statement_status_body` | probe + drill | holds |
| I-4 | Dosage status ∈ {not_assessed, unknown, verified_finding} | DB `clinical_statement_dosage_status` | probe REJECTED | holds |
| I-5 | Interaction has counterpart; others do not | DB `clinical_statement_counterpart` | probe REJECTED | holds |
| I-6 | Dosage and special population name population | DB `clinical_statement_population` | constraint in migration | holds (not probed separately) |
| I-7 | Statements immutable after save | model `save()` raises | model code | holds in ORM; **bypass via SQL** (F-3 class) |
| I-8 | Statement unique per draft payload | DB `unique_clinical_statement` | constraint | holds |
| I-9 | Recorder of a statement or citation cannot check it | `publication_problem` / `contributor_ids & checker_ids` | Q-series, `log_20` | holds at approval/publish |
| I-10 | Mismatch blocks approval, publication, reaffirmation (ADR §2) | `publication_problem` reads **newest** check only | `log_20` S1–S3 | **VIOLATED — F-1** |
| I-11 | Mismatch recorded before approval refuses approval | `publication_problem` | C6b; overlap trials (6/6 approval-first, 0 violations) | holds |
| I-12 | Mismatch recorded after approval refuses publication | evidence fingerprint + publish gate | C6c; overlap trials (publish REFUSED 6/6) | holds (approval row remains, OD-06) |
| I-13 | Gap with citation refused | `publication_problem` ("ارزیابی‌نشده با ارجاع") | code | holds (not separately probed) |
| I-14 | Interaction "none" requires a supporting verified negative | `publication_problem` | code | holds (not separately probed) |
| I-15 | Check refers to newest statement evidence (no stale check) | `citation_check` uses `expected_check_id` | C-series | holds |
| I-16 | Qualification entry append-only, not self-recorded | DB `clinical_qual_not_self_recorded`, service | Q04 | holds |
| I-17 | Recognized requires expiry; expiry ≤ 730 days | DB `clinical_qual_decision_expiry`; `validate_qualification_inputs` | Q03 | holds |
| I-18 | Expired qualification does not approve | `require_qualification` / `current_qualification` | Q02 (boundary inclusive on last day) | holds |
| I-19 | Withdrawn qualification stops pending approval | `checker_problem` / re-check at publish | Q07, C4, C8b | holds |
| I-20 | Re-recognition does not revive pre-withdrawal approval | **not enforced** | Q09 | **VIOLATED (candidate, OD-05)** |
| I-21 | Author cannot approve own draft | `review_draft` | Q05 | holds |
| I-22 | Earlier writer cannot approve a revision carrying their statement | `lineage_contributor_ids` | Q06b | holds |
| I-23 | Earlier writer cannot approve a statement-less revision | not enforced (ADR §6 carve-out) | Q06 | by design, OD-07 |
| I-24 | Only one approval per draft version | `DraftConflict` on latest review | C1 | holds |
| I-25 | Approval and rejection race: only one recorded | `_lock_latest_review` | C2 | holds |
| I-26 | Two reaffirmations: one recorded | `DraftConflict` | C5 | holds |
| I-27 | Two publishers: one publication | `DraftConflict` | C7 | holds |
| I-28 | Permission revoked during wait: no write | `require_staff` after lock | C3, C9 | holds |
| I-29 | Qualification withdrawn during wait: no write | re-check after lock | C4, C8b | holds |
| I-30 | Published text cannot be altered via app | fingerprint + staff chain check | `log_40`, `log_41` | holds for app; **F-3/F-5 for DB writers** |
| I-31 | Withdrawal hides page, API and search without leaking reason | public read filter | `log_40` | holds |
| I-32 | Content past grace hidden (404) on all public surfaces | `REVIEW_EXPIRY_GRACE_DAYS` filter | `log_40` (due+91 → 404) | holds |
| I-33 | Unpublished draft absent from all public surfaces | public read filter | `log_40` | holds |
| I-34 | Staff identifiers not in public output | serializer | `log_40` token-leak test (0 leaked) | holds |

The hard-coded `invariant_ok` in `conc/conc_tests.py` (C6) is **not used as evidence**. Every result above comes from the printed outcome of the scenario.

## 7. Adversarial tests (fabricated data only)

### 7.1 Qualification and lifecycle (`clinical/test_ai03_scratch_qualification_lifecycle.py`, `log_52`, 10 OK)

| ID | Edge case | Expected (rule) | Actual | Verdict |
|---|---|---|---|---|
| Q01 | Unqualified reviewer approves | refused | REFUSED DraftConflict | pass |
| Q02a | Approval on the last day of qualification | accepted (inclusive) | ACCEPTED | pass |
| Q02b | Approval the day after qualification ends | refused | REFUSED DraftConflict | pass |
| Q03 | 730-day qualification | accepted | ACCEPTED | pass |
| Q03 | 731-day qualification | refused | REFUSED DraftError | pass |
| Q03 | Qualification ending today / withdrawn with a date / dietitian profession | refused | REFUSED DraftError ×3 | pass |
| Q04 | Self-recorded qualification (service and DB) | refused | REFUSED PermissionDenied and IntegrityError | pass |
| Q05 | Author approves own draft | refused | REFUSED PermissionDenied | pass |
| Q06 | Earlier writer approves statement-less revision | ADR §6: carve-out | ACCEPTED | documented carve-out (OD-07) |
| Q06b | Earlier writer approves revision carrying their statement | refused | REFUSED PermissionDenied | pass |
| Q07 | Approver withdrawn before publish | refused | REFUSED DraftConflict | pass |
| Q08 | Approver's entry expires between approval and publish | refused | REFUSED DraftConflict | pass |
| Q09 | Approval before withdrawal, then re-recognition, then publish | refused (intent unknown) | ACCEPTED | **candidate defect (OD-05)** |
| Q10 | Publish with review date 731 vs 730 days | 731 refused, 730 accepted | REFUSED DraftError / ACCEPTED | pass |

Results are in `evidence/scratch_qualification_results.json`. Q09 is listed as a candidate: the ADR does not state whether an earlier approval survives a withdrawal and re-recognition. The owner must rule on that intent.

### 7.2 Public surfaces and privacy (`clinical/test_ai03_scratch_public_privacy.py`, `log_40` and `log_41`)

- **Surfaces:** `/clinical/<pk>/`, `/api/v1/clinical/<pk>/`, `/api/v1/clinical/?q=`, `/search/?q=`.
- **Roles:** anonymous, ordinary authenticated, staff viewer, reviewer, publisher, qualification manager. **The approver role is not a separate account in this test:** approval and publication share the reviewer and publisher permission sets, and the test used the publisher account. An approver-only account was therefore not exercised separately.
- **Token-leak test:** zero internal tokens (staff IDs, check notes) in any role's response; published record 200 for every role.
- **Unpublished draft:** absent from all public surfaces (PASS).
- **Expiry:** due 2027-01-04; visible within grace; 404 on page, API and search after 90 days (PASS).
- **Withdrawal:** 404 on page and API; reason not leaked (PASS).
- **Plain SQL title edit (fingerprint kept):** hidden from public read (PASS). The fingerprint check works.
- **Recomputed unkeyed fingerprint (F-5):** the first run of this test assumed the public path would serve the tampered row and failed (404). Investigation showed the test had changed only the title, while `valid_publication` recomputes `search_text` from the title (`publication_search_text`). The corrected test rebuilds `search_text` and then `publication_sha256` (`log_41`, rc 0). Result: the public API **serves the altered title (HTTP 200)**; the staff chain check returns `valid_publication = False`.

**Threat model for the fingerprint (OD-01):**

| Property | Unkeyed SHA-256 (as shipped) | Keyed HMAC (option) |
|---|---|---|
| Detects accidental edit by app bug or ad hoc SQL that keeps the fingerprint | yes | yes |
| Detects an attacker with direct DB write who edits text and recomputes fingerprint | **no** (reproduced) | yes, if the key is outside the DB |
| Detects an attacker with DB write who can read the key | no | no |
| Restore | fingerprints restore with the data | key must be restored or re-sealed |
| Rotation | not needed | key rotation and re-sealing procedure needed |

Do not claim that the public path blocks a database writer. It does not.

### 7.3 Other adversarial probes

- Notices: `record_review_notices` writes `ClinicalReviewNotice` rows. Nothing sends them (§9.4).
- Expiry and withdrawal reproduction: §7.2.
- Constraint probes: §6 and `drill/verify_populated.out`.

## 8. Concurrency (two independent PostgreSQL sessions)

Database `ai03_conc`, restored from `dump_1_populated_0004.dump` for each run. Harness: `conc/conc_tests.py` (run 2, `conc_run2.out`, rc 0) and `conc/conc_tests2.py` (run 3, `conc_run3.out`, rc 0, after restoring the database). Run 1 failed because of a harness bug (a username mapping), not a product result; run 3's first attempt failed because it re-used setup code (duplicate user), also not a product result.

| Race | Outcome | Verdict |
|---|---|---|
| C1 two reviewers approve same draft | one OK, one DraftConflict; 1 approval row | pass |
| C2 approve vs reject | approve OK, reject DraftConflict; only approval recorded | pass |
| C3 reviewer permission revoked while approval waits | PermissionDenied; 0 decisions | pass |
| C4 qualification withdrawn while approval waits | DraftConflict; 0 decisions | pass |
| C5 two reaffirmations | one OK, one DraftConflict; 1 row | pass |
| C6 mismatch recorded while approval waits | **both committed** (approval OK, mismatch OK) | state recorded; see C6b/C6c |
| C6-overlap (`conc/conc_c6_overlap.py`, DB `ai03_conc_c6`, 6 trials) | approval committed first in 6/6 (lock order), mismatch 13–25 ms later; publish REFUSED 6/6; 0 approval-after-mismatch violations | pass; still no protection against an approval being stored over a mismatch that appears later (OD-06) |
| C6b mismatch before approval | approval REFUSED | pass |
| C6c approval → mismatch → publish | publish REFUSED (evidence image differs) | pass; approval row remains (OD-06) |
| C7 two publishers | one OK, one DraftConflict; 1 publication | pass |
| C8a qualification withdrawn before publish | publish REFUSED | pass |
| C8b qualification withdrawn while publish waits | DraftConflict; 0 publications | pass |
| C9 publisher permission revoked while publish waits | PermissionDenied; 0 publications | pass |

**C6 verdict (explicit):** the approval-plus-mismatch state **is** recorded in the database. The overlap trials show the draft lock serialises the two writes: the approval commits first in every trial, and the mismatch follows 13–25 ms later. No trial stored an approval after a mismatch that already existed, so the lock does not allow an approval to read past a mismatch. Publication is blocked by the publish gate in 6/6 trials, which is the control ADR 0245 relies on. The approval row stays in history and is not marked superseded (OD-06). Verdict: **no publication-level defect in the overlap window; the approval-then-mismatch state is a history-representation issue for the owner.** Caveat: `created_at` is written by Python at insert, not at commit. The ordering is inferred from the insert order under the lock, not from commit timestamps. The earlier C6 row in `conc_run2.out` is from a database that later runs overwrote, so it is not used as ordering evidence.

## 9. Full exact-tree test results

Detailed per-command table: `AI03_CLINICAL_TEST_AND_WORKLOG.md` §3.

Summary:

- Static gates on `82b5805e`: `manage.py check`, `makemigrations --check --dry-run` (no changes), MigrationLoader graph (clinical 0001–0004, no conflicts), fresh `migrate` on a new database, `pip check`, runtime lock verification: all exit 0.
- Restore: `daroobank.test_synthetic_restore` (5 OK), `daroobank.test_synthetic_encrypted_restore` + `test_synthetic_restore_guard` (11 OK), run with the exact CI environment variables and settings. Exit 0.
- Browser: `daroobank.test_browser` on the 5.2.20 overlay, **Chromium**, 1 OK, 160.8 s, exit 0. `npm audit` in `tests/browser`: 0 vulnerabilities. This is **not** CI evidence: CI skips the Chromium step on this head.
- Focused clinical (20 tracked modules, 269 tests): exit 0, all OK.
- Focused permission and public (20 modules, 160 tests): exit 0, 1 skipped (`catalog.test_synthetic_search_benchmark`, opt-in `DAROOBANK_SEARCH_BENCHMARK=1`, not set).
- Full synthetic suite: 5.2.19 clean `Ran 2237, OK (skipped=10)`; 5.2.20 clean rerun: 2237 OK, skipped=10, rc 0 (run alone, 19:00:03Z → 19:23:40Z) (§9.3).
- Skips (10 in each full run) are all env-gated, opt-in tests: 5 restore-drill tests (`DAROOBANK_RESTORE_TESTS`), 2 encrypted-restore tests (`DAROOBANK_ENCRYPTED_RESTORE_TESTS`), 1 Chromium test (`DAROOBANK_BROWSER_TESTS`), 1 stale-archive replay (`DAROOBANK_RESTORE_TESTS` + PostgreSQL client tools), 1 search benchmark (`DAROOBANK_SEARCH_BENCHMARK`). Each was run separately with its switch set: restore 5 OK (`log_70`), encrypted 11 OK (`log_71`), Chromium 1 OK on 5.2.20 (`log_74`), stale-archive replay **FAIL on PR / OK on main** (`log_93`/`log_94`, F-10). The search benchmark was **not run** (opt-in timing benchmark, not a correctness gate).
- `compileall`, `git diff --check` (committed range), `pip-audit`: §9.5.

### 9.1 Django 5.2.19 vs 5.2.20 (distinction)

- **PR exact tree, original requirements** = `requirements.txt` as committed: **Django 5.2.19**, hashed. This is the tree CI audits, and it fails the audit.
- **PR application tree with a Django 5.2.20 overlay** = the same committed tree plus `django==5.2.20` installed in a separate venv (`venv-520`). No tracked file changed. The overlay is what PR #34 introduces.
- **Merge with #34** was **not** performed in this audit. The prior closeout's merged-tree results (2,237 on the #34 merge) are carried forward as prior evidence only.

### 9.2 Dependency audit

| Target | Command | Exit | Result |
|---|---|---|---|
| PR pins (5.2.19) | `pip-audit -r requirements.txt --no-deps --disable-pip` | 1 | **7 advisories** on `django 5.2.19`, fixed in 5.2.20 (`pip_audit_pr37.json`) |
| Overlay (5.2.20) | `pip-audit -r overlay_django_5220_req.txt --no-deps --disable-pip` | 0 | **No known vulnerabilities** (`pip_audit_overlay_5220.json`) |
| Browser deps | `npm audit --prefix tests/browser --audit-level=info` | 0 | 0 vulnerabilities |

Local runs used `--no-deps --disable-pip` against the pinned file, so the results audit the pinned versions only. They are not the CI command (`pip-audit --strict -r requirements.txt`), which is the authoritative check and is red on this head.

### 9.3 Full synthetic suite (clean tree)

- The first full runs were **contaminated** and are kept as evidence only (`log_10_CONTAMINATED_with_scratch_files_partial.txt`, `log_90_CONTAMINATED_with_scratch_files_partial.txt`). My three untracked scratch modules were on disk, and the pin tests count on-disk files (`tree_files()` uses `rglob`). Six count-pin tests failed. Moving the scratch files out and re-running the same 26 pin tests on the PR tree gave rc 0 (`log_84`), and on `main` they also pass (`log_83`). The PR tree is not defective here. The cause was my scratch files.
- Both suites were then rerun **clean** with the scratch files held outside the tree.
  - **5.2.19 (PR exact tree):** `log_10b_full_suite_519_CLEAN.txt`: **`Ran 2237 tests in 1410.023s`, `OK (skipped=10)`, SUITE_RC=0**, 18:35:30Z → 18:59:08Z. Matches the carried-forward 2,237 / 10 figure, now as new evidence.
  - **5.2.20 overlay, first clean run:** `log_90b_full_suite_520_CLEAN.txt`: `Ran 2237 tests in 1410.237s`, `FAILED (failures=1, skipped=10)`, SUITE_RC=1. The single failure is `daroobank.test_migration_reversibility…test_the_throwaway_database_is_dropped_again`, a **cross-run collision**, not a product defect (see (b) below).
  - **5.2.20 overlay, full clean rerun (alone, nothing else running):** `log_90c_full_suite_520_CLEAN_RERUN.txt`: Ran 2237 tests, OK (skipped=10), SUITE_RC=0, 19:00:03Z → 19:23:40Z, 1410.8 s.
- **Re-run of flaky suites:**
  - (a) The failing test was re-run alone on 5.2.20: `Ran 1 test … OK` (`log_91`). The whole `test_migration_reversibility` module on 5.2.19: `Ran 7 tests … OK` (`log_92`).
  - (b) Cause, verified from code: the test's `finally` block drops its own probe database with `DROP DATABASE IF EXISTS … WITH (FORCE)`, so it cannot leave its own database behind. Its check, however, queries **every** database on the cluster with the prefix `daroobank_migration_probe_`. The two concurrent suites shared one cluster, so the other run's probe database was present at the moment of the check. Under concurrent runs the check is not reliable; run serially it passes. (At 18:55:59 the cluster had 0 probe databases.)
- **(c) Stale-archive replay** (one of the 10 skips, run separately with its switch set): `log_93` on the PR tree: **FAIL**, `4 != 3 : the stale archive restored an unexpected accounts count`. The same test on `main`: **OK** (`log_94`). See F-10.
- The pin failures were a scratch-file cause, not flakiness.

### 9.4 Notices

- `record_review_notices` writes `ClinicalReviewNotice` rows (`notices.py:35`) and is run only by the manual command `record_clinical_review_notices`. The staff notices page lists them.
- No `send_mail` / `EmailMessage` call in `clinical/`. No cron, scheduler or deploy job runs the command (`grep` over `.github`, `deploy`, `docker*`).
- **Answer: notices are stored and shown; they are not scheduled and not sent.** Owner decision OD-08.

### 9.5 Other gates

- `compileall -q` over the tree (excluding `node_modules` and `.git`): exit 0 (`log_60_compileall.txt`).
- `git diff --check ba774e8 82b5805e…`: exit 0 (committed range; no whitespace errors).

## 10. Prior-session results carried forward (not new)

- 2,237 tests OK, 10 skipped, on 5.2.19 and on the 5.2.20 overlay (prior closeout §5.2).
- Clinical governance 85 OK; restore drill 5 OK; encrypted restore 11 OK; Chromium smoke OK on 5.2.20 (prior).
- Re-run this session, so now **new evidence**: restore drills (5, 11), Chromium (1, 5.2.20), focused clinical (269), focused permission/public (160), **full synthetic suite on 5.2.19 (2,237, OK, skipped=10)**, and the 5.2.20 full clean rerun (§9.3).

## 11. Documentation and integration audit

### 11.1 ADR 0245 and ADR index

- ADR files: **245 on PR tree** (`docs/ARCHITECTURE_DECISIONS/[0-9]{4}-*.md`), **244 on `main`** (highest 0244). The PR adds exactly one file, 0245. **No duplicate numbers** on either tree.
- `0245-clinical-statement-evidence-and-reviewer-qualification.md` is **added** by the PR (`git diff --name-status`: `A`). `0243` and `0239` and the index `README.md` are modified.
- References to `0245`: **49 files** in the PR tree (`grep -rl 0245`, excluding `.git` and `node_modules`), including the ADR index README, code comments, docs and tests. Relative-link check of all Markdown: **1,499 links checked, 0 broken** on the PR tree (1,482 on main, 0 broken). Anchors checked.

### 11.2 Count pins and line references (measured, not edited)

| Measure | PR tree | main | Note |
|---|---|---|---|
| Clinical models | 11 | 6 | +5 |
| Clinical permissions | 3 | 2 | +1 |
| Clinical migrations | 4 | 3 | +1 (0004) |
| Clinical routes (all) | 23 | 17 | +6 staff routes, 0 public |
| `QUALIFICATION_LINES` (`daroobank/test_data_governance_plan.py:82`) | 180 (measured with the test's own `qualification_lines()` helper, 180 lines, 2 disclaimers) | 30 (pin `:82`, measured 30) | matches the PR body on PR tree; main pin matches main |
| `MAX_REVIEW_HORIZON_DAYS` | 730 | — | matches ADR and policy doc |
| `MAX_QUALIFICATION_DAYS` | 730 | — | matches ADR and policy doc |
| `REVIEW_EXPIRY_GRACE_DAYS` | 90 | — | matches ADR and policy doc |
| `REVIEW_NOTICE_DAYS` | 30 | — | matches ADR and policy doc |
| `MAX_LINEAGE` | 50 | — | matches ADR "up to 50 versions" |
| `MAX_STATEMENTS` / `MAX_CITATIONS_PER_STATEMENT` | 24 / 4 | — | matches ADR §limits |

Six count-pin tests in `daroobank/` failed only when my three untracked scratch files were present, because the pins count on-disk files. Clean, they pass on the PR tree and on main. The pins were measured, not edited.

### 11.3 Conflict classification (documentation and integration)

- **Documentation drift:** none found for the constants above. The ADR says "development-only implementation" and "proposals" for the policy values, consistent with `CLINICAL_POLICY_DECISIONS.md` ("nothing here is approved").
- **Internal inconsistency:** ADR 0245 §2 (mismatch blocks approval, publication and reaffirmation) vs code (latest check only). **Class: decision-record vs implementation conflict, F-1.**
- **Internal wording:** ADR 0245 §6 states a universal lineage rule, then carves out statement-less drafts. **Class: wording, OD-07.**
- **Count-pin fragility:** pins count the working tree, including untracked files. **Class: process, not a PR defect.**
- **Stage-A dependency:** PR #37 pins 5.2.19. **Class: stage order, OD-14.**

## 12. Findings register

| ID | Severity (audit's judgement) | Title | Status |
|---|---|---|---|
| **F-1** | High (safety gate contradicts decision record) | A later confirmed check clears an earlier mismatch; approval, publication and reaffirmation then succeed | Reproduced (`log_20`); defect vs ADR §2. Owner decides the rule (OD-02) |
| **F-2** | High (irreversible data loss on downgrade) | Reverse of 0004 deletes statements, citations, checks, qualifications, notices and snapshot data; reapply restores schema only | Reproduced (drill). Owner decides (OD-04) |
| **F-3** | High (integrity) | Direct SQL `UPDATE` of a published row is accepted; no trigger | Reproduced. Stated limit. Owner decides (OD-03) |
| **F-4** | Medium (candidate defect) | Re-recognition revives a pre-withdrawal approval | Reproduced (Q09). Intent unclear. Owner ruling (OD-05) |
| **F-5** | Medium (stated limit, reproduced) | Unkeyed fingerprint: a DB writer who recomputes it changes the public text | Reproduced (`log_41`). Owner decides keying (OD-01) |
| **F-6** | Low (history representation) | Approval row remains after a later mismatch; publish gate blocks | Verified (C6, C6c). Owner decides (OD-06) |
| **F-7** | High (release gate, documented) | PR pins Django 5.2.19; 7 advisories; live CI red at audit steps | Verified live; fixed by #34 (5.2.20). OD-14 |
| **F-8** | Low (process) | Count pins count untracked files; my scratch files caused 6 false failures | Measured; not a PR defect |
| **F-9** | Low (documentation) | ADR §6 lineage rule wording vs carve-out | Documentation; OD-07 |
| **F-10** | Medium (test pin, not CI-gated) | Stale-archive replay pins `accounts: 3`. The PR's restore fixture now also creates `synthetic-qualification-manager` via `qualify_reviewer()`, so the replay restores 4 accounts. The PR updated the other pins in the same block (tables 38→43, migrations 34→35) but not this one. Passes on `main`. Opt-in; CI does not run it. | Reproduced (`log_93` FAIL, `log_94` OK). Not fixed here: count pins are measured, not edited. |
| **F-11** | Low (test isolation) | Migration-reversibility probe test checks the whole cluster for its prefix; parallel suites on one cluster collide | Reproduced once (5.2.20 run), not on rerun. Run suites serially or on separate clusters |

## 13. Untested items

- Chromium on the **exact PR tree (5.2.19)** was not run; the 5.2.20 overlay was run.
- C6 overlap: the test uses 6 trials with a held lock. It does not prove absence of a race in other interleavings.
- The search benchmark (`DAROOBANK_SEARCH_BENCHMARK=1`) was not run.
- The stale-archive replay **fails** on the PR tree (F-10), so its pinned measurements are not a passing check for this head.
- CI's Chromium step: not reproduced in CI (skipped on the head).
- Merge with PR #34 and merge with the integration branch: not performed.
- `inspect_postgresql_schema` and `verify_runtime_lock` were run for the static gates; the full PostgreSQL `inspect` on the drill DBs was not separately run in this session.
- Public API on a real HTTP server with browser clients under load: not tested.
- Notices delivery: none exists to test.
- Encrypted backup of a populated clinical database: the encrypted restore probe is a synthetic fixture, not a clinical dataset.
- Owner decisions: none selected; no policy tested as approved.
- 12 named edge cases: 10 scratch tests with 14 probes were run. The Q-numbers in §7.1 are the ones run. Any edge case not listed there is untested.

## 14. Verdict restated

**NOT READY — TECHNICAL DEFECTS FOUND.** PR #37 stays **EXCLUDED from Stage-A regardless**. Owner decisions OD-01 to OD-14 are required before any later review. Nothing here approves the clinical policy or production use.

## 15. Artifacts

- Logs: `/home/user/ai03/log_*.txt`, `/home/user/ai03/drill/*`, `/home/user/ai03/conc/conc_run*.out`, `/home/user/ai03/log_41_*`, `/home/user/ai03/log_52_*`.
- JSON: `/home/user/ai03/evidence/scratch_public_privacy_results.json`, `/home/user/ai03/evidence/scratch_qualification_results.json`, `/home/user/ai03/pip_audit_pr37.json`, `/home/user/ai03/pip_audit_overlay_5220.json`, `/home/user/ai03/docs_links_pr37.json`, `/home/user/ai03/docs_links_main.json`, `/home/user/ai03/authz_inventory_pr37.json`.
- Worklog: `/home/user/ai03/worklog.md`.
- Scratch tests (untracked, not committed): `/home/user/ai03/scratch_hold/`.
- C6 overlap: `ai03_evidence/conc_c6_overlap.py`, `ai03_evidence/c6_overlap.out`, `ai03_evidence/c6_overlap_results.json` (DB `ai03_conc_c6`, disposable).
- Full-suite reruns: `ai03_evidence/logs/log_90c_full_suite_520_CLEAN_RERUN.txt` (5.2.20, 2237 OK, skipped=10, rc 0).
