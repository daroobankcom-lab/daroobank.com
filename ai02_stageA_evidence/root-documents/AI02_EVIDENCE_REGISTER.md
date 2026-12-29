# Evidence register — every headline claim and the file behind it

Written at the end of the mission, by re-reading the bundle rather than the reports. Each
row is a claim as it appears in the deliverables, the artifact that supports it, and the
verdict after checking. **Four claims failed this audit and were corrected or withdrawn in
the documents**; they are listed first, because that is the useful part.

## 1. Claims this audit changed

| claim as written | verdict | what the documents say now |
| --- | --- | --- |
| "an unrelated writer behind a stuck 250 ms writer waits 8.1 ms on D (baseline 6.7), where C waits 260.6 ms" | **withdrawn, then re-measured.** `hold_lock_latency` exists only in `probes/race-C-candB.json`; no preserved probe produced 8.1 ms. A purpose-built probe was run afterwards in a rebuilt environment: **D waits 10.57 / 11.72 ms median (two runs) behind a 250 ms hold on another identity, baseline 8.65 / 9.11 ms** | report §6.5 carries both numbers, labels the two instruments, and no longer quotes 8.1 ms |
| "the exact-IRC row at pk 51 is hidden" | **corrected.** 51 is the synthetic fixture's primary key in the database-free module; the database probe used pk 108 (PR #35), 105 (Candidate B), 406 (D) | report §7 lists the per-run pks and states the claim is visibility, not the pk |
| "the control full suite: 5 failures, 13 errors" cited to `suites/suite-candB.log` | **corrected.** The preserved log is a different run (13 failures) made with a stray file in the tree; the 5-failure run's log was not preserved | validation §3 carries the provenance warning; the matrix row says which number comes from which run |
| "27 of 431 catalog tests ≈ 6 % create duplicates on purpose" | **corrected.** Measured: B⁺ adds 1 `setUpClass` error + 13 tests; D adds 1 + 12, over a control of 453 tests | 13 of 431 ≈ 3 % in the comparison, the closeout and the decision register |
| "D records one acknowledgement + evidence row per identity" in the swap | **softened.** The swap probe records the outcome and the final IRCs, not the acknowledgement count | the report says the trigger records the admissions and does not quote a count from that probe |
| "B⁺ took 1, 1 and 2 deadlocks across three 4 × 15 runs" | **qualified.** Only the first run's file is preserved | `probes/README.md` states which runs were kept; the report footnote says the same |

## 2. Claims that held

| claim | artifact | check |
| --- | --- | --- |
| baseline create/create duplicates 23 of 31 trials; 26 of 31 without a barrier; update/update 10 of 31; model 31 of 31; bulk 31 of 31 | `probes/race-baseline-candB.json` | keys `trials_with_more_rows_than_expected` = 23 / 26 / 10 / 31 / 31, `trials` = 31 |
| B⁺ and D duplicate **0 of 31** in every scenario; C duplicates on model and bulk 31 of 31 | `probes/race-{Bplus,C,D}-*.json` | same keys, all 0 except C's `model_model`/`bulk_bulk` at 31 |
| equal-load fuzz: baseline 10 856 rows, C 10 695, B⁺ 3 with 18 deadlocks, D 3 with 0 | `probes/fuzz-*-8t45s.json` | `invariant` sums and `deadlocks` |
| 4 × 15 fuzz: 3 797 / 3 660 / 3 / 3 rows, B⁺ the only tree that deadlocked | `probes/fuzz-{baseline,candB-c,candB-bplus,D}.json` | same |
| Finding A: PR #35 returns 0 candidates and hides the exact row; Candidate B and D return it | `probes/ai01-findings-*.json` | `candidates_returned`, `exact_match_hidden`, `blocking_duplicates` |
| Finding B: PR #35 reaches the database with `DataError` at 12 ligatures and 101 `ﬁ`; Candidate B and D refuse at validation, boundary at exactly 200 characters | `probes/ai01-findings-*.json` + `logs/offline-regressions-*.log` | `result` per case; the offline module fails 3 of 7 on PR #35 and passes 7 of 7 on B and D |
| N-2: the repair path creates a duplicate on the baseline and is refused on B⁺/D | `probes/repair-stale-*.json` | `duplicate_created_by_repair`, `result: error` |
| N-4: the swap commits on the baseline, is refused on B⁺ even with acknowledgement, commits on D | `probes/swap-*.json` | `outcome.a_to_b` / `outcome.b_to_a` |
| the guard passes 21 scenarios, twice | `probes/guard-scenarios-and-races-31.json`, `probes/guard-scenarios-replication-D.json` | 21 JSONL documents, all `ok: true`; the replication run at 11:20:41Z also 21/21 |
| the offline regression module needs no database | `logs/offline-regressions-*.log` | 7 tests in ~25 ms; the same run with nothing listening on the configured port also passed 7/7 |
| catalog suites: control 453 (3 F / 9 E), C 453 (3 F / 9 E), B⁺ 431 (3 F / 24 E), D 438 (3 F / 23 E) | `suites/suite-*-catalog.log` | the `Ran` line and the `FAILED` line of each file |
| full suites: control 2193 (13 F / 13 E in the preserved run), D 2171 (60 F / 46 E) twice | `suites/suite-candB.log`, `suites/suite-candB-d-clean.log`, `suites/suite-candB-d.log` | the `Ran` line of each file |
| every D failure is in one of seven families, none unexplained | `suites/suite-candB-d-clean.log` | 106 blocks re-parsed: 28 guard refusals, 12 inspection-policy, 41 count pins, 4 migration pins, 2 fixture breaks, 1 foreign-key pin, 17 environment |
| D applies to a database that already holds a duplicate, rolls back and re-forwards | worklog entries + the `reproduce.sh` block, which reproduced it with 2 rows / 1 acknowledgement | **the second reproduction's console output was not saved**; only the worklog line records it. The first run's figures (3 holders, 2 unacknowledged, 1 acknowledged, rollback to 0 tables / 0 triggers / 3 rows kept) are in the worklog too and equally without a saved console |
| B⁺ cannot be applied over a duplicate | worklog line quoting `Key (irc_normalized)=(dup-1) is duplicated` | no saved console either — the same gap as above |
| the patch applies to Candidate B and to PR #35 and reproduces the tested tree | `patches/05_irc_acknowledgement_registry.patch` (sha256 `c4f08460…`), `migrations/` | re-checked at the end of the mission: `git apply --check` clean on an export of `0d5be25` and on `11149f7`; `diff -r` against the tested tree empty |
| the manifest verifies | `SHA256SUMS.txt` | `sha256sum -c` clean over all 55 files in the bundle |

## 3. Gaps this register does not close

* The migration drill (dirty data) has **no saved console output** for either run — the
  database it ran in died with the sandbox, and `reproduce.sh` regenerates it from scratch
  in about a minute on a machine with PostgreSQL.
* ~~The latency of D behind a held lock was never measured.~~ Closed in a rebuilt environment:
  `probes/latency-idle-and-heldlock-*.json` (report §6.5). C's 260.6 ms came from a
  different harness, so the two figures are comparable in meaning, not in instrument.
* The 8 × 45 fuzz files do not name their tree.
* Two of three B⁺ 4 × 15 runs and two of three D 4 × 15 runs were not preserved.

None of these gaps changes a conclusion in the reports; each narrows what the reports may
claim, and they are stated here rather than in a footnote nobody reads.
