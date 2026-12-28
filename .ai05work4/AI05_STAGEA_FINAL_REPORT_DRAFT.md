# AI05 Stage-A Pricing Completion — Final Report

Status: candidate tree `d5490d27456fe92acc7182fb6fff9c8702dda6ee` (HEAD `4b91afbd86b1f2c17f6c5a8a2d1135d41667f031`).
FULL suite on this exact tree and the Chromium browser suite are recorded in §Evidence runs; the verdict in §Verdict is scoped accordingly.
Timer: started epoch 1798488143 (`.ai05work4/timer-start.txt`); exceeded the 7,200s genuine-work floor during verification (see worklog S-00…S-09).

## Identity
- Baseline: Stage-A `3752aaeb9ee1dd4773da3c25483ac48f66576eed` (PR #39 head `1ec73b9…` untouched; `main` untouched).
- Candidate branch: `cand-sa` (local worktree only; NOT pushed). Final commit/tree recorded at publication; reproducible patch `.ai05work4/candidate-stageA.patch` (diff vs baseline) with SHA-256 in §Checksums.
- Patches 1–5: re-extracted from PR #39 comments 8035856555/8048389170; SHA-256 5/5 exact vs prior manifest:
  - P1 caefa9aa667a6554b61a5c18781c85750a7a400ac68fac8db135a6a985a5d210
  - P2 c83f51cd4d71d899eff1bc6c640d7eb5ea54e7581a3c371beebe672b10db2a8e
  - P3 4fdbfd8c6606f805f7c4af190bbfedce651f559b7055bb5bcbcd4400d56229ca
  - P4 1462216a03f78800e5df0719efc97df7de95fefbf578c6133aa95e726091782a
  - P5 05e51b21a2d74f31e73e409602739bc4ef4cbd38b28470151e2f41416a5f78ed
  - Original Patch-5 full tree `9d0c38e3…` abbrev only, UNRECOVERED — never claimed. Historical reconstructions R-C2/R-C3 labelled as reconstructions, not originals.
- A0 intermediate (P1+P3 on PR#39 head) reproduced exactly: tree `70d37a01a5953146eae5fd0cc98aa9cba78fd1df`.

## What was built on Stage-A (candidate delta, 13 new tracked files)
New files: pricing/anomalies.py, pricing/pipeline.py, pricing/migrations/0004…, 0005…, 0006…, pricing/test_pipeline.py, pricing/test_staff_observations.py, pricing/test_observation_concurrency.py, pricing/test_withdrawal.py, daroobank/test_staff_inflight_price_observation_writes.py, templates/staff/price_observations.html, templates/staff/price_observation_detail.html, docs/ARCHITECTURE_DECISIONS/0245-price-update-pipeline.md.
Staff views union: Stage-A `pricing/staff_views.py` + pristine A0 Patch-5 content (5× `bad_request(request)` sites verified).

## pricing.0004 rollback data-loss fix
Old 0004 moved `anomaly_reasons` data into the model column via a lossy reverse (`['backdated']` → `[]` after rollback/re-forward, reproduced in prior missions).
New strategy: 0004 creates a snapshot table `pricing_priceobservationanomalyreasonssnapshot` (observation FK PROTECT); 0005 adds the column + RunPython: backward copies column values into snapshot rows, forward restores from snapshot. Round trip 0005↔0004 is loss-free (populated drill GREEN: `['backdated']`, flagged=True preserved). Rolling back to 0003 drops the snapshot table and IS destructive — labelled as such everywhere; never described as loss-free.

## Provenance matrix (stage → implementation → evidence)
| Stage | Implementation | Evidence |
|---|---|---|
| Intake | `pricing/importer.py:stage_csv` + receipt staging (`stage_price_with_receipt`), rights attestation required | pricing suite (262 tests pre-recount) |
| Source/evidence association | candidate source_name/url/record + payload_sha256; `ensure_candidate_integrity` re-derives digest | pricing.reviews tests |
| Validation | CSV bounds, exact `amount_to_rial`, category/unit allowlists | importer/reviews tests |
| Package identity comparison | `suggest_product` exact 5-field identity (irc, manufacturer, strength, dosage_form, package_description); `product_fingerprint` | pricing tests + corrupt-presentation suite |
| Preliminary review | `record_preliminary_review`: reviewer≠stager, acceptance binds exact package+fingerprint | pricing tests |
| Promotion to draft | `promote_accepted_candidate` (latest review = accept, package unchanged, single draft) / `create_draft` | pipeline tests |
| Submit / approve | `pricing/approvals.py`: author≠reviewer, state machine, append-only decisions | approvals + concurrency tests |
| Anomaly detection | `pricing/anomalies.py`; threshold `PRICE_ANOMALY_THRESHOLD=None` default (owner decision 3 OPEN — no invented threshold); reasons persisted + snapshot-preserved across migration rollback | anomaly tests; populated drill |
| Publication | `publish` (approved-only); public `prices()` published-only | workflow tests; browser suite (TBD) |
| Withdrawal / supersession | `withdraw`: published-only, reviewer≠author, reason 12–1000 chars, post-lock `recheck_actor`, append-only decision, timestamps retained | pricing/test_withdrawal.py (6 tests) |
| Historic comparison | predecessor = prior comparable approved observation (same package/category/unit/currency, strictly earlier effective date); else all three columns NULL → «مشاهده قبلی قابل مقایسه وجود ندارد», never zero | pricing tests |
| Staff audit trail | append-only `PriceObservationDecision` (submit/approve/reject/publish/withdraw) | workflow tests |
| Public display | `templates/prices.html`: source amount + rial separate, 4 timestamps, predecessor change, anomaly note; fabricated demo visibly labelled; product page explicit unavailable wording; withdrawn excluded automatically | browser suite (TBD) |
| Unavailable/unverified states | draft/submitted/approved-unpublished/withdrawn never appear as current market prices | workflow + withdrawal tests |

## Measured candidate schema
39 applied migrations (24 project), 41 tables, 380 columns, 149 indexes, 191 inventory constraints, 68 FKs, 6 pricing migrations (0001–0006), 32 project models, 58 staff routes (15 public unchanged), catalog rollback cascade 17 migrations, contenttypes rollback 33.

## Evidence runs
- Stage-A baseline FULL: 2227 tests OK (skipped=10) — `.ai05work4/stageA-baseline-full.log`.
- Candidate FULL #1 (tree afbe1581…): 2322 tests, 20 failures + 4 errors, 0 pricing-workflow failures — all census/regeneration pins classified in `.ai05work4/candidate-final-failures.txt`.
- Candidate FULL #2 (tree 7d915121…): 2322 tests, 1 failure (AUTHORIZATION_REVIEW line pin 221→225) — `candidate-final2-full.log`.
- Candidate FULL #3 (tree 0d5cb9e2…): 2322 tests OK (skipped=10), EXIT=0 — `candidate-final3-full.log`. One later fixture-only change (browser publish reason) required FULL #4 on the exact final tree; see below.
- Candidate FULL #4 (final tree d5490d27…): **Ran 2322 tests, OK (skipped=10), EXIT=0** — `candidate-final4-full.log`.
- Pricing suite: 262 OK pre-recount; included in FULL.
- Staff authorization matrix / object routes / denial parity / CSRF gate: OK (in 289-test family run).
- Mutation probes (price mutation, stale decision token, source attestation refusals): 5/5 OK pre-filter tree; re-verified inside FULL pricing suite.
- Populated rollback drill: GREEN (incl. snapshot round-trip; 0003 destructive boundary asserted).
- Restore / encrypted restore: backup-recovery suite OK (in FULL).
- Browser/Chromium: 10 tests OK under `daroobank.browser_test_settings` + `DAROOBANK_BROWSER_TESTS=1` (real Chromium, `tests/browser/smoke.cjs`: public pages + staff workflows, responsive widths 320/390/768/1440, axe audits at 390). First run exposed one fixture defect — the synthetic public price is anomaly-flagged and publish() correctly demanded a reason; fixture now publishes with a visible reason. Service behaviour unchanged.

## Owner decisions (all five OPEN — none decided by this mission)
1. Approver departure / package changes after approval — OPEN.
2. Required reasons for publishing flagged prices — OPEN (no new reason rule invented).
3. Anomaly threshold — remains `None`; no number invented.
4. Import stager approval authority — OPEN; no staff publishing rights authorized.
5. Public price behaviour after package edits — OPEN.

## Verdict (two scopes, never conflated)
- **Standalone Pricing workflow: COMPLETE.** Intake, evidence association, validation, package-identity comparison, preliminary review, promotion, submit/approve, anomaly flagging (threshold `None`, owner decision 3), publication, withdrawal, historic comparison, append-only audit trail and public display with explicit unavailable/unverified states are implemented and tested on the candidate tree.
- **Integrated Stage-A tree: READY FOR OWNER REVIEW — not production-ready.** The full suite is green on the exact candidate tree (§Evidence runs), the `pricing.0004` rollback data-loss is fixed with a tested snapshot strategy, and all census pins are recounted to measured values. Production enablement remains gated by the five OPEN owner decisions (§Owner decisions), the disabled anomaly threshold, and the labelled destructive boundary at `pricing 0003`. Populated rollback to `pricing 0003` remains destructive and is never described as loss-free.
- The prior integrated verdict ("NOT READY — TECHNICAL DEFECTS REMAIN", old integration tree) is superseded for this Stage-A candidate only; it is not rewritten for older trees.

## Checksums
- Candidate patch vs Stage-A baseline (`candidate-stageA.patch`): SHA-256 `eb1626628f7a036bb9a655b2884a0bce731399329bafe95ac688678e7d01824f` (regenerated after final commit; verify with `sha256sum`).
- Candidate tree: `d5490d27456fe92acc7182fb6fff9c8702dda6ee`; HEAD `4b91afbd86b1f2c17f6c5a8a2d1135d41667f031` (local branch `cand-sa`, not pushed — deliverable patch is the publication artifact).
- Patch SHA-256s (PR #39 comments): see §Identity. Original Patch-5 tree `9d0c38e3…` abbrev only, unrecovered.
