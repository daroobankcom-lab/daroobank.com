# AI-05 Stage-A → AI-00 Handoff

## What this is
Reconstruction of the complete pricing workflow (intake → publication →
withdrawal, with provenance, anomaly flags and historic comparison) on the
exact Stage-A baseline `3752aaeb9ee1dd4773da3c25483ac48f66576eed`, merging
the A0 tree (PR #39 head + Patch 1 + Patch 3, reproducibly
`70d37a01a5953146eae5fd0cc98aa9cba78fd1df`) into Stage-A and completing the
staff observation workflow (Patch-5 union in `pricing/staff_views.py`,
5× `bad_request(request)` verified), the preserving migration pair
0004/0005, migration 0006 (withdrawn status), withdrawal service+UI, and a
full census recount of the tree's pin suites.

Original Patch-5 full tree `9d0c38e3…` remains UNRECOVERED (abbreviated
reference only). Nothing in this mission claims it. Historical
reconstructions R-C2/R-C3 from earlier missions stay labelled
reconstructions.

## Artifacts
- Candidate patch (diff vs Stage-A baseline): `.ai05work4/candidate-stageA.patch`
  SHA-256 `eb1626628f7a036bb9a655b2884a0bce731399329bafe95ac688678e7d01824f`;
  candidate tree `d5490d27456fe92acc7182fb6fff9c8702dda6ee`, HEAD `4b91afbd…`.
- Candidate commits (local branch `cand-sa`, worktree only, NOT pushed):
  merge → preserving migrations → withdrawal → withdrawn filter → recounts.
- Final report: `AI05_STAGEA_FINAL_REPORT.md` (this mission, review branch).
- Evidence: baseline FULL 2227 OK; candidate FULL #3 2322 OK (skipped=10) on tree `0d5cb9e2…`;
  browser suite 10 OK (Chromium, responsive 320/390/768/1440); FULL #4 on exact final tree `d5490d27…` recorded in report.
- Owner register: `AI05_STAGEA_OWNER_REGISTER.md` — all five OPEN.
- Worklog: `.ai05work4/WORKLOG.md` (append-only, UTC/epoch/monotonic).
- Logs: baseline FULL, candidate FULL ×2, family reruns under `.ai05work4/`.

## Key facts for AI-00
- `pricing.0004` data-loss fixed by snapshot-table design: backward copies
  `anomaly_reasons` to `pricing_priceobservationanomalyreasonssnapshot`,
  forward restores. Populated drill GREEN (`['backdated']` preserved).
  Rollback to 0003 drops the snapshot table — destructive, labelled.
- Measured candidate schema: 39 applied (24 project), 41 tables,
  380 columns, 149 indexes, 191 constraints, 68 FKs, 6 pricing migrations,
  32 project models, 58 staff routes (15 public unchanged).
- 13 new tracked files vs baseline (verified via
  `git diff --diff-filter=A`).
- Census recounts are measured-literal updates only; no test deleted or
  weakened. The shared staff fixture gained a second promotable candidate
  so `rows.price` remains pending-review for workspace counting.
- Five owner decisions OPEN; threshold `None`; no invented policy.

## What AI-00 should do next
1. Review final tree + patch checksums in the final report.
2. Decide the five owner questions (register) before any enablement.
3. If merging: keep standalone-Pricing and integrated verdict scopes
   separate; populated rollback to 0003 must stay labelled destructive.
4. PR #39 and `main` were not touched by this mission.
