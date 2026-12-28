# AI-02 Stage-A-D — the cost of the guard, and what it does under a race

Measured 2026-12-28 with `harness/race_and_latency_probe.py`, one fresh database per tree on the
same synthetic PostgreSQL 16.2 cluster, 2 vCPU sandbox, `--iterations 100 --trials 3`. Raw output:
`probes/race-latency-stage-a-plus-05.json` and `probes/race-latency-stage-a-d.json`.

The two labels are the two states this stage can be compared in: **Stage-A + patch `05`** is the
acknowledgement registry on its own, and **Stage-A-D** adds the derived projection (`0012`), the
synonym bound and census (`0013`), the legacy backfill and delete guard (`0014`) and the
evidence `PROTECT` (`0015`). Both trees carry the same partial unique index, so the race result
below is a property of the registry in both.

## Latency, sequential, unique codes

| Measurement | Stage-A + `05` | Stage-A-D | Difference |
|---|---|---|---|
| `ProductPresentation.objects.create` median | **2.29 ms** | **2.98 ms** | +0.69 ms |
| … p95 | 3.52 ms | 3.87 ms | +0.35 ms |
| raw `irc` update median (`QuerySet.update`) | **0.50 ms** | **0.93 ms** | +0.43 ms |
| … p95 | 0.68 ms | 1.28 ms | +0.60 ms |

The delta is the `BEFORE` trigger deriving `irc_normalized` and the `AFTER` trigger maintaining
the registry, on writes that are otherwise identical. It is a cost per write, not a per-row scan:
nothing here indexes or rewrites the table.

## The race

Sixteen threads insert the *same* IRC at once, three trials, on a fresh code per trial:

| Trial (Stage-A + `05`) | created | refused as duplicate | other errors | claims held |
|---|---|---|---|---|
| 1 | 1 | 15 | 0 | 1 |
| 2 | 1 | 15 | 0 | 1 |
| 3 | 1 | 15 | 0 | 1 |

| Trial (Stage-A-D) | created | refused as duplicate | other errors | claims held |
|---|---|---|---|---|
| 1 | 1 | 15 | 0 | 1 |
| 2 | 1 | 15 | 0 | 1 |
| 3 | 1 | 15 | 0 | 1 |

Wall time for the sixteen inserts: 65.6 / 73.0 / 64.3 ms (Stage-A + `05`) and
115.3 / 95.4 / 99.6 ms (Stage-A-D). The refusal is the real unique index, not an application
lock: fifteen sessions reach PostgreSQL and fifteen are refused by it, and every refusal carries
`catalog_ircholder_single_unacknowledged`.

Sixteen threads then acknowledge the same code at once, on Stage-A-D: **16 acknowledged, 0
refused, 16 evidence rows**. That is the intended asymmetry — one unacknowledged claim, any
number of acknowledged duplicates, one evidence row each, written by the same trigger in the
same transaction as the claim.

## What this is not

One run on one machine against a local cluster over a Unix socket, two cores, no TLS, no pool.
It compares two trees under identical conditions and nothing more; it is not a capacity figure
and it is not a production claim.
