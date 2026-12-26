# AI-02 — duplicate normalized IRC under concurrency: audit and evidence bundle

This directory is the reproducible evidence for

* `AI02_FINAL_IRC_CONCURRENCY_AUDIT.md`
* `AI02_CONCURRENCY_REMEDIATION_COMPARISON.md`

Nothing here changes product behaviour. The three patches in `patches/` are
**proposals on disposable trees**, not applied to any branch.

## What was tested

Baseline tree `base/` = PR #42 head (`d66efef`) with the complete PR #34
runtime patch applied through `git apply -3` (Django 5.2.20 pin), 10 files,
no merge commit. PR #35 was checked out read-only in a separate worktree
(`11149f7`) purely to test the interactions described in the comparison.

| system | version |
| --- | --- |
| PostgreSQL | 16.2 (`pgserver` wheels, clusters on ports 55450/55451, sockets `/tmp/ai02x/sockA`, `/tmp/ai02x/sockB`) |
| Django | 5.2.20 for the pre-restart campaigns, **5.2.19** (the version pinned in `requirements.txt`) for the post-restart re-check — the race and the remedy reproduce on both |
| Python | 3.11.2 |
| `track_commit_timestamp` | `on` for cluster B (commit order taken from `pg_xact_commit_timestamp`, never from Python clocks) |

Rebuild recipe (this is what actually worked after the sandbox restart, and it is
all `reproduce.sh` needs):

```
python3 -m venv venv && ./venv/bin/pip install -r requirements.txt && ./venv/bin/pip install pgserver
export PYBIN=$PWD/venv/bin/python
export PGBIN=$PWD/venv/lib/python3.11/site-packages/pgserver/pginstall/bin
export BASE_TREE=<PR #42 checkout with PR #34 applied> PATCH=$PWD/ai02_evidence/patches/01_scoped_irc_advisory_lock.patch
bash ai02_evidence/reproduce.sh          # own cluster, own port, ~52 s
```

Databases (all disposable, none shared with another agent):
`race_b` baseline, `race_c` scoped lock, `race_d` single writer, `race_e` unique
index, `race_f`/`race_g` migration cost, `race_h` 1 M-row migration cost,
`race_i` migration refusal, `race_j` PR #35.

## Files

| path | content |
| --- | --- |
| `harness/race_harness.py` | the concurrency harness, cases A/B/C/C2/D/F/F2/G. Writes `trials.csv`, `rows.jsonl`, `sql.json`, `summary.json` |
| `harness/path_probes.py` | writer paths the main harness does not cover: projection repair (H), update-vs-update (I), the session-scoped CSV confirm lock (E1 same key, E2 different keys) |
| `harness/index_behaviour_probe.py` | acknowledged duplicate and CSV batch behaviour, baseline vs unique index |
| `harness/bulk_probe.py` | `bulk_create` and raw SQL writes against each remedy |
| `harness/bench.py` | contention/throughput bench (unrelated creates, head-of-line, unrelated edits) |
| `harness/pr35_checks.py` | duplicate-evidence coverage on PR #42 vs PR #35, identity-package uniqueness |
| `harness/abba_probe.py` | two CSV batches listing the same IRCs in opposite order (deadlock test) |
| `harness/model_save_probe.py` | model-level `save(update_fields=['irc'])` from two sessions (fifth writer path, no revision row) |
| `harness/quality_probe.py` | `quality_irc.inspect_irc` against a duplicate pair, and blank-IRC legality under each remedy |
| `harness/consistency.py` | re-derives every headline number in both reports from the artefacts in this directory |
| `harness/mkpatch.sh` | how the patches below were produced |
| `trials/base-race/` | baseline, 60 trials per case |
| `trials/base-outcome/` | baseline outcome cases only, 60 trials, no interleaving patch |
| `trials/lock-race/` | scoped advisory lock, 30 trials per case |
| `trials/restrict-race/` | single-writer lock, 30 trials per case |
| `trials/index-race/` | partial unique index, 30 trials per case |
| `trials/pr35-lock-race/` | scoped lock applied to PR #35's tree, 10 trials per case |
| `trials/lock-soak/` | scoped lock, 60 trials each of A, B, C2 (180 trials) |
| `trials/restrict-soak/` | single writer, 60 trials each of A, C2, F2 |
| `trials/index-soak/` | unique index, 60 trials each of C2, F2 |
| `trials/index-graceful/` | unique index plus the savepoint mapping (proposal 04), 20 trials each of A,B,C2,F2 |
| `trials/clusterC/` | independent third cluster: baseline and scoped lock, 20 trials each |
| `probes/` | raw JSON for every probe and bench run |
| `patches/` | the three proposals plus `SHA256SUMS.txt` |
| `VERIFICATION.md` | claim → evidence → how to re-check, one row per headline claim |
| `logs/WORKLOG.tsv` | append-only UTC / Unix / `/proc/uptime` worklog — contemporaneous to 01:29:47Z (committed state) and to 02:46:44Z in the sandbox; carries a `GAP` line for the sandbox restart and continues after it |
| `trials/reproduce2/` | the same campaign re-run on a rebuilt environment after the sandbox restart (`reproduce.sh`, Django 5.2.19, PostgreSQL 16.2) |
| `logs/RECONSTRUCTED_TIMELINE.md` | the interval lost with the sandbox, rebuilt from surviving artefacts and labelled as reconstructed — **not** the original log |
| `logs/log.sh` | the logger that produced it |

