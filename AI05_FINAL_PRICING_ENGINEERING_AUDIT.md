# AI-05 — Final Pricing Engineering Audit (PR #39)

**Mission:** Extended continuation — technical validation of the Pricing lane.
**Start:** 2026-12-25T18:15:54Z · **Finish:** see `AI05_PRICING_TEST_AND_WORKLOG.md`.
**Environment actually used:** fresh venv, Django **5.2.20** (PR #34 requirement
set, extracted to `/tmp/req5220.txt`, no tracked file modified), PostgreSQL
**16.2** (real server binaries from the `pgserver` wheel; UTF8 cluster on unix
socket `/tmp/pgsock:55432`). All test counts below were **executed in this
session** unless labelled *[inherited]*.

## Verdict

**`CONDITIONALLY READY — OWNER DECISIONS REQUIRED`**

Scoped precisely: the standalone Pricing candidate (Tree A, below) is
technically validated — full suite green twice, pricing security/concurrency
suites green, migration drill completed, stale pins corrected. It is **not**
ready to integrate until (1) the five owner decisions in
`AI05_PRICING_OWNER_DECISION_REGISTER.md` are answered, (2) the integration
owner reconciles the census/pin failures on Trees B/C (77 / 133, enumerated in
the worklog), (3) the original Patch-5 tree is recomputed by its owner, and
(4) CI runs on the exact candidate (no CI run exists on any patched tree).

**Stage-A: PR #39 Pricing remains EXCLUDED.** This verdict is not Stage-A
inclusion, not a merge authorization, and not a production release. Clinical
PR #37 is likewise excluded from this candidate and was not touched.

## Trees under test (local validation commits, nothing pushed)

| Tree | Content | Commit (local) | Tree SHA | Full suite (this session) |
|---|---|---|---|---|
| A — standalone #39 | P1+P3 on `1ec73b9…` + pin corrections | `79ab415c41cbda3d7bbe2788d426aa4518901637` | `7be7c56e17347abd61fa00a568954c13ec27624c`; pre-pin-fix tree `70d37a01a5953146eae5fd0cc98aa9cba78fd1df` reproduced exactly | **2,219 OK / 10 skipped, exit 0, twice** (1,197.9s; 1,149.9s) |
| B — integration | Tree `96016dd3…` (P2+P3r+P4) + pin-family corrections | `882486633ee932bc3537025ad0db1c70afa6dea1` | `77e65486bef1ed51d8af49bc0daff726ebcd2c31`; base tree `96016dd304fc30d97648b49d92376b8ea203ef69` reproduced exactly | unmodified: **2,253 tests, 77 failures, 10 skipped** (1,280.0s); after pin-family corrections: **75 failures** (1,266.0s, commit `8824866…`) — all plan/census suites, no pricing behaviour failure |
| C — integration + #36 | Tree B + #36 (`cbbd360…`) + Patch 5 — **labelled reconstruction, not the original** | `a1903a188fbf6e8b965a6ac9788a099c684d62b4` | `9e19743a364a5ef08a72e05981e0b140428f4f1e` | **2,298 tests, 133 failures, 10 skipped** (1,328.4s) — all plan/census suites; pricing/staff/csrf/publication subset 334 OK |

Patch manifest re-verified: all five SHA-256s match (see
`AI05_PATCH5_RECOVERY_AND_TREE_RECONSTRUCTION.md` for Patch 5);
obsolete `60b7b7db…`, `6fde49a7…`, `0b4cf291…` excluded. P1→`03c13727…`,
P1+P3→`70d37a01…`, integration→`96016dd3…` reproduced this session.
Live refs re-checked at mission start: PR #39 `1ec73b9…`, integration
`504e72e…`, #36 `7ccb0d7…`, #34 `03e37ed…` — unchanged. Last CI on #39 head
(run 51254280921, 2026-12-23) failed on the pre-existing Django 5.2.19 base;
no CI has run on any patched tree.

## What was executed this session (summary; detail in worklog)

- Environment: Django 5.2.20 venv + PostgreSQL 16.2 (UTF8). `manage.py check`
  clean, `makemigrations --check` clean on A/B/C candidates; `pip check` clean;
  `compileall` clean.
- Full synthetic suite: Tree A twice OK; Tree B 77 pin failures; Tree C 133
  pin failures. Failure lists preserved in `.ai05work/tree{B,C}-full1.log`.
  **This resolves the inherited 76-vs-77 discrepancy: 77.**
- Pricing subset (277 tests incl. authorization matrix, in-flight writes,
  write-route inventory, CSRF gate): OK on A. Tree C subset (334 incl.
  publication tests): OK.
- Security/concurrency: see `AI05_PRICING_SECURITY_AND_CONCURRENCY_RESULTS.md`.
- Deep nesting/malformed flags: real HTTP probe (10,000-deep array, 5,000-deep
  dict, mixed/scalar shapes, bogus filter) — all 200/400 as appropriate, no 500.
- Migration drill: populated DB forward/rollback/re-forward + dump/restore —
  see `AI05_PRICING_DATABASE_AND_MIGRATION_EVIDENCE.md`.
- Stale pins: measured live schemas (A: 35 migs/38 tables/356 cols; B: 37/40/377)
  and corrected the pin families in candidates A and B; opt-in
  `StaleArchiveReplayTests` reproduced failing (35≠34) twice, then passes.
  Remaining B/C failures are cross-lane census pins owned by integration
  reconciliation — enumerated, not silently waived.

## Data-flow map (audited in code, exercised by tests)

Staged `PriceCandidate` (importer; `staged_by`, rights attestation, payload
hash) → preliminary review (`PriceCandidateReview`, reviewer ≠ stager not
required by code) → promotion to draft `PriceObservation` (candidate locked,
exact package match recomputed, duplicate refused) → submit (author only,
post-lock recheck) → approve/reject (review permission rechecked after lock,
author≠reviewer, expected-decision stale-page guard, evidence+package
revalidation `_require_current_package`, anomaly detection recorded) →
publish (latest approver only, permission rechecked, flagged requires visible
reason, evidence rights still present) → public `/prices/` list (published
only). Decisions append-only (`PriceObservationDecision` save/delete refused).
Lock order: observation (`no_key`) → candidate → package. Every transition:
single transaction, decision row written atomically with status change.

## Remaining gaps (honest list)

1. No CI on any candidate tree (push not authorized in this session; local
   commits preserved, hashes above).
2. Original Patch-5 tree (`9d0c38e3…` abbrev.) not reproduced — see Patch 5 doc.
3. Trees B/C census pins (75/133 in candidate trees) await integration-owner reconciliation on
   the real integrated candidate; do not carry A/B pin numbers over by addition.
4. Five owner decisions open (register doc). Threshold stays `None`.
5. Browser/smoke tests not run (no Chromium harness in sandbox); encrypted
   restore drill covered indirectly via backup-plan suites (opt-in replay ran).
6. Django 5.2.19 (PR #39 base lock) carries the seven PR #34 CVEs; candidates
   here were validated on 5.2.20 — final candidate must not be downgraded.
