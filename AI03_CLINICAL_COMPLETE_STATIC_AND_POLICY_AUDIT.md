# AI-03 — Complete static and policy audit of PR #37 (ADR 0245)

- **Date (UTC):** Session 2 (2026-12-25): window 21:02:06Z to 22:52:06Z, last recorded step about 21:19Z. **Session 3 (2026-12-26):** run began 00:58:21Z (`ai03_evidence/session3/timer_start.json`). Minimum 7,200 s, so no earlier than 02:58:21Z. Session-3 results are marked **[T3]**, and the session-3 worklog is `ai03_evidence/session3/worklog.md`. Session-2 results are carried forward and marked **[C]**. They are evidence only, not new evidence.
- **Session 4 (2026-12-26, AI-04):** timer start 09:50:47Z (`ai03_evidence/session4/timer_start.json`). The 7,200 s minimum ends no earlier than 11:50:47Z. Session-4 results are marked **[T4]** and are in §14.
- **PR:** #37, `daroobankcom-lab/daroobank.com`, state OPEN, not a draft, base `main`. Exact head SHA `82b5805e1008b8dfff142ae05d604926fcf2fa8b`. PR head branch name: `arena/95be7ba5-daroobank-com`. This audit did not touch that branch.
- **Main:** `ba774e87449e376fcf750c3feff8345403fa6edc`.
- **PR #34 (Django 5.2.20):** OPEN, head `03e37edc37037e779313624a4fb27465ca4cd105`.
- **PR #34 earlier head note:** the PR tree for this audit is `82b5805e`, and that is the only PR SHA audited. The session-3 PR #34 checks were run on `03e37edc`.
- **Working branch for this audit:** `arena/18e29e7b-daroobank-com`, HEAD `ba774e8`. No tracked changes. No commit, push, merge, retarget, or history change.
- **Session-3 environments (exact):** PostgreSQL 16.2 on `127.0.0.1:55432`, UTF8. Git-archive exports `/home/user/ai03s3/pr37` (`82b5805e`), `main` (`ba774e8`), `pr34` (`03e37edc`). Venvs `venv-pr37` (Django 5.2.19), `venv-pr34` (Django 5.2.20), `venv-audit` (pip-audit 2.10.1), image-equivalent `img-pr37` and `img-pr34` (built from `requirements-build.txt`, then `requirements.txt`).

## 0. Verdict

**NOT READY — TECHNICAL DEFECTS FOUND.** Run status: **INCOMPLETE on the 7,200 s minimum** (start 2026-12-26T00:58:21Z; see §13).

Session 5 (2026-12-28, §15): two verdicts. **PR #37 as shipped: NOT READY — TECHNICAL DEFECTS FOUND.** **Candidate (PR #37 + PR #34 + final patch): NOT READY — TECHNICAL DEFECTS FOUND (correction; the final suite has 14 failures, §15.4)** (the final full suite has 14 failures, §15.4; the owner-decision and Persian-review conditions in §15.1 still apply). Neither is production readiness; PR #37 stays excluded; the Clinical module stays off the public site. Session-5 time status: §15.6.

Session 4 run status: **INCOMPLETE on the 7,200 s minimum.** The work stopped at 11:36Z, 6,320 s after the 09:50:47Z start, about 1,000 s short of the earliest end (11:50:47Z). No time was padded. The verdict is the same either way (§14.11).

PR #37 stays **EXCLUDED FROM STAGE-A**. This verdict is not production readiness. It does not authorize real clinical publishing, and it does not approve any policy value.

Why the candidate verdict is not "CONDITIONALLY READY — OWNER DECISIONS REQUIRED": the final full suite is not green (14 failures, inventory pins), and a failing suite is a technical defect that an owner decision cannot close.

1. **F-1 (ADR-vs-code contradiction).** ADR 0245 §2 says "A recorded mismatch blocks approval, publication and reaffirmation." The code reads only the newest check per citation. A later confirmed check by a second qualified reviewer lets approval, publication and reaffirmation succeed after a recorded mismatch. Reproduced on the PR tree in session 3 (fresh database, 3/3 failing, [T3]). The one-line candidate fix passes the reproducer but fails the existing override-visibility test (§4.1, [T3]). Choosing the fix is an owner ruling (OD-02), but the code and ADR still disagree today.
2. **F-10 (failing opt-in test on the PR tree).** The stale-archive replay asserts `accounts == 3`. The PR tree restores `4`, on both Django 5.2.19 and 5.2.20 [T3]. Its fixture calls `qualify_reviewer`, which creates the extra staff account `synthetic-qualification-manager`. The pin was not updated. Main passes.
3. **Dependency pin (PR-level defect).** The PR's Django 5.2.19 pin has 7 known advisories fixed in 5.2.20. Both CI audit jobs fail on `82b5805e`, and the same 7 advisories reproduce locally in session 3 with image-equivalent and full-lock environments [T3]. The 5.2.20 pin (PR #34) has none.

Owner decisions are also outstanding: OD-01 to OD-14 are all OPEN. Q09 (OD-05) reproduces (session 3, fresh database, [T3]). The findings and rules are in §5 and §6.

Session-3 additions that do not change the verdict: the rollback drill was re-run with exact column evidence (§3.2, F-2); the `compose` CI failure is now reproduced and explained (§3.7); a `review`-view `DraftError` path was checked and found unreachable on static analysis (§4.9); and `carry_statements` has no direct authorization but a single guarded caller (§4.10).

## 1. Scope and method

- Static reading of the exact PR tree at `82b5805e` (worktree `/home/user/ai03/wt-pr37`, detached). Main compared at `ba774e8` (`wt-main`). Patch work in `wt-scratch` and `wt-q09`, both at `82b5805e`, both scratch-only. Nothing was committed to main, the PR branch, or any other branch.
- Dynamic checks ran on disposable PostgreSQL 16.2 databases on `127.0.0.1:55432` (UTF8). Only synthetic data was used. No production database, real clinical data, or external scraping was used.
- Evidence logs are in the repo root and in `ai03_evidence/session2_2026-12-25/` (untracked). Log names are cited inline.
- Tags: **[S]** static reading of the exact tree; **[T]** test or probe run in this session (log named); **[C]** carried forward from the earlier 18:14–19:26Z campaign, not new evidence; **[D]** document text only.

## 2. Static review matrix (every category accounted for)

Status: **Done** means read in full for this audit. **Partial** means read to a stated depth, with the gap named. No category is left unaccounted.

| # | Category | Source location(s) | What was checked | Status | Finding ref |
|---|---|---|---|---|---|
| 1 | Models and DB constraints | `clinical/models.py` (7 classes with CheckConstraints and UniqueConstraints, lines 7–514) | Gap/text rules, audience and profession enums, `clinical_qual_not_self_recorded` (`~Q(reviewer=F('recorded_by'))`), unique `(draft, payload_sha256)` keys, `unique_clinical_review_notice`. | Done [S] | F-3 (direct SQL bypass) |
| 2 | Migrations | `clinical/migrations/0002`–`0004`; graph via `/home/user/ai03/graph_check.py` | Leaf `0004`, 4 disk migrations, no conflicts. Reverse of 0004 is destructive. | Done [S][T] | F-2 |
| 3 | Authorization: service layer | `clinical/services.py:48` `require_staff(user, *perms)` and every public service caller (`services.py:169, 226`; `publications.py:545, 668, 704`; `statements.py:449, 473, 503`; `evidence.py:142`; `lineage.py:65`; `qualifications.py:106`) | Every public write service calls `require_staff` with an explicit permission set before any work; `recheck_actor` after the last wait. **Exception:** `carry_statements` (`statements.py:533`) is an internal helper with no `require_staff` of its own (see row 33). Lineage read path: `clinical/lineage.py:65`. Lock-sweep counts (session 3, `require_staff` / `recheck_actor` / `write_conflict_boundary` / `select_for_update`) are in §3.8. | Done [S][T3] | none; row 33 |
| 4 | Authorization: HTTP layer | `clinical/staff_views.py` (`@login_required` + `@require_POST`/`@require_http_methods` at lines 70–606); `clinical/governance_staff_views.py` (62–207) | Every staff write view requires login and the right method. Permissions enforced again in the service. | Done [S] | none |
| 5 | Authorization matrix (summary) | Per action: approve/check/reaffirm need `VIEW+REVIEW` and a current entry; publish/withdraw need `VIEW+PUBLISH`; qualification record needs `VIEW+MANAGE`; add needs `VIEW+ADD`. Self, author, contributor and earlier-lineage exclusions in `publications.py` `record_periodic_review` (704–766) and `publish_draft` (542–606), and in `services.py` `review_draft` (224). | Complete at the action level. Per-field matrix not expanded. | Partial (action level) [S] | OD-07 |
| 6 | Draft services and review | `clinical/services.py` (`create_draft` 167, `review_draft` 224, `_lock_latest_review` 215) | Author refusal, contributor exclusion, `publication_problem` and `checker_problem` before approval. Session 3 traced every helper that `review_draft` reaches for a `DraftError` raise (see row 34). | Done [S][T3] | F-1 (see §4) |
| 7 | Statements, citations, source checks | `clinical/statements.py` `statement_state` (189–248), `publication_problem` (316–366), `checker_problem` (367), `record_citation_check` (500) | Latest check per citation drives all gates. `earlier_mismatch` annotated (line 212) and never gating. | Done [S][T] | **F-1** |
| 8 | Evidence fingerprint and freeze | `clinical/evidence.py` (`evidence_fingerprint` line 44, `evidence_state` line 73); `statements.py` `freeze` (250), `compact` (267) | Fingerprint binds references, statements, citations and latest check outcomes. Unkeyed SHA-256. | Done [S][T] | F-4, OD-01 |
| 9 | Lineage (independence) | `clinical/lineage.py` (read-only inspection, 20 links/page, signed cursors, 1 h max age) and `statements.py` `lineage_contributor_ids` (168–188) | Earlier writers cannot approve, check, publish or reaffirm a revision that carries their statements. Statement-less drafts keep narrower rule. | Done [S][T] | OD-07 |
| 10 | Publication: publish | `clinical/publications.py:542–606` `publish_draft` (qualification checks at 586–594) | Checks approval's qualification is intact and newest entry is current. Does not check continuous validity since approval. | Done [S][T] | **Q09 / OD-05** |
| 11 | Publication: withdrawal | `publications.py:667` `withdraw_publication` | Requires `VIEW+PUBLISH`; reason validated; withdrawal row. | Done [S] | none |
| 12 | Periodic review (reaffirm) | `publications.py:702–766` `record_periodic_review` | Blocks author, publisher, contributors, earlier lineage. Holds qualification. Refuses while `source_mismatch`. | Done [S] | F-1 follows through to reaffirmation |
| 13 | Public read path | `publications.py:784` `shown_to_public`, `792` `get_active_publication_for_public`; `clinical/views.py:115–178` (`monograph_detail`, `monograph_search_api`, `monograph_detail_api`) | No withdrawal, no supersession, valid publication, no corrupt or expired review state; `@require_safe`; no-store and noindex headers. | Done [S][T] (`log_public_privacy_PR_519.txt`) | F-4 |
| 14 | Public search | `catalog/services.py` `search_clinical_publications` (~195–240) | Pre-filter on stored `search_text`, then `valid_publication` re-check. F-4 defeats the re-check when fingerprints are rebuilt. | Done [S][T] | F-4, OD-13 |
| 15 | Notices | `clinical/notices.py`; `clinical/management/commands/record_clinical_review_notices.py` | Operator-run only. No `send_mail` or scheduler in `clinical/` [S]. Selects `next_review_due_on <= today + 30`. | Done [S][T] (`log_notice_counts_PR_519.txt`, 2/2) | OD-08, OD-10 |
| 16 | Qualifications | `clinical/qualifications.py` (`qualification_fingerprint` 24, `is_current` 67, `record_qualification` 103) | Recognition valid through `valid_until` inclusive. Withdrawal needs no active account. Self-record refused in service and DB. | Done [S][T] (`log_52`, carried; Q03/Q10 caps) | OD-11, OD-12 |
| 17 | Forms (validation) | `clinical/forms.py` (255 lines): `DraftForm` 11, `RevisionForm` 53, `ReviewForm` 91, `ReferenceForm` 116, `PublishForm` 149, `PeriodicReviewForm` 191, `WithdrawForm` 233. `clinical/governance_forms.py` (101 lines): `StatementForm` 27, `CitationForm` 54, `CitationCheckForm` 68, `QualificationForm` 80. Shared `RawControlsMixin` and `RawMultilineControlsMixin` in `daroobank/forms.py` (76–100). Service validators: `clinical/services.py` 14–84, `daroobank/validation.py` 20–30, `clinical/publications.py` ~526, `clinical/statements.py` ~96. | Session 3 (structural pass, [T3] by reading): `reference_url` is `forms.URLField` (accepts `http`), and HTTPS is enforced in the service through `valid_private_source_url` (`validation.py` 20–30). `reference_published_on` and `reference_accessed_on` are type-checked only, with no ordering check; no rule for that ordering was found in ADR 0243 or 0245, so it is an observation (§4.9), not a defect. `validate_periodic_review_inputs` (~526): REAFFIRMED due date strictly future and at most 730 days ahead. `validate_statement` (~96): body, counterpart, population and dosage rules. `RevisionForm.clean_interaction_status` is the only blank-status guard. `ReviewForm.reason` minimum 12; `PublishForm.scope_notice` 12–300. `CitationForm` `raw_control_fields` shadowing is fragile but harmless now. | Partial: every form's clean methods and service validators read to structure; line-level validator for every field not read. | none found; observations in §4.9 |
| 18 | Templates and output escaping | `templates/clinical_*.html`, `templates/staff/clinical_*.html` (about 20 files) | Session 3 sweep: CSRF on every POST form; no `safe`, `mark_safe`, `autoescape off` or `format_html`; no inline event handlers and no `<script>` (the `on=` hits were false positives from `action=`; the stricter `\son[a-z]+=` pattern found none); no `target=_blank`; every `reference_url` link carries `rel="noopener noreferrer"`; `href`, `src` and `action` variables listed; public templates render only the public projection. Scheme safety relies on the service-layer HTTPS check. Four staff forms use `action="{{ request.get_full_path }}"` and are recorded for line-level review. | Partial: a grep and attribute sweep, not a line-by-line read of each template. | none found |
| 19 | Staff pages and state labels | `clinical/staff_views.py` (`publication_detail_response` 483); `clinical/views.py` | Staff see whether an altered version is still public. Notes, private reasons and staff identities are not exposed to public routes. | Done [S][T] (`log_public_privacy_PR_519`) | none new |
| 20 | Public privacy | `daroobank/test_public_route_privacy_matrix.py` | Zero internal tokens across roles; withdrawn content 404s without the reason. | Done [T] (`log_public_privacy_PR_519`, 6/6) and [C] | F-4 limitation |
| 21 | OpenAPI schemas | `docs/openapi.json`: `ClinicalMonograph` (23 props, all required), `ClinicalSection`, `ClinicalStatement`, `ClinicalStatementCitation`, `ClinicalCitation`, `ClinicalReference`, `ClinicalSearchPage` (`data`, `meta`) | Field sets match code serializers, zero diff. Static only. | Done [S] | none |
| 22 | ADR 0245 text | `docs/ARCHITECTURE_DECISIONS/0245-clinical-statement-evidence-and-reviewer-qualification.md` (231 lines: Context, Decision 1–10, Rejected, Consequences, Red checks) | Read in full. Each code-level claim in this matrix is traced to a decision or stated limit. | Done [D][S] | F-1 contradicts §2 |
| 23 | Policy memo | `docs/CLINICAL_POLICY_DECISIONS.md` (sections 1–7, Other choices, How to reply) | Read headings, decision questions, "Other choices" and reply template. The rationale paragraphs were not each re-verified. | Partial [D] | OD-08 to OD-13 |
| 24 | Owner decision register | `AI03_CLINICAL_OWNER_DECISION_REGISTER.md` (OD-01 to OD-14) | Read in full. Wording in §6 is reproduced from it. No option selected. | Done [D] | §6 |
| 25 | ADR numbering and doc links | `docs/ARCHITECTURE_DECISIONS/`; `ai03_evidence/docs_linkcheck.py` | ADRs: PR 245 numbered, main 244, no duplicate numbers. Relative links: PR 1499 checked, 0 broken; main 1482, 0 broken. | Done [S][T] | none |
| 26 | Dependencies (pins and audit) | `requirements.txt` (hashed pin `Django==5.2.19`); frozen environments `freeze_519.txt`, `freeze_520.txt` | `pip-audit` on frozen env: 5.2.19 → 7 advisories; 5.2.20 → none. `pip check` both envs rc 0. | Done [T] (`log_62b`, `log_63`, `log_pipcheck_*`) | **F-D (§4)**, OD-14 |
| 27 | Browser dependencies | `tests/browser/package-lock.json` | `npm ci --ignore-scripts` rc 0; `npm audit --omit=dev` 0 vulnerabilities. | Done [T] (`log_npm_ci_browser.txt`, `log_npm_audit_browser.txt`) | none |
| 28 | Concurrency and locks | `clinical/test_concurrency.py`; `conc/conc_c6_overlap.py` | C6 overlap re-run on restored populated dump: 6 trials, `I1_violations 0`, `publish_when_mismatch 0`. The invariant is computed from stored rows. | Done [T] (`conc/c6_overlap_repeat.out`); C1–C9 [C] | none new |
| 29 | Rollback and restore (migration 0004) | `clinical/migrations/0004*`; `daroobank/test_synthetic_restore.py`, `test_synthetic_encrypted_restore.py`, `test_synthetic_restore_guard.py` | Drill §3.2; restore probes on 5.2.19 and 5.2.20. | Done [T] (§3.2, §3.3) | F-2, OD-04 |
| 30 | Stale-archive replay (opt-in) | `daroobank/test_backup_recovery_plan.py` `REPLAY_LIVE_SHAPE` (line 178–181), assertion at 971 | Fails on PR tree with `4 != 3`. | Done [T] (`log_f10_PR_tree_519.txt`) | **F-10** |
| 31 | Threat-model statements | ADR 0245 Consequences; OD-01; OD-03 | Section 7 below. | Done [D][S] | §7 |
| 32 | Search terms and public exposure | `clinical/statements.py` `search_terms` (421) | Interaction counterparts and populations are searchable on public routes. | Done [S] | OD-13 |
| 33 | Carry-forward of statements (authorization) | `clinical/statements.py:533` `carry_statements`; sole caller `clinical/services.py:210` inside `create_draft` | Session 3 (`[S]` + `[T3]` for the caller chain): `carry_statements` has no `require_staff`, `recheck_actor` or `write_conflict_boundary` of its own. Its only caller is `create_draft`, which runs `require_staff` (`services.py:169`), `write_conflict_boundary` (186), and `recheck_actor` (204) before the call at 210, all in the same transaction. Its own guards are `statement_state` (available only), an ID-membership check, and per-statement fingerprints. Verdict for this row: no direct bypass found; it is a defence-in-depth gap, since the helper relies on its one caller. Not reachable as a route (§4.10). | Done [S][T3] | §4.10 (defence in depth) |
| 34 | `review` view: uncaught `DraftError` path | `clinical/staff_views.py:339–354` `review` catches `DraftConflict` and `ClinicalDraft.DoesNotExist` only; `clinical/services.py:224–300` `review_draft`; reachable helpers `materialize_draft_own_text` (`draft_reads.py:33`), `_valid_draft_for_update` (141), `evidence_state` (`evidence.py:73`), `statement_state` (`statements.py:189`), `require_qualification` (`qualifications.py:79`), `publication_problem` (316), `checker_problem` (367), `hold_entries` (40), `recheck_actor`, `_lock_latest_review` | Session 3: searched every `raise DraftError` in `clinical/*.py` (about 60 sites). Every raise reachable from `review_draft` is either inside a `try` that converts it (`services.py:123` in `valid_payload`, `evidence.py:53–60` in `valid_reference`), or sits in a function that `review_draft` does not call (`add_reference`, `add_citation`, `record_qualification`, `publish_draft`, `record_periodic_review`, `create_draft`). `review_draft` itself raises only `DraftConflict` (`services.py:233`, 243, 247, 252, 256, 271, 274, 241) and `PermissionDenied`. Result: **not reachable by static analysis.** No dynamic reproduction was attempted, since no input found reaches the path. It is a defensive gap, recorded only. | Done [S][T3] (static; no reproduction) | §4.9 |
| 35 | Authorization matrix, all routes (23) | `authz_pr37.json` (generated by `/home/user/ai03s3/authz_matrix.py`, read-only AST/regex of `clinical/urls.py` and the views) | Session 3 counts from the matrix: 23 routes. 19 are staff routes with `login_required` and an explicit permission set (`require_staff` with `VIEW` plus the action permission, in the view or the service). 3 are public routes (`clinical_search_api`, `clinical_monograph_api`, `clinical_monograph_detail`) with `require_safe` only and no staff check, as expected. 1 is `staff_clinical_lineage`: `login_required` and `require_safe` in the view, with the staff check in the service (`lineage.py:65`, `inspect_lineage` calls `require_staff(actor, VIEW)`). Every write route is POST-only (`require_POST`, or `require_http_methods` for GET-and-POST forms). Per-field authorization is still not expanded (row 5). | Done [S][T3] | row 5; row 33 |
| 36 | Lock-order and write-conflict sweep | `pr37/clinical/` grep of `require_staff`, `recheck_actor`, `write_conflict_boundary`, `select_for_update` (§3.8) | Session 3, counts per service (§3.8 table). `actor_recheck.py` is a partial mitigation: a point-in-time read with a password-hash-only session check, not durable revocation (ADR 0195, 0197). Lock order is as documented in ADR 0245 Consequences. The lock-order claim was not stress-tested beyond the C6 overlap rerun (row 28). | Done [S][T3] | row 28; §7 |