## Reproducing the whole result from scratch

`reproduce.sh` creates its own cluster, database and work tree, and refuses to
touch an existing one:

```bash
BASE_TREE=<PR42+PR34 checkout> PYBIN=<python> PGBIN=<pg16 bin> \
PATCH=$PWD/ai02_evidence/patches/01_scoped_irc_advisory_lock.patch \
  bash ai02_evidence/reproduce.sh
```

It aborts if the baseline does **not** reproduce, and again if the patched tree
still produces a duplicate. Executed end to end in this session on a fresh
cluster (port 55462): baseline A/C2/F2 = 20/20 two rows each, patched = 0/20
each with A's barrier preempted 20/20 (`trials/reproduce/`).

## Reproducing one run

```bash
source /tmp/ai02x/env.sh                      # DAROOBANK_DEBUG=1, POSTGRES_*, PGBIN
export PGHOST=/tmp/ai02x/sockB PGUSER=ai02admin
createdb -p 55451 race_again
cd <evidence-tree>                            # base, or a copy with one patch applied
PYTHONPATH=$PWD POSTGRES_PORT=55451 POSTGRES_DB=race_again \
  /tmp/ai02x/venv/bin/python manage.py migrate
PYTHONPATH=$PWD POSTGRES_PORT=55451 POSTGRES_DB=race_again \
  /tmp/ai02x/venv/bin/python harness/race_harness.py --cases A,B,C,C2,F,F2,G \
  --trials 30 --barrier-timeout 3 --out /tmp/again --label again
```

`--barrier-timeout` matters: cases A/C/F synchronise *inside* the duplicate
pre-check. On a tree where a lock is taken before that check, the peer cannot
reach the barrier, so the wait times out and the trial records
`barrier_preempted=1`. That column is itself the evidence that the lock sits
before the check; on the unmodified tree it stays 0.

## Audit-only variant, not shipped

`probes/abba_naive_lock.json` was produced with a tree (`rem-naive`) whose CSV
import takes the per-row lock *inside* the loop instead of up front in sorted
order. It exists solely to show that the ordering matters (5/5 trials deadlocked);
no patch in `patches/` contains that variant.

## Honest limits

* Owner data was **not** available. Every number about duplicate counts or
  migration cost comes from synthetic rows created for this audit.
* The single-process, two-thread harness uses two genuinely independent
  PostgreSQL backends (distinct pids, transactions and snapshots, verified per
  trial), but it runs on one machine with 2 CPUs.
* 12 catalog tests fail identically on the unmodified tree in this sandbox
  (list in the audit, §7). They are environmental, not caused by any proposal;
  the sandbox could not reproduce the green `catalog` suite reported earlier on
  a different cluster, and that discrepancy is reported rather than hidden.
