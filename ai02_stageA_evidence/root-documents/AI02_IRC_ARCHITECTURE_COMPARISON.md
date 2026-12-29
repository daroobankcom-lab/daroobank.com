# IRC integrity: architecture comparison

Companion to `AI02_FINAL_UNIVERSAL_IRC_INTEGRITY_ARCHITECTURE.md`. Every number here was
measured in this mission on Candidate B (`0d5be25`, tree `38c05aca`) and three derivative
trees, 31 trials per scenario, two real sessions per trial. Evidence files are named per
row.

| | **status quo** | **A** per-identity lock in the service | **B** partial unique index | **B+** B with savepoints | **C** global single-writer lock | **D** claim registry + trigger + token |
| --- | --- | --- | --- | --- | --- | --- |
| service create (`W01`) | duplicates 23/31 | blocked | blocked | blocked, product error | blocked | blocked, product error + evidence |
| service update (`W02`) | duplicates 10/31 | blocked | blocked | blocked, product error | blocked | blocked, product error + evidence |
| CSV import (`W03`, `W04`) | racing row duplicated or aborted | row refused/skipped | row refused/skipped | row skipped, batch survives | row refused | row skipped, batch survives |
| direct model save (`W07`, `W08`) | **duplicates 31/31** | not covered | blocked (raw `IntegrityError`) | blocked (raw `IntegrityError`) | **duplicates 31/31** | blocked (raw `IntegrityError`) |
| `bulk_create` (`W09`) | **duplicates 31/31**, may write blank projection | not covered | blocked if projection present | same | **duplicates 31/31** | blocked twice (projection-required, then identity) |
| `bulk_update`, `QuerySet.update()` (`W10`, `W11`) | duplicates | not covered | blocked | blocked | not covered | blocked |
| raw SQL / `COPY` (`W12`) | duplicates | not covered | blocked | blocked | not covered | blocked; acknowledged raw writes recorded |
| projection repair (`W05`) | **creates a duplicate (N-2)** | not covered | refused, raw error | refused, raw error | not covered | refused, raw error |
| acknowledged duplicate | allowed, recorded in revision JSON | allowed | **forbidden** | **forbidden** | allowed | **allowed, recorded in an append-only evidence table** |
| identity packages (`W14`) | duplicates, no check | not covered | not covered (different table) | not covered | not covered | not covered |
| applies to data that already holds duplicates | n/a | n/a | **no — index build fails** | **no** | n/a | **yes — backfill marks them acknowledged** |
| rollback | n/a | drop the code | drop index | drop index | drop the code | drop triggers + tables, rows preserved (measured) |
| unrelated writer, server idle (median / max) | 6.1 / 6.7 ms | small | 6.1 / 7.1 ms | 6.2 / 7.0 ms | **260.6 ms** median behind a held 250 ms lock (only C measured) | 7.1 / 8.5 ms idle; **behind a held lock: not measured** |
| new schema objects | none | none | 1 index | 1 index | none | 2 tables, 1 partial index, 4 triggers |
| new failure modes | — | writer that never enters the service is unprotected | cannot acknowledge; cannot migrate dirty data; operator error surface is a DB error on non-service paths | same as B | every writer waits; still blind to ORM/bulk/raw | a writer can set the token deliberately; superuser can disable triggers; registry can be edited by a DBA |
| code touched | — | `manual_entry`, `manual_views` | migration only | migration + `manual_entry` + `projection_repair` | `manual_entry` | migration + `irc_guard.py` + `manual_entry` + `models.py` |
| evidence | `probes/race-baseline-candB.json` | previous mission | previous mission | `probes/race-Bplus-candB.json` | `probes/race-C-candB.json` | `probes/race-D-candB-d.json`, `probes/guard-scenarios-and-races-31.json` |

## How to read the two decisive columns

* **B+ protects everything but changes the product.** It is the smallest change that is
  actually universal, and it is the wrong answer if the acknowledged-duplicate workflow is
  part of the product the owner wants. It also cannot be installed on a database that
  already contains a duplicate — measured failure — so it requires a data census and a
  cleanup window.
* **D protects everything and keeps the product**, at the cost of a protocol: a duplicate
  can only be admitted by a transaction that says so, and every admission leaves a row in
  an append-only table. Its honest weaknesses are that the token is a statement rather than
  a cryptographic authorisation, and that identity packages remain outside it.

**A and C are not universal** and should be described as what they are: service-path
locks. C is strictly stronger than A inside the service and strictly more expensive; the
260 ms head-of-line measurement is the price of that strength, and it still does not cover
`bulk_create`.

## Cost of the transition, per option

| option | migration | data work | code | operator-visible change |
| --- | --- | --- | --- | --- |
| A | none | none | small | none, if writers stay in the service |
| B | one index | census + delete/merge duplicates first | none | acknowledgement disappears |
| B+ | one index | same | small | acknowledgement disappears; batched refusals become product errors |
| C | none | none | small | every writer queues; batch latency propagates to unrelated operators |
| D | two tables, one index, four triggers, backfill | none (backfill is automatic) | medium (token protocol + error translation) | acknowledgement remains; refusals name the holding record; a new evidence table appears in the schema |

## Test-fixture cost, measured

Measured against a control run of the same suite on Candidate B, which has its own
pre-existing environmental failures in this sandbox:

| run | tests | failures | errors | skipped |
| --- | --- | --- | --- | --- |
| control (Candidate B, `0010`) | 453 | 3 | 9 | 1 |
| B+ (`0011` = unique index) | 431 | 3 | **24** | 1 |
| D (`0011` = registry + triggers) | 438 | 3 | **23** | 1 |

The control's 3 failures and 9 errors are the isolated-database / legacy-migration family
(environmental — see the regression matrix §3). Diffing the failure names:

* **B+ adds 14 distinct blocks**: 1 `setUpClass` error plus 13 tests. The class that fails
  to set up is `catalog.test_quality_irc.CatalogIRCInspectionTests` (and `test_quality`),
  whose fixtures create `irc='001'` twice and a loop of rows all `irc_normalized='001'`.
  That is **13 of 431 catalog tests ≈ 3 %** written around the premise *a duplicate IRC row
  can exist* — and under B+ they cannot be repaired, only replaced by a different assertion.
* **D adds 13 distinct blocks**: 1 `setUpClass` error plus 12 tests, and the contract test
  `catalog.test_manual_entry…test_duplicate_irc_requires_acknowledgement` **passes on D**
  while it errors on B+. Same fixture cost, but the scenarios stay expressible.

| option | what those ~6 % of fixtures need |
| --- | --- |
| A | nothing — they keep working, the race does too |
| B / B+ | **rewritten to assert something else**: under B+ there is no legitimate way to place two rows on one IRC, so a test of "what the UI does with a legacy duplicate" cannot be expressed at all |
| C | nothing — they keep working, and the duplicates they create still exist |
| D | **one added argument** (`acknowledge_duplicates=True`) or one `clearing_acknowledgement()` block — the scenario stays expressible, and the test can then assert the evidence row |

### The same load, three trees

`probes/fuzz-{baseline,Bplus-8t45s,D-8t45s}.json` — 8 threads, 45 s, six writer paths,
three IRCs:

| tree | deadlocks | rows for the three IRCs |
| --- | --- | --- |
| baseline | 0 | **10 856** |
| B⁺ | **18** | 3 |
| D | **0** | 3, one unacknowledged holder each |

This is the practical meaning of "B+ makes the duplicate unrepresentable": the loss is not
in production data (there is none yet), it is in the ability to *test, reproduce and repair*
the legacy state the owner's own database may contain.