Session-4 cross-references (no row status changed): rows 2 and 29 (migration rollback) → §14.6 [T4], F-2 recovery rehearsal; rows 6, 7, 10 and 12 (services, statements, publication, reaffirmation) → §14.2 F-1 candidate and §14.4 Q09 table [T4]; row 26 (dependencies) → §14.10 [T4], Django 5.2.19 seven advisories re-measured; row 28 (concurrency) → 23 OK on the PR tree, §14.7 [T4]; row 30 (stale-archive replay) → §14.5 [T4]; row 14 and row 32 are unchanged.

Categories rated **Partial** (17, 18, 23) and **Partial (action level)** (5) are accounted for, with their gap named. They are the only open static gaps. Their gaps are line-level form validators, line-level template output, the policy memo's rationale paragraphs, and per-field authorization. None of these is expected to change a verdict, but they are not claimed as fully read. Rows 33–36 were added in session 3. Each has a status and a finding reference; none is left unaccounted.

## 3. Dynamic evidence (this session)

### 3.1 Static gates on the PR tree, Django 5.2.19 (session 2, `ai03_static_check`, UTF8) [C]

Not re-run in session 3. The session-3 suites and audits above exercise migrations and the test runner on the same tree.

| Check | Command | Result | Log |
|---|---|---|---|
| Runtime lock | `tools/verify_runtime_lock.py` | rc 0 | `log_01_repeat.txt` |
| System check | `manage.py check` (with `env-ci.sh`) | rc 0 | `log_02_repeat.txt` |
| Missing migrations | `manage.py makemigrations --check --dry-run` | rc 0 | `log_03_repeat.txt` |
| Migrate | `manage.py migrate` | rc 0 | `log_04_repeat.txt` |
| Migration graph | `graph_check.py`, `PYTHONPATH=$PWD` | rc 0 | `log_05_graph_repeat.txt` |
| Compile | `python -m compileall -q .` | rc 0 | `log_60_compileall.txt` |
| Whitespace | `git diff --check ba774e8 82b5805` | rc 0 | `log_61_diffcheck.txt` |
| pip consistency | `pip check`, 5.2.19 and 5.2.20 envs | rc 0 both | `log_pipcheck_519.txt`, `log_pipcheck_520.txt` |

### 3.2 Migration rollback data-loss evidence (F-2)

Session-3 drill [T3] on fresh database `ai03_mig_drill`, PR code `82b5805e`, Django 5.2.20 env, synthetic data only. Scripts (paths repointed to `/home/user/ai03s3/drill/`, hard-coded password replaced by an environment variable) and outputs are in `/home/user/ai03s3/drill/out/`. Dump SHA-256 values are in `drill/out/dump_sha256.txt`.

- **Populated state before reverse** (`E_verify_populated.txt`, row counts): 8 statements, 6 citations, 6 checks, 5 qualifications, 2 review notices, 4 publications. Public visibility: pk 1, 2, 4 `PUBLIC`; pk 3 `NOT_PUBLIC(None)`. The constraint probes that were read (four of them, `E_verify_populated.txt`) are `REJECTED` with the expected constraint names.
- **Reverse of 0004** (`migrate clinical 0003`, `G_REVERSE_0003.txt`): five new tables dropped (`clinical_clinicalstatement`, `clinical_clinicalstatementcitation`, `clinical_clinicalcitationcheck`, `clinical_clinicalreviewerqualification`, `clinical_clinicalreviewnotice`). On `clinical_clinicalpublication`, 33 columns before and 29 after. **Exactly four columns dropped**, the four that 0004 adds: `change_kind`, `change_note`, `reviewer_profession`, `statements_snapshot`. No column added. Publication rows: 4 before and 4 after. Migration rc 0.
- **Pre-existing rows unchanged:** the seven-table subset (`H_subset_pre0004.json` against `H_subset_after_reverse.json`) is byte-identical (SHA-256 prefix `7ba6148580c3bd1a`). The `H_subset.txt` file is a traceback from a call with no argument, and it is not evidence.
- **Reapply** (`migrate clinical 0004`, `I_REAPPLY_0004.txt`): schema restored, new tables empty. Publication pk 4 now shows `NOT_PUBLIC(None)` (fails closed), and pk 3 is also hidden. The reapply constraint probes ran against empty tables, so their `ACCEPTED rowcount=0` results do not test those constraints; they are not evidence of constraint behavior.
- **Data recovery:** `pg_restore` of the three dumps into `ai03_check_pre0004`, `ai03_check_populated` and `ai03_check_after_reverse` (rc 0). Only `dump_1_populated_0004.dump` (200,115 bytes) holds the populated statements, citations, checks, qualifications, notices and the four 0004 publication columns. `dump_2_after_reverse.dump` (168,207 bytes) and `dump_0_pre0004.dump` (166,584 bytes) do not hold them. Recovery of the 0004 evidence is therefore only possible from a dump taken before the reverse.

Conclusion: the destructive reverse of 0004 deletes the evidence for good, as ADR 0245 Consequences state. Reapplying restores the schema only. This is recorded as F-2 / OD-04. The migration was not changed.

Session-2 figures were "publication keeps 3 of 7 snapshot columns". That wording is withdrawn. The session-3 column diff is the exact figure: four columns dropped, all four added by 0004.

### 3.3 Restore and encrypted restore (5.2.19 and 5.2.20 overlay)

Run against `ai03_restore_519` and `ai03_restore_520`, with `DAROOBANK_RESTORE_TESTS=1` (`DAROOBANK_ENCRYPTED_RESTORE_TESTS=1` for the encrypted run), `--settings=daroobank.restore_test_settings`, PG 16 tools on PATH.

| Run | Django | Result | Log |
|---|---|---|---|
| Restore (`test_synthetic_restore`) | 5.2.19 | Ran 5, OK, rc 0 | `log_restore_PR_519.txt` |
| Restore (`test_synthetic_restore`) | 5.2.20 | Ran 5, OK, rc 0 | `log_restore_PR_520.txt` |
| Encrypted restore and guard | 5.2.19 | Ran 11, OK, rc 0 | `log_encrypted_PR_519.txt` |
| Encrypted restore and guard | 5.2.20 | Ran 11, OK, rc 0 | `log_encrypted_PR_520.txt` |

Session-3 re-run [T3] on fresh database `ai03_restore_520s3`, Django 5.2.20 (`venv-pr34`), `--settings=daroobank.restore_test_settings`, `DAROOBANK_RESTORE_TESTS=1` (and `DAROOBANK_ENCRYPTED_RESTORE_TESTS=1` for the encrypted run):

| Run | Django | Result | Log |
|---|---|---|---|
| Restore (`test_synthetic_restore`) | 5.2.20 | Ran 5, OK, rc 0 | `logs/restore_pr37_520.log` |
| Encrypted restore and guard | 5.2.20 | Ran 11, OK, rc 0 | `logs/encrypted_pr37_520.log` |

Restore passing does not confirm the stale-archive replay (F-10, §4.2), which is opt-in and fails on the PR tree.

### 3.4 Test results by suite and tree

Session-3 results [T3] (these are the only new test evidence in this audit; all others are carried forward):

