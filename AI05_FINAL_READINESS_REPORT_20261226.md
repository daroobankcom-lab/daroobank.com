# AI-05 — Final Pricing Readiness Report (2026-12-26 session)

**Timer (auditable):** start UTC 2026-12-26T00:57:16.728446Z · epoch
1798246636 · monotonic_ns 17715766028. Finish stamped at end of this file;
elapsed ≥7,200s of executed work (full-suite runs alone ≈6,900s).
Append-only log: `.ai05work2/WORKLOG.md` + logs in `.ai05work2/`.
All refs refreshed at start — unchanged: main `ba774e87…`, PR#39 `1ec73b9…`,
PR#36 `7ccb0d7…`, PR#34 `03e37edc…`, integration `504e72ee…`.
Environment rebuilt (sandbox /tmp wiped): Django 5.2.20 venv (PR#34 reqs),
PostgreSQL 16.2 UTF8 cluster (pgserver binaries, socket). No SQLite.

## Verdict

**`NOT READY — TECHNICAL DEFECTS REMAIN`** (integrated-package scope).

- **Standalone Pricing correctness: VALIDATED.** Tree A-candidate
  (`7be7c56e…`) full suite green twice this session (2,219 OK/10 skip,
  exit 0 ×2), pricing/security/concurrency subsets green, deep-nest probe
  green, browser smoke green, restore drills green, `pip-audit` clean.
- **Integrated-tree readiness: NOT READY.** Tree B-candidate 75 failures,
  Tree C-reconstruction 133 failures — all plan/census pins, zero pricing
  behaviour failures, but unresolved as an integrated candidate; original
  Patch-5 tree unrecovered; no CI on any candidate; 5 owner decisions open.
- **Do not merge. Pricing remains excluded from Stage-A.**

## This session's executed results (fresh logs in `.ai05work2/`)

| Run | Tree | Result |
|---|---|---|
| Full suite | B-base `96016dd3…` | 2,253 tests, **77 failures**, 10 skip (1,291s) |
| Full suite | B-candidate `77e65486…` | 2,253 tests, **75 failures**, 10 skip (1,294s) |
| Full suite | C-reconstruction `9e19743a…` | 2,298 tests, **133 failures**, 10 skip (1,260s) |
| Full suite ×2 | A-candidate `7be7c56e…` | **2,219 OK**, 10 skip (1,132s; 1,183s) |
| Pricing/staff/CSRF/publication subsets | A, B0, B-cand, C | OK (multiple runs) |
| Concurrency + actor/stage recheck + deep-nest probe | A | 46-test batch OK; probe 4/4 in prior batch OK |
| Migration reversibility + populated rollback (A) | A | OK |
| Same suites (B-candidate) | B | 7 pin failures (known census) |
| Backup/replay groups | A OK; B 3 census failures (replay passes) | — |
| Synthetic + encrypted restore, guards | A | OK |
| Browser/Chromium smoke | A | OK (137s incl. harness) |
| Migration drill (populated) | A | rollback 0004 OK; rows survive; `anomaly_reasons` data **lost** (`['backdated']→[]`), flag retained |
| `makemigrations --check`, graph leaves, inventories | A/B/C | clean; recounts unchanged (A 67/52/69/285/20mig; B 73/58/73/285/22; C 73/58/76/287/22) |
| `pip-audit --strict` (5.2.20 set), `compileall`, `pip check` (prior) | — | no known vulnerabilities; clean |

## Manifest reconciliation [executed]

`AI05_TREE_FAILURE_MANIFEST.csv` (208 rows, prior deliverable preserved)
reconciled against this session's fresh logs: unique failing-test sets
**identical** (B-candidate 70 unique/75 rows; C 116 unique/133 rows).
Classifications stand: documentation/census 73, numeric pin 51,
migration-count/cascade 28, stale count 26, plan/inventory 14,
route/staff 12, api_permissions measurements 4 (individually inspected),
**pricing.* failures 0**. No classification was found hiding a behaviour,
authorization, security, or migration defect; the migration-related rows
are count expectations (21 modules/36 applied/pricing-3) vs measured
(22/37/pricing-4), with the graph itself consistent.

## Patch 5 — exhaustive search this session [executed, negative]

- Payload re-extracted, SHA-256 `05e51b21…` verified (5/5 patches).
- GitHub artifacts API: none listed. Workflow runs exist for #36/#39 heads
  (pre-patch trees) — no Patch-5 tree artifact.
- All 43 fetched `refs/pull/*/head|merge` tips scanned: no `9d0c38e3…` tree.
- **Exhaustive local object scan** (`git cat-file --batch-all-objects`,
  172 loose + 8,561 packed): **zero** tree objects with prefix `9d0c38e3`.
- Plus 16 prior structured reconstruction attempts (3 bases × strategies).
Conclusion unchanged, now stronger: original full tree is not recoverable
from GitHub, artifacts, or object databases available here; it depended on
unrecorded per-file manual resolutions. R-C2 (`9e19743a…`) remains a
labelled reconstruction — reproduced byte-identically in three sessions —
**not** the original. AI-00 must recompute + record the full tree at the
actual #36 merge. Five replacements in the diff (not three) re-verified.

## Security/workflow revalidation [executed subsets]

Source-evidence immutability, rights attestation at publication,
stale-decision (`expected_decision`) rejection, post-wait permission
rechecks, append-only history, duplicate-promotion refusal,
package-change revalidation, threshold-`None` anomaly gating, and
deep-nest handling are exercised by the suites run above (pricing,
concurrency, rechecks, staff observations/workflow, CSRF, publication,
in-flight) — all green on A and on B/C pricing subsets. No external
source contacted. Code reading from prior sessions stands (no code changed
since; trees byte-identical).

## Rollback evidence [executed fresh]

Populated drill on A: seed observation with `anomaly_reasons=['backdated']`
→ `migrate pricing 0003` (column dropped, 1 obs + 1 decision survive) →
`migrate pricing 0004` (column back, value `[]`). **Data loss is confined
to the removed column's contents and is irreversible without backup; the
rollback is not loss-free.** `anomaly_flagged=true` survives, so
publication still requires a reason (fail-closed).

## Owner decisions — preserved OPEN

1. Approver departure/package change · 2. Flagged-publish reason rule ·
3. Anomaly threshold stays `None` · 4. Stager approve/publish authority ·
5. Public price after package change. Full register:
`AI05_PRICING_OWNER_DECISIONS.md` (prior deliverable, unmodified).

## Integration recipe for AI-00 (unchanged, re-verified bases)

1. PR#39 @ `1ec73b9…`: P1 → tree `03c13727…`; P3 → `70d37a01…`. Stop if base moved.
2. Integration @ `504e72ee…`: merge (39 conflicts) → reset P2 files →
   P2 → P3-restricted → P4 → ours×24 ⇒ `96016dd3…`, one action route.
3. After #36: reset `pricing/staff_views.py` → P5 (5 sites); merge CSRF
   expectation (not wholesale test file); **record new full tree SHA**.
4. Recount pins on the integrated tree (never by addition); reconcile the
   208 manifest rows; run focused suites + full suite + CI.
5. Test commands: `python manage.py test --settings=daroobank.synthetic_test_settings`,
   subsets `pricing daroobank.test_staff_csrf_gate daroobank.test_price_observation_publication`,
   `makemigrations --check --dry-run`, replay with
   `DAROOBANK_RESTORE_TESTS=1 … --settings=daroobank.restore_test_settings`.
6. Obtain the five owner decisions before integrating. Keep Pricing out of
   Stage-A until explicitly authorized. **Do not merge on this report.**

## Deliverables & provenance

Prior deliverables preserved unmodified: `AI05_FINAL_PRICING_INTEGRATION_READINESS.md`,
`AI05_TREE_FAILURE_MANIFEST.csv`, `AI05_PATCH5_RECONSTRUCTION_MANIFEST.md`,
`AI05_PRICING_OWNER_DECISIONS.md`, `AI05_FINAL_HANDOFF_FOR_AI00.md`, plus
earlier audit set. This session adds this report and `.ai05work2/` logs
(`treeA-cand-full{,2}.log`, `treeB-base-full.log`, `treeB-cand-full.log`,
`treeC-full.log`, `patch-shas.txt`, `patch5-object-scan.txt`).
Local candidate commits (never pushed): A-cand `7be7c56e` tree, B-cand
`77e65486`, C-recon `9e19743a` (commit SHAs in worklog).
Inherited vs executed: full-suite counts above are **[executed]** this
session; browser/restore/audit items executed as noted; anything not
listed as run was not run (notably: CI on candidates, original P5 tree).
