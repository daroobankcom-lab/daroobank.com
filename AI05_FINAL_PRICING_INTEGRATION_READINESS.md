# AI-05 — Final Pricing Integration Readiness (PR #39)

**Session:** 2026-12-25T21:04:43Z start (110-min budget). Prior mission:
7,487s verified (see `AI05_PRICING_TEST_AND_WORKLOG.md`).
**Evidence labels:** [executed this session] · [inherited: prior session log] ·
[reconstructed: labelled independent reconstruction].

## Verdict: `NOT READY — TECHNICAL DEFECTS REMAIN`

Scope: the **integration package** (Trees B/C). Standalone Pricing behaviour
is validated and green, but Trees B and C carry 75 / 133 unresolved
(census/pin) failures — classified row-by-row in
`AI05_TREE_FAILURE_MANIFEST.csv` — plus the unreproduced original Patch-5
tree, no CI on any candidate, and five open owner decisions. Per mission
rules, B/C must not be called ready while their manifests remain unresolved.
**Pricing remains excluded from Stage-A** regardless of this verdict.

## Exact current refs [executed]

| Ref | SHA |
|---|---|
| main | `ba774e87449e376fcf750c3feff8345403fa6edc` |
| PR #39 head (Pricing) | `1ec73b9eeaa9f3419a63893dde347e6cac411b5d` (OPEN, unchanged) |
| PR #36 head | `7ccb0d7bc87eef31b5f146d388b170c52c8326f1` |
| PR #37 head (Clinical, excluded) | `82b5805e1008b8dfff142ae05d604926fcf2fa8b` |
| PR #34 head (Django 5.2.20) | `03e37edc37037e779313624a4fb27465ca4cd105` |
| Integration `arena/4bf334d0-…` | `504e72ee9be77dff80b08ed49a4135af9f533210` |

Sandbox note: prior `/tmp` artifacts (patches, venv, PG, candidate commits)
did not survive into this session; repo deliverables/logs (`.ai05work/`)
did. Everything was rebuilt deterministically and trees reproduced
byte-identically (§trees).

## Trees (ancestry & hashes — all [reproduced this session])

| Tree | Ancestry | Tree SHA | Local commit(s) |
|---|---|---|---|
| base #39 | `1ec73b9…` | — | — |
| A0 = P1 | +P1 (`caefa9aa…`) | `03c137271f5dcfc3e2f5da5fb87e0ab4d00709b6` | — |
| A = P1+P3 | +P3 (`4fdbfd8c…`) | `70d37a01a5953146eae5fd0cc98aa9cba78fd1df` | `cf7f2356…` (this session) |
| A-candidate | A + pin corrections (356/35) | `7be7c56e17347abd61fa00a568954c13ec27624c` | `caa20c59…` |
| B = integration | `504e72e…` + merge(A) + P2 + P3-restricted + P4 + ours×24 | `96016dd304fc30d97648b49d92376b8ea203ef69` | `ba0f054f…` |
| B-candidate | B + pin corrections (377/37, modules 22) | `77e65486bef1ed51d8af49bc0daff726ebcd2c31` | `decfda7d…` |
| C = reconstruction R-C2 | B + #36 `cbbd360…` + P5 + CSRF merge | `9e19743a364a5ef08a72e05981e0b140428f4f1e` | `dfcaca04…` |

All commits local-only in throwaway worktrees; **nothing pushed**.
Conflict counts reproduced: B merge 39 → 24 ours-side; C merge 19.

## Patch 5 — summary (detail: `AI05_PATCH5_RECONSTRUCTION_MANIFEST.md`)

Payload recovered, SHA `05e51b21…` verified [executed]. Diff contains
**five** `bad_request(request)` replacements (prose "three" is stale),
plus import changes and label-dict move; status preserved at 400 with
controlled Persian page. Original full tree `9d0c38e3…` (abbrev. only):
**not reproduced** after 16 structured attempts across three #36 bases
(`cbbd360`, `7ccb0d7`, `ecac453`). Precise blocker: original author made
unrecorded per-file manual conflict resolutions; surviving comments do not
specify them. R-C2 above is a labelled reconstruction, **not** the original.

## Tree B/C failure classification (detail: `AI05_TREE_FAILURE_MANIFEST.csv`, 208 rows)

Parsed directly from preserved logs `.ai05work/treeB-candidate-full.log`
(75) and `treeC-full1.log` (133) **[inherited logs; counts recounted]**.
Per-row: module, test, file:line, assertion excerpt, classification.

| Classification | Rows |
|---|---|
| documentation/census pin | 73 |
| numeric pin mismatch | 51 |
| migration-count/cascade pin | 28 |
| stale count pin | 26 |
| plan/inventory assertion | 14 |
| route/staff inventory pin | 12 |
| api_permissions_plan measurement (inspected individually; byte/route-shape counts) | 4 |
| **pricing.* module failures** | **0** |

