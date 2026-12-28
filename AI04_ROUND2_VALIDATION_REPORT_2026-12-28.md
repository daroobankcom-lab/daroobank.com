# AI-04 round 2 — validation report (2026-12-28)

**Status: INCOMPLETE.** Not a readiness claim. Not a Stage-A recommendation. Not an integration recommendation.

## 0. Blockers and time

- **Stage-A baseline `3752aaeb9ee1dd4773da3c25483ac48f66576eed` does not exist in this repository.** It is not reachable from any of the 78 fetched refs (including `refs/pull/38/*`). `gh api` returns 422 for `commits/` and 404 for `git/commits/`. The candidate could not be built from it. Everything below uses **PR #38 head `c956d569`** as the closest verifiable base, labelled as such. Please supply the Stage-A object or a ref that contains it.
- **Time.** T0 = 2026-12-28T20:02:05Z. Last worklog entry = 20:29:36Z. Elapsed ≈ 27.5 min, against the 120 min (7,200 s) minimum. Wall-clock is an upper bound on active time, and it is below the minimum, so the requirement is not met.
- The earlier round's 4,335 s total is not added to this round's figure.

## 1. Patch v3

- File: `AI04_multicast_nat64_fix_candidate_v3.diff` (repo root).
- SHA-256: `76a18018e7c956b978d9b3b33d03cc1fa92f24c91b7fecaf1c47ff1be503b6f5`. Verified this round.
- Applies cleanly to `c956d569` (this round, worktree `/tmp/ai04e/pr38`).
- In the full run on the guarded tree, **no SSRF or fetch test fails** (see §5).
- Mocked resolver and connection only. Not proof of real network behaviour.

## 2. SSRF edge matrix (exact IPv4 and IPv6, pure function, no sockets)

File: `AI04_evidence_2026-12-28/ssrf_edge_matrix.py` and `ssrf_edge_matrix_output.txt`.

- 48 literals: **45 agree** with the expected result, **2 are probe-only** (no expectation set), and **1 is a policy-consistent refusal** (6to4, below).
- The one: `2002:808:808::` (6to4 embedding public `8.8.8.8`) is **refused**. The existing test `test_six_to_four_policy_is_unchanged_public_6to4_stays_refused` pins that. My matrix expected acceptance; I was wrong to, and the code is right under the current policy. Owner decision **D-01**.
- Covered and agreeing: IPv4 this-network, RFC1918, CGNAT, loopback, link-local and metadata, IETF, TEST-NETs, 198.18/15, multicast, reserved, broadcast; IPv6 unspecified, loopback, link-local, ULA, multicast, deprecated site-local, documentation, and the three v3 special-use blocks; mapped, NAT64 well-known, IPv4-compatible, SIIT-translated, and 6to4-embedded internal addresses refused; public forms accepted.
- Probe-only, refused: `64:ff9b:1::/48` (RFC 8215 local-use NAT64) and a Teredo address.

## 3. Mixed answers, DNS rebinding and pinning

Existing tests (unchanged this round, green in the full run): `test_one_internal_answer_refuses_the_whole_name_even_with_a_public_one`, `test_mixed_answers_refuse_the_whole_name_and_connect_nothing`, `test_connection_is_pinned_to_the_validated_address_and_resolved_once`, `test_dns_rebinding_is_checked_on_every_connection_and_the_socket_goes_to_the_checked_ip`. Code: `fetch._public_address` resolves once, refuses if any answer is non-public, and returns one address that the connection uses.

## 4. Migration safety (measured)

Full evidence: `AI04_MIGRATION_SAFETY_POLICY_2026-12-28.md` and `AI04_evidence_2026-12-28/migrate_*` logs.

| Case | Result |
|---|---|
| Reverse `sources 0001`, empty database (guarded) | OK; re-forward OK |
| Reverse, one populated `MonitoredSource` row (guarded, `0003`) | **refused** rc=1; row kept; migrations still applied |
| Same populated reverse, unguarded control (`c956d56`) | rc=0 silent; **row lost** (`rows: 0`) |
| Guard tests `test_intelligence_migration_guard` | green 2/2 on guarded tree; red 2/2 on control |

**Known race (not closed):** the count and the drop run in separate migration transactions. A row committed between them is lost. Recorded in the policy and in D-12.

