# AI-05 — Pricing Patch Manifest and Final Audit (PR #39)

**Date:** 2026-12-25 (continuation session)
**Repository:** `daroobankcom-lab/daroobank.com`
**Lane:** PR #39 is the Pricing lane / AI-05, despite the misleading title
("AI-04: Price Intelligence & Automated Price Updates").
**Live PR #39 head re-checked this session:** `1ec73b9eeaa9f3419a63893dde347e6cac411b5d`
(base `main`, state OPEN) — unchanged. **No patch was pushed, no PR was merged
or retargeted, and remote state was not modified by this audit.**

> ## Stage-A verdict: **EXCLUDED / NOT CERTIFIED**
>
> PR #39 / Pricing remains **excluded from the current Stage-A local-review
> candidate**. The patched trees below are local validation trees only; they
> are not an integrated candidate, they have no GitHub CI run, and the
> integration trees still carry known census/pin failures owned by the
> integration reconciliation. Nothing in this document certifies Pricing for
> Stage-A, authorizes a production deployment, or authorizes a merge to
> `main` or integration.

---

## 1. Evidence provenance — what this session did vs. what it inherited

This continuation session has **no PostgreSQL server and no project Django
environment** (only Python 3.11.2; `psql`/`postgres`/`initdb` absent). It
therefore did **not** re-run the full test suite or any HTTP-level test.
Evidence is labelled throughout as one of:

- **[verified this session]** — recomputed here from the live repo/PR comments.
- **[comment evidence]** — reported in PR #39 comments 8035856555 / 8048389170 /
  8066927496 by the prior AI-05 sessions; payloads (where quoted) re-verified
  by SHA-256 here, but the *test outcomes* were not re-run here.

Verified this session:

1. Live PR #39 head refreshed via `gh pr view 39` → `1ec73b9…` (above).
2. All five patch payloads extracted from comments 8035856555 (P1, P2) and
   8048389170 (P3, P4, P5) and **SHA-256 checked — 5/5 match the manifest**
   (table in §2).
3. Patch 1 applied with `git apply --index` on base `1ec73b9` in a throwaway
   worktree → `git write-tree` = `03c137271f5dcfc3e2f5da5fb87e0ab4d00709b6` ✓;
   Patch 3 then applied → tree `70d37a01a5953146eae5fd0cc98aa9cba78fd1df` ✓.
4. Integration tree reconstructed exactly per comment 8048389170 §2:
   integration `504e72ee9be77dff80b08ed49a4135af9f533210`, merge of the
   locally-committed P1+P3 tree (39 conflicts), `git checkout HEAD -- <P2 files>`,
   apply P2, apply P3 restricted to P2's files, apply P4 → 24 files remain
   conflicted; taking integration's side (`--ours`) of all 24 →
   `git write-tree` = `96016dd304fc30d97648b49d92376b8ea203ef69` ✓.
   `pricing/` in that tree is byte-identical to the standalone P1+P3 tree
   (`git diff --cached <standalone> -- pricing/` empty) ✓, and exactly one
   `name='staff_price_observation_action'` route exists in `daroobank/urls.py` ✓.
   (Local validation commits made for this reconstruction were never pushed.)
5. Patch 5's file (`pricing/staff_views.py`) applied cleanly onto the
   integration tree after a #36 merge in two variants (#36 head `7ccb0d7…` and
   `cbbd360…`), but **the full resulting tree for integration+#36 was not
   reproduced**: neither conflict-resolution variant tried produced a tree
   beginning `9d0c38e3`. The full Patch-5 tree SHA therefore remains
   **unavailable** — only the 8-character abbreviation `9d0c38e3` exists in
   the sources, and it is reported as such below. Nothing was invented to
   complete it.
6. Deeply-nested flag input exercised at the unit level with the *actual*
   patched code (§5), using a Django 5.2.19 wheel in an isolated target dir.
7. Migration files recounted directly per tree (§6); historical migration
   blobs compared across base / standalone / integration trees (§6).
8. Security behaviour audited by reading the patched code (§4).
9. `handoff-report.md` is **not present** in this checkout (checked). This
   audit is reconstructed from the GitHub PR #39 comments; no unavailable
   file is pretended to have been read.

---

## 2. Authoritative patch manifest (all SHA-256 verified this session)

The five patches have **different bases and integration points. They do not
apply to one commit.** Do not concatenate them or apply them in arbitrary
order, and do not re-apply P1/P3 to the integration tree after merging #39
(they reach `pricing/` through the merge; P2/P3-restricted/P4 settle the
integration-side files).

