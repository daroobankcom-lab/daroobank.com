# AI05 Final Pricing Integration Readiness Report — continuation mission 2026-12-26

Auditable timer: start epoch 1798278669 (2026-12-26T09:51:09Z), monotonic_ns 15074113174.
Append-only worklog: `.ai05work3/WORKLOG.md`. Evidence logs: `.ai05work3/`, `.ai05work2/`, `.ai05work/`.
Provenance labels: **[executed]** = run in this mission on the named tree; **[inherited]** =
preserved log/record from a prior mission, not re-run; **[reproduced]** = byte-identical tree
hash re-derived this mission.

## Verdict (two scopes, never conflated)

- **Standalone Pricing (patched PR #39 on its base): CORRECT — validated.** Tree A-candidate
  full suite green this mission [executed]; pricing behaviour, security probes, concurrency
  and migration drills pass on every tree tested.
- **Integrated trees (Pricing on shared integration / Candidate B / +#36): NOT READY.**
  Census/pin failures remain (non-pricing suites), five owner decisions are OPEN, and the
  original full Patch-5 tree (`9d0c38e3…`, abbrev. only) remains unrecovered despite
  exhaustive search [inherited, re-confirmed by label discipline]. **Do not merge; Pricing
  stays out of Stage-A.**

## Trees (this mission)

| Tree | Tree SHA-256-prefix (git tree) | Status |
|---|---|---|
| A0 = P1+P3 on PR#39@1ec73b9 | `70d37a01a5953146eae5fd0cc98aa9cba78fd1df` | reproduced [executed] |
| A-candidate = A0 + pin corrections | `7be7c56e17347abd61fa00a568954c13ec27624c` | reproduced [executed] |
| B-base = integration@504e72ee merge recipe | `96016dd304fc30d97648b49d92376b8ea203ef69` | reproduced [executed] |
| B-candidate (historical pinfix) | `77e65486bef1ed51d8af49bc0daff726ebcd2c31` | inherited record; full-suite log preserved |
| B-extended (AI05 extended pin corrections v1–v6) | `f49e00c577fc52d35b2e911351d85ab12fe40c3c` | executed this mission, labelled extended |
| CB+P = AI-01 Candidate B `0d5be257…` + patched #39 | `2dfa3722d7c3830eb4d174b97f186354b8ede808` | executed this mission |
| C R-C2 (historical reconstruction) | `9e19743a364a5ef08a72e05981e0b140428f4f1e` | inherited, reproduced in two prior sessions |
| C-extended R-C3 = B-extended + PR#36 + P5 + CSRF hand-merge | `7d26350b1a9ff7e4dce68920ba2c39187e61953c` | executed this mission, labelled |
| Original full Patch-5 tree | `9d0c38e3…` (abbrev. only) | **unrecovered** — never invent suffix |

## Executed evidence (this mission)

- Patch payloads 1–5 re-extracted; SHA-256 5/5 match recorded manifest (unchanged hashes;
  obsolete `60b7b7db…`, `6fde49a7…`, `0b4cf291…` never applied).
- A-candidate FULL ×2 this mission: 2,219 tests OK (10 skipped), exit 0 both runs [executed].
- CB+P: `pricing/` byte-identical to patched A0; `catalog/` unchanged vs Candidate B
  (AI-02 exact-IRC/normalized-synonym behaviour preserved); exactly one
  `staff_price_observation_action` route.
- CB+P focused pricing/staff/CSRF/publication suites OK; 5 independent mutation probes OK
  (evidence-amount mutation refused at approve; rights-attestation withdrawal refused;
  stale `expected_decision` refused; duplicate promotion refused; deep-nested JSONB
  (`[`×10000) list/detail HTTP 200).
- CB+P FULL: 2,282 tests, 78 failures / 10 skipped, **zero `pricing.*` failures** [executed].
- CB+P fresh PostgreSQL: 37 applied migrations, 40 tables, 377 columns; one leaf per app;
  no conflicts; `check` and `makemigrations --check` clean [executed].
- CB+P populated `pricing.0004` drill [executed]: row with
  `anomaly_reasons=['backdated']`, `anomaly_flagged=True` → rollback to 0003 drops the
  `anomaly_reasons` column (data lost), flag retained; re-forward to 0004 restores column
  with `[]`. **Rollback is not loss-free and must never be described as such.**
- B-extended pin suites: 105 tests OK (backup/MFA/read-audit/db-migration/document-links/
  reversibility/secret-rotation) [executed].
- C-extended focused pricing+CSRF: 263 OK incl. hand-merged unified-rejection expectation
  with DEBUG-difference control [executed].
- PR #39 head re-verified `1ec73b9eeaa9f3419a63893dde347e6cac411b5d`; main `ba774e87…`.
  Nothing pushed to PR #39/main; no merge performed.

## Failure reconciliation (208-row manifest + this mission)

- Preserved manifest `AI05_TREE_FAILURE_MANIFEST.csv`: 208 rows (B-candidate 75 + C R-C2 133),
  zero `pricing.*`; classes: documentation/census pin 73, numeric pin mismatch 51,
  migration-count/cascade pin 28, stale count pin 26, plan/inventory assertion 14,
  route/staff inventory pin 16.
- CB+P 78 records reconcile exactly: B-candidate's 70 unique failing tests **plus 3**
  (`test_secrets_access_plan` ×2, `test_backup_operating_service_plan.test_no_migration_was_added`),
  all census/pin class, 0 `pricing.*` [executed analysis].
- B-extended FULL [executed]: 2,253 tests, **52 failures** / 10 skipped (B-base 77 →
  B-candidate 75 → B-extended 52); zero `pricing.*` failures; remaining failures are
  deeper census suites (`test_architecture_hosting_plan` 12, `test_backup_operating_service_plan`
  12, `test_api_permissions_plan` 5, `test_monitoring_response_plan` 5, …) — the extended
  pin pass fixed the schema/migration/document pin family (105-suite subset green) but the
  integrated tree is still not green without an owner-authorized full recount.
- B-base FULL fresh [executed]: 2,253 tests, **77 failures** / 10 skipped, 0 `pricing.*`;
  failing-test set **identical** to the prior mission's preserved log (72 unique tests).
  This resolves the old 76-vs-77 reporting discrepancy: 77 = unmodified B-base,
  75 = historical B-candidate after its limited pinfix.
- C-extended FULL [executed]: 2,298 tests, **120 failures** (105 unique) / 10 skipped,
  0 `pricing.*` (R-C2 baseline: 133 records / 116 unique).
- No classification hides a behaviour/auth/security/migration failure: every failure on
  B/C-family trees is in plan/inventory/census suites (`daroobank.test_*_plan`,
  `test_document_links`, `test_migration_reversibility`, one `clinical.test_publications`
  route-count pin). Pricing behaviour suites are green on all trees.

## Five owner decisions — all OPEN (AI05 does not choose)

1. Approval validity after approver departure / package change.
2. Flagged-publish reason rule (today: any visible text; rejection 12–1000 chars).
3. Anomaly threshold baseline — `PRICE_ANOMALY_THRESHOLD` stays `None` (verified:
   `approvals.py` getattr default None).
4. Stager approving others' drafts (today: allowed).
5. Published price after package edit (today: stays public).

## AI-00 integration recipe (bases re-verified this mission)

1. PR#39 @ `1ec73b9…`: apply P1 → tree `03c13727…`; P3 → `70d37a01…`. Stop if base moved.
2. Integration @ `504e72ee…`: merge patched #39 `--no-commit` (39 conflicts); reset P2's
   18 files to integration side; apply P2; apply P3 restricted to P2 files; apply P4;
   take integration side of remaining 24 → `96016dd3…`; verify one
   `staff_price_observation_action` route and `pricing/` == standalone patched.
3. Candidate-B variant (AI-01 `0d5be257…`): same recipe → `2dfa3722…` (this mission).
4. After #36: reset `pricing/staff_views.py` to B side → apply P5 (five
   `bad_request(request)` sites); hand-merge CSRF unified-rejection expectation into
   `test_staff_csrf_gate.py` (keep B inventory); **record the new full tree SHA** — the
   original `9d0c38e3…` full hash must be recomputed from the actual merge, never invented.
5. Test: `python manage.py test --settings=daroobank.synthetic_test_settings` (Django
   5.2.20, PostgreSQL 16.2, UTF8 cluster). Expect census-pin failures on integrated trees
   until an owner-authorized pin-correction pass; Pricing suites must be green.

## Constraints honoured

No merge/push to `main` or PR #39; no force-push/rebase/history rewrite; no production or
shared DBs (synthetic PostgreSQL 16.2 on a local socket only); no test deleted or weakened
(pin corrections only recount measured literals on disposable trees); obsolete patch
payloads never applied; no clinical code or Source Intelligence behaviour changed.