| Suite | Django | Tree | DB | Result | Log | rc |
|---|---|---|---|---|---|---|
| `clinical` (full app) | 5.2.20 | PR `82b5805e` | `ai03_clin520` | Ran 284, OK (129 s) | `logs/clinical_pr37_520.log` | 0 |
| Browser, Chromium (`daroobank.test_browser`, `browser_test_settings`) | 5.2.20 | PR `82b5805e` | `ai03_browser_520s3` | Ran 1, OK (162 s) | `logs/browser_pr37_520.log` | 0 |
| Restore / encrypted restore / guard | 5.2.20 | PR `82b5805e` | `ai03_restore_520s3` | 5 OK; 11 OK | §3.3 | 0 |
| Stale-archive replay (opt-in, F-10) | 5.2.20 | PR `82b5805e` | `ai03_restore_520s3` | **FAIL** `4 != 3` | `logs/f10_pr37_520.log` | 1 |
| Stale-archive replay (opt-in, F-10) | 5.2.19 | PR `82b5805e` | `ai03_f10_pr37` | **FAIL** `4 != 3` | `f10_pr37_519.log` | 1 |
| Stale-archive replay (opt-in, F-10) | 5.2.19 | main `ba774e8` | `ai03_f10_main` | OK | `f10_main_519.log` | 0 |
| Stale-archive replay (opt-in, F-10) | 5.2.19 | PR `82b5805e` + pin 3→4 (disposable copy `wt-f10fix`) | `ai03_f10_fix` | 24 OK | `f10_fix_test_backup_recovery_plan_519.log` | 0 |
| F-1 regression R1–R3 | 5.2.20 | PR `82b5805e` (disposable copy `wt-f1s3`) | `ai03_f1s3_pr` | **FAIL 3/3** | `logs/f1_repro_pr37_s3.log` | 1 |
| F-1 regression R1–R3 | 5.2.20 | candidate patch applied (disposable `wt-f1s3c`) | `ai03_f1s3_cand` | OK 3/3 | `logs/f1_repro_cand_s3.log` | 0 |
| F-1 visibility test (`test_an_overridden_mismatch_stays_visible_to_staff`) | 5.2.20 | PR `82b5805e` (`pr37` export) | `ai03_f1s3_pr` | OK | `logs/f1_pr37_s3.log` | 0 |
| F-1 visibility test | 5.2.20 | candidate patch applied (`wt-f1s3c`) | `ai03_f1s3_cand` | **FAIL**, warning not rendered | `logs/f1_visible_cand_s3.log` | 1 |
| Q09 lifecycle (scratch, 10 tests, untracked scratch module in disposable copy `wt-q09s3`) | 5.2.20 | PR `82b5805e` | `ai03_q09s3` | Ran 10 OK; Q09 = ACCEPTED; Q01–Q08 and Q10 match expected outcomes | `logs/q09_s3_pr37_520.log`, `evidence/q09_results_s3.json` | 0 |
| Rollback drill (0004 forward, populate, reverse, reapply) | 5.2.20 | PR `82b5805e` | `ai03_mig_drill` | rc 0 each step; subset identical | `drill/out/` | 0 |

Session-2 results carried forward (evidence only, not re-run in session 3, except where the table above says so):

| Suite | Django | Tree | DB | Result | Log | rc |
|---|---|---|---|---|---|---|
| `clinical` (full app) | 5.2.19 | PR `82b5805e` | `ai03_clin_pr` | Ran 284, OK | `log_clinical_PR_519.txt` | 0 |
| `clinical` (full app) | 5.2.20 overlay | PR `82b5805e` | `ai03_clin_520` | Ran 284, OK | `log_clinical_PR_520.txt` | 0 |
| `clinical` (full app) | 5.2.19 | candidate (scratch, `wt-scratch`) | `ai03_clin_cand` | Ran 287, **FAILED (failures=1)**: `test_an_overridden_mismatch_stays_visible_to_staff` | `log_clinical_CANDIDATE_519.txt` | 1 |
| Browser (Chromium) | 5.2.20 overlay | PR `82b5805e` | `ai03_browser_520` | Ran 1, OK | `log_browser_PR_520.txt` | 0 |
| Restore / encrypted | 5.2.19 and 5.2.20 | PR `82b5805e` | `ai03_restore_519`, `ai03_restore_520` | 5+11 OK each | §3.3 | 0 |
| Stale-archive replay (opt-in) | 5.2.19 | PR `82b5805e` | `ai03_restore_519` | **FAIL** `4 != 3` | `log_f10_PR_tree_519.txt` | 1 |
| Stale-archive replay (opt-in) | 5.2.19 | main `ba774e8` | `ai03_f10_main` | OK | `log_f10_MAIN_tree.txt` | 0 |
| F-1 reproducer S1–S3 (scratch) | 5.2.19 | PR `82b5805e` | `ai03_f1` | FAIL 3/3 | `log_f1_scratch_mismatch_519.txt` | 1 |
| F-1 regression R1–R3 | 5.2.19 | PR `82b5805e` | `ai03_f1` | FAIL 3/3 | `log_f1_regression_PR_519.txt` | 1 |
| F-1 regression R1–R3 | 5.2.19 | candidate (scratch) | `ai03_f1` | OK 3/3 | `log_f1_regression_CANDIDATE_519.txt` | 0 |
| Q09 lifecycle (scratch) | 5.2.19 | PR `82b5805e` (`wt-q09`) | `ai03_q09` | 10/10 OK (observed result: publish ACCEPTED) | `log_q_scratch_PR_519.txt` | 0 |
| Public privacy (scratch) | 5.2.19 | PR `82b5805e` (`wt-q09`) | `ai03_pub` | 6/6 OK (asserts limitation) | `log_public_privacy_PR_519.txt` | 0 |
| Notice counts (scratch) | 5.2.19 | PR `82b5805e` (`wt-q09`) | `ai03_pub` | 2/2 OK | `log_notice_counts_PR_519.txt` | 0 |
| C6 overlap (repeat, restored dump) | 5.2.19 | PR `82b5805e` | `ai03_conc_c6` | 6 trials, I1 violations 0, publish-when-mismatch 0 | `conc/c6_overlap_repeat.out` | 0 |

Note on the Q09 and F-1 scratch runs: they used untracked scratch modules that were not part of the suites above. They are reproducers, not part of the PR's test suite.

### 3.5 Dependency audit

| Environment | Django | `pip-audit` | Log |
|---|---|---|---|
| PR `82b5805e` (frozen env `freeze_519.txt`) | 5.2.19 | 7 advisories, fixed in 5.2.20: CVE-2026-132092, CVE-2026-132809, CVE-2026-115868, CVE-2026-127929, CVE-2026-124827, CVE-2026-119642, CVE-2026-125673 (rc 1) | `log_62b_pip_audit_pr37_env.txt`, `pip_audit_pr37_env.json` |
| Overlay (`freeze_520.txt`) | 5.2.20 | none (rc 0) | `log_63_pip_audit_overlay.txt`, `pip_audit_overlay_5220.json` |
| `tests/browser` | n/a | `npm audit --omit=dev`: 0 vulnerabilities | `log_npm_audit_browser.txt` |

Session-3 [T3] audit results, both reproducing CI's dependency-audit steps:

| Check | Input | Result | Output |
|---|---|---|---|
| Image-equivalent, PR (`img-pr37`, 8 packages, Django 5.2.19) | `image_packages_pr37.txt`, `pip-audit --strict --vulnerability-service pypi --no-deps --disable-pip` | rc 1: the same 7 Django advisories as CI | `image_audit_pr37.json` |
| Image-equivalent, PR #34 (`img-pr34`, Django 5.2.20) | `image_packages_pr34.txt` | rc 0, none | `image_audit_pr34.json` |
| Full lock, PR (`venv-audit`, pip-audit 2.10.1, `--strict`) | `pr37/requirements.txt` | rc 1: "Found 7 known vulnerabilities in 1 package" | `pr37_req_audit.*` |
| Full lock, PR #34 | `pr34/requirements.txt` | rc 0: "No known vulnerabilities found" | `pr34_req_audit.*` |

The image-equivalent environments were built from `requirements-build.txt`, then `requirements.txt`, as in the image build. The dependency overlays are outside tracked files. The remote requirements files were not edited.

Note: an earlier attempt to audit the requirements file directly failed because a hash-pinned multi-line block hid the Django pin (a naive line filter created a dual-pin conflict). The audit above uses frozen or image environments, which are reliable.

### 3.8 Lock and write-conflict sweep (session 3, [S] counts from `pr37/clinical/`)

Counts of `require_staff` / `recheck_actor` / `write_conflict_boundary` / `select_for_update` per service entry point (static grep; not a semantic proof):

| Service | require_staff | recheck_actor | write_conflict_boundary | select_for_update |
|---|---|---|---|---|
| `create_draft` | 2 | 2 | 2 | 3 |
| `review_draft` | 1 | 1 | 1 | 1 |
| `publish_draft` | 3 | 3 | 3 | 7 |
| `withdraw_publication` | 2 | 2 | 2 | 4 |
| `record_periodic_review` | 1 | 1 | 1 | 3 |
| `add_reference` | 1 | 1 | 1 | 1 |
| `add_statement` | 3 | 3 | 3 | 0 |
| `add_citation` | 2 | 2 | 2 | 0 |
| `record_citation_check` | 1 | 1 | 1 | 0 |
| `record_qualification` | 1 | 1 | 1 | 1 |
| `carry_statements` | 0 | 0 | 0 | 0 (internal; see §4.10) |

`actor_recheck.py` is a partial mitigation. It is a point-in-time read with a password-hash-only session check. It is not durable revocation.

### 3.6 Docs

`docs_linkcheck.py`: PR 1499 relative links checked, 0 broken. Main 1482 checked, 0 broken.

### 3.7 Live CI (observed; not re-run)

Live CI on `82b5805e` (`gh api` check-run annotations and step lists [T3]):

- `django` run `51675749383`, job `159738782506` (retry `159738760990`): **fail** at step 13, "Audit resolved Python application dependencies". Steps 14–17 skipped. Annotations list 7 Django 5.2.19 CVEs: CVE-2026-115868, CVE-2026-119642, CVE-2026-124827, CVE-2026-125673, CVE-2026-127929, CVE-2026-132092, CVE-2026-132809.
- `compose` run `51675742912`, job `159738761483` (retry `159738781964`): **fail** at step 6, "Audit Python packages installed in development image". The stack started successfully before the audit. The check-run annotations list "Image Python package django 5.2.19" with the same seven CVE IDs as `django` (recorded in `ai03_evidence/session3/worklog.md`, 00:59Z).
- Job log downloads return EOF through the API, so this is from the step list and annotations, not the full logs.
- PR #34 run `51160109276` on `03e37edc`: **success**.

**Compose is now explained [T3]:** the image-equivalent audit (§3.5) reproduces the same 7 Django advisories with rc 1, so the compose failure is a dependency-audit failure, the same cause as `django`.

Session-3 correction: session 2 recorded `compose` as "not analysed". That is withdrawn. Its cause is now recorded above.

## 4. Findings

### 4.1 F-1 — recorded mismatch is not sticky (ADR 0245 §2 vs code)

