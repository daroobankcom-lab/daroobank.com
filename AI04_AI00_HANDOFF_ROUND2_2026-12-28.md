# AI-00 handoff — AI-04 round 2 (2026-12-28)

**Status: INCOMPLETE.** Read `AI04_ROUND2_VALIDATION_REPORT_2026-12-28.md` first.

## Blocking facts

1. **Stage-A baseline `3752aaeb9ee1dd4773da3c25483ac48f66576eed` is not in this repository.** It is not reachable from any fetched ref, and the GitHub API returns 422/404 for it. The candidate was built on PR #38 head `c956d569` instead. Please supply the object or a ref.
2. **Time requirement not met.** About 27.5 min of wall-clock from T0 (20:02:05Z) against 120 min. Recorded honestly; no time was added.

## What is verified

- Patch v3 `76a18018e7c956b978d9b3b33d03cc1fa92f24c91b7fecaf1c47ff1be503b6f5`, applies cleanly to `c956d569`. No SSRF or fetch test fails on the guarded tree.
- Migration guard `0003` (reverse-only): populated reverse refused with the row intact; unguarded control loses the row. Patch: `AI04_migration_guard_0003.diff`, SHA-256 `7363f2940747b1646259c2773da50669d06fda5558576328bba14e587b80de65`.
- Restore drills (synthetic, incl. encrypted): 16 tests, all ran, 0 skipped.
- Merge: 46 conflicted paths = 34 test files + 12 docs. **0 code or migration conflicts.**

## What is not verified or not fixed

- **Full suite on PR #38 + v3 + guard: `Ran 2234 … FAILED (failures=33)`, 31 unique IDs.** All explained by count pins moved by the three files this round adds. Not fixed. Register: `AI04_FAILURE_REGISTER_ROUND2_2026-12-28.csv`.
- **Merged candidate not resolved.** 163 conflict blocks (117 numeric, 46 textual). Needs a per-block recount and reading, then a full run.
- **Append-only is an ORM-instance guard only.** Queryset `update`, `bulk_update`, `delete`, and raw SQL all succeed on append-only rows (measured). Owner decision D-05.
- **Migration race:** the reverse guard's count and the drop run in separate transactions. A row committed between them is lost. Not closed (D-12).
- **Browser checks not run:** no Chromium, and the browser download host is not allowed.
- **Retention, reviewer independence, publication gate:** retention is not implemented; findings have no reviewer-vs-starter check; no publication path exists.

## Decisions for the owner

See `AI04_OWNER_DECISION_REGISTER_ROUND2_2026-12-28.md`. D-01 to D-12 kept. Notably:
- **D-12** changed: the guard refuses populated reverses. Accepting the refusal and the known race is an owner call.
- **D-01:** the matrix's 6to4 result is refused, consistent with the existing pin.
- **D-03 / D-04:** numeric and docs conflicts need owner-approved recount and wording.
- **D-10:** the migration count on a correct merged tree should be 22 (catalog 10 + sources 3). Confirm after the merge is built.

## Standing limits

No crawling. No restricted source. No real personal or health data. No external ingestion. No publication of unapproved findings. Synthetic fixtures and mocked sources only. No production-readiness claim. No Stage-A certification. No integration recommendation. Main, PR #38, PR #36, and other agents' branches are unchanged. Google Docs and Google Drive were not used; both are off.