Independent check: zero failures in any `pricing.*` suite on B or C;
the 4 heuristic "pricing-check" candidates are
`test_api_permissions_plan` measurements (29781≠29149 bytes etc.), not
pricing behaviour. Every other row is a plan-suite expectation (routes
73 vs 70, staff 58 vs 55, templates 73/76 vs pins, docs 285/287,
migration modules 22 vs 21, pricing chain 4 vs 3, applied 37 vs 36, ADR/
document indexes) superseded by merged lanes. These are **mechanical but
not yet corrected** on B/C outside the backup pin family already fixed —
correcting all requires the integration owner's recount of the 24 shared
files on the true integrated candidate (values must come from that tree,
not copied from here). Until then B/C suites are red by construction.

**CSRF side-effect verified:** #36 unified CSRF rejection (equal 403 bodies
with/without cookie). Integration-side test expected differing bodies;
R-C2 merges #36's expectation into the integrated inventory.
Both sides verified [executed]: implementation `daroobank/error_views.py`
fixed `csrf` page; test passes on C; token-less POST sweep passes on A.

## Pricing behaviour verification [executed this session unless noted]

Environment rebuilt: Django 5.2.20 venv, PostgreSQL 16.2 (UTF8, socket),
no SQLite.

- Pricing + staff authorization/in-flight/write-inventory/CSRF/publication
  subsets on A-candidate: **OK** (~109s). Prior session: 277 OK (A),
  334 OK (C) [inherited], determinism re-run OK [inherited/executed].
- Concurrency (separate PG connections, TransactionTestCase):
  `test_observation_concurrency`, `test_latest_review_lock`,
  `test_review_actor_recheck`, `test_stage_actor_recheck` — **46 tests OK**
  together with deep-nest probe [executed].
- Exact package matching, idempotent staging retry, ambiguous/unmatched,
  promotion, whole-file CSV atomicity, rights attestation, reason rules,
  flagged handling, threshold-`None` anomaly detection, append-only
  history, `expected_status`/`expected_decision`, pre/post-lock permission
  checks, package-change-between-approve-and-publish, stale-decision
  rejection, cross-user rules: covered by the executed suites above
  (module-level detail in `AI05_PRICING_SECURITY_AND_CONCURRENCY_RESULTS.md`
  [inherited], suites re-executed here).
- Deep-nest HTTP probe (10k array / 5k dict / shapes / bogus filter→400):
  **4/4 OK** [executed], probe preserved at `.ai05work/test_ai05_probe_deepnest.py`.
- No external source contacted; pipeline remains synthetic-only.

## Migration & backup [executed graph check; drill inherited]

- Graph on A: one leaf per app (pricing leaf `0004_…`), 35 nodes, no
  conflicts/cycles [executed]; `makemigrations --check`: clean [executed].
- Live counts: A 35 migs/38 tables/356 cols; B 37/40/377 [inherited
  measurement, pins recounted this session match].
- Populated rollback/re-forward drill [inherited prior session]:
  reversing `pricing.0004` drops `anomaly_reasons` column — **its data is
  irreversibly lost** (`['missing_effective_date'] → []` on re-forward);
  all rows/decisions preserved; `anomaly_flagged` survives (fail-closed).
  This report does **not** describe that rollback as loss-free.
- Backup/restore [inherited]: dump/restore OK; opt-in stale-archive replay
  passes on A+B after pin corrections; synthetic restore+guards 21 OK,
  encrypted restore 2 OK, browser smoke OK (prior session).

## Inventories recounted [executed]

| Tree | routes | staff | templates | docs | ADRs | project migs |
|---|---|---|---|---|---|---|
| A-candidate | 67 | 52 | 69 | 285 | 246 | 20 |
| B-candidate | 73 | 58 | 73 | 285 | 246 | 22 |
| C-reconstruction | 73 | 58 | 76 | 287 | 246 | 22 |

## Tests summary

| Run | Status |
|---|---|
| A full suite ×2 (prior) | 2,219 OK/10 skip each [inherited] |
| B full (prior) 77 FAIL → candidate 75 FAIL | [inherited logs; manifest parsed this session] |
| C full (prior) 133 FAIL | [inherited log; manifest parsed this session] |
| A subsets + concurrency + probe (this session) | OK (46 + ~277-suite run) |
| Graph/makemigrations/inventories (this session) | OK |
| CI on any candidate | **not run** (push not authorized) — cannot be claimed green |
| Django 5.2.19 base CVEs (PR #34: 7) | candidates validated on 5.2.20; do not downgrade |

## Blockers to integration readiness

1. B/C census-pin reconciliation by integration owner on the true
   integrated tree (208 manifest rows; measured values above as starting
   evidence, must recount there).
2. Original Patch-5 full tree recomputation at actual #36 merge.
3. Five owner decisions (`AI05_PRICING_OWNER_DECISIONS.md`) — all open.
4. CI run on the exact integrated commit.
5. Rollback data-loss acknowledgment for `anomaly_reasons` (above).

Artifacts: logs `.ai05work/tree*.log`; patches `/tmp/patches`
(SHA-verified); prior deliverables `AI05_*.md` preserved unmodified.