**Migration count, measured per tree:** main 19; PR #38 20; integration 21 (adds `catalog/0009` and `0010`); PR #38 + guard 21. A correct merge should have 22. This is not yet confirmed on a built merged tree.

## 5. Full suite (PR #38 + v3 + guard `0003`)

- `Ran 2234 tests … FAILED (failures=33, skipped=10)`, EXIT 1. Log: `full_pr38_v3_guard.log` (copied in evidence as the summary and ID list).
- Unique failing IDs: **31**. Register: `AI04_FAILURE_REGISTER_ROUND2_2026-12-28.csv`.
- Causes, all from the three files this round adds (one migration, one test module, and tracked-file growth):
  - migration counts and inventory: 9
  - test-module count: 6
  - tracked-file population: 5
  - structured count pins: 4
  - other count pins: 7
- Two of them are policy-shaped, not just counts: `test_the_two_data_operations_reverse_to_noops` assumes every data operation reverses to `RunPython.noop`, and the guard does not. That pin needs an explicit policy change, which is an owner decision.
- **Not fixed.** I did not edit any pin. A pin edit that is traced to the three added files is possible, but each one is a measurement and a document quote, and the mission forbids fixing them by simply changing the number. This is an explained failure set, not a clean run.
- No SSRF, fetch, intelligence, or migration-guard test is in the failing set.

## 6. Merged candidate (integration `504e72ee` into PR #38)

- Merge reproduced: **46 conflicted paths**, all test files (34) or docs (12). **0 application code or migration conflicts.** main merges cleanly into both trees.
- Conflict blocks by marker count: **163** (117 numeric-only, 46 textual, 0 one-sided). Register: `AI04_evidence_2026-12-28/conflict_register_merged_163_blocks.csv`.
- Earlier round's "207 hunks" is a different count (hunks, not conflict blocks). Both are reported; they must not be mixed.
- **Not resolved.** Numeric blocks are measurements from two snapshots; each needs a recount on the merged tree, one block at a time. Textual blocks need reading. The merged candidate is not built to a passing state and is not validated.

## 7. Source Intelligence completeness

- Rights gate, authorization, scope binding, expiry, withdrawal, and fail-closed refusal codes: `AI04_SOURCE_RIGHTS_AND_ATTRIBUTION_REPORT_2026-12-28.md`.
- **Gaps (not implemented):** reviewer independence from the check starter; retention and purge policy; any publication gate (none exists, which keeps findings internal); browser checks.
- Restore drills: `test_synthetic_restore` and `test_synthetic_encrypted_restore` (7 drill tests) plus the restore guard (9 tests) all **ran and passed** on synthetic data (16 tests, 0 skipped). Evidence: `restore_drills_synthetic.log`.

## 8. Append-only enforcement (measured)

`AI04_evidence_2026-12-28/append_only_probe_output.txt`, on a synthetic `SourceRegistryChange` row:

- instance `save()`: refused. instance `delete()`: refused.
- queryset `update()`: **succeeded** (1 row). queryset `bulk_update()`: **succeeded**. queryset `delete()`: **succeeded**.
- raw SQL `UPDATE`: **succeeded**. raw SQL `DELETE`: **succeeded**.

So `AppendOnlyRecord` is an ORM-instance guard only. It does not protect history from queryset or SQL writes. No database trigger exists. Owner decision **D-05**. I did not add one, because the standing constraint requires owner approval for this decision.

## 9. Browser checks

**Not run.** The browser test is skipped unless `DAROOBANK_BROWSER_TESTS=1` and needs Chromium. No browser binary is installed. Playwright's browser download host is outside the sandbox's allowed network hosts. No browser evidence exists for this round.

## 10. What is still open

1. A Stage-A baseline (`3752aaeb`) that exists in the repository, or the owner's decision to use PR #38 head as the base.
2. Pin recount for the 31 explained failures (owner-approved approach, traced to the three added files).
3. Numeric and textual resolution of the 163 merged blocks, then a full run on the merged tree.
4. Owner decisions D-01 to D-12 (`AI04_OWNER_DECISION_REGISTER_ROUND2_2026-12-28.md`).
5. Browser evidence (needs Chromium on an allowed host).
6. Reviewer-independence and retention rules (owner design).

## 11. Not claimed

No Stage-A certification. No production-readiness claim. No integration recommendation. No real source was contacted. No crawling. No publication path was added. Source Intelligence stays excluded from Stage A.
