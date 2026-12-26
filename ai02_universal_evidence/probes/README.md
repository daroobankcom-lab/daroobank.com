# Provenance of every probe file

Each file below was written by the named harness on the named tree, in the disposable
sandbox described in `../README.md`. Files are **never edited** after a run; where a file
is weaker than the claim it supports, that is stated here rather than repaired.

## Race matrix (`harness/race_probe.py`, 31 trials per scenario + 10 latency trials)

| file | tree | notes |
| --- | --- | --- |
| `race-baseline-candB.json` | Candidate B `0d5be25` | `create_create` 23/31, `create_create_free` 26/31, `update_update` 10/31, `model_model` 31/31, `bulk_bulk` 31/31, `unrelated_latency` median 6.1 / max 6.7 ms |
| `race-Bplus-candB.json` | B⁺ candidate | 0 duplicates everywhere; model/bulk refused with `IntegrityError:duplicate`; latency 6.1 / 7.1 |
| `race-C-candB.json` | C candidate | 0 on the service, **31/31 on model and bulk**; latency 6.2 / 7.0; `hold_lock_latency` 260.6 ms median over a held 250 ms lock (**C only**) |
| `race-D-candB-d.json` | D candidate | 0 duplicates everywhere; latency 7.1 / 8.5 |

A second run of the baseline scenarios (not preserved as a file, quoted in the reports as
"2nd run") produced 12/31 for `create_create` and 13/31 for `update_update`. Those numbers
are observations from the session, not files in this bundle.

## Mixed-writer fuzz (`harness/mixed_fuzz.py`)

| file | tree | threads × seconds | deadlocks | rows for the three identities |
| --- | --- | --- | --- | --- |
| `fuzz-baseline.json` | Candidate B | 4 × 15 | 0 | 3 797 |
| `fuzz-candB-c.json` | C | 4 × 15 | 0 | 3 660 |
| `fuzz-candB-bplus.json` | B⁺ | 4 × 15 | **1** | 3 |
| `fuzz-D.json` | D | 4 × 15 | 0 | 3 |
| `fuzz-baseline-8t45s.json` | Candidate B | 8 × 45 | 0 | 10 856 |
| `fuzz-Bplus-8t45s.json` | B⁺ | 8 × 45 | **18** | 3 |
| `fuzz-C-8t45s.json` | C | 8 × 45 | 0 | 10 695 |
| `fuzz-D-8t45s.json` | D | 8 × 45 | 0 | 3 |

Caveats, stated rather than fixed:

* The four `*-8t45s.json` files carry `"tree": "unknown"` because the probe was invoked
  without `PROBE_TREE`; the tree is identified by the file name and by the command that
  produced it, not by the document. The numbers are unaffected.
* Three 4 × 15 runs on B⁺ were made in the session, with 1, 1 and 2 deadlocks. **Only the
  first is preserved here**; the other two counts are session observations.
* D was run three times at 4 × 15 (all 0 deadlocks, 3 rows); only one file is kept.

## AI-01 findings (`harness/ai01_findings_probe.py`)

| file | tree | Finding A | Finding B |
| --- | --- | --- | --- |
| `ai01-findings-pr35.json` | PR #35 `11149f7` | 0 candidates, exact row (pk 108) invisible | `DataError` at 12 ligatures and at 101 `ﬁ` |
| `ai01-findings-candB.json` | Candidate B | 1 candidate, pk 105 visible | refused by validation at both |
| `ai01-findings-candB-d.json` | D | 1 candidate, pk 406 visible | refused by validation at both |

The primary keys differ per run because rows accumulate in a shared sequence; the claim is
visibility, not the pk.

## Repair path and IRC swap

| file | tree | result |
| --- | --- | --- |
| `repair-stale-baseline.json` | Candidate B | the repair **creates** the duplicate (`duplicate_created_by_repair: true`) |
| `repair-stale-Bplus.json` | B⁺ | `IntegrityError` naming `catalog_presentation_irc_normalized_unique` |
| `repair-stale-D.json` | D | `IntegrityError` naming the holding presentation and the requirement to acknowledge |
| `swap-candB.json` | Candidate B | both edits commit, `duplicate_identities: 1` |
| `swap-candB-bplus.json` | B⁺ | **both refused**, even with `acknowledge_duplicates=True` |
| `swap-candB-d.json` | D | both commit, `duplicate_identities: 1` |

The swap probe records the outcome and the final IRCs; it does **not** count the
acknowledgement rows the trigger writes, so the reports describe the D behaviour as "the
admissions are recorded by the trigger" and do not quote a count from this file.

## Guard scenarios (`harness/irc_guard_probe.py`)

| file | tree | result |
| --- | --- | --- |
| `guard-scenarios-and-races-31.json` | D | 21/21 scenarios pass, JSONL: one document per scenario plus a trailing summary |
| `guard-scenarios-replication-D.json` | D | a second run at 2026-12-26T11:20:41Z: 21/21 again |
