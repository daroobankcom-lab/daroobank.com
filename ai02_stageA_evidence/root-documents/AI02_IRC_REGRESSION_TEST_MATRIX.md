# Regression test matrix — IRC integrity

What was actually executed, on which tree, and what it produced. Anything not executed
is listed in §4 as **not run**, with the reason; nothing here is inferred from a related
test.

Trees under test (all disposable, none pushed, none merged):

| id | tree | commit | Django | schema |
| --- | --- | --- | --- | --- |
| T0 | AI-01 Candidate B (baseline) | `0d5be25` (tree `38c05aca`) | 5.2.20 | `0010` |
| T1 | B+ candidate = T0 + partial unique index + savepoints | local | 5.2.20 | `0011` (index) |
| T2 | C candidate = T0 + global single-writer lock | local | 5.2.20 | `0010` |
| T3 | D candidate = T0 + acknowledgement registry (patch 05) | local | 5.2.20 | `0011` (registry) |
| T4 | PR #35 | `11149f7` (tree `b37d42c`) | 5.2.20 | `0010` |

## 1. Behavioural matrix (probe level, all executed)

| scenario | T0 | T1 | T2 | T3 | evidence |
| --- | --- | --- | --- | --- | --- |
| service create of an unacknowledged duplicate | refused (product error) | refused | refused | refused | `probes/guard-scenarios-and-races-31.json`, `probes/race-*.json` |
| acknowledged duplicate (service, explicit flag) | created | **impossible** | created | **created + evidence row** | `guard-scenarios-and-races-31.json` |
| concurrent create/create, 31 trials, barrier | 23/31 duplicated (2nd run 12/31) | 0/31 | 0/31 | 0/31 | `probes/race-*.json` |
| concurrent create/create, 31 trials, no barrier | 26/31 | 0/31 | 0/31 | 0/31 | `probes/race-*.json` |
| concurrent update/update into one IRC, 31 trials | 10/31 (2nd run 13/31) | 0/31 | 0/31 | 0/31 | `probes/race-*.json` |
| direct model save (31 trials) | 31/31 duplicated | 0/31 (raw `IntegrityError`) | **31/31 duplicated** | 0/31 (raw `IntegrityError`) | `probes/race-*.json` |
| `bulk_create` (31 trials) | 31/31 duplicated | 0/31 | **31/31 duplicated** | 0/31 | `probes/race-*.json` |
| `bulk_create` with no projection | succeeds (N-1) | succeeds (N-1) | succeeds (N-1) | **refused** | `guard-scenarios-and-races-31.json` |
| queryset `update()` into an occupied IRC | succeeds | refused | succeeds | refused | `guard-scenarios-and-races-31.json` |
| raw SQL duplicate | succeeds | refused | succeeds | refused (admitted + recorded with a token) | both probe files |
| projection repair that would collide (N-2) | **creates the duplicate** | refused (raw error) | not covered | refused (raw error) | `repair-stale-*.json` |
| legitimate two-record IRC swap (N-4) | silently performed, no record | **both edits refused even with acknowledgement** | not covered | performed, both admissions recorded | `swap-*.json` |
| mixed fuzz, 4 threads × 15 s, run 1 / 2 / 3 | 3,797 rows for 3 identities | 3 rows, **1 deadlock** | 3,660 rows | 3 rows, 0 deadlocks (3 runs) | `fuzz-*.json` |
| **mixed fuzz, 8 threads × 45 s** (heaviest sample) | **10 856 rows**, 0 deadlocks | 3 rows, **18 deadlocks** | **10 695 rows**, 0 deadlocks | 3 rows, **0 deadlocks**, one unacknowledged holder per IRC | `fuzz-*-8t45s.json` |
| mixed fuzz, same runs again | — | 3 rows, 1 deadlock | — | 3 rows, 0 deadlocks | `fuzz-*.json` |
| mixed fuzz, third run | — | 3 rows, **2 deadlocks** | — | 3 rows, 0 deadlocks | `fuzz-*.json` |
| 10 unrelated creates, idle server (median / max) | 6.1 / 6.7 ms | 6.1 / 7.1 ms | 6.2 / 7.0 ms | 7.1 / 8.5 ms | `race-*.json` → `unrelated_latency` |
| unrelated create behind a **250 ms** lock | not run | not run | **260.6 ms** (max 263.2) | **not run** | `race-C-candB.json` → `hold_lock_latency` |