| # | SHA-256 (verified ✓) | Base / apply on | Expected result | Files | Source comment |
|---|---|---|---|---|---|
| 1 | `caefa9aa667a6554b61a5c18781c85750a7a400ac68fac8db135a6a985a5d210` | PR #39 at `1ec73b9eeaa9f3419a63893dde347e6cac411b5d` | tree `03c137271f5dcfc3e2f5da5fb87e0ab4d00709b6` **[verified this session]** | 16 | 8035856555 |
| 3 | `4fdbfd8c6606f805f7c4af190bbfedce651f559b7055bb5bcbcd4400d56229ca` | PR #39, directly after Patch 1 | tree `70d37a01a5953146eae5fd0cc98aa9cba78fd1df` **[verified this session]** | 16 | 8048389170 |
| 2 | `c83f51cd4d71d899eff1bc6c640d7eb5ea54e7581a3c371beebe672b10db2a8e` | Integration at `504e72ee9be77dff80b08ed49a4135af9f533210`, during the merge of patched #39 | settles the pricing/route/authorization files (see conflict counts below) | 18 | 8035856555 |
| 4 | `1462216a03f78800e5df0719efc97df7de95fefbf578c6133aa95e726091782a` | Integration, after Patches 2 and 3(restricted) | tree `96016dd304fc30d97648b49d92376b8ea203ef69` with integration's side of the 24 remaining files **[verified this session]** | 1 (`daroobank/test_price_observation_publication.py` — adds `expected_decision` to requests) | 8048389170 |
| 5 | `05e51b21a2d74f31e73e409602739bc4ef4cbd38b28470151e2f41416a5f78ed` | `pricing/staff_views.py`, after PR #36 is merged (checked at #36 `cbbd360…` and `7ccb0d7…`) | replaces `HttpResponseBadRequest(...)` calls with `bad_request(request)` and drops the import — **the diff itself contains 5 call-site replacements** (`price_candidates`, `price_review`, `price_observations`, `price_observation_action`, `price_promote`), although the surrounding prose in 8035856555/8048389170 says "three". The verified diff is authoritative; treat "three" as stale prose. | 1 | 8048389170 |

