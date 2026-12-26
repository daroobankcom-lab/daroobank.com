# AI-05 → AI-00 Handoff — Pricing Integration Package (PR #39)

**Verdict: `NOT READY — TECHNICAL DEFECTS REMAIN`** (integration-package
scope; standalone Pricing behaviour validated). **Stage-A: keep PR #39
EXCLUDED** unless the owner separately authorizes inclusion. Do not merge
PR #39 or push these patches without owner direction.

## What is technically verified

- All 5 patch payloads SHA-256-verified (twice, independent sessions):
  P1 `caefa9aa…`, P3 `4fdbfd8c…`, P2 `c83f51cd…`, P4 `1462216a…`,
  P5 `05e51b21…`. Obsolete: `60b7b7db…`, `6fde49a7…`, `0b4cf291…` — never use.
- Trees reproduced byte-identically twice: P1→`03c13727…`, P1+P3→`70d37a01…`,
  integration→`96016dd3…`; pin-corrected candidates A `7be7c56e…`,
  B `77e65486…`; reconstruction C `9e19743a…` (labelled, not original).
- Behaviour: full suite green twice on A (2,219/10); pricing/security/
  concurrency suites green on A/B/C subsets; deep-nest HTTP probe 4/4;
  migration graph single-leaf, `makemigrations --check` clean;
  `pip-audit` clean on 5.2.20 set (prior session). Zero `pricing.*`
  failures in B/C full logs (manifest parse: 208 rows, all plan/census).

## Incorporate in this exact order (if/when authorized)

1. On PR #39 @ `1ec73b9eeaa9…`: apply P1, verify tree `03c13727…`; apply P3,
   verify `70d37a01…`. (Bases must match exactly — if #39 head moved, STOP
   and rebase; do not force-apply.)
2. On integration @ `504e72ee9be7…`: merge patched #39 `--no-commit`
   (39 conflicts); reset P2's 18 files to integration side; apply P2;
   apply P3 restricted to P2 files; apply P4; take integration side of
   remaining 24 → verify tree `96016dd3…`, one
   `staff_price_observation_action`, `pricing/` == standalone patched.
3. Only after #36 merges: reset `pricing/staff_views.py` to integration
   side, apply P5 (verified diff: **five** `bad_request(request)` sites,
   import removal + label move to `.models`). Record the resulting full
   tree SHA — the original `9d0c38e3…` was never reproduced (16 attempts;
   per-file manual resolutions unrecorded). Merge CSRF expectation from
   #36 (unified rejection body) into integrated inventory — do not take
   #36's 48-route test wholesale.
4. Reconcile pins **by recounting the integrated tree** (starting evidence:
   B = 37 migs/40 tables/377 cols/73 routes/58 staff/73 templates/285 docs;
   C = 73/58/76/287; A = 35/38/356). Remaining work itemised in
   `AI05_TREE_FAILURE_MANIFEST.csv` (208 rows). Do not copy counts between
   trees or infer by addition.
5. Run CI on the exact integrated commit (none exists yet for any tree).

## Risks / known losses

- Reversing `pricing.0004` **loses `anomaly_reasons` data** (rows survive;
  re-forward returns `[]`). Not loss-free.
- Two silent merge traps if order is wrong: duplicate
  `staff_price_observation_action` route; #36 removing
  `HttpResponseBadRequest` import that pre-P5 views still call (→ 500).
- Threshold disabled (`PRICE_ANOMALY_THRESHOLD = None`) — do not set a
  value without owner decision #3.

## Owner decisions required before integration

All five OPEN (see `AI05_PRICING_OWNER_DECISIONS.md`): (1) approval after
approver departure/package change; (2) flagged-publish reason rule;
(3) anomaly baseline/threshold; (4) stager approve/publish authority;
(5) public price after package edit. AI-05 selected none.

## If excluding Pricing from Stage-A (default)

Do nothing with P1–P5. PR #39 head stays `1ec73b9…`; patches remain
comment-carried (8035856555, 8048389170) with verified hashes above.
This handoff + `AI05_FINAL_PRICING_INTEGRATION_READINESS.md` +
`AI05_PATCH5_RECONSTRUCTION_MANIFEST.md` + `AI05_TREE_FAILURE_MANIFEST.csv`
are the complete package. Local reconstruction commits from this session
(worktrees `/tmp/wt*`, not pushed): A `caa20c59…`, B `decfda7d…`,
C `dfcaca04…` — trees as above; conversation-independent reproduction
recipe is in the readiness report.