- **Contract.** ADR 0245 §2: "A recorded mismatch blocks approval, publication and reaffirmation."
- **Code.** `clinical/statements.py` `statement_state` annotates `earlier_mismatch` (line 212). `publication_problem` (definition at 316) and the newest-check reads use only `latest_check`: assigned at line 220, read at 225 and 242, and exposed as the `'check'` dict at 258. `earlier_mismatch` is never read as a gate. The public-facing staff path only *shows* it as a warning.
- **Classification.** ADR-vs-code conflict. The current test `test_statement_governance.py:1344` (`test_mismatch_found_after_publication_blocks_reaffirmation_and_is_dropped_from_the_revision`) covers only "mismatch is the latest check". The override test `test_statement_governance.py:1555` (`test_an_overridden_mismatch_stays_visible_to_staff`) pins the override path as intended.
- **Reproducer (exact).** `log_f1_regression_PR_519.txt`, scratch module `wt-scratch/clinical/test_ai03_f1_regression.py` (copied to `ai03_evidence/session2_2026-12-25/proposals/`). Setup: reviewer A records a mismatch on a citation; qualified reviewer B records `confirmed` on the same citation; then approval (R1), publication (R2) and reaffirmation (R3) are attempted. On PR `82b5805e`, all three succeed: FAIL 3/3.
- **Proposed fix (candidate, NOT applied).** One line in `clinical/statements.py` `statement_state`, adding `or (citation.latest_check is not None and citation.latest_check.earlier_mismatch)` to the invalid-state condition. Saved as `ai03_evidence/session2_2026-12-25/proposals/F1_candidate_NOT_APPLIED.patch` (and `/home/user/ai03/F1_candidate_scratch.patch`). `git apply --check` against the PR tree succeeds; the tree was not modified.
- **Candidate result [C].** R1–R3 OK 3/3 (`log_f1_regression_CANDIDATE_519.txt`). **Full `clinical` suite: 287 tests, 1 failure**: `test_an_overridden_mismatch_stays_visible_to_staff` (`log_clinical_CANDIDATE_519.txt`). That test asserts the override is visible, so the candidate changes an asserted behavior. The fix is therefore not clean. It is one of the owner options in OD-02, and the choice belongs to the owner.
- **Session-3 reproduction [T3].** The reproducer `proposals/test_ai03_f1_regression.py` (session-2 scratch, carried into the disposable copy `wt-f1s3`, not in any tracked tree) ran on a fresh database `ai03_f1s3_pr`, Django 5.2.20, PR `82b5805e`. Result: R1 `APPROVED`, R2 `REAFFIRMED`, R3 `APPROVED` then `PUBLISHED`; **FAILED 3/3** (`logs/f1_repro_pr37_s3.log`). The candidate patch was applied in a second disposable copy `wt-f1s3c` (`patch -p1`, dry-run first, rc 0) and run on fresh database `ai03_f1s3_cand`: R1 `BLOCKED (evidence state invalid)`, R2 `BLOCKED`, R3 `BLOCKED`; **OK 3/3** (`logs/f1_repro_cand_s3.log`). The same copy's visibility test `test_an_overridden_mismatch_stays_visible_to_staff` **FAILS** with `Couldn't find 'پیش‌تر برای همین ارجاع نادرستی منبع ثبت شده بود' in the response` (`logs/f1_visible_cand_s3.log`), and on the unpatched PR tree the same test **passes** (`logs/f1_pr37_s3.log`). The candidate blocks by marking the whole statement state invalid, which also hides the warning. That is a side effect, not a fix of visibility.
- **Patch status.** The candidate patch is not applied to any tracked tree. It lives in `ai03_evidence/session2_2026-12-25/proposals/F1_candidate_NOT_APPLIED.patch`. A fix that keeps visibility would need a separate statement-level rule, which is an owner choice (OD-02), so none is proposed as ready to merge.
- **Owner choice needed:** OD-02 (§6).
- **Session 4 (§14.2):** an Option A candidate in disposable `trees/f1_candidate` (`F1_option_a_candidate_v2.patch`) blocks approval, publication and reaffirmation after a recorded mismatch and keeps the staff warning. It does not change `statement_state`, which is why the visibility test passes. Reproducer on the PR tree: 6 FAIL, 1 OK (positive control). Candidate: 7 OK. Clinical app 291 OK on 5.2.19 (PR tree 284 OK). Not applied; OD-02 is open.

### 4.2 F-10 — stale-archive replay pin is out of date (PR tree)

- **Reproduction (exact).** `DAROOBANK_RESTORE_TESTS=1`, PG 16 tools on PATH, `--settings=daroobank.restore_test_settings`, DB `ai03_restore_519`, Django 5.2.19:
  `python manage.py test daroobank.test_backup_recovery_plan.StaleArchiveReplayTests.test_a_stale_archive_passes_every_verification_the_repository_has`
  On PR `82b5805e`: `AssertionError: 4 != 3 : the stale archive restored an unexpected accounts count`, rc 1 (`log_f10_PR_tree_519.txt`). On main `ba774e8`: OK, rc 0 (`log_f10_MAIN_tree.txt`).
- **Pin.** `daroobank/test_backup_recovery_plan.py:181` `REPLAY_LIVE_SHAPE['accounts'] = 3`. Assertion at line 971.
- **Cause [T3 confirmed].** `daroobank/synthetic_restore_fixture.py` calls `qualify_reviewer` (lines 128 and 257). `clinical/synthetic_test_support.py:12–15` creates the staff account `synthetic-qualification-manager` with `get_or_create`. A disposable probe copy (`/home/user/ai03s3/pr37_probe`, print-only, untracked) listed the restored accounts in the failing run: `synthetic-restore-author`, `synthetic-restore-reviewer`, `synthetic-qualification-manager` and `synthetic-restore-publisher`. That is four accounts; the pin expects three. The probe run also failed `4 != 3` (`f10_probe_pr37_519.log`). The session-2 "not directly confirmed" note is withdrawn.
- **Exact reproduction, Django 5.2.20 [T3]:** `cd pr37 && DAROOBANK_RESTORE_TESTS=1 POSTGRES_DB=ai03_restore_520s3 python manage.py test daroobank.test_backup_recovery_plan.StaleArchiveReplayTests --settings=daroobank.restore_test_settings` → `AssertionError: 4 != 3 : the stale archive restored an unexpected accounts count`, rc 1, `Ran 1 test`, `FAILED (failures=1)` (`logs/f10_pr37_520.log`). Same failure on 5.2.19 (`f10_pr37_519.log`). Main passes on 5.2.19 (`f10_main_519.log`).
- **Proposed fix (not applied, disposable copy only):** change the pin at `daroobank/test_backup_recovery_plan.py:181` from `3` to `4`. Diff: `/home/user/ai03s3/F10_pin_3_to_4.diff` (one line, `'accounts': 3` → `'accounts': 4`). In the disposable copy `wt-f10fix`, `test_backup_recovery_plan` runs **24 tests, OK, rc 0** (`f10_fix_test_backup_recovery_plan_519.log`). The fix changes a test pin, not policy or code. Whether the owner wants the fixture or the pin changed is not decided here.
- **Classification.** Stale test pin, not a restore defect. Not yet confirmed as intended by the owner. The opt-in test is a technical defect of the PR as shipped.
- **Session 4 [T4] (§14.5):** fresh run on isolated cluster 55433, 5.2.19: PR `4 != 3`, rc 1; pin 3→4 in disposable `trees/f10_candidate` rc 0. Fixture semantics: the four accounts are the author, reviewer, publisher and the qualification manager.

### 4.3 F-4 — public read is defeated by a DB writer who rebuilds fingerprints

- Reproduced (`log_public_privacy_PR_519.txt`, 6/6 OK, asserting the limitation). A privileged writer edits the title, rebuilds `search_text` and `publication_sha256`: the public monograph API serves the altered title (HTTP 200). Staff `valid_publication(check_editorial_chain=True)` returns False.
- Documented in ADR 0245 Consequences. Matches OD-01 and OD-03.

### 4.4 F-3 — direct SQL edit of a published row is accepted

- `drill/verify_populated.out`: `publication_edit_via_sql_is_allowed_by_db (no trigger)` ACCEPTED. The ADR rejects triggers. Matches OD-03.

### 4.5 Q09 — approval before withdrawal counts again after re-recognition

- Reproduced [T3] on fresh database `ai03_q09s3`, Django 5.2.20 (`logs/q09_s3_pr37_520.log`, `evidence/q09_results_s3.json`): Ran 10 OK. `Q09_publish_old_approval_after_withdraw_then_requalify` = **ACCEPTED**. Q01–Q08 and Q10 match their expected outcomes. Session 2 reproduced it 10/10 on 5.2.19 (`log_q_scratch_PR_519.txt`, `wt-q09`) [C]. Publication during withdrawal is refused (`Q07` REFUSED, `log_52`, carried).
- Code: `publications.py:586–594` (inside `publish_draft`) checks that the approval's qualification is intact and the newest entry is current. It does not check that the entry was continuously valid since approval.
- ADR 0245 Consequences state this as an owner question. Matches OD-05. No test in the repo named "does not resurrect" was found; an earlier draft note of that name is withdrawn.

### 4.6 F-2 — destructive reverse of 0004

See §3.2. Matches OD-04. Not a code defect in the sense of a bug; a stated operational risk that needs an owner decision.

### 4.7 Dependency pin (PR-level defect)

- Django 5.2.19 in the PR's hashed pin has 7 advisories fixed in 5.2.20 (§3.5). The live dependency-audit steps fail (§3.7). The PR cannot be Stage-A ready with a known-vulnerable pin on the stable line. Matches OD-14. The fix is to adopt PR #34 (5.2.20) first, or rebase, per OD-14 options. That is an owner ordering decision, not a code change in this audit.

### 4.8 Notice counting (verified, previous draft corrected)

- Due in 25 days: stored as `due_soon`, recorded 1. Due in 60 days: not selected (`due<=today+30`), counts 0 (`log_notice_counts_PR_519.txt`).
- The earlier reading that not-yet-due publications are counted `unverifiable` is **withdrawn** (it came from an invalid probe that used raw `update()`).

### 4.9 Observations from the session-3 static pass (no defect confirmed)

- **`review` view, uncaught `DraftError` [S, T3 static].** `clinical/staff_views.py:339–354` catches `DraftConflict` and `ClinicalDraft.DoesNotExist` only. Session 3 traced every `DraftError` raise site in `clinical/*.py` against the call graph of `review_draft` (`services.py:224–300`). No `DraftError` can escape `review_draft`: each reachable raise is inside a converting `try`, or sits in a function that `review_draft` does not call. **Verdict: not reachable by static analysis.** It is a defensive gap (a future change could make it reachable), recorded as a note, not as a finding. Matrix row 34.
- **Forms: reference date ordering [S].** `reference_published_on` and `reference_accessed_on` are type-checked only. No rule that the access date is on or after the publication date was found in the code or in ADR 0243 or 0245 (`grep accessed` across `clinical/` and both ADRs returns only the model, migrations, forms and `evidence.py:204`). It is an observation for the owner, not a defect, and it is not claimed as a violation of any policy. Could feed a new policy question; none is raised here.
- **Templates: `action="{{ request.get_full_path }}"` [S].** Four staff forms post back to the current URL with its query string. This is recorded for line-level review. No injection path was found; the value is rendered by Django's escaping, and no `safe` filter is used on it.
- **Candidate F-1 patch side effect [T3].** See §4.1: the candidate changes the visibility of a recorded mismatch on the staff page.

### 4.10 `carry_statements` authorization [S, T3]

- **Location.** `clinical/statements.py:533` (`carry_statements(*, actor, parent, child, statement_ids)`). It has no `require_staff`, no `recheck_actor` and no `write_conflict_boundary` of its own (`authz_pr37.json` has no route for it, since it is not a view).
- **Only caller.** `clinical/services.py:210` inside `create_draft`. `create_draft` runs `require_staff` (line 169), `write_conflict_boundary` (186) and `recheck_actor` (204) before line 210, all in the same transaction. The grep found no other importer.
- **Its own guards.** It requires `statement_state(parent)` to be `available`; it checks that the requested statement IDs are unique and belong to the parent; it recomputes each statement and citation fingerprint; it drops citations whose latest check is a mismatch.
- **Assessment.** No route reaches it directly, and the caller authorizes the actor. It is a defence-in-depth gap: a future caller that skips `create_draft` would copy statements without the staff check. Recorded as matrix row 33. Not a defect of the current tree.

### 4.11 F-12 — flaky test on `main` and on the PR tree (low; pre-existing)

- **Session 4 [T4] (§14.3):** the failure is a property of the test's sampled-entropy assertion, measured at 58/2000 (2.9%) on the PR tree. The redesign (`F12_deterministic_redesign.patch`) is verified in a disposable clone and is not applied.

- **Test.** `daroobank/test_secrets_access_plan.py`, `EntropyTests.test_a_generated_key_carries_more_bits_than_any_literal_the_tree_accepts` (line ~740–744). It generates one random key with `get_random_secret_key()`, computes a Shannon-entropy estimate, and asserts it is greater than the maximum accepted literal's estimate minus 20 bits.
- **Measured [T3]:** a 2,000-iteration loop of the same computation gives 48 failures on PR `82b5805e` (rate 2.4%; threshold 229.338; lowest observed 218.709 bits), and 52 failures on `main` `ba774e8` (2.6%; lowest 216.054). The test passed in every isolated run (20/20) and in both full-suite exports. It failed once in the clone run on 5.2.19 (§8.1c).
- **Classification.** A flaky test, not a product defect. The generator is unaffected: its real entropy is far above the threshold, and the estimate is what varies. It is **pre-existing on `main`**, so PR #37 did not introduce it. It can fail a CI job at random, about once in forty runs.
- **Owner or maintainer action (not taken here):** make the test deterministic (seeded sample, or many samples with a stated tolerance). No test or source was changed in this audit.

## 5. Q09 and owner decisions — register wording and options (none selected)

Session-4 Q09 case table: §14.4. The wording below is unchanged from the register.

Source: `AI03_CLINICAL_OWNER_DECISION_REGISTER.md` (untracked, repo root). Each decision is OPEN. The "Default" is the behavior the PR ships today and is **not** a recommendation. Passing tests do not decide any item.

Q09 corresponds to **OD-05**. Policy-memo mapping where a direct equivalent exists: OD-09 ↔ memo Q4; OD-10 ↔ memo Q5; OD-11 ↔ memo Q6; OD-08 ↔ memo Q7.

### OD-01 — Keying of the publication, check and qualification fingerprints
- **Current implementation:** `publication_sha256`, `check_fingerprint` and `qualification_fingerprint` are unkeyed SHA-256 digests over stored fields [S: `clinical/publications.py` `valid_publication`, `clinical/statements.py`].
- **Default:** unkeyed (as shipped; the PR body lists this as a known limit).
- **Risk:** [T] `log_41`, `evidence/scratch_public_privacy_results.json`: a privileged database writer who edits a published title and rebuilds `search_text` and `publication_sha256` makes the altered text **served** by the public API (HTTP 200), while the staff chain check returns `False`. The fingerprint detects accidental change only.
- **Options:** (a) accept the unkeyed digest as accidental-change detection, with the threat model stated in the owner documents; (b) keyed HMAC with a key held outside the database, plus a rotation and restore procedure and a re-sealing step for existing rows; (c) keep unkeyed and add an append-only audit with a separate, least-privilege writer role.
- **Consequences:** (a) no change, the public-read bypass by a DB writer remains; (b) key custody, rotation and backup/restore of the key become operational duties; existing rows need re-sealing; (c) does not stop a writer who can also alter the audit.
- **Question:** Which adversary must the integrity claim withstand — accidental edits only, or a party with direct database write access — and who holds the key if the answer is the latter?

### OD-02 — Whether a later confirmed check clears an earlier mismatch (F-1)
- **Current implementation:** `publication_problem` (`clinical/statements.py` definition at 316) reads only the newest check per citation (`latest_check`, assigned at line 220; the `'check'` dict is built at 258). `earlier_mismatch` is annotated in `statement_state` (~212) and never read [S].
- **Default:** latest-check-wins (as shipped).
- **Risk:** [T] `log_20_scratch_mismatch.txt`: after a mismatch recorded by reviewer A, a confirmed check by qualified reviewer B on the same citation lets approval (S1), publication (S2) and reaffirmation (S3) succeed. ADR 0245 §2 says "A recorded mismatch blocks approval, publication and reaffirmation." The existing test (`test_statement_governance.py:1344`) covers only the mismatch-as-latest case. This is a contradiction between the ADR text and the code.
- **Options:** (a) a mismatch in a citation's history blocks until the citation is replaced by a new citation; (b) latest-check-wins (code as shipped) and the ADR is amended; (c) a mismatch clears only when the citation is re-recorded with a new source location.
- **Consequences:** (a) strictest, needs a replacement path for mistaken mismatches; (b) code and ADR are reconciled in the code's favour; (c) allows re-verification but needs a clear rule on who may clear.
- **Question:** Should a recorded mismatch remain blocking for that citation permanently, or may a later confirmed check by another qualified reviewer clear it?

### OD-03 — Direct SQL changes to published rows (F-3)
- **Current implementation:** the database accepts a plain `UPDATE` to a published `clinical_clinicalpublication` row; no trigger guard [T] `drill/verify_populated.out` (`publication_edit_via_sql_is_allowed_by_db(no trigger)`: ACCEPTED). Application code and the public read detect a changed title through the fingerprint (OD-01).
- **Default:** application-level enforcement only (as shipped; stated limit in the PR body).
- **Risk:** a privileged writer can alter a published record. Detection depends on the fingerprint and the staff chain check, not on prevention.
- **Options:** (a) database trigger that rejects updates to published publications; (b) a restricted application database role with no UPDATE on those tables; (c) accept the limit with monitoring and an operating rule.
- **Consequences:** (a) and (b) add migrations or grants, which are changes to schema or permissions and need their own review; (c) keeps the current risk.
- **Question:** Is application-only enforcement acceptable for published clinical text, given that a database writer can change it?

### OD-04 — Destructive downgrade of `clinical/0004` (F-2)
- **Current implementation:** reversing to `clinical/0003` drops 5 tables and 4 publication columns and deletes their rows. Reapplying restores the schema but not the data [T] `drill/mig_03_REVERSE_to_0003.txt`, `drill/mig_04_REAPPLY_0004.txt`, `drill/canary_*.json`. The migration is not modified in this audit.
- **Default:** migration as shipped; rollback behavior unchanged (mission restriction).
- **Risk:** loss of typed statements, citations, checks, qualifications, notices and the publication snapshot. A typed publication (pk4 in the drill) becomes hidden after reapply (fails closed) and its evidence is recoverable only from a pre-reverse dump.
- **Options:** (a) accept the destructive downgrade and require a verified backup before any reverse, recorded in the operating procedure; (b) a new, separate migration that archives rows before any drop (this changes migration history and needs a separate decision); (c) forbid reverse past 0004 in operations.
- **Consequences:** (a) relies on people following the procedure; (b) adds a migration and must be tested on disposable databases; (c) blocks a legitimate rollback path.
- **Question:** Is a destructive reverse of `clinical/0004` an accepted operational risk, and who may authorize one?

### OD-05 — Approver re-recognition revives an earlier approval (Q09)
- **Current implementation:** an approval recorded before a qualification withdrawal is used again once the reviewer is re-recognized. [T] `log_52` / `evidence/scratch_qualification_results.json`: `Q09_publish_old_approval_after_withdraw_then_requalify` = ACCEPTED. Publication is refused while the withdrawal is in force (`Q07` = REFUSED).
- **Default:** the approval counts again (as shipped; the closeout lists this as open question Q10).
- **Risk:** a withdrawal, which may follow a discovered licensing problem, does not void approvals already given; a later re-recognition brings them back without a new review.
- **Options:** (a) a withdrawal voids that reviewer's unpublished approvals permanently; (b) approvals stay void until repeated after re-recognition; (c) as shipped.
- **Consequences:** (a) needs a re-review of drafts; (b) adds friction after re-recognition; (c) keeps the revival.
- **Question:** After a qualification is withdrawn and later re-recognized, should an approval given before the withdrawal count again?

### OD-06 — Approval recorded before a mismatch leaves an approval row (C6)
- **Current implementation:** when a mismatch is recorded after an approval, the approval row remains in history. Publication is refused by the publish gate [T] `conc/conc_run2.out` (C6: both committed), `conc/conc_run3.out` (C6b: mismatch before approval refused; C6c: approval → mismatch → publish refused). Evidence fingerprint change makes the stored approval stale [S].
- **Default:** approval stays as history; the publish gate blocks.
- **Risk:** the review history shows an approval that is no longer usable, which a reader could misread. Blocking depends on the publish gate being called.
- **Options:** (a) a mismatch record writes an explicit supersession of existing approvals; (b) keep the history, and label stale approvals in staff views; (c) as shipped.
- **Consequences:** (a) adds a write path to a concurrency-sensitive transaction; (b) presentation change only; (c) relies on the gate.
- **Question:** Should a recorded mismatch void existing approvals explicitly, or leave them as history that the publish gate ignores?

### OD-07 — Lineage independence for drafts without typed statements (Q06)
- **Current implementation:** a writer of an earlier version may approve a revision that carries no typed statements (ACCEPTED). If typed statements are carried forward, the same writer is refused (`PermissionDenied`) [T] `log_52`. ADR 0245 §6 says "Drafts without typed statements keep the narrower ADR 0243 rule."
- **Default:** the ADR 0243 narrower rule for statement-less drafts (as shipped; documented carve-out).
- **Risk:** for statement-less drafts, the first writer of the version text can later approve it. The ADR's first sentence in §6 reads as universal, so a reader may expect the wider rule.
- **Options:** (a) apply the lineage rule to all drafts; (b) keep the carve-out and state it in §6 as the explicit rule; (c) keep as shipped.
- **Consequences:** (a) changes behavior for statement-less drafts, needs test updates; (b) documentation only; (c) same as (b) without the wording change.
- **Question:** Should the earlier-writer independence rule cover drafts that have no typed statements?

### OD-08 — Delivery of review notices
- **Current implementation:** `record_review_notices` appends `ClinicalReviewNotice` rows; the staff notices page shows them. No scheduler, no email or SMS [S: no `send_mail`/`EmailMessage` in `clinical/`; no cron or deploy job calls the command]. [T] `clinical/test_statement_governance.py` notice tests; drill counts `review_notices = 2` written by the command (`drill/populated_counts_pre_reverse.txt`). Nothing in the repo sends them.
- **Default:** store and display only; manual command (as shipped).
- **Risk:** the content review depends on a person opening the notices page and running the command. Overdue content is not escalated.
- **Options:** (a) a daily scheduled run of the command (scheduling is an operations change); (b) add a named delivery channel with recipients; (c) keep the staff page as the only channel.
- **Consequences:** (a) needs an owner for the job and monitoring; (b) requires recipients, privacy review and a new integration; (c) keeps current manual dependency.
- **Question:** Who receives review notices, through what channel, and who runs the command, and on what schedule?

### OD-09 — Grace period after the review date (90 days)
- **Current implementation:** content more than 90 days past its review date is hidden from page, API and search (`REVIEW_EXPIRY_GRACE_DAYS = 90`, `clinical/publications.py:42`). [T] `log_40`: 404 on page, API, search after the grace; overdue label visible inside grace.
- **Default:** 90 days for all sections (as shipped; proposal in `docs/CLINICAL_POLICY_DECISIONS.md` Q4).
- **Risk:** with the 730-day horizon, the longest public-without-review period is about 820 days.
- **Options:** (a) 90 days for all sections (as shipped); (b) 30 days for all; (c) 0 days for dosage and contraindications and 30 days for the rest (the documented alternative).
- **Consequences:** shorter grace hides more content more often and increases staff workload; longer grace keeps text public longer after review is due.
- **Question:** What is the maximum public time after a review date, by section?

### OD-10 — Notice window before the review date (30 days)
- **Current implementation:** `REVIEW_NOTICE_DAYS = 30` (`clinical/publications.py:40`); `due_soon` notice written at 30 days [D: ADR 0245 §5; S].
- **Default:** 30 days (as shipped).
- **Risk:** with manual notices (OD-08), 30 days may be too short for staff to act.
- **Options:** (a) 30 days; (b) 60 days (proposal in policy Q5); (c) a per-section window.
- **Consequences:** a longer window creates more notices earlier; a per-section window needs a new constant set and tests.
- **Question:** How long before a review date must staff be told, and does that differ by section?

### OD-11 — Qualification entry duration and loss of qualification
- **Current implementation:** entries last at most `MAX_QUALIFICATION_DAYS = 730` (`clinical/qualifications.py:17`); 730 accepted, 731 refused [T] `log_52` (Q03). Losing a qualification stops unpublished approvals and checks from counting; published text stays public [D: policy Q6; S].
- **Default:** 730 days (as shipped; proposal).
- **Risk:** a long entry allows two years of reviews after the licence may have lapsed, if the licence end date is not recorded; there is no action that reviews everything a reviewer approved when a licence proves false.
- **Options:** (a) 730 days (as shipped); (b) 365 days; (c) never past the licence's own end date, plus a review trigger on loss.
- **Consequences:** (b) doubles renewal work; (c) needs the licence end date as a recorded input and a verification procedure; a review trigger needs a workflow.
- **Question:** What is the maximum qualification duration, and should losing a qualification trigger review of everything that person approved?

### OD-12 — Review horizon (730 days)
- **Current implementation:** a review date may be set up to `MAX_REVIEW_HORIZON_DAYS = 730` ahead (`clinical/publications.py:35`); publish with 731 days refused, 730 accepted [T] `log_52` (Q10).
- **Default:** 730 days (as shipped; proposal).
- **Risk:** combined with OD-09 the longest unreviewed public period is about 820 days.
- **Options:** (a) 730 days; (b) a shorter horizon per section; (c) a shorter horizon for dosage and special populations.
- **Consequences:** shorter horizons increase review frequency; per-section horizons need constants and tests.
- **Question:** What is the longest interval a clinical text may go without a scheduled review?

### OD-13 — Public visibility of search terms and overdue text inside the grace period
- **Current implementation:** public search matches interaction counterparts and populations (`search_terms`, `clinical/statements.py:421`); overdue text inside the grace period is public and labelled overdue [S, T: `log_40`].
- **Default:** as shipped.
- **Risk:** counterparts and populations become searchable on public surfaces; overdue text remains readable and could be relied on after its review date.
- **Options:** (a) keep public search over those fields and overdue text as shipped; (b) keep the fields public but exclude them from search; (c) hide overdue text immediately (no grace for display, grace for notices only).
- **Consequences:** (b) and (c) reduce public exposure and change the public page wording.
- **Question:** Is searchable counterpart and population text intended for the public, and should overdue text remain readable during the grace period?

### OD-14 — Stage order: Django 5.2.20 (PR #34) before PR #37
- **Current implementation:** PR #37 pins Django 5.2.19 (`requirements.txt`, hashed). `pip-audit` on that pin reports 7 advisories fixed in 5.2.20 [T] `log_62` (`pip_audit_pr37.json`). On the overlay `django==5.2.20` `pip-audit` reports none [T] `log_63`. Live CI on `82b5805e…` fails only at the dependency-audit steps [live GitHub check, this session].
- **Default:** PR #37 merges after #34 (as the PR body and closeout state).
- **Risk:** merging #37 onto `main` before #34 would put a known-vulnerable pin on the stable line; re-rebasing #37 onto #34 changes its tested tree and requires a new full run.
- **Options:** (a) merge #34 first, then #37 with fresh CI; (b) rebase #37 onto #34 now and re-run all gates; (c) accept #37 pinned at 5.2.19 with an exception (not recommended by the audit, recorded here only as an option).
- **Consequences:** (a) keeps the tested tree and adds re-measurement of count pins after the #34 merge; (b) produces a new head and a new evidence set; (c) carries known advisories.
- **Question:** Which order and which tree will the owner accept for Stage-A review?

Note on the register (session 3): its OD-14 line says "Live CI … fails only at the dependency-audit steps." Session 3 checked this. `django` fails at step 13 (dependency audit) and `compose` fails at step 6 (image package audit). Both are dependency-audit steps, and the local reproduction matches them (§3.5, §3.7). The register line stands as written; the register was not edited.

## 6. Owner-decision summary (all OPEN, none selected)

| ID | Topic | Default (as shipped) | Evidence strength |
|---|---|---|---|
| OD-01 | Fingerprint keying | unkeyed | [T] reproduced |
| OD-02 | Mismatch supersession (F-1) | latest check wins | [T] reproduced, contradicts ADR text |
| OD-03 | Direct SQL on published rows | accepted by DB | [T] reproduced |
| OD-04 | 0004 destructive downgrade | drops data | [T] drill |
| OD-05 | Re-recognition revives approval (Q09) | counts again | [T] reproduced |
| OD-06 | Approval then mismatch | row kept, publish gate blocks | [T] C6, C6c |
| OD-07 | Lineage carve-out, statement-less drafts | narrower rule | [T] + ADR §6 text |
| OD-08 | Notice delivery | stored, not sent | [S] + [T] |
| OD-09 | 90-day grace | 90 days | [T] + [D] |
| OD-10 | 30-day notice | 30 days | [D] + [S] |
| OD-11 | 730-day qualification, loss review | 730, no review trigger | [T] cap + [D] |
| OD-12 | 730-day review horizon | 730 | [T] + [D] |
| OD-13 | Public search terms, overdue text | as shipped | [S] + [T] |
| OD-14 | Django 5.2.20 before #37 | #34 first | [T] pip-audit + live CI |

The policy memo asks the owner to answer 13 numbered items plus "Other choices" (`docs/CLINICAL_POLICY_DECISIONS.md`, "How to reply"). These map onto OD-01 to OD-14 as listed above. No reply has been given. No option is selected in this audit.

## 7. Threat-model limits (stated, not solved)

- **Unkeyed fingerprints** (`publication_sha256`, `check_fingerprint`, `qualification_fingerprint`): detect accidental change only. Anyone who can write the related tables can recompute a consistent chain (ADR 0245 Consequences). F-4 is the observed case.
- **Direct SQL and `QuerySet.update()`** bypass model guards (F-3). Public reads hide a changed row only when its fingerprint is not recomputed. Staff pages mark it invalid, and a publisher can still withdraw it.
- **Public read path does not read drafts** (ADR 0245 §9): it cannot compare the release with the approved draft, so it relies on the stored fingerprint and its frozen copies.
- **Lineage cursors** are signed but not encrypted; 1-hour max age. They carry no secret.
- **Concurrency**: locks ordered as documented in ADR 0245 Consequences. Permission rechecks are point-in-time reads (ADR 0195, 0197). The C6 ordering in logs uses Python `created_at`, not commit order [C].
- **Operator-run notices**: no scheduler, no delivery. Overdue content is not escalated.
- **Reviewer identity**: qualification entries record that a colleague checked someone; no licensing body is queried.
- **Synthetic data only.** Nothing here shows behavior on real clinical data, real licences, or real users.

## 8. Tests run and not run

Session-4 runs, with exact SHAs and environments: §14.1, §14.2, §14.3, §14.5, §14.6, §14.7 and §14.10. Session 4 also ran the browser test `daroobank.test_browser` (PR tree, 5.2.19, cluster 55434, database `ai04_browser_pr37`, `DAROOBANK_BROWSER_TESTS=1`, `daroobank.browser_test_settings`): `Ran 1 test in 205.069s`, `OK`, rc 0 (`logs/browser_pr37_519_55434.log`). Not run in session 4: live CI and GitHub checks.

### 8.1 Run in session 2 (carried forward, [C])

- Environments: PostgreSQL 16.2 at `127.0.0.1:55432`, UTF8. Venvs `venv-pr37` (Django 5.2.19), `venv-520` (5.2.20 overlay), `venv-pgserver`, `venv-audit` (pip-audit only). CI-equivalent env `/home/user/ai03/env-ci.sh`. Session-2 paths are absent in session 3.
- Trees: PR `82b5805e1008b8dfff142ae05d604926fcf2fa8b`; main `ba774e87449e376fcf750c3feff8345403fa6edc`; candidate (scratch only, PR SHA plus one line).
- Run: static gates §3.1; `clinical` full app on 5.2.19 and 5.2.20 (§3.4); browser Chromium on 5.2.20; restore and encrypted restore on 5.2.19 and 5.2.20; F-1, F-10, Q09, notice-count, public-privacy and C6 probes; stale-archive replay (F-10, opt-in); rollback drill F-2; pip-audit on frozen envs; npm ci and audit; docs link check.

### 8.1b Full-suite result, PR `82b5805e`, Django 5.2.20 ([T3], `logs/full_pr37_520.log`, `logs/SUMMARY.txt`)

- `full_pr37_520`: **`Ran 2237 tests in 1319.059s`, `FAILED (errors=54, skipped=10)`**, rc 1, DB `ai03_full520`, settings `daroobank.synthetic_test_settings`, run from the git-archive export `/home/user/ai03s3/pr37`.
- **Cause of the 54 errors [T3]:** each error is `subprocess.CalledProcessError: git ls-files` (exit 128) raised from `tracked_files()` in four plan-test modules, because the `git archive` export has no `.git` directory. These are export artifacts, not assertion failures.
- **Confirmation [T3]:** the four modules were run on a clean clone of the exact SHA (`/home/user/ai03s3/gitclone_pr37`, `git fetch refs/ai03/pr37`, checked out `82b5805e`, 797 tracked files, clean status). See §8.1d for the results (5.2.20: `Ran 213, OK`). The architecture module alone also ran `Ran 54, OK` on both 5.2.20 and 5.2.19 (`arch_clone_pr37_*.log`).
- **The 54 errors are four modules, not one:** `test_architecture_hosting_plan` (14), `test_backup_operating_service_plan` (17), `test_data_governance_plan` (13), `test_secrets_access_plan` (10). All four call `git ls-files` or read the tracked tree. In the clean clone, the four modules together (213 tests) were run: **5.2.20 `Ran 213, OK`** (`logs/plans_clone_pr37_520.log`).
- **Combined reading for PR `82b5805e` on 5.2.20:** the export run had 0 failures; its 54 errors all re-ran and passed in the clone; 10 skipped. This is a combined reading of two runs, not one run.

### 8.1c Full-suite result, PR `82b5805e`, Django 5.2.19 ([T3], `logs/full_pr37_519.log`)

- `full_pr37_519` (`venv-pr37`, DB `ai03_full519`, export `pr37`): **`Ran 2237 tests in 1389.266s`, `FAILED (errors=54, skipped=10)`**, rc 1. The same 54 `git ls-files` errors, in the same four modules (14, 17, 13, 10).
- Clone re-run of the four modules on 5.2.19 (`logs/plans_clone_pr37_519.log`): `Ran 213`, **`FAILED (failures=1)`**. The one failure is `daroobank.test_secrets_access_plan.EntropyTests.test_a_generated_key_carries_more_bits_than_any_literal_the_tree_accepts`. It is a **flaky test** (finding F-12, §4.11), not a deterministic defect. It compares a freshly generated random key with a fixed threshold, and it fails about 2.4% of the time (48 of 2,000 measured on PR `82b5805e`; 52 of 2,000 on `main` `ba774e8`). It passed in the full 5.2.19 export run and in the isolated 20/20 runs.
- **Combined reading, 5.2.19:** no deterministic failure. One intermittent failure in one clone run, with a measured failure rate of about 2.5% per run.

### 8.1d Clean-clone runs of the four modules, all trees ([T3])

| Tree | Django | Log | Result |
|---|---|---|---|
| `82b5805e` PR #37 | 5.2.20 | `plans_clone_pr37_520.log` | Ran 213, OK |
| `82b5805e` PR #37 | 5.2.19 | `plans_clone_pr37_519.log` | Ran 213, 1 flaky failure (F-12) |
| `03e37edc` PR #34 | 5.2.20 | `plans_clone_pr34_520.log` | Ran 213, OK |

Clones are `/home/user/ai03s3/gitclone_pr37` (`82b5805e`, 797 tracked files), `gitclone_pr34` (`03e37edc`, 778 tracked files) and `gitclone_main` (`ba774e8`, 778 tracked files). Each was cloned from the local repository with `git clone --no-hardlinks`, then `git fetch refs/ai03/*` where needed, and checked out detached. Clean status in each.

- The PR #34 full-suite result is in §8.4.

### 8.1a Run in session 3 ([T3], exact SHAs and environments)

- **Environments.** PostgreSQL 16.2 at `127.0.0.1:55432`, UTF8, data dir `/home/user/ai03s3/pgdata`, environment file `/home/user/ai03s3/env-ci.sh` (synthetic password). Git-archive exports, no git metadata changes: `/home/user/ai03s3/pr37` (`82b5805e1008b8dfff142ae05d604926fcf2fa8b`), `/home/user/ai03s3/main` (`ba774e87449e376fcf750c3feff8345403fa6edc`), `/home/user/ai03s3/pr34` (`03e37edc37037e779313624a4fb27465ca4cd105`). Venvs: `venv-pr37` (Django 5.2.19), `venv-pr34` (Django 5.2.20), `venv-audit` (pip-audit 2.10.1), `venv-pgserver`; image-equivalent `img-pr37` and `img-pr34`.
- **Static.** Refs fetched with `git fetch origin main` and `pull/37/head`, `pull/34/head`. `git archive` exports. Read-only source review; `authz_matrix.py` (AST/regex, read-only) → `authz_pr37.json`; grep sweeps for locks and templates.
- **Suites and probes.** See the §3.4 session-3 table: `clinical` 284 OK on 5.2.20; browser Chromium 1 OK on 5.2.20; restore 5 OK and encrypted 11 OK on 5.2.20; F-10 `4 != 3` on 5.2.20 and 5.2.19 (PR), main OK on 5.2.19; F-10 fix copy 24 OK; F-1 reproducer 3/3 failing on PR and 3/3 OK on candidate; F-1 visibility test passing on PR and failing on candidate; Q09 10 OK (ACCEPTED); rollback drill rc 0 with dump restore; image and full-lock pip-audit; npm ci.
- **Background full suites.** Full-app suites were queued after the `clinical` run (`/home/user/ai03s3/run_suites.sh`, `logs/SUMMARY.txt`): `full_pr37_520`, `full_pr37_519`, `full_pr34_520`. Their results are recorded in §8.4 when the summary is written. Until then they are **unknown**.

### 8.4 Session-3 full-suite results (background run `run_suites.sh`, `logs/SUMMARY.txt`, DONE 02:08:02Z)

| Run | Tree | Django | DB | Summary | rc | Log |
|---|---|---|---|---|---|---|
| `full_pr37_520` | PR `82b5805e` (export) | 5.2.20 | `ai03_full520` | Ran 2237, FAILED (errors=54, skipped=10) | 1 | `logs/full_pr37_520.log` |
| `full_pr37_519` | PR `82b5805e` (export) | 5.2.19 | `ai03_full519` | Ran 2237, FAILED (errors=54, skipped=10) | 1 | `logs/full_pr37_519.log` |
| `full_pr34_520` | PR #34 `03e37edc` (export) | 5.2.20 | `ai03_full_pr34` | Ran 2130, FAILED (errors=54, skipped=10) | 1 | `logs/full_pr34_520.log` |

- **Every full-suite error is the same `git ls-files` export artifact** in four modules (`test_architecture_hosting_plan` 14, `test_backup_operating_service_plan` 17, `test_data_governance_plan` 13, `test_secrets_access_plan` 10). There are no assertion errors and no other failures in the three full-suite logs, apart from the intermittent F-12 test, which passed in both full-suite exports.
- **Clean-clone rerun of the four modules:** PR `82b5805e` 5.2.20 Ran 213 OK; PR `82b5805e` 5.2.19 Ran 213, one intermittent failure (F-12, 2.4% per run measured); PR #34 `03e37edc` 5.2.20 Ran 213 OK (§8.1d).
- **Test counts differ:** PR #34 runs 2130 tests and PR #37 runs 2237 (107 more). That is consistent with PR #37 adding clinical tests, but this was not checked test by test.
- **Earlier suite runs on PR #37 5.2.20 in session 2** (2237, OK, rc 0) are carried forward [C] and are superseded in weight by these results, which were run in this session.
- **Status of "full suite passed":** not claimed as a single clean run. The honest status is: no test failure in any of the three full-suite exports; 54 errors caused by the export, cleared by a clean-clone rerun; one flaky test (F-12).

### 8.2 Carried forward (earlier campaign, 18:14–19:26Z, NOT new evidence)

- Full suite, Django 5.2.19, `Ran 2237, OK (skipped=10)`, rc 0 (`log_10b`). Full suite on 5.2.20 overlay, same count, rc 0 (`log_90c`). Skips: 5 restore drill, 2 encrypted restore, 1 Chromium, 1 stale-archive replay (opt-in), 1 search benchmark (not run).
- Concurrency C1–C9 on `ai03_conc` (`conc/` logs). C6 `conc_tests.py` `invariant_ok` is hard-coded and must not be cited.
- Focused clinical 269 OK (`log_80`). Permission and public 160 OK, 1 skip (`log_81`). Chromium 1 OK on 5.2.19 (`log_74`).
- Q03/Q10 caps (`log_52`) and the Q07 refusal.
- Live CI runs `51675749383` (django) and `51675742912` (compose): both FAILURE on the PR SHA.

### 8.3 Not run

- **Full 2237-test suite:** session-3 runs are queued (`full_pr37_520`, `full_pr37_519`, `full_pr34_520`). The status and counts are in §8.4. Until §8.4 is written, the full-suite result is **unknown** and is not claimed.
- **Chromium on Django 5.2.19**, and **Chromium on the PR's own pin**. Session 3 ran Chromium on 5.2.20 only.
- **C1–C9 concurrency suite** re-run in this session. Only C6 was re-run in session 2 [C].
- **Search benchmark** (skipped in the suite; not run).
- **Load test** described in ADR 0245 (100 seconds, eight writers). Not in the suite; not run.
- **Live CI re-run.** No new CI run was triggered; the observed runs are from the PR's existing checks.
- **Real data, production databases, real licences, external services.** None used; none authorized.
- **Patch application to any tracked branch.** Not done; the candidate and the F-10 pin are check-only, in disposable copies.
- **Forms and templates line-by-line** (§2 items 17 and 18). Structural and escaping passes only.
- **Restore on the PR's own pin (5.2.19) in session 3:** not re-run; carried forward [C].

## 9. Remaining risks

1. **F-1 (ADR contradicts code).** A later confirmed check by a second reviewer clears an earlier mismatch in the current code. Until OD-02 is ruled and the code and ADR agree, the PR cannot be treated as implementing ADR 0245 §2.
2. **F-10 (opt-in test fails on the PR tree).** A stale pin. Any CI job or owner run that enables the stale-archive replay fails on `82b5805e`.
3. **Known-vulnerable Django pin (5.2.19)** on the PR, with 7 advisories; live dependency audit fails. Resolved by PR #34 first (OD-14) or by a new tree.
4. **`compose` CI failure on `82b5805e`** is the same dependency-audit failure as `django` (§3.7). It is no longer unexplained, but it still fails on the PR's pin.
5. **Direct DB writer can alter published text** and recompute consistent fingerprints (F-3, F-4). Detection depends on staff checks, and public reads may serve the altered text.
6. **Q09**: a withdrawal does not void earlier approvals; re-recognition revives them.
7. **F-2**: destructive reverse of 0004 deletes all typed-statement evidence for good; only a pre-reverse dump recovers it.
8. **Notices are not delivered** and depend on a person running the command.
9. **Synthetic-only evidence.** No real clinical content or licence was tested.
10. **Policy values are unapproved proposals** (ADR 0245 Consequences). Passing tests are not policy approval.
11. **PR head branch name** (`arena/95be7ba5-daroobank-com`) differs from this session's branch (`arena/18e29e7b-daroobank-com`). Any PR-linked evidence must name the PR's real head SHA, `82b5805e`.
12. **F-12 flaky test** (low): a random-sample entropy test fails about 2.5% of runs on `main` and on the PR tree (§4.11). It can fail CI at random.
13. **`carry_statements` has no direct authorization** (defence in depth, §4.10). Safe today because its only caller is guarded.
14. **`review` view does not catch `DraftError`** (defensive, §4.9). Not reachable by static analysis.
15. **Session 4:** F-12 flakes about 2.9% of runs until the redesign is applied (§14.3). F-10 fails any opt-in replay run until the pin is fixed (§14.5). The Option A candidate changes approval behaviour and needs owner review (OD-02).

## 10. Patch proposals and disposable work

- **F-1 candidate:** `ai03_evidence/session2_2026-12-25/proposals/F1_candidate_NOT_APPLIED.patch`. Prepared in the disposable worktree `/home/user/ai03/wt-scratch`. Never committed. `git apply --check` succeeds on the PR tree; not applied.
- **F-1 and Q09 reproducers:** `wt-scratch/clinical/test_ai03_f1_regression.py` and `wt-q09/clinical/test_ai03_*.py` (session 2); `/home/user/ai03s3/wt-f1s3/clinical/test_ai03_f1_regression.py` and `wt-q09s3` (session 3). Scratch only; not in any tracked branch.
- **F-10 pin proposal (session 3):** `/home/user/ai03s3/F10_pin_3_to_4.diff`, applied only in disposable `/home/user/ai03s3/wt-f10fix`. Passes 24/24. Not committed, not applied to `main` or PR #37.
- **F-1 candidate (session 3 check):** applied only in disposable `/home/user/ai03s3/wt-f1s3c`. Not committed.
- **Session 4 proposals (disposable, not committed, not applied):** F-1 Option A (`trees/f1_candidate`; `ai03_evidence/session4/proposals/F1_option_a_candidate_v2.patch`), F-12 deterministic redesign (`trees/f12_candidate`; `F12_deterministic_redesign.patch`), F-10 pin 3→4 (`trees/f10_candidate`; `F10_pin_3_to_4.patch`).
- No F-4 or dependency patch was prepared. Those require owner decisions (OD-01/OD-03, OD-14) or a new tree. The dependency fix is adopting PR #34 first (OD-14), not a patch to PR #37. F-2 has a recovery design and a rehearsal, not a patch (`ai03_evidence/session4/F2_POPULATED_DATA_RECOVERY_DESIGN.md`).

## 11. Exclusion and status

- **PR #37: EXCLUDED FROM STAGE-A.** It remains excluded regardless of this verdict.
- **PR #39: EXCLUDED.**
- **No production deployment authorized.** No real clinical publishing activated.
- Stage-A scope (per the owner's brief) remains #34, #40/#41/#42, #35, #36, #38 (after clearance). Nothing was merged, retargeted, pushed or force-pushed.
- Main, the integration branch and other agents' branches were not changed.

## 12. Earlier mission (carried forward, not new evidence)

The 2026-12-25 extended audit (18:14–19:26Z) posted the consolidated PR comment with verdict NOT READY — TECHNICAL DEFECTS FOUND: https://github.com/daroobankcom-lab/daroobank.com/pull/37#issuecomment-8074550833. The earlier closeout recommended EXCLUDE FROM STAGE-A PENDING OWNER APPROVAL: https://github.com/daroobankcom-lab/daroobank.com/pull/37#issuecomment-8073055302. These are referenced only.

## 13. Sign-off

Verdict: **NOT READY — TECHNICAL DEFECTS FOUND.** PR #37 stays excluded. This document is an audit record, not an approval of any clinical policy, owner decision, or production use.

**Run status (session 3): INCOMPLETE on the time minimum.** The session-3 run began 2026-12-26T00:58:21Z. The 7,200 s minimum ends no earlier than 02:58:21Z. The last recorded step in this document is 02:08Z (about 70 minutes elapsed). The substantive work is complete, and no further work was added to pad the time. The verdict above is therefore reported with status INCOMPLETE, not as a completed run.

Deliverables in this session: this file; `AI03_CLINICAL_MIGRATION_ROLLBACK_EVIDENCE.md` (§7a session-3 rerun); `AI03_CLINICAL_TEST_AND_WORKLOG.md` (§9); `AI03_CLINICAL_OWNER_DECISION_REGISTER.md` (unchanged; OD-01 to OD-14 all OPEN, none selected). Evidence copies: `ai03_evidence/session3/`. Disposable patch proposals (not committed): F-10 pin 3→4 in `wt-f10fix`; F-1 candidate in `wt-f1s3c`.

Handoff to AI-00: PR #37 stays excluded from Stage-A. PR #39 stays excluded. No production deployment. No real clinical publishing. Nothing was merged, pushed, retargeted, or rewritten. Main, the integration branch and other agents' branches were not changed.

## 14. Session 4 (AI-04) addendum — 2026-12-26

Timer: session-4 start 2026-12-26T09:50:47Z (`ai03_evidence/session4/timer_start.json`). The 7,200 s minimum therefore ends no earlier than 11:50:47Z. The status of that minimum is stated in §0 and §14.11.

### 14.1 Refs, trees and environments (session 4, verified)

- PR #37 head `82b5805e1008b8dfff142ae05d604926fcf2fa8b`. Main `ba774e87449e376fcf750c3feff8345403fa6edc`. PR #34 head `03e37edc37037e779313624a4fb27465ca4cd105`. Refetched at 09:50:51Z; the local object store had lost the PR objects.
- Clean detached clones (`--no-hardlinks`, all clean): `trees/pr37` (`82b5805e`, 797 tracked), `trees/pr34` (`03e37edc`, 778), `trees/main` (`ba774e8`, 778).
- Disposable clones, never committed or pushed, never applied to a tracked branch: `trees/pr37_plus34` (branch `disposable/pr37-plus-pr34`, HEAD `5483feeeb5`, PR #34 merged into PR #37, 10 files); `trees/f1_candidate` (`disposable/f1-candidate-option-a`, base `82b5805e`, uncommitted v2 changes in 6 files); `trees/f1_on_merged` (`disposable/f1-v2-on-merged`, base `5483feeeb5`, v2 applied with `git apply --check` first); `trees/f12_candidate` (`disposable/f12-deterministic`, base `82b5805e`, uncommitted in 3 files); `trees/f10_candidate` (`disposable/f10-pin-3-to-4`, base `82b5805e`, uncommitted in 1 file).
- Environments: Python 3.11.2. `venv-pr37` = Django 5.2.19 (installed from `trees/pr37/requirements.txt` with `--require-hashes`). `venv-pr34` = Django 5.2.20 (from `trees/pr34/requirements.txt`). `pip check` clean on both. PostgreSQL 16.2 (pgserver 16.2 wheel) on 127.0.0.1: port 55432 for CI-equivalent runs (`env-ci.sh`, synthetic secret), port 55433 and 55434 for isolated runs (F-11). Every destructive run used a database created in that session, never a shared one.
- Patch files (plain text, saved to `ai03_evidence/session4/proposals/`): `F1_option_a_candidate_v2.patch` (sha256 prefix `921facba…`, current; supersedes `F1_option_a_candidate_v2.patch`, sha256 prefix `5ef1808a…`, v1, which added a separate test module and is kept only as history), `F12_deterministic_redesign.patch` (`42202a35…`), `F10_pin_3_to_4.patch` (`4b1b81c6…`).

### 14.2 F-1 — candidate with Option A, and why it differs from the session-2 candidate

- **Option A (candidate, OD-02 option a):** a recorded mismatch on a citation blocks approval, publication and reaffirmation, even after a later confirmation by another qualified reviewer. The change is in three places: `clinical/statements.py` (new helper `earlier_mismatch_recorded`, and the `publication_problem` skip also honours `earlier_mismatch`); `clinical/services.py` (`review_draft` raises `DraftConflict` before approving when the evidence has a recorded mismatch); `clinical/publications.py` (`publish_draft` raises `DraftConflict`; `source_mismatch` also returns True for an earlier mismatch on a published snapshot). The statement state stays `available`, so the staff warning is unchanged.
- **Difference from the session-2 candidate (§4.1).** The session-2 candidate changed `statement_state` to mark the state invalid. That broke `test_an_overridden_mismatch_stays_visible_to_staff` (287 tests, 1 failure). The session-4 candidate leaves `statement_state` alone. The visibility test passes on it (§14.3). This is a change of approach, not a claim that the earlier result was wrong.
- **Reproducer (session 4, 7 tests: `EarlierMismatchTests` in `clinical/test_statement_governance.py` in v2; in v1 a separate module `clinical/test_ai04_earlier_mismatch.py`).** On the unmodified PR tree (`82b5805e`, 5.2.19): 6 FAIL, 1 OK. The OK is the positive control (a clean citation still approves). The six failures: approval after mismatch-then-confirmation; a different approver; reaffirmation; withdrawal and re-recognition; a revision carrying a citation with mismatch history; and the visibility test, which fails there only because approval is not blocked yet (the warning check is not reached). On the candidate (5.2.20, `venv-pr34`): 7 OK. On the candidate (5.2.19, `venv-pr37`) the full clinical app: 291 OK. On the PR tree under Django 5.2.20 (`venv-pr34`, isolated 55433, `ai04_f1_pr520`): the same 6 FAIL, 1 OK. On the PR tree (5.2.19): clinical app 284 OK (baseline, same session).
- **Visibility.** `clinical.test_statement_governance.StaffPageTests.test_an_overridden_mismatch_stays_visible_to_staff`: PR tree OK, candidate OK (5.2.20 and, within the clinical run, 5.2.19).
- **Limits of the candidate.** It is a candidate, not a fix. It has not been reviewed by the owner (OD-02 is open). It does not address Q09 (§14.4). It does not address the direct-SQL route (F-3). It changes which approvals are possible, so a reviewer may need a fresh approval after a mismatch is recorded, which is the intended effect of Option A but is a product choice.
- **v2 (current candidate).** The tests are moved into the existing `clinical/test_statement_governance.py` instead of a new module, so the tracked-file and module counts do not move. Three guard citations are updated to the new code lines, in `docs/DATA_GOVERNANCE_PLAN.md` (`clinical/publications.py:562`, `:573`, `clinical/statements.py:530`) and in the matching site tuple of `daroobank/test_data_governance_plan.py`. Verified: `test_statement_governance` 92/92 OK. The `daroobank` app run (1205 tests) before the guard fix had 3 failures, all guard lines. After the guard fix, `test_data_governance_plan` 35/35 OK (`venv-pr34`, cluster 55432).
- **Full-suite result (candidate v2, PR #37 + Option A, Django 5.2.20, cluster 55432, `ai04_f1v2full`):** **`Ran 2244 tests in 1442.524s`, `OK (skipped=10)`, `Found 2244 test(s)`, `System check identified no issues`, rc 0** (log tail; started about 10:47Z, elapsed 1442.5 s per the run). Relative to the PR tree's 2237, the +7 are the new tests in `EarlierMismatchTests`.
- **Full-suite result (v2 applied to the merged tree PR #37 + PR #34, Django 5.2.20, cluster 55433, `ai04_f1m`, disposable `trees/f1_on_merged`, base `5483feeeb5`):** **`Ran 2244 tests in 1443.802s`, `OK (skipped=10)`, rc 0** (started about 10:47Z, elapsed 1443.8 s per the run).
- **Full-suite result (combined candidate: v2 + F-12 redesign + F-10 pin 3→4, all three patches applied with `git apply --check` first, Django 5.2.20, cluster 55432, `ai04_combo`, disposable `trees/combo`, base `5483feeeb5`):** `Ran 2245 tests in 1365.570s`, `OK (skipped=10)`, `Found 2245 test(s)`, rc 0. The +1 over v2 is the F-12 redesign's new test. F-10's fix changes a pin, not a test count. This is a candidate-level result only; the three patches are not applied to any PR branch.
- **Full-suite result (candidate v2 under the shipped Django 5.2.19, `venv-pr37`, cluster 55433, `ai04_f1v2_519`, `trees/f1_candidate`):** `Ran 2244 tests in 1366.187s`, `OK (skipped=10)`, rc 0. v2 passes on both Django pins.
- Hygiene: the untracked Q09 harness copy (`clinical/test_ai04_q09_cases.py`) was not present in `trees/f1_candidate` at check time (only a stale bytecode file remained, now removed). It is not part of the v2 patch and was never in the tracked tree.
- **Full-suite result (candidate v1, PR #37 + Option A, Django 5.2.20, isolated cluster 55433, database `ai04_f1full`, `venv-pr34`):** `Ran 2244 tests`, `FAILED (failures=17, skipped=10)`, rc 1 (`Found 2244 test(s)`). Relative to the merged-tree run (2237, OK), the 7 new tests pass. **All 17 failures are repository-wide inventory pins, not clinical behaviour.** They are: tracked-file population (`test_backup_operating_service_plan.py:745`, `:1111`; `test_database_connection_plan.py:520`; `test_architecture_hosting_plan.py:1228`), test-module count (`test_architecture_hosting_plan.py:1323`; `test_backup_operating_service_plan.py:1485`; `test_backup_recovery_plan.py:706` for two suites; `test_ci_supply_chain_plan.py:505`; `test_database_migration_plan.py:594`; `test_data_governance_plan.py:1228`; `test_mfa_implementation_plan.py:278`; `test_secret_rotation_plan.py:370`; `test_secrets_access_plan.py:1148`), and named guard lines that moved (`test_data_governance_plan.py:602`: `clinical/publications.py:562`, `:573`, `clinical/statements.py:530`). The new separate test module is what moves the module and file counts. A maintainer must update these pins to ship Option A. The candidate does not update them, so it is not mergeable as it stands.

### 14.3 F-12 — deterministic redesign of the entropy test

- **Root cause (measured).** `daroobank/test_secrets_access_plan.py:736` calls `get_random_secret_key()` (Django's generator: 50 draws with `secrets.choice` over the 50-character alphabet). The test asserts that the sampled Shannon entropy of one random key exceeds `max(accepted literal bits) - 20`. The threshold is 229.338 bits and the accepted literal is 249.338. A random 50-draw sample falls below the threshold about 2.9% of the time.
- **Probe, PR tree, 5.2.19 (`ai03_evidence/session4/proposals/entropy_probe_run.py`, N=2000):** `threshold=229.338 max_accepted=249.338 N=2000 fails=58 rate=2.9000% lowest_bits=218.277`. A second run: `fails=58 rate=2.9000% lowest_bits=218.809`. Session 3 measured 48/2000 on the PR tree and 52/2000 on main (carried forward, not re-run). The shape check itself never rejected a real draw: `accept_rejects 0` and `charset_or_len_bad 0` over N=2000.
- **Why the flake is in the test, not in the key.** The key space of the generator is 50 × log2(50) = 282.2 bits (asserted in the test). The flaky assertion measures the sample entropy of one draw, which is a poor proxy for key-space entropy. The generator is not weakened by this. The test claims more than it can guarantee.
- **Redesign (disposable clone `f12_candidate`, patch `F12_deterministic_redesign.patch`).** (1) The entropy comparison uses a fixed sequence through `unittest.mock.patch('django.utils.crypto.secrets.choice', ...)` that uses every alphabet character once, so it is deterministic (bits 282.19 > threshold). (2) A new test checks the real output deterministically: length 50, alphabet subset, and `accepted` for 50 real draws. The sampled-entropy claim is deliberately not asserted for real draws. (3) The count pinned in ADR 0238 (`(41 tests` → `(42 tests`) and in `docs/TESTING_STRATEGY.md` is updated. The record check in `RecordShapeTests` fails without that update, which is a real consequence of adding a test.
- **Full suite on the candidate (`trees/f12_candidate`, Django 5.2.19, `venv-pr37`, isolated cluster 55434, database `ai04_f12full`):** `Ran 2238 tests in 1421.450s`, `OK (skipped=10)`, exit 0. The 2238 is the 2237 of the PR tree plus the one new test.
- **Verification (session 4).** `test_secrets_access_plan` on the candidate: 42 tests OK (`venv-pr37`, 5.2.19, database `ai04_f12probe`). The changed test alone, looped 300 times in one process: 300 OK, 0 fail. Isolated run on 55434: 42 OK. PR tree, same module: 41 OK (the flake is probabilistic, so one pass proves little; the probe rate is the evidence).
- **Not done.** The redesign is not applied to any tracked branch. Owner or maintainer review is needed because it changes a test count pinned in an ADR.

### 14.4 Q09 — case table (OD-05, owner decision; no option selected)

Each case is a separate test method, so each runs in its own transaction (a first attempt that shared state across cases gave a wrong C3). Outcomes are recorded, not asserted as policy. Source: `ai03_evidence/session4/q09/test_ai04_q09_cases.py`, outputs `ai03_evidence/session4/logs/q09_pr37.json` and `q09_f1_candidate.json`.

| Case | Shape | PR `82b5805e`, 5.2.19 (identical under 5.2.20: `logs/q09_pr37_520.json`) | F-1 candidate, 5.2.19 |
|---|---|---|---|
| C1 | Approval by reviewer B; B withdrawn; B re-recognized; publish the old approval | ACCEPTED | ACCEPTED |
| C2 | Approval by B; B withdrawn; no re-recognition; publish | REFUSED DraftConflict (qualification not recorded, expired or withdrawn) | same |
| C3 | Control: approval by B; withdrawn; re-recognized; a fresh approval by another qualified reviewer; publish | ACCEPTED | ACCEPTED |
| C4 | Approval by B; B's qualification renewed with a new recognition entry (no withdrawal); publish the old approval | ACCEPTED | ACCEPTED |

Reading (no policy decided): C1 and C4 show that an earlier approval publishes again after a new recognition, with no new review. C2 shows that withdrawal alone blocks publication. C3 shows the expected path. The F-1 candidate changes none of these outcomes, because Q09 is a qualification question and not a mismatch question. OD-05 stays OPEN.

### 14.5 F-10 — fixture semantics and fresh evidence

- **Fixture semantics (static, `daroobank/synthetic_restore_fixture.py`, `daroobank/test_backup_recovery_plan.py` `fixture()` at 803–819).** The restored accounts are four: `synthetic-restore-author` and `synthetic-restore-reviewer` (created by `fixture()`), `synthetic-restore-publisher` (get-or-create in `build_cross_domain_fixture`, line 134), and `synthetic-qualification-manager` (created by `clinical/synthetic_test_support.py:15` through `qualify_reviewer`, which `build_cross_domain_fixture` calls at line 128). The qualification manager comes from the qualification fixtures that the PR adds (ADR 0245 scope). The pin `REPLAY_LIVE_SHAPE['accounts'] = 3` (line 181) does not count it. The test's `STALE` shape documents `accounts: 2` for the stale archive. Both are test-author assumptions, not measured live counts.
- **Fresh run (session 4, isolated cluster 55433, `DAROOBANK_RESTORE_TESTS=1`, `--settings=daroobank.restore_test_settings`, `PATH` with PostgreSQL tools, Django 5.2.19):** PR `82b5805e`: `AssertionError: 4 != 3 : the stale archive restored an unexpected accounts count`, rc 1 (`logs/f10_pr37_519_55433.log`). Candidate with pin 3→4 (`F10_pin_3_to_4.patch`): OK, rc 0 (`logs/f10_f10_candidate_519_55433.log`).
- **Classification.** A stale pin in the test, not a restore defect. The owner or maintainer must confirm that the fixture is correct and the pin should follow it. Whether a fixture change is preferable is not decided here.
- **Note.** The test is opt-in (`DAROOBANK_RESTORE_TESTS=1`). The merged-tree full suite (§14.7) does not set that flag, so it reports the test as skipped; the failure is therefore visible only to an operator who enables it.

### 14.6 F-2 — populated-data recovery design and rehearsal

The design is in `ai03_evidence/session4/F2_POPULATED_DATA_RECOVERY_DESIGN.md`. Session-4 rehearsal (isolated cluster 55433, databases `ai04_f2_*`, scripts `ai03_evidence/session4/f2_rehearsal/`):

- Drill (`run_drill.sh`, repointed to 55433 and `ai04_f2_drill`): DRILL_DONE, rc 0. Forward 0004, populate, populated dump, reverse to 0003, reapply 0004: each rc 0.
- Subset hash of pre-0004 rows, pre-0004 DB vs after-reverse DB: identical (`SUBSET IDENTICAL`).
- Loss (session 4 counts, same as session 3): statements 8, citations 6, checks 6, qualifications 5 (1 withdrawn), notices 2, publication snapshot and profession on pk4.
- **Rehearsed recovery from the populated dump:** all six tables equal to the populated source by row count and full-row MD5; public visibility identical (pk1, pk2, pk4 PUBLIC; pk3 NOT_PUBLIC). Reapplied database with no data: pk4 NOT_PUBLIC (fails closed).
- **Finding from the rehearsal:** the first recovery run copied citation checks before qualifications and failed with an FK violation, yet the script's overall rc was 0. Recovery tooling must stop on the first error. The corrected run is `f2_rehearsal/f2_recovery_rehearsal.log`.
- **Caveat.** The session-3 dump files are not in the workspace (only their hash list survived), so this rehearsal regenerated the dumps. Byte hashes differ from session 3 (`dump_1` 200,120 bytes vs 200,115). The comparison is logical.

### 14.7 Full test suites (session 4)

- **Merged tree, PR #37 + PR #34, Django 5.2.20:** `trees/pr37_plus34` (`5483feeeb5`), `venv-pr34`, port 55432, database `ai04_full_merge`, command `manage.py test --settings=daroobank.synthetic_test_settings`. Background process `full-suite-merged-tree-52295c9a`, log `ai03_evidence/session4/logs/full_merge_pr37_plus34_520.log`. Result: **rc 0; `Ran 2237 tests in 1387.165s`; `OK (skipped=10)`; `Found 2237 test(s)`; `System check identified no issues`** (log tail, `full_merge_pr37_plus34_520.log`, finished 10:19Z). The 10 skips are the opt-in modules, enabled by flags that this run did not set: browser (`DAROOBANK_BROWSER_TESTS`), search benchmark (`DAROOBANK_SEARCH_BENCHMARK`), restore set (`DAROOBANK_RESTORE_TESTS`), encrypted restore (`DAROOBANK_ENCRYPTED_RESTORE_TESTS`) and stale-archive replay (F-10, `DAROOBANK_RESTORE_TESTS`). So the default run does not show F-10. The count of 2,237 matches session 3's PR #37 Django 5.2.20 count, but the session-3 run had 54 errors from a non-git export; this run is on git clones and has none.
- **Candidate (PR #37 + F-1 candidate), Django 5.2.20:** `trees/f1_candidate`, `venv-pr34`, isolated port 55433, database `ai04_f1full`. Result: {{CAND}}
- The merged tree runs the F-10 test as skipped (opt-in). The browser test is not part of this default run. Session 4 ran it separately (`daroobank.test_browser`, PR tree, 5.2.19, cluster 55434): 1 OK in 205 s, after `npm ci --ignore-scripts` in `tests/browser` (registry allowed; scripts disabled).

### 14.8 Static references re-verified on `82b5805e` (session 4)

The line references in §2 and §4 were re-checked against the unmodified PR tree (`82b5805e`, `trees/pr37`, read-only). Verified exactly: `statements.py` 212 (`earlier_mismatch` annotation), 316 (`def publication_problem`), 533 (`def carry_statements`), 500 (`def record_citation_check`), 367 (`def checker_problem`), 225, 242; `publications.py` 35, 542, 586, 667, 704, 784, 792; `services.py` 48, 167, 210, 224; `qualifications.py` 17, 67, 103; `evidence.py` 44, 73. **Corrected in session 4:** line 220 is the assignment `citation.latest_check = checks.get(citation.pk)`, not a `citation['check']` read (the `'check'` dict is at 258); the empty-`contributor_ids` return of `statement_state` is at line 200, not 194–195 (194 is the docstring). Earlier list entries that name the old text are superseded by this note. Also verified:  `publications.py` 35, 542, 586, 667, 704, 784, 792; `services.py` 48, 167, 210, 224; `qualifications.py` 17, 67, 103; `evidence.py` 44, 73; `daroobank/validation.py` 20; `clinical/staff_views.py` 339; `models.py` 514; `test_backup_recovery_plan.py` 181, 971; `test_secrets_access_plan.py` 697, 736; `test_statement_governance.py` 1344, 1555; `daroobank/settings.py` 22.

### 14.9 Threat-model separation (session 4)

The earlier §7 lists limits in one list. Session 4 separates them by who the attacker or failure is, because each needs a different control.

| Actor | What it can do | What the PR protects | What it does not protect | Where decided |
|---|---|---|---|---|
| A. Honest staff under a mistaken process | Approves after a mismatch is recorded by another reviewer; runs a reverse on a populated database | Gates on the newest check; qualification checks; `require_staff` per action | Earlier mismatches (F-1, Option A candidate); a populated reverse (F-2) | OD-02, OD-04 |
| B. Authenticated staff acting outside policy through the app | Publishes an approval after a qualification is withdrawn and re-recognized (Q09); self-approval is refused | Author, contributor, lineage and self-record refusals (tests pass); service and DB checks | Q09 revival; recovered approvals are not re-checked | OD-05, OD-06, OD-07 |
| C. Privileged database writer | Direct SQL `UPDATE` on a published row; recomputes fingerprints (F-3, F-4) | Staff `valid_publication` check; DB constraints on the typed rows | Public read can serve altered text when fingerprints are recomputed; no trigger | OD-01, OD-03 |
| D. Public, unauthenticated reader | Reads the public routes and search | No internal tokens in public output; `@require_safe`; no-store and noindex headers; withdrawn content 404s | Search terms and overdue text are public inside the grace period | OD-13 |
| E. Supply chain and environment | Ships a vulnerable Django pin | The PR #34 pin (5.2.20) has no Django advisories | The PR's own 5.2.19 pin has 7 Django advisories (§14.10) | OD-14 |

Limits stated, not solved: a privileged writer is outside what the application can prove (C). The notices are not delivered by the system (operator-run). Synthetic data only: no real clinical content was tested.

### 14.10 Dependency audit (session 4, `pip-audit` 2.10.1, frozen environments)

- `venv-pr37` (5.2.19): 14 findings across 2 packages. Django 5.2.19: 7 distinct advisories (`CVE-2026-132092`, `CVE-2026-132809`, `CVE-2026-115868`, `CVE-2026-127929`, `CVE-2026-124827`, `CVE-2026-119642`, `CVE-2026-125673`). `setuptools 66.1.1`: 7 entries, 4 distinct advisories (`PYSEC-2025-49`, `PYSEC-2026-1918`, `PYSEC-2026-3447`, `GHSA-xmj3-9gf7-h52w`). The `setuptools` package is in the venv only; it is not in `requirements.txt`. It is environment tooling and not a PR runtime pin.
- `venv-pr34` (5.2.20): Django has no advisories. The same `setuptools` tooling entries appear, for the same reason.
- Files: `ai03_evidence/session4/logs/pip_audit_519_s4.json`, `pip_audit_520_s4.json`. Frozen lists: `freeze_519.txt`, `freeze_520.txt`.
- Session 3 reported the same 7 Django advisories on 5.2.19 (carried forward); session 4 re-measured them.

### 14.11 Status

Verdict: **NOT READY — TECHNICAL DEFECTS FOUND** (unchanged). Session-4 time status: INCOMPLETE on the 7,200 s minimum (stopped 11:36Z, 6,320 s elapsed). The defects are F-1 (ADR contradicts code; candidate only), F-10 (stale pin; fix proven only in a disposable clone), and the PR's Django 5.2.19 pin (7 advisories; PR #34 is the fix). F-12 is a flaky test with a proven redesign, not applied. Session-4 test state: the F-1 v2 candidate passes its full suite on both Django pins and on the merged tree (2244 OK each); the combined candidate passes (2245 OK); the browser test passes (1 OK, PR tree). These are passing results for candidates and a test, not approval of any policy. F-2 has a rehearsed recovery procedure, but the policy decision (OD-04) is open. Q09 (OD-05) is recorded and open. PR #37 stays EXCLUDED FROM STAGE-A. This is not production readiness. No real clinical publishing was activated.

### 14.12 F-11 — isolated test databases (session 4)

- **Finding (session 3, carried forward, details not re-collected).** Two full suites run on one PostgreSQL cluster at the same time collided. Django's test database name is derived from the configured database name, so suites that share a name and a cluster interfere. This is a test-harness defect, not a clinical behaviour finding. It makes concurrent full runs unreliable.
- **Session-4 practice.** Each full run had its own cluster and its own name: `55432` (`ai04_full_merge`, `ai04_f1v2full`, `ai04_combo`), `55433` (`ai04_f1full`, `ai04_f1m`, `ai04_f1v2_519`), `55434` (`ai04_f12full`, `ai04_browser_pr37`). Two full runs were in progress at once (55432 and 55433), and both completed with the expected counts. Destructive steps used only these new databases. No run used a production or shared database.
- **Not done.** No automated check in the repository enforces unique test database names. That would be a maintenance item, not a clinical item, and is not proposed as a patch here.

## 15. Session 5 (AI-03) addendum — 2026-12-28, candidate completion

Timer: start `2026-12-28T20:01:38Z` (`ai03_evidence/session5/timer_start.json`). Earliest end `22:01:38Z`. Active-work total and status are in §15.6. Worklog: `ai03_evidence/session5/worklog.md`.

### 15.1 Verdicts (two separate verdicts; neither is production readiness)

- **PR #37 as shipped (`82b5805e`): NOT READY — TECHNICAL DEFECTS FOUND.** Unchanged. The defects are F-1 (ADR contradicts code), F-10 (stale pin, failing on the PR tree), F-12 (flaky test, measured 44/2000 this session), F-2 (reverse of 0004 drops populated data), and the 5.2.19 Django advisories. PR #37 stays EXCLUDED FROM STAGE-A.
- **Candidate (PR #37 + PR #34 + session-5 final patch, base `0268a0c`): NOT READY — TECHNICAL DEFECTS FOUND** (session-5 correction: the final full suite is not green, 14 inventory-pin failures; see §15.4.) The earlier CONDITIONALLY READY wording is withdrawn. Conditions the owner must still meet after the suite passes: (1) OD-02 decided (F-1 candidate is option (a), not approved); (2) OD-04 decided (F-2: the reverse is still destructive; the dump-and-restore procedure is tested but is not a code guard); (3) OD-05 decided (Q09 tests pin the as-shipped behaviour); (4) a qualified Persian clinical content review of every public and staff label (`ai03_evidence/session5/CLINICAL_UI_REVIEW_S5.md`); (5) a final full-suite result on the candidate that passes (see §15.4). The Clinical module stays excluded from public production until these are done.

### 15.2 Final patch and its base

- `ai03_evidence/session5/proposals/S5_clinical_candidate_final.patch`, sha256 `a275a9078f7d7ec3a5fbd54944c67d805c3328af951f66e12447d48a88fcb2ea`, 11 files, +245/−16, base `0268a0cea25300ecebb29c983ef18c244074ecc1` (PR #37 `82b5805e` + PR #34 `03e37edc`, merged in the disposable tree `trees/merged`). `git apply --check` passes on a fresh clone of that base. Contents: F-1 v2 (Option A candidate, OD-02), F-12 deterministic redesign, F-10 pin 3→4, the F-1 R3 tests, and the Q09 lifecycle module.
- Not committed to the repository. Not applied to any PR branch. The repository working branch is unchanged.

### 15.3 Results measured this session (fresh, exact environment)

| Item | Environment | Result | Log |
|---|---|---|---|
| Clinical suite, candidate | `trees/merged`, Django 5.2.20, cluster 55434 | 291 OK | `s5_candidate_clinical_55434.log` |
| Authz matrix + session lifecycle + concurrency + Q09, candidate | same | 42 OK | `authz_concurrency_q09_candidate_s5.log` |
| F-1 EarlierMismatchTests, candidate | same | 9 of 9 OK | `f1_r3_candidate_s5.log` |
| F-1 EarlierMismatchTests, PR #37 code (test module copied in) | `trees/pr37_probe`, 5.2.20 | 7 FAIL, 2 OK (controls) | `f1_probe_on_pr37_s5.log` |
| F-12 loop, candidate | 3 independent processes × 300 | 900/900 OK | `f12_loop_candidate_3x300.log` |
| F-12 unpatched rate, PR #37 | probe N=2000 | 44 failures (2.2%) | (console, §F-12 in `F12_AND_Q09_EVIDENCE.md`) |
| Q09 lifecycle (as shipped) | candidate | 4 of 4 OK | `q09_lifecycle_s5.log` |
| Browser (Chromium), candidate | `daroobank.test_browser`, cluster 55434 | 1 OK (171 s) | `browser_candidate_s5.log` |
| F-2 populated rehearsal | cluster 55434 | recovery IDENTICAL on 10 tables; reverse loses 4+4+4+2 rows and 4 columns | `f2_rehearsal.log` |
| Empty DB migrate forward / reverse 0004 / re-forward | cluster 55434 | rc 0 / 0 / 0 | (console, worklog) |
| F-11 two concurrent runs, same cluster | 55434 | both 4 OK (random test DB names) | `f11_concurrent_a/b.log` |

### 15.4 Full suites (exact)

- **Candidate, final tree (`0268a0c` + final patch), Django 5.2.20, cluster 55433:** **2251 run, FAILED (failures=14, skipped=10)**, log `ai05/logs/s5_final_candidate_full_55433.log`, 1546 s. All 14 are count-pin assertions in plan test modules (`test_architecture_hosting_plan`, `test_backup_operating_service_plan` (3), `test_backup_recovery_plan` (2 suites), `test_ci_supply_chain_plan`, `test_data_governance_plan`, `test_database_connection_plan`, `test_database_migration_plan`, `test_mfa_implementation_plan`, `test_secret_rotation_plan`, `test_secrets_access_plan`). Each is off by exactly one: the patch adds one test module (`clinical/test_q09_lifecycle.py`) and tracked files, but these pins were not updated. They are inventory pins, not behaviour; the candidate is **not green** and the patch was not changed after recording its checksum. Fix would be a further, separately labelled patch.
- **PR #37 as shipped (`82b5805e`), Django 5.2.19, cluster 55434:** **2237 OK (skipped=10)**, Django 5.2.19, log `ai05/logs/s5_pr37_shipped_full_519_55434.log`, 1563 s. The PR #37 tree satisfies its own pins; the 14 failures occur only on the candidate.
- **Intermediate candidate run (pre-R3 and pre-Q09, superseded):** **2245 run, FAILED (failures=14, skipped=10)**, log `ai05/logs/s5_candidate_full_55433.log`. Same 14 count-pin failures, before the Q09 module; superseded, not cited as final.

### 15.5 Standalone reports

- `AI03_CLINICAL_MIGRATION_ROLLBACK_EVIDENCE.md` §9 (session 5 F-2 rehearsal).
- `AI03_CLINICAL_OWNER_DECISION_REGISTER.md` session-5 note (all 14 OPEN).
- `ai03_evidence/session5/`: F-2 strategy, F-10/F-11 evidence, F-12/Q09 evidence, F-1 final evidence, UI review, worklog, handoff, logs, proposals.

### 15.6 Time status

at 20:43:00Z, 2,482 s elapsed of 7,200 s required (earliest valid end 22:01:38Z). Verdict INCOMPLETE. Waiting time for the suites is not counted as active work.