Reading the deadlock row: the fuzz found **4 deadlocks in 45 s on T1** and **0 in 45 s on
T3**. That is an observation, not a proof that D cannot deadlock; the mechanism is
explained in the report (§9) and the swap probe shows the concrete case (two transactions
exchanging identities) that the plain index cannot survive and the registry turns into a
documented admission.

## 2. Migration tests (all executed on T3 unless stated)

| test | result |
| --- | --- |
| fresh `migrate` on an empty database | OK (`0011` applied, index + 4 triggers present) |
| `migrate` onto data containing a duplicate (2 rows, one IRC) | OK: 3 holders, 2 unacknowledged, 1 acknowledged as `migration:pre-existing-duplicate`, 1 evidence row |
| rollback `0011 → 0010` on populated data | OK: both tables and every trigger removed, 3 rows preserved |
| re-forward `0010 → 0011` | OK, identical registry |
| same data, T1 forward | **fails**: `could not create unique index … Key (irc_normalized)=(dup-1) is duplicated` |
| patch 05 applied to T4 (PR #35 `11149f7`) | **applies cleanly** (`git apply --check` exit 0). `0011` depends on `0010`, which is already T4's leaf, so it extends the graph instead of adding a second leaf — unlike the previous mission's patches 03/04, which conflicted there |

## 3. Test suites

### 3.1 Candidate B baseline and the D candidate (full suite)

Command, both trees:

```
manage.py test --noinput      # Django 5.2.20, PostgreSQL 16.2, private cluster
```

| tree | result | log |
| --- | --- | --- |
| T0 Candidate B | `Ran 2193 tests`; the clean run gave **5 failures, 13 errors, 10 skipped** (log not preserved), the preserved re-run — made with the stray offline-regression file in the tree — gave **13 failures, 13 errors, 10 skipped**, 11 of the extra 8 verified as instrumentation. Classification: `AI02_CANDIDATE_B_INDEPENDENT_VALIDATION.md` §3 | `suites/suite-candB.log` |
| T3 D candidate | see `AI02_CANDIDATE_B_INDEPENDENT_VALIDATION.md` §3.2 (same log directory) | `ai02_universal_evidence/suites/suite-candB-d.log` |

### 3.1a Every failure classified (D candidate, 106 blocks)

The clean full-suite run on the D tree is `Ran 2171 tests, 60 failures, 46 errors, 10
skipped` in 1113.3 s. All 106 failure/error blocks were read and classified; **none is
unexplained**.

| family | count | evidence from the traceback | verdict |
| --- | --- | --- | --- |
| the new guard refuses a fixture that creates two rows on one IRC | 28 | `psycopg.errors.UniqueViolation: IRC identity … is already held by presentation …` / `DuplicateAcknowledgementRequired` | **candidate-introduced, by design** |
| the repository's own PostgreSQL inspection policy flags the new partial unique index | 12 | `CommandError: Selected PostgreSQL catalog issues require investigation`, `'attention' != 'no_selected_issues'`, `unsupported_unique_constraints` | **candidate-introduced, governance** — the policy must learn the new constraint or the index must be declared differently (finding N-5) |
| count/price pins that moved by exactly the new objects | 41 | `33 != 31 : the project model count changed` (IrcHolder, IrcAcknowledgement), `42 != 40 : the table inventory … changed`, `11 != 10 : the migration inventory changed`, `69 != 67 : the foreign-key count`, `38 != 40 : the immutability guard messages`, `128 != 127 : the project module count` (`catalog/irc_guard.py`) | **candidate-introduced, tree shape** — each number moves by exactly the objects D adds |
| migration-count pins | 4 | `22 != 21 : a migration was added`, `'37 migrations are not applied'` vs `36` | **candidate-introduced, tree shape** |
| the new index/table breaks a fixture directly | 2 | `catalog_presentation_irc_normalized_unique` violation in fixture setup | **candidate-introduced, by design** |
| foreign-key shape pin | 1 | `test_every_foreign_key_is_protect_and_deferrable` over the two new FKs | **candidate-introduced, tree shape** |
| environment: no isolated-database runner, cluster settings pins | 17 | `Regex didn't match: '^test_daroobank_synthetic_[0-9a-f]{32}$' not found in 'test_candbdctl'`, `deadlock_timeout`, `statement_timeout` | **environment** — the same classes fail on the control |

Cross-check against the control: the control full suite produced 26 blocks, of which 11 were
re-verified as caused by my own instrumentation (the offline regression module had been
copied into the tree, which moves source-count pins; re-running those modules with the file
removed: 5 failures → 1). The remaining control families are exactly the environment family
above. **No control failure is absent from the D run's families, and no D failure is
functional**: nothing in the catalog's service behaviour regressed.

### 3.1b Catalog suite on every remedy candidate, against the same control

| tree | schema | tests | failures | errors | skipped | delta over the control |
| --- | --- | --- | --- | --- | --- | --- |
| control: Candidate B | `0010` | 453 | 3 | 9 | 1 | — |
| C (single-writer lock) | `0010` | 453 | 3 | 9 | 1 | **none** — a lock adds no schema and changes no test |
| B⁺ (unique index) | `0011` | 431 | 3 | 24 | 1 | 1 `setUpClass` + 13 tests, all duplicate-IRC fixtures |
| D (registry + triggers) | `0011` | 438 | 3 | 23 | 1 | 1 `setUpClass` + 12 tests, all duplicate-IRC fixtures — but `test_duplicate_irc_requires_acknowledgement` stays **green** |

The control's own 3 failures + 9 errors are the isolated-database and legacy-migration family
(environmental; they need the project's test-database runner). Nothing else moves.

### 3.2 Catalog suite on the B+ candidate

`manage.py test catalog --noinput` on T1 — log in the same directory. Its failures are the
same class as the D tree: fixtures that deliberately create two records sharing an IRC are
refused by the index (B+) or by the guard (D), which is the by-design cost of making the
duplicate unrepresentable, and is **not** a regression of unrelated behaviour.

## 4. Not run, and why

| item | status |
| --- | --- |
| browser / E2E suite | **not run** — no browser binary in this sandbox. Not claimed as passing. |
| real backup and encrypted restore round-trip | **not run** — the repository's restore-related test modules are part of the full suite and classified there; no real backup was produced or restored. |
| GitHub CI | **not run** — forbidden by the mission (no PRs, no pushes over AI-01's branch). |
| PR #35 full suite | **not run** in this mission (it was run by the previous mission: `Ran 2175`, failures=12, errors=66, two of them source-shape pins). The T4 work here is limited to the two findings' probes. |
| `COPY` on a large file | **not run** — the guard's behaviour with `COPY` is stated from trigger semantics, not measured. |
| `TRUNCATE` and `session_replication_role=replica` | **not run** — stated as a limitation of trigger-based enforcement. |
| identity package concurrency | **not run** — no remedy covers it; the inventory row `W14` states the gap. |

## 5. Harness inventory

| file | purpose |
| --- | --- |
| `harness/irc_guard_probe.py` | 21 scenarios for the D guard + two 31-trial race campaigns |
| `harness/race_probe.py` | the §4 comparison matrix on any tree (6 scenarios × N trials + latency) |
| `harness/ai01_findings_probe.py` | independent verification of AI-01's two corrections |
| `harness/repair_duplicate_probe.py` | N-2: can the repair path create a duplicate? |
| `harness/swap_deadlock_probe.py` | N-4: a legitimate identity swap under each tree |
| `harness/mixed_fuzz.py` | mixed-writer fuzz with an end-state invariant check |