Full Patch-5 tree: **not available.** Only the abbreviation `9d0c38e3`
(integration + #36 tree) appears in comment 8066927496. This session attempted
reconstruction (integration tree + #36 at `7ccb0d7…`, then at `cbbd360…`;
`pricing/staff_views.py` reset to integration side + Patch 5, CSRF test kept
from #36 per 8048389170, remaining conflicts taken first from integration
side, then from #36 side). Patch 5 applied cleanly in every attempt, but no
attempt produced a `9d0c38e3…` tree, so the per-file resolution used for that
tree is not recoverable from the comments alone. **Do not invent the rest of
this SHA.** A future integration owner must recompute it from their actual
merge.

### Exact order

Standalone PR #39 lane: **P1 → P3** (never P1 alone as the deliverable).
Integration lane: merge patched #39 into `504e72e…` → reset P2's 18 files to
integration side → **P2 → P3 restricted to P2's files → P4** → integration's
side of the 24 remaining files. Then, only after #36 merges: **P5** on
`pricing/staff_views.py`. If any base moves, stop and rebase — do not
force-apply onto a moved base (8048389170).

### Conflict-count discrepancy in the sources (recorded, not smoothed over)

- 8035856555: P2 "resolves 18 of the 42 files"; trial merge kept integration
  side of "the 24 files left to you" (18 + 24 = 42 files touched/conflicted
  at that stage).
- 8048389170: "The merge reports **39 conflicts**. These commands settle the
  pricing, route and authorization files… **24 files stay conflicted**."
- 8066927496 table: P2 "18 of 24 merge-conflicted files settled" (wording
  differs again).

This session's reconstruction reproduced the 8048389170 numbers exactly:
**39 unmerged paths at merge start → 24 remaining after P2 + restricted P3 + P4**.
The "42" in 8035856555 evidently counts files touched by the merge rather
than unmerged paths (including auto-merged ones such as
`daroobank/urls.py`, `pricing/forms.py`, `daroobank/test_price_observation_publication.py`).
Use **39 → 24** for planning; do not quote "18 of 42" without this note.

### Extraction recipe (from 8048389170, payloads are base64+xz in the comments)

```bash
export P=$(mktemp -d)
gh api repos/daroobankcom-lab/daroobank.com/issues/comments/8035856555 --jq .body > "$P/old.md"
gh api repos/daroobankcom-lab/daroobank.com/issues/comments/8048389170 --jq .body > "$P/new.md"
get() { awk "/^BEGIN-$2/{p=1;next} /^END-$2/{p=0} p" "$P/$1.md" | base64 -di | xz -dc > "$P/$3"; }
get old 1 1-pr39-pricing-authorization.patch
get old 2 2-integration-resolution.patch
get new 3 3-pr39-evidence-and-stale-pages.patch
get new 4 4-integration-publication-tests.patch
get new 5 5-with-pr36.patch
sha256sum "$P"/*.patch   # must match the table above
```

---

## 3. Supersession history — discard these

| Version | Where | Status |
|---|---|---|
| `60b7b7db…` (described "yesterday" before 8032333957) | pre-8032333957 | **Superseded** — "please don't use that one" (8032333957) |
| Patch 1 `6fde49a76d3573a6a03247f8da0c7cecaae2a7eb6754cfb5718e87371b8989ae`, tree `8f2bb2ec6f11d485d19f79054007fb514551303c`; Patch 2 `0b4cf29138407fa775f4e9a5c203d7e6a2cd7f26f67219a9f743240e56c3783d` | 8032333957 | **OBSOLETE — do not use.** Replaced because a further review found defects (evidence changed after review could still be approved/published; malformed stored evidence → HTTP 500; silent 409s; repeated `intent` accepted; UTC-vs-Tehran date bug) — 8035856555 |
| Patches 1–2 `caefa9aa…` / `c83f51cd…` | 8035856555 | **Still valid and unchanged** (confirmed by 8048389170) |
| Patches 3–5 `4fdbfd8c…` / `1462216a…` / `05e51b21…` | 8048389170 | Current |
| Sign-off summary (no payloads) | 8066927496 | Current handoff |

**Never re-apply `60b7b7db…`, `6fde49a7…`, or `0b4cf291…`.**

---

## 4. Security behaviour audit (patched standalone tree `70d37a01…`, read this session)

All references below are to the patched tree unless stated. Behavioural
(test-level) confirmation is from comment evidence (§7); this session audited
the code paths directly.

| Control | Behaviour in patched tree | Location |
|---|---|---|
| Route-level permission, deny-by-default | `price_observation_action`: `request.POST.getlist('action') == ['submit']` is the *only* path not requiring `pricing.review_pricecandidate`; missing, unknown, or repeated actions also require it, and the check runs **before** the record lookup, so view-only staff get the same refusal regardless of payload. `_require_permission` also demands active + staff + `pricing.view_pricecandidate`. | `pricing/staff_views.py:77-81, 368-376` |
| Permission recheck on publish (and approve/reject/submit/promote) | Every service re-verifies the actor **after** taking the row lock via `recheck_actor(...)` with the route's permission set (`REVIEW_PERMISSIONS = view + review`); a revocation while waiting for the lock refuses the decision. Publish additionally re-checks that the caller is the latest approver. | `pricing/approvals.py:43-56, 256-258 (approve), 308-310 (reject), 330-332 (submit), 355-357 (publish)`; `publish` approver check at end of `publish()` |
| Revocation during in-flight action | Covered by the post-lock recheck above plus session-auth-hash recheck in draft creation (`create_draft`). Comment evidence: dedicated in-flight tests (`test_review_actor_recheck`, `test_stage_actor_recheck`, `test_staff_inflight_price_observation_writes`, race rounds) pass on all trees. | `pricing/approvals.py`, `pricing/test_*recheck*.py` |
| Candidate locking & decision ordering | Observation locked with `select_for_update(no_key=True)` inside `write_conflict_boundary`; candidate locked next, then package rows (`suggest_product(..., lock=True)`). Lock order observation → candidate → package everywhere; `no_key` avoids the approve-vs-publish deadlock noted in 8048389170. | `pricing/approvals.py:141-169, 186-223, 251-300, 346-end` |
| Stale-page protection | Form carries `expected_status` **and** `expected_decision` (latest decision pk shown, `0` if none); service refuses with 409/`ObservationConflict` if a newer decision was recorded after the page was opened. Route also 409s on status mismatch. | `pricing/staff_views.py:337-342, 381-383`; `pricing/approvals.py:128-138 (_require_latest_decision)`; Patch 4 updates integration publication tests to send it |
| Package identity revalidation | `_require_current_package`: locks candidate, re-materializes bounded JSON, `ensure_candidate_integrity`, requires `staged_by` + rights attestation still present, compares **every** copied source value (amount, currency, category, unit, dates, source revision…) with the candidate, then recomputes the exact match under lock and requires suggested product == observation's package. Run on approve **and** publish. Draft creation does the same recompute. | `pricing/approvals.py:111-125, 141-169, 179-223` |
| Source-evidence integrity | Stored evidence must still agree with the observation and carry its rights attestation; candidate payload hash is the `source_revision`; duplicate draft from same source revision refused under lock. Corrupt/oversized candidate JSON is bounded (`bounded_candidates`/`materialize_candidate`) and refused with 409, not 500. | `pricing/approvals.py:155-161, 206-214`; `pricing/reviews.py: ensure_candidate_integrity` |
| Decision-history protection | `PriceObservationDecision` and `PriceCandidateReview` are append-only: `save()` on existing pk and `delete()` raise `ValidationError`. All transitions write a decision row in the same transaction as the status change. | `pricing/models.py` (`PriceObservationDecision.save/delete`, `PriceCandidateReview.save/delete`) |
| Self-approval / cross-user rules | Author can never approve/reject own observation (checked before **and** after lock, `PermissionDenied`); only the author may submit; second promotion of same candidate is 409. **But** the person who *staged* the candidate is not the observation author, so a stager holding review permission may approve/publish another person's draft — unchanged, owner decision #4 (§8). | `pricing/approvals.py:251-260, 324-336`; `pricing/pipeline.py` promote path (Patch 3) |
| Controlled error handling (`bad_request`) | Standalone tree: the five `HttpResponseBadRequest` sites in `pricing/staff_views.py` (lines 156, 256, 303, 403, 422 in tree `70d37a01…`) work because the import exists there. **Trap:** #36 removes that import without a Git conflict → `NameError`/HTTP 500 on e.g. `?status=x`. Patch 5 (after #36) replaces all five sites with `bad_request(request)` and removes the import. In the standalone/integration trees without #36, do **not** apply Patch 5. | `pricing/staff_views.py`; Patch 5 diff |
| Route uniqueness | Exactly one registration each of `staff_price_observations`, `staff_price_observation_detail`, `staff_price_observation_action` in standalone `daroobank/urls.py:72-74` **[verified]**; exactly one `staff_price_observation_action` in reconstructed integration tree **[verified this session]** (Patch 2 removes the silent duplicate the merge otherwise keeps). 8048389170 also verified no duplicate route name with #36 merged. | `daroobank/urls.py` |
| Timezone correctness | Approval-date validation uses project timezone (`timezone.localdate`), fixing the 00:00–03:30 Tehran staging bug from the obsolete patch. | `pricing/approvals.py:98 (verification_problems)` |
| Flagged-price publishing gate | Publishing a flagged observation (`anomaly_flagged` or non-empty/unreadable `anomaly_reasons`) requires a reason with visible content (`_says_something`: at least one letter/number/punctuation character; invisible-only text refused). No length/content rule — owner decision #2. Reject reason: 12–1000 chars (`valid_review_reason` + `_says_something`). | `pricing/approvals.py:66-73, 303-306, 371-374` |
| Anomaly threshold | `PRICE_ANOMALY_THRESHOLD = None` in `daroobank/settings.py:141` (standalone tree) — detection records codes but the percentage threshold check is disabled (`threshold is not None` guard). **Not changed by any patch.** | `pricing/anomalies.py`, `pricing/approvals.py:247-248` |

No new defect was found in this code read. The remaining known trap is the
Patch-5/import interaction above, which is handled by Patch 5 at the correct
integration point — applying patches in the wrong order/context recreates it.

---

## 5. Deeply nested price-flag input — result

**Question (task §5C):** a flag list nested thousands of levels deep raised
HTTP 500 on the price queue/detail pages (left open in 8035856555). Does it
remain on the latest patched tree? Is it reachable via normal inputs or only
direct DB corruption? What is the minimal safe correction?

**This session's reproduction (unit level, actual patched code):**

- Stdlib baseline: `json.loads("["*10000 + "1" + "]"*10000)` → `RecursionError`
  **[reproduced this session]** — this is the raw failure the field must absorb.
- The actual `FlagListField` class extracted verbatim from patched
  `pricing/models.py:100-113`, instantiated under Django 5.2.19:
  `from_db_value(<10,000-deep payload>)` → **`None`** (no exception);
  `from_db_value('["missing_effective_date"]')` → `['missing_effective_date']` ✓.
- The actual `_anomaly_labels` extracted from patched `pricing/staff_views.py:273-281`,
  executed against stored shapes `None`, `[["x"]]`, `{"a":1}`, `[123]`,
  `["bogus_code"]`, `["missing_effective_date"]` → `['نامشخص']`, `['نامشخص']`,
  `['نامشخص']`, `['نامشخص']`, `['bogus_code']` (unknown string codes stay
  visible), `['تاریخ مؤثر نامشخص']` — **no exception in any case** ✓.

**Conclusion:** the deeply-nested case **does not remain** on the patched
trees. The fix already present is the minimal safe correction and no further
change is proposed: `FlagListField.from_db_value` catches
`(ValueError, RecursionError)` → `None`, and `_anomaly_labels` renders any
non-list/non-string shape as «نامشخص» instead of iterating unbounded nested
data. (Note: with the field returning `None`, `publish()` treats
`anomaly_reasons != []` as flagged and demands a reason — fail-closed.)

**Reachability:** only via **direct database corruption/write bypassing the
application**. Normal paths cannot create such a value:
`anomaly_reasons` is written only by `approve()` from `detect_anomalies()`
(a flat list of known string codes), and no form/importer accepts a raw flag
list from a user. The HTTP-level confirmation (10,000-level nested value stored
via raw SQL → queue/detail/public list all HTTP 200, plus 6 further
adversarial values, on both standalone `70d37a01…` and integration
`96016dd3…`) is **[comment evidence]** from 8066927496 §4 and was **not**
re-run this session (no PostgreSQL here). The unit-level execution above
verifies the exact code that evidence relies on.

---

## 6. Migrations — counts, stale pins, and `pricing/0004`

### 6.1 Direct recounts (this session; files, not additive inference)

Recounted from the trees themselves. Contrib counts are from the Django
5.2.19 wheel (`auth` 12, `contenttypes` 2, `sessions` 1 = 15; `admin` is not
in `INSTALLED_APPS` for this project's applied set per the prior measured
counts). Applied-count = migration-file count only if the graph is fully
applied; the DB-measured counts from prior sessions agree (see below).

Standalone patched #39 tree `70d37a01…` — project files:
`catalog` 8, `clinical` 3, `ingestion` 2, `pricing` 4, `sources` 1,
`staff_security` 2 = **20 project files** (+15 contrib = **35**) ✓ matches
8066927496's measured `django_migrations` count of 35.

Reconstructed integration tree `96016dd3…` — project files:
`catalog` 10, `clinical` 3, `ingestion` 2, `pricing` 4, `sources` 1,
`staff_security` 2 = **22 project files** (+15 contrib = **37**) ✓ matches
8066927496's measured 37. Each tree was counted on its own; the integrated
count was **not** derived by adding standalone numbers. PR #36's head
(`7ccb0d7…`) contains no migration file beyond those already in the
integration tree (its `catalog` 0001–0008 ⊂ integration 0001–0010,
`pricing` 0001–0003 ⊂ 0001–0004), consistent with "#36 adds no migrations".

### 6.2 Stale applied-count pins — patches 1–5 correct none of them

**Standalone tree (actual 35; pins say 34)** — verified by grep this session:

- `daroobank/test_backup_recovery_plan.py`: line 27 (prose "34 applied migrations"),
  line 181 (`CURRENT_SCHEMA 'applied migrations': 34`), line 241
  (`REPLAY_LIVE_SHAPE 'applied migrations': 34`), line 252 (`APPLIED_MIGRATIONS = 34`),
  line 657 (asserts the literal `'applied migrations': 34}` appears in doc text).
- `daroobank/test_database_migration_plan.py`: line 229 (`'applied migrations': 34`);
  line 39 prose ("34 of 36 rows… of 34 applied migrations").
- `daroobank/test_mfa_implementation_plan.py`: line 116 (`'applied migrations': 34`).
- `daroobank/test_read_audit_plan.py`: line 49 (`'applied migrations': 34`), line 143 prose.
- `docs/BACKUP_RECOVERY_PLAN.md`: line 110 ("38 tables and 34 migrations");
  line 209 describes a *future* step "applied migrations 34 → 35" (historical framing,
  but the "today" pins it rests on are the stale ones).

These pins are self-consistent inside the standalone tree but false against
the measured 35 — they are part of why the integration census tests fail
(§7) and must be corrected by whoever owns those files at integration time,
after recounting the actual schema on the integrated candidate. The TOC
kind-counts for standalone #39 were reported correct by AI-01; the drift is
in the applied-count pins above.

**Integration tree `96016dd3…` (actual 37; pins say 36)** — verified by grep
this session on the reconstructed tree: `daroobank/test_backup_recovery_plan.py`
lines 183, 243, 254 (`APPLIED_MIGRATIONS = 36`), 659; `test_database_migration_plan.py:229`;
`test_mfa_implementation_plan.py:116`; `test_read_audit_plan.py:49` — all
`'applied migrations': 36`, i.e. stale by exactly 1, plus the same family of
docs (`docs/PHASE1_RELEASE_EVIDENCE.md` "36 applied rows", `docs/READ_AUDIT_PLAN.md`
"36 applied migrations", `docs/MFA_IMPLEMENTATION_PLAN.md` "36 applied
migrations", `docs/BACKUP_RECOVERY_PLAN.md`, `docs/DATABASE_MIGRATION_PLAN.md`)
listed in 8066927496 §3. **A future AI-00 integrated candidate must recount
the actual schema, applied migrations, TOC header and selected TOC entries
directly — do not infer the integrated count by adding standalone numbers.**

### 6.3 Migration `pricing/0004_price_observation_anomaly_reasons` reversibility

- Content **[inspected this session]**: depends on
  `pricing.0003_priceobservation_priceobservationdecision_and_more`; single
  operation `AddField(anomaly_reasons, JSONField(blank=True, default=list))` —
  a plain schema operation with an automatic reverse (drop column). No data
  migration, no `RunPython`, no historical file altered.
- Historical integrity **[verified this session]**: blobs for pricing
  0001–0003 are identical across base `1ec73b9…`, standalone patched tree,
  and integration tree (`95e9b317…`, `0dce500e…`, `e09253ee…` respectively);
  `0004` blob is identical in standalone and integration trees (`ae5470e0…`).
- Forward → rollback to 0003 → re-forward on a disposable PostgreSQL DB,
  existing-row survival, graph and `makemigrations --check`: **[comment
  evidence]** from 8066927496 §5 (scratch DB: full migrate → column present,
  pricing 0001–0004 recorded; `migrate pricing 0003` drops the column;
  re-apply restores it). **Not re-run this session** — no PostgreSQL/Django
  project environment exists here. This remains an item for the integration
  owner's disposable-DB verification; nothing about 0004's content suggests
  irreversibility (rollback drops only the added column; pre-existing
  `PriceObservation` rows are untouched by the forward migration).

---

## 7. Test evidence — full picture, including what's missing

**No GitHub CI run exists on any patched tree** (stated in 8035856555,
8048389170, 8066927496). All results below are local PostgreSQL runs from
prior sessions **[comment evidence]**; none was re-run in this continuation
session (see §1). Patch payloads behind these trees *were* SHA-verified and
trees *were* reproduced here (§1), so the counts attach to the exact trees
named.

| Tree | Tests | Skipped | Result [comment evidence] |
|---|---|---|---|
| Patch 1 only `03c13727…` (Django 5.2.19) | 2,209 | 10 | **OK** (8035856555; re-run confirmed in 8048389170) |
| Patches 1+3 `70d37a01…` standalone #39 (Django 5.2.19) | 2,219 | 10 | **OK, no failures** (8048389170) |
| Integration `96016dd3…` (Django 5.2.20) | 2,253 | 10 | **FAILED** — 76 failures (8048389170) / 77 failures (8066927496 table). *Discrepancy of 1 between the two comments is unresolved in the sources; both agree every failure is a census/pin plan test.* |
| Integration + #36 `9d0c38e3…` (abbrev only) | 2,298 | 10 | **FAILED — 133 failures**, all census/pin plan tests (8048389170, 8066927496) |

Other evidence from the comments (not re-run here):

- 8035856555: trial merge (P1+P2, Django 5.2.20, tree `5278ec38…`): 2,243 tests,
  77 failures, all stale counts/line numbers in 20 files; races through the
  real HTTP route 25 approve/reject + 15 publish rounds each recorded exactly
  one decision; 45 guards removed one at a time — 41 made a test fail, the
  other 4 are backed by a second check (removing both also fails a test).
- 8048389170: over real HTTP on the #36 demo DB, one fabricated price passed
  staging → review → rejection → resubmission → approval → publication with
  every wrong step refused; stored evidence/reviews/flags corrupted in 91
  ways → 1,001 page loads, no HTTP 500; 10 rounds of mixed concurrent
  requests, no 500 and no invalid decision history; breaking main guards one
  at a time (a second copy of the route included) fails a test each time,
  except the three amount fields which back each other up.
- 8066927496: **no Pricing behaviour test fails on any of the four trees**
  (incl. `pricing/test_observation_concurrency.py`, `pricing/test_pipeline.py`,
  `pricing/test_staff_observations.py`,
  `daroobank/test_staff_inflight_price_observation_writes.py`,
  `daroobank/test_staff_authorization_matrix.py`,
  `daroobank/test_staff_write_route_inventory.py`).

**The integration failures cannot be ignored** — they are enumerated, not
waived: routes 73 vs 70, staff 58 vs 55, migrations 37 vs 36, templates 73 vs
71, documents 245 vs 244, `APPLIED_MIGRATIONS` 36 vs 37, pricing migration
chain 4 vs 3 — all inside the 24 integration-owner files (20 of them test
files), plus stale line-number pins (e.g. in
`daroobank/test_data_governance_plan.py` the pricing lines become
`pricing/approvals.py:289` and `pricing/models.py:164`, `:172` with #36).
They are **not** a Pricing defect and were deliberately not forced away by
the patch series; reconciling them is the integration owner's job on an
actual integrated candidate, after a direct recount (§6.2). Until then the
integration trees are **not a certified candidate** for anything.

---

## 8. Owner decisions — all five open, none chosen by AI-05

For each: current behaviour (patched tree), risk, options, consequence of
each option, and the recommended question for the repository owner.
**AI-05 chose none of them; the anomaly threshold stays disabled.**

### Decision 1 — Approved price when the approver leaves or package identity changes

- **Current behaviour:** The observation stays approved-but-unpublished (or
  submitted) and simply waits. If the package identity drifts, the
  `_require_current_package` guard refuses publish/approve against the old
  evidence (409) — but nothing selects a new price, reassigns the approval,
  or returns it to draft automatically.
- **Risk:** Stale approved prices linger invisibly; staff may work around the
  guard by staging a duplicate; long-lived approvals outlive the approver's
  tenure/context.
- **Options:** (a) Leave it unpublished; a new draft must be entered from a
  new source revision. (b) Let a reviewer send it back to draft with a
  reason. (c) Let a second reviewer approve it again.
- **Consequences:** (a) Cleanest audit trail, most manual rework, risk of
  duplicate staging. (b) Keeps one observation, adds a reversible transition
  that itself needs permission/locking rules. (c) Fastest, but weakens the
  "approver publishes" chain and needs a rule for who the second approver may
  be.
- **Recommended owner question:** "When an approved-but-unpublished price's
  approver leaves, or its package identity changes, should it (a) stay stuck
  until a fresh draft is staged, (b) be returnable to draft by a reviewer
  with a recorded reason, or (c) be re-approvable by a second reviewer — and
  who may do (b)/(c)?"

### Decision 2 — Minimum reason required to publish a flagged price

- **Current behaviour:** Any reason containing at least one visible
  (letter/number/punctuation) character is accepted — length 1 suffices;
  invisible-only text is refused. Rejection, by contrast, requires 12–1000
  characters. Unknown anomaly codes render as the raw code or «نامشخص».
- **Risk:** A token reason ("x") satisfies the gate for a price the system
  itself flagged; audit value of the recorded reason is low.
- **Options:** (a) Keep any-visible-text. (b) Apply the same 12–1000 character
  rule as rejection. (c) Require a pick from a fixed reason list, optionally
  plus free text.
- **Consequences:** (a) Least friction, weakest accountability. (b) Consistent
  with existing rejection rule, still gameable with boilerplate. (c)
  Strongest reporting/analysis, needs the list maintained and translated.
- **Recommended owner question:** "What must a reason to publish a flagged
  price contain — any visible text, 12–1000 characters like a rejection, or a
  selection from a fixed list (plus optional free text)?"

### Decision 3 — Anomaly threshold baseline (`PRICE_ANOMALY_THRESHOLD`)

- **Current behaviour:** `None` (disabled) in settings; `detect_anomalies`
  still records structural codes (missing date, currency/category/unit
  change, backdated) and flags publication-gating, but the
  percentage-change code (`change_above_threshold`) can never fire. No
  number is invented by any patch.
- **Risk:** Leaving it off indefinitely means large legitimate-looking jumps
  pass unflagged; turning it on with no baseline would flag noise and train
  staff to rubber-stamp reasons (compounding Decision 2).
- **Options:** (a) Keep disabled indefinitely. (b) Keep disabled now; collect
  approved price-change history as a baseline, then the owner picks a number.
  (c) After (b), set a threshold per price category.
- **Consequences:** (a) No false positives, no protection. (b) Delays
  protection until data exists; baseline collection is passive. (c) Most
  precise, needs per-category maintenance.
- **Recommended owner question:** "Should the percentage anomaly threshold
  stay disabled until an approved-price baseline exists — and if so, after
  what volume/period should you set a single value vs. per-category values?"
  *(AI-05 recommendation recorded in all prior comments: keep disabled until
  you decide.)*

### Decision 4 — May the stager approve/publish another person's candidate?

- **Current behaviour:** **Yes.** The observation's *author* (who promoted /
  submitted the draft) cannot approve it, but the candidate's *stager*
  (`staged_by`) is a different field and is not checked: a stager holding
  `pricing.review_pricecandidate` may approve and publish a draft authored
  by someone else. They still cannot do the preliminary candidate review
  unless separately permitted, and publish still requires being the latest
  approver.
- **Risk:** The person who sourced the evidence can also be the person who
  approves its promotion to a public price (when a colleague authored the
  draft) — a weaker four-eyes property than the author≠approver rule suggests.
- **Options:** (a) Allow as today (stager may approve/publish others' drafts).
  (b) Forbid stager from approving/publishing observations derived from
  candidates they staged. (c) Allow approve but require a different publisher.
- **Consequences:** (a) Maximum staffing flexibility; relies on permission
  assignment. (b) Strongest separation; may block small teams where the
  stager is the only reviewer — needs an exception path. (c) Splits the
  control; approver still interested party at approval time.
- **Recommended owner question:** "May the person who staged a source
  candidate approve or publish the resulting price when someone else authored
  the draft — or should stager, author, approver and publisher be four
  distinct people?"

### Decision 5 — Public price after its package is edited (or package no longer exists as such)

- **Current behaviour:** A **published** observation stays published and
  visible under the package's *new* strength/pack size if the package is
  later edited; a price can also remain public for a package presentation
  that no longer matches (or no longer is) what it was approved against.
  Nothing hides or withdraws it automatically. (Added as a new open decision
  in 8048389170.)
- **Risk:** The public price list can silently show a price attached to a
  different strength/pack than was reviewed — a correctness/trust issue that
  no staff queue surfaces.
- **Options:** (a) Leave as today (stays public under new identity).
  (b) Automatically hide (unpublish-pending-review) when the package identity
  fingerprint changes. (c) Keep public but flag for staff review and surface
  the mismatch on the detail page.
- **Consequences:** (a) No disruption; silent mislabelling risk. (b) Safest
  public surface; needs a defined re-review/republish path and may flicker
  prices offline on legitimate edits. (c) Visible internally, still public
  meanwhile; needs queue ownership.
- **Recommended owner question:** "If a package is edited after its price went
  public — or a public price's package no longer exists — should the price
  (a) stay public under the new identity, (b) be hidden pending re-review, or
  (c) stay public but be flagged for staff?"

---

## 9. Stage-A exclusion and compliance statement

**Stage-A verdict: EXCLUDED / NOT CERTIFIED.**

Expected Stage-A local-review scope (per task): PR #34 (Django 5.2.20),
PR #40/#41/#42 (manual catalog), PR #35 (normalized IRC), PR #36
(local-review and Docker/Windows support), PR #38 (Source Intelligence,
after clearance). **PR #39 Pricing is not in it and must remain excluded.**

Compliance with this mission's prohibitions:

- ✅ No patch pushed to PR #39 — live head re-verified `1ec73b9…` at audit start.
- ✅ PR #39 not merged; `main` and integration not modified (all reconstruction
  was in throwaway local worktrees with local-only validation commits).
- ✅ Obsolete payloads (`60b7b7db…`, `6fde49a7…`, `0b4cf291…`) identified and
  **not** applied.
- ✅ Anomaly threshold unchanged (`PRICE_ANOMALY_THRESHOLD = None`); no number chosen.
- ✅ No owner policy decision made (§8 — all five open).
- ✅ No historical migration altered (blob-verified, §6.3).
- ✅ Patches verified, not blindly applied remotely; the two silent merge
  traps (duplicate `staff_price_observation_action` route; #36 dropping the
  `HttpResponseBadRequest` import) are documented with their Patch 2 / Patch 5
  resolutions, and Patch 5's diff (5 call sites) supersedes the "three calls"
  prose.

**What remains for others before Pricing could ever be reconsidered:**
(1) AI-00/integration owner applies P1→P3 to #39 and P2→P3(restricted)→P4 at
integration, then P5 after #36 — in that order, on unmoved bases;
(2) direct recount and correction of all census/pin files (§6.2, §7) on the
integrated candidate — including recomputing the full Patch-5 tree SHA
replacing the `9d0c38e3` abbreviation; (3) a CI run on the patched trees
(none exists); (4) disposable-PostgreSQL re-verification of `pricing/0004`
forward/rollback/re-forward on the integrated candidate; (5) owner answers
to Decisions 1–5 (§8). Until then: **EXCLUDED / NOT CERTIFIED.**
