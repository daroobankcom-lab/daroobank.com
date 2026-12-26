# AI-02 evidence bundle — universal IRC integrity

Everything here was produced in a disposable sandbox (PostgreSQL 16.2 on a private
cluster, Django 5.2.20, Python 3.11). Nothing in this directory modifies a branch, a pull
request or `main`. `SHA256SUMS.txt` lists every file with its digest; regenerate with
`sha256sum -c SHA256SUMS.txt`.

## Layout

| path | what it is |
| --- | --- |
| `harness/irc_guard_probe.py` | 21 behaviour scenarios for the acknowledgement guard plus two 31-trial race campaigns on the same tree |
| `harness/race_probe.py` | the comparison matrix: 6 scenarios × N trials + unrelated-writer latency, on any tree |
| `harness/ai01_findings_probe.py` | independent verification of AI-01's Findings A and B on PR #35, Candidate B and the D candidate |
| `harness/repair_duplicate_probe.py` | can `projection_repair.apply_projection` create a duplicate? (finding N-2) |
| `harness/swap_deadlock_probe.py` | a legitimate two-record IRC swap under each tree (finding N-4) |
| `harness/mixed_fuzz.py` | mixed-writer fuzz (service/model/bulk/update/raw) with an end-state invariant check and deadlock counting |
| `probes/*.json` | the machine-readable output of each run; the file name names the tree |
| `patches/05_irc_acknowledgement_registry.patch` | the experimental D candidate as a patch against Candidate B `0d5be25` |
| `migrations/` | the same migration and guard module as plain files, for reading |
| `regressions/` | the portable, database-free regression module for AI-01's two findings |
| `regressions/` | `test_irc_offline_regressions.py`: seven `SimpleTestCase`s, no database needed, that fail on PR #35 (both AI-01 findings) and pass on Candidate B |
| `logs/` | console output of the runs cited in the reports, the append-only worklog and its `log.sh` |
| `reproduce.sh` | rebuilds the whole chain from a clean clone: three trees, the D patch, the dirty-data migration drill, the probes, the offline module and both full suites |
| `suites/` | full-suite and catalog-suite logs |

## Reproducing

All probes take the usual environment (`DAROOBANK_DEBUG=1`, `POSTGRES_*`, `PYTHONPATH`) and
are run from the root of the tree under test:

```
DAROOBANK_DEBUG=1 POSTGRES_USER=… POSTGRES_HOST=… POSTGRES_PORT=… POSTGRES_DB=… \
PYTHONPATH=<tree> <venv>/bin/python <tree>/../../harness/race_probe.py > out.json
```

Each probe prints a JSON document on stdout (warnings may precede it; slice from the first
`{`). The trials are real concurrent sessions with a barrier; the numbers are samples, not
proofs of impossibility — a zero count means "not observed in N trials".

## What is *not* in this bundle

No database dumps, no credentials, no screenshots. Coordinates appear only as environment
variable names. The PostgreSQL facts used as evidence (backend pid, transaction id,
snapshot, `xmin`, `pg_xact_commit_timestamp`) are quoted in the reports, not exported.
