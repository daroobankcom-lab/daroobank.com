# AI-03 — Final clinical validation and exclusion closeout

**PR:** #37 — Require checked evidence and qualified reviewers for clinical statements
**Branch:** `arena/95be7ba5-daroobank-com`
**Exact head SHA (refreshed live):** `82b5805e1008b8dfff142ae05d604926fcf2fa8b`
**Base:** `main` at `ba774e87449e376fcf750c3feff8345403fa6edc`
**PR state (refreshed live):** `OPEN`, `mergeable=MERGEABLE`, `mergeStateStatus=UNSTABLE` (checks failing, not a textual merge conflict)
**Closeout date:** 2026-12-25
**Session branch for this file:** `arena/18e29e7b-daroobank-com` (at `ba774e8`, does not contain PR #37)

> **Recommendation: EXCLUDE FROM STAGE-A PENDING OWNER APPROVAL.**
>
> PR #37 MUST remain excluded from the Stage-A local-review candidate and from any production deployment until the repository owner explicitly approves (1) the clinical model expansion and (2) the irreversible rollback/data-loss implications of `clinical/0004`, in addition to the policy values in `docs/CLINICAL_POLICY_DECISIONS.md`.
>
> Passing tests are technical evidence only. They do not constitute policy approval and do not authorize activation of Clinical in Stage-A or production.

---

## 1. Scope and restrictions compliance

This closeout is a **read-only verification and reporting** task. The following were **not** done:

- PR #37 was **not** merged, retargeted, rebased, or history-rewritten.
- No clinical policy was modified.
- Reviewer qualification rules were **not** changed.
- Migration history was **not** rewritten and rollback behavior was **not** changed.
- No new application-code commits were pushed.
- No shared, integration, or production database was used. No destructive migration test was run in this session.
- The full test campaign was **not** repeated. The head SHA is unchanged from the previously validated head, so per instructions the prior isolated campaign results below are carried forward as the completed evidence, clearly separated from live CI state.

The only actions taken were: live GitHub refresh (`gh pr view`, `gh pr checks`, `gh api`), read-only inspection of the PR #37 branch via `git show`/`git diff` (no checkout of clinical code into the session branch), creation of this report file, and (if successful) one PR #37 comment containing this final evidence report.

---

## 2. A — PR #37 refresh (live)

| Item | Live value |
|---|---|
| PR number / title | #37 — Require checked evidence and qualified reviewers for clinical statements |
| URL | https://github.com/daroobankcom-lab/daroobank.com/pull/37 |
| Head branch | `arena/95be7ba5-daroobank-com` |
| Head SHA | `82b5805e1008b8dfff142ae05d604926fcf2fa8b` (matches the previously reported SHA; **unchanged**) |
| Base | `main` |
| State | `OPEN` |
| Mergeable / merge state | `MERGEABLE` / `UNSTABLE` |
| Updated | 2026-12-25T12:54:46Z (at time of refresh) |
| Diff vs `ba774e8` | 111 files changed, 5,864 insertions, 683 deletions (22 files under `clinical/`, 25 under `docs/`, remainder in `daroobank/test_*`, `catalog/`, `templates/`, `README.md`, `docs/openapi.json`) |

The branch head was also confirmed via `gh api .../branches/arena/95be7ba5-daroobank-com` → `sha=82b5805e1008b8dfff142ae05d604926fcf2fa8b`.

**Stage-A context (unchanged):** PR #34 (Django 5.2.20), PR #40/#41/#42 (manual catalog), PR #35 (normalized IRC), PR #36 (local Windows/Docker review), and PR #38 (Source Intelligence, after clearance) are the intended Stage-A set. PR #37 Clinical and PR #39 Pricing remain excluded. No production deployment is authorized.

---

## 3. B — Exact failing CI step (verified, not assumed)

### 3.1 Live CI state for PR #37

`gh pr checks 37` reports **both jobs fail**:

- `compose` — **fail** — run `51675742912`, job `159738761483`
- `django` — **fail** — run `51675749383`, job `159738782506`

`statusCheckRollup` contains **four completed `FAILURE` check runs** across two workflow runs, both on head `82b5805e1008b8dfff142ae05d604926fcf2fa8b`:

| Run | Event | Workflow | Jobs |
|---|---|---|---|
| `51675749383` | `pull_request` | Development checks | `django` FAILURE, `compose` FAILURE |
| `51675742912` | `push` | Development checks | `django` FAILURE, `compose` FAILURE |

**GitHub CI is not green.**

### 3.2 Exact failing steps

Verified via `gh api .../actions/runs/<id>/jobs` (step-level conclusions):

**`django` job** — every step succeeds **except one**:

- ✅ Set up job, Initialize containers, checkout, setup-python
- ✅ Check direct runtime pins, Install dependencies, Reject an incorrect artifact hash
- ✅ Check dependencies and configuration
- ✅ **Run synthetic tests on PostgreSQL**
- ✅ Prepare matching PostgreSQL clients for isolated restore drill
- ✅ **Run isolated synthetic restore drill**
- ✅ **Run isolated synthetic encrypted restore probe**
- ❌ **FAILURE: `Audit resolved Python application dependencies`** (`pip-audit --strict -r requirements.txt`)
- ⏭️ Skipped (never reached): setup-node, Install browser test dependencies, Audit browser test dependencies, **Run isolated synthetic Chromium tests**

**`compose` job** — every step succeeds **except one**:

- ✅ Set up job, checkout, setup-python, Prepare synthetic build-context probes, Validate and start development stack
- ❌ **FAILURE: `Audit Python packages installed in development image`**
- ⏭️ Skipped: Check volume survives normal shutdown

So on PR #37, the **full synthetic test suite and both restore drills pass in CI**; the jobs stop only at the Python dependency audit. The Chromium step does not run in CI on this head because the audit fails first.

### 3.3 Root cause

PR #37 still pins **Django 5.2.19** (`requirements.txt` / `requirements.in` on `82b5805`):

```
Django==5.2.19
```

The audit therefore reports the seven known Django 5.2.19 advisories (see PR #34 body for the CVE list). PR #34 upgrades Django to **5.2.20** and is **green** (`django` pass, `compose` pass, run `51160109276`). The PR #37 body itself states: “Both CI jobs now stop only at the audit of Django 5.2.19, which #34 upgrades.”

### 3.4 Comparison with PR #40 / #41 / #42 (verified, not assumed)

The mission required verifying rather than assuming identity with PR #40/#41/#42. Live check:

| PR | Head | Django pin | `django` job | `compose` job | Failing step(s) |
|---|---|---|---|---|---|
| #37 | `82b5805` | 5.2.19 | fail | fail | Audit resolved deps / Audit image packages |
| #40 | `6dc171d` | 5.2.19 | fail | fail | **Same two audit steps** |
| #41 | `93de190` (stacked on #40) | 5.2.19 | fail | fail | **Same two audit steps** |
| #42 | `d66efef` (stacked on #40) | 5.2.19 | fail | fail | **Same two audit steps** |
| #39 | `1ec73b9` | 5.2.19 | fail | fail | **Same two audit steps** |
| #34 | `03e37ed` | **5.2.20** | **pass** | **pass** | — |
| #35 | `11149f7` | **5.2.20** | **pass** | **pass** | — |
| #36 | `7ccb0d7` | **5.2.20** | **pass** | **pass** | — |
| #38 | `c956d56` | **5.2.20** | **pass** | **pass** | — |

**Conclusion:** PR #37’s failure **is** identical in step and root cause to PR #40/#41/#42 (and #39): all pin Django 5.2.19 and fail only at the dependency audit. This was verified from live step data, not assumed. The fix is PR #34 (Django 5.2.20), which must merge first. PR #35/#36/#38 already carry 5.2.20 and are green.

---

## 4. C — Prior final-report comment status

A prior AI-03 closeout comment **already exists** on PR #37:

- Comment ID `8066810850`, created `2026-12-25T12:54:46Z`, titled “AI-03 — Final clinical validation closeout”.

That comment correctly reports the head SHA, local evidence, CI failure, `clinical/0004` reverse behavior, and the 13 open policy questions. However, it does **not** contain the exact required recommendation string `EXCLUDE FROM STAGE-A PENDING OWNER APPROVAL` (verified: zero matches), and this deliverable file did not yet exist.

**Disposition:** this file and the new PR #37 comment published alongside it are the **authoritative final report**. They complete the prior comment by adding the exact required recommendation, the verified step-level CI comparison with PR #40/#41/#42, the full owner-decision grouping, and the conflict-footprint classification. The prior comment is not deleted or edited; this report supersedes it for Stage-A gating purposes.

Earlier PR #37 comments (for traceability, not repeated here): AI-00 ADR 0245 reservation (`7982942367`), AI-03 count requests (`8011073596`, `8031255203`), `ec1dfa2` push note (`8035497383`), hardening push note (`8048343491`).

---

## 5. D — Reconciliation: local vs CI evidence

### 5.1 Newly run in this closeout

**None.** The head SHA (`82b5805`) is unchanged, so the full campaign was not repeated per instructions. No new test, restore, browser, migration, or audit run was executed in this session. All test numbers below are **prior isolated local evidence** for the exact head (or, where noted, the head merged locally with PR #34), carried forward without re-attribution.

### 5.2 Prior isolated local evidence (exact head `82b5805`, disposable synthetic PostgreSQL 16.2 UTF-8 databases)

| Area | Result | Django | Notes |
|---|---|---|---|
| Full synthetic suite | **2,237 tests OK, skipped=10, 0 failures** (1,366.074 s) | 5.2.19 | Isolated clean checkout of exact head |
| Full synthetic suite | **2,237 tests OK, skipped=10, 0 failures** (1,379.665 s) | 5.2.20 | Same application code, 5.2.20 environment (head merged locally with #34) |
| Focused clinical governance suite | **85 tests OK** | — | `clinical/test_statement_governance.py` area |
| Clean inventory suites | **213 tests OK** | — | — |
| Synthetic restore drill | **5 tests OK** | — | Opt-in, isolated |
| Encrypted restore + restore guards | **11 tests OK** | — | Opt-in, isolated |
| Chromium smoke | **OK** (142.735 s) | 5.2.20 | Django 5.2.19 run also OK; **local only** — CI Chromium step is skipped on this head (see §3.2) |
| Migration / schema | `migrate --noinput`, `check`, `makemigrations --check --dry-run`, `inspect_postgresql_schema` succeeded; `no_selected_issues` | — | No model changes detected |
| Compile / diff | `compileall`, `git diff --check` succeeded | — | — |
| Runtime / deps | Runtime lock verification, `pip check` succeeded | — | — |
| `pip-audit` | **Zero advisories** | 5.2.20 | Against 5.2.20 lock; against PR’s unchanged 5.2.19 requirements: **7 known advisories** |
| Browser deps | `npm audit`: **zero vulnerabilities** | — | — |

Additional trial-merge evidence recorded in the PR body (not re-run here): head merged locally with #34 (5.2.20) → 2,237 tests, 10 skipped; with #34+#36 → 911/912 clinical/catalog/pricing/privacy tests pass, 1 skipped; with #34+integration branch → 910/912 pass, 1 skipped (other needs changelog entry kept). Upgrade of a `main`-filled database changes no existing row; reverse+reapply leaves typed-statement versions hidden.

### 5.3 Live CI evidence (separate from local)

| Area | CI result on `82b5805` |
|---|---|
| Synthetic tests on PostgreSQL | ✅ **Pass** (both `django` jobs) |
| Isolated synthetic restore drill | ✅ **Pass** |
| Isolated synthetic encrypted restore probe | ✅ **Pass** |
| Python dependency audit | ❌ **Fail** (Django 5.2.19 advisories) — sole failing step |
| Chromium tests | ⏭️ **Skipped** (audit fails first; local Chromium PASS above is not CI evidence) |
| Overall | ❌ **FAILURE** (4 FAILURE check runs) |

### 5.4 Reconciliation rules applied

- **Local ≠ CI.** Local 5.2.20 zero-advisory and Chromium PASS do not make GitHub CI green. CI remains red until PR #34 (5.2.20) merges and the branch is re-run.
- **Django version is always stated.** 2,237/10-skipped holds on both 5.2.19 and 5.2.20 locally; CI runs on 5.2.19.
- **No cross-branch attribution.** Counts above are for `82b5805` (and its local #34 merge). PR #34’s own 2,130-test run is a different tree and is not attributed to #37.
- **Skipped tests are the opt-in restore/browser tests** (10 skipped in the full run), run separately and passing locally.
- The earlier local worktree was removed/reset during validation; the stable build without PR #37 was not reconstructed. Nothing in this closeout depends on that worktree.

---

## 6. E — Migration `clinical/0004`: forward / reverse / data loss (reaffirmed)

**File:** `clinical/migrations/0004_statement_evidence_and_governance.py` (on PR #37 branch only; `main` has `0001`–`0003` only)
**Dependencies:** `('clinical', '0003_editorial_publication_lifecycle')`, `swappable_dependency(AUTH_USER_MODEL)`

### 6.1 Exact operations (verified by reading the file)

| Operation | Count | Detail |
|---|---|---|
| `CreateModel` | 5 | `ClinicalCitationCheck`, `ClinicalReviewerQualification`, `ClinicalReviewNotice`, `ClinicalStatement`, `ClinicalStatementCitation` |
| `AddField` | 16 | 4 on `ClinicalPublication` (`change_kind`, `change_note`, `reviewer_profession`, `statements_snapshot`); FK fields on `ClinicalCitationCheck`, `ClinicalReviewerQualification`, `ClinicalDraftReview`, `ClinicalPeriodicReview`, `ClinicalReviewNotice`, `ClinicalStatement`, `ClinicalStatementCitation` |
| `AddConstraint` | 18 | Check/unique constraints on publications, qualifications, notices, statements, citations, checks |
| `AddIndex` | 1 | `clinical_qual_reviewer_pk_idx` |
| `RunPython` / `RunSQL` / `SeparateDatabaseAndState` / `elidable` | **0** | No data operation, no elidable state |

### 6.2 Forward behavior

- Adds tables and columns only. **No existing row is rewritten.**
- Earlier publications keep their fingerprints and stay public unless more than 90 days overdue.
- Approvals recorded before this change have **no qualification** and cannot be published until the approval is repeated.

### 6.3 Reverse behavior — destructive, no data preservation

Django auto-reverses each operation. There is **no data-preserving reverse**:

- Reversing the 5 `CreateModel` operations **drops the 5 new tables**.
- Reversing the 16 `AddField` operations **removes the added columns** (including `ClinicalPublication.statements_snapshot` and the qualification FKs on reviews).
- Reversing constraints/index drops them.

**Data-loss consequences of `migrate clinical 0003` (or any rollback past `0004`):**

- Permanently deletes all rows in `ClinicalStatement`, `ClinicalStatementCitation`, `ClinicalCitationCheck`, `ClinicalReviewerQualification`, and `ClinicalReviewNotice`.
- Permanently deletes data in added fields (notably `ClinicalPublication.statements_snapshot`, `change_kind`, `change_note`, `reviewer_profession`, and qualification links on `ClinicalDraftReview` / `ClinicalPeriodicReview`).
- **Reapplying the migration does not reconstruct deleted rows or field data.** Tables/columns return empty.
- After a reverse+reapply cycle, versions with typed statements stay hidden (per PR-body trial evidence).

### 6.4 Mandatory handling

- **Never** run this reverse against Stage-A, the stable build, a shared/integration database, or production.
- Use **disposable PostgreSQL databases only** for any forward/reverse testing.
- The migration was **not** modified to hide or suppress this behavior, and must not be.
- The repository owner must explicitly approve these rollback/data-loss implications before PR #37 can enter Stage-A. This is a Stage-A gate, independent of test results.

---

## 7. F — Policy file status (reconfirmed unapproved)

**File:** `docs/CLINICAL_POLICY_DECISIONS.md` — exists **only on the PR #37 branch**. It does **not** exist on `main` or on the session branch (`arena/18e29e7b` at `ba774e8`).

Header (verbatim status):

> Date: 2026-12-23, two questions added 2026-12-24. Status: **nothing here is approved.** The clinical workflow in ADR 0245 is built and tested with invented data only. It uses starting values so that it can run; they are proposals until you confirm them. Do not enter or publish real clinical content before then.

ADR 0245 (`docs/ARCHITECTURE_DECISIONS/0245-clinical-statement-evidence-and-reviewer-qualification.md`) status is likewise **“development-only implementation”** and states: “The seven sections, the two accepted professions, 90 days of grace, 30 days of notice and 730 days of qualification validity are proposals. The owner has not approved them.”

**Therefore: passing tests do not constitute permission to activate Clinical in Stage-A or production.** The file remains unapproved at closeout.

---

## 8. G — Owner decisions required before any later Clinical inclusion

No item below is decided by tests. The owner must explicitly approve each before PR #37 enters Stage-A (and, separately, before any production use). Grouped per the mission:

### G1. Clinical model expansion (Stage-A gate)
- Approve the expansion itself: 5 new models/tables, 1 new permission (`manage_clinicalqualification`), 6 new staff routes, 1 migration (`clinical/0004`), no new public route.
- Approve the clinical taxonomy, audiences, and credentials expansion (PR #33 requires owner authorization before the model expands).
- Approve the seven sections (indications, contraindications, warnings, adverse effects, interactions, dosage, special populations) or name additions/removals (mechanism, storage, overdose, counselling currently have no section; each needs a migration). *[Policy Q1]*

### G2. Qualified reviewer rules
- Are **pharmacist and physician** sufficient? Does any section need a particular profession or specialty? (Currently either may approve any section.) *[Q2]*
- Licence verification level: colleague record only, manual outside licence check by a named person (recommended), or automatic check (none identified; do not assume). Who is responsible? *[Q3]*
- Maximum qualification-entry duration: 730 days (current) vs 365 days (recommended), never past the licence’s own end date. *[Q6, duration part]*

### G3. Evidence requirements
- Separate source checker and approver: never / dosage+contraindications only / always? (Currently one qualified person may both check and approve; writer+reviewer+publisher is the minimum.) *[Q11]*
- End the older “no interaction” route (free-text “no interaction, confirmed by source” without an opened source) before real content? *[Q8]*
- Patient-group free text (including on `not_assessed` statements): accept with reviewer catch, or move to a fixed clinician-supplied list? *[Other choices]*

### G4. Approval / reaffirmation standards
- Public grace period after review date: 90 days for everything (current) vs 30 days / 0 days for dosage+contraindications (recommended split). Longest public-without-review is ~820 days (730-day horizon + 90-day grace). *[Q4, days part]*
- Does a recorded source mismatch hide published text automatically? (Currently no; mismatch blocks approval/publication/reaffirmation but does not hide.) *[Q4, hide part]*
- Notice interval before review date: 30 days (current) vs 60 days (recommended). *[Q5]*
- Notices: manual `record_clinical_review_notices` command (current) vs daily schedule before launch (recommended). No email/SMS is sent. *[Q7]*
- Refuse reaffirmation while a source is recorded as `inaccessible`? (Currently allowed; only `mismatch` blocks.) *[Q12]*
- Later rejection of an already-public text: keep public until publisher withdraws (current) vs hide at once? *[Q13]*

### G5. Qualification withdrawal behavior
- When a qualification ends/is withdrawn, unpublished approvals/checks by that person stop counting; **already-published content stays public**. If a licence proves false, there is no single button to find/withdraw all their reviews. Should losing a qualification trigger review of everything they approved? *[Q6, review part]*
- Repeat an unpublished approval when its reviewer’s account is closed or permission lost? (Currently it still counts while the entry runs; withdrawal stops it.) *[Q9]*
- Repeat an unpublished approval recorded before a withdrawal if a new entry is later recorded? (Currently it counts again.) *[Q10]*

### G6. Public-version consistency
- Frozen-evidence comparison (statements/citations/main text vs approved draft) is implemented; public reads cannot compare main text/title/reference against drafts (public role must not read drafts). Closing the direct-SQL + recomputed-unkeyed-fingerprint bypass needs a **keyed fingerprint** — a decision about key storage, rotation, and restore. Approve or defer? *[Known limits]*
- Staff visibility for inconsistent public versions is implemented (pages now state whether altered text is public vs hidden). Confirm the wording/behavior is accepted.
- Search and monograph page must use identical concern wording (implemented). Confirm.

### G7. Irreversible rollback / data-loss implications
- Explicitly approve that reversing `clinical/0004` **permanently deletes** statements, citations, source checks, qualifications, notices, and added-field data, and that reapplying does not restore them (§6).
- Approve the operational rule: reverse only on disposable databases; never on Stage-A/stable/shared/production.

**Reply form:** `docs/CLINICAL_POLICY_DECISIONS.md` ends with a 13-item copy-and-return form. No answer means the item stays unapproved.

---

## 9. H — Integration conflict footprint (only where it affects the future merge plan)

Live GitHub state: PR #37 is `MERGEABLE` / `UNSTABLE` against current `main` — i.e., **no textual conflict with `main` today**; `UNSTABLE` reflects failing checks (Django 5.2.19 audit), not a merge conflict.

The footprint below is from the PR body’s trial merges (to be **re-measured after each merge** — counts move). It matters only for the future merge plan after owner approval; it does not affect the Stage-A exclusion.

### H1. Genuine clinical code conflicts — none remaining (except changelog order)
- Clinical code **no longer conflicts** with the integration branch, #35, #40, or #41 (PR #37 adopted the integration changelog check in `clinical/test_publications.py`).
- #38 and #39 **do** conflict in `clinical/test_publications.py` on **changelog order only** — take the integration version. Not a logic conflict.
- #36 conflicts in `clinical/staff_views.py` on **imports only** — keep both (PR #37 helpers + #36 `bad_request`).
- #36 `daroobank/test_readonly_runtime_role.py` needs **both table lists, its own first**.

### H2. Shared documentation / count-pin conflicts — the bulk of the footprint
- PR #37 touches 111 files; most non-clinical churn is hard-coded counts and prose pins in `daroobank/test_*` and `docs/*`.
- `QUALIFICATION_LINES` is **180** on PR #37 (one import wrapped) vs **30 or 39** pinned on other branches — must be re-measured after each merge. The plan’s line references are now test-checked; a merge that moves code fails and names the line.
- Per PR body: #33 and #34 merge cleanly; #35, #36, #38, #39, #40, #41 conflict **mostly on hard-coded counts**, which need measuring again after each merge.
- ADR numbering: AI-00 reserved **0245** for this PR; #38 and #39 will be renumbered.

### H3. Manual precedence decisions required
1. **Merge #34 first** (Django 5.2.20) — clears both red CI jobs on all 5.2.19 branches.
2. **Then #37** (after owner approval) — re-measure `QUALIFICATION_LINES` and all prose pins after each subsequent merge.
3. For #38/#39 `clinical/test_publications.py`: take integration changelog order.
4. For #36 `clinical/staff_views.py` imports: keep both sides.

**Assessment:** the footprint is **dominated by shared count-pin/documentation churn**, not genuine clinical-logic conflicts. It does not block the exclusion decision. It must be handled at merge time with re-measurement, not by pre-emptive edits now.

---

## 10. Closeout summary

| Question | Answer |
|---|---|
| Head SHA | `82b5805e1008b8dfff142ae05d604926fcf2fa8b` (unchanged) |
| Live CI | ❌ FAIL — both jobs fail only at Django 5.2.19 audit; tests + restore drills pass in CI |
| Local evidence | 2,237 OK / 10 skipped on 5.2.19 and 5.2.20; restore 5 OK; encrypted restore 11 OK; Chromium OK (local); pip-audit zero on 5.2.20 |
| Newly run this session | None (SHA unchanged; campaign not repeated) |
| `clinical/0004` reverse | Destructive — drops 5 tables, 16 fields; data loss irreversible |
| Policy file | **Unapproved** (“nothing here is approved”) |
| Owner decisions outstanding | Model expansion + 13 policy items (§8) |
| Stage-A disposition | **EXCLUDED** |

**No merge, retarget, rebase/history rewrite, policy change, migration-behavior change, new application-code commit, or push was performed.** PR #37 remains `OPEN` and excluded from Stage-A.

---

*End of AI-03 final clinical validation and exclusion report.*
