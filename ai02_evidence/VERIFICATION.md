# AI-02 — claim → evidence → how to re-check

Every headline sentence in `AI02_FINAL_IRC_CONCURRENCY_AUDIT.md` and
`AI02_CONCURRENCY_REMEDIATION_COMPARISON.md`, with the artefact that supports it.
`harness/consistency.py` checks the machine-readable ones automatically.

| claim | evidence | re-check |
| --- | --- | --- |
| The race reproduces with two independent sessions | `trials/base-race/summary.json`: A 60/60, B 59/60, C 60/60, C2 60/60, F 60/60, F2 58/60, G 0/60 | `python ai02_evidence/harness/consistency.py` |
| It is not a harness artefact | C2 and F2 need no interleaving patch (`trials/base-race`, cases C2/F2) | same |
| Sessions are genuinely independent | per-trial `backend_pid`, `xid`, `snapshot`, `isolation` in `trials/base-race/trials.csv`; 714 two-row sessions, all read committed, distinct xids, zero advisory locks | `consistency.py` |
| Commit order comes from PostgreSQL | `rows.jsonl` rows carry `xmin` and `pg_xact_commit_timestamp` values (`track_commit_timestamp=on`) | `rows.jsonl` |
| The only lock in the code base is session-scoped | `catalog/manual_views.py:25-26,140`; probe E1 (same key → 1 row) vs E2 (two keys → 2 rows) in `probes/path_probes.json` | `python harness/path_probes.py` on a fresh DB |
| Projection repair can create a duplicate | `probes/path_probes.json` H: `rows_sharing_normalized_before=1`, `after=2` | same |
| Two edits can claim one identity | probe I in the same file: both sessions commit, 2 rows | same |
| A model-level save can claim one identity with no revision row | `probes/model-*.json`: 5/5 duplicates on base, A and C, `revision_rows=0`; 0/5 with the index | `python harness/model_save_probe.py` |
| Bulk and raw writes bypass a service-layer lock | `probes/bulk-*.json`: 2 rows under A and C, refused under B | `python harness/bulk_probe.py` |
| The scoped lock prevents the race on every service path | `trials/lock-race/summary.json` 0/30 per case, `trials/lock-soak` 0/60 on A/B/C2, `trials/clusterC/lock` 0/20 | `bash ai02_evidence/reproduce.sh` |
| The lock sits before the duplicate check | `barrier_preempted` column: 30/30 in case A on the remedy trees, 0 on every baseline trial | `trials/lock-race/trials.csv` |
| The single-writer lock prevents the race but stalls unrelated writers | `trials/restrict-race`, `trials/restrict-soak` (0 duplicates) and `probes/bench-rem-restrict*.json` (1/8 singles queued, 995–1101 ms, in 4/4 runs) | `python harness/bench.py` |
| The unique index prevents the race by refusal, not by reporting | `trials/index-race` (1 row every trial, 30/30 refusal sessions on A/B/C/C2), `trials/index-soak` on C2/F2 | same harness |
| The unique index changes documented behaviour | `probes/quality-rem-index.json` (acknowledged duplicate refused with `ValidationError`), `probes/index-*` behaviour probe, `trials/index-race` | `python harness/quality_probe.py`, `python harness/index_behaviour_probe.py` |
| It also breaks test fixtures that rely on duplicates | catalog suite on the index tree: `Ran 424 … failures=9, errors=24`; `catalog.tests.ProductSearchTests` 8/8 error alone | `manage.py test catalog` on that tree |
| Lock ordering is deadlock-free in design and in practice | `probes/abba_sorted_lock.json` 0 deadlocks vs `probes/abba_naive_lock.json` 5/5; `probes/fuzz-*.json` 0 deadlocks with 4 mixed writers | `python harness/abba_probe.py`, `python harness/mixed_fuzz.py` |
| Migration is cheap; its cost is the census gate and the write window | `sqlmigrate` output, 0.89 s at 200 k rows, 2.22 s at 1 M rows, refusal `RuntimeError` with the offending groups | `manage.py sqlmigrate catalog 0011`, `manage.py migrate` on seeded data |
| The index migration collides with PR #35's `0010` | `migrate --plan` on PR #35's tree with `patches/03` applied: `CommandError: Conflicting migrations detected; multiple leaf nodes …` | apply the patch to `11149f7` |
| The lock patch works on PR #35's tree too | `trials/pr35-lock-race/summary.json`: 0/10 on A, B, C2, F2 | apply `patches/01` to `11149f7` |
| PR #35 weakens exact-IRC duplicate evidence | `probes/pr42_checks.json` (blocking=1) vs `probes/pr35_checks.json` (blocking=0, exact row outside the 50-row bound) | `python harness/pr35_checks.py` on each tree |
| Identity packages cannot take a unique index | `probes/pr35_checks.json`: `CREATE UNIQUE INDEX` fails with `Key (irc_normalized)=(pkg-irc-1) is duplicated` | same |
| `quality_irc` is not a duplicate detector | `probes/quality-base.json`: a duplicate pair is reported `consistent: 1`, `inconsistent: 0` | `python harness/quality_probe.py` |
| Blank IRCs stay legal under every remedy | `probes/quality-*.json` blank-IRC block: 3/3 concurrent blank rows commit on base, lock and index trees | same |
| Option B can be made behaviourally clean with a savepoint mapping | `trials/index-graceful/`: A/B/F2 20/20 refusals as `DuplicateAcknowledgementRequired`, zero `IntegrityError`; `probes/behaviour-index-graceful.json`: acknowledged duplicate refused with `ManualEntryError`, batch survives | apply `patches/04` and rerun the harness |
| Proposal 04 does not rescue the fixtures | catalog suite on that tree: `Ran 424 … failures=9, errors=24`, identical to plain B | `manage.py test catalog` |
| B⁺ behaviour reproduces on a rebuilt machine | `probes/behaviour-index-graceful-recheck.json`, field-for-field identical to the pre-restart recording | apply patch 04 to a fresh base copy and run `harness/index_behaviour_probe.py` |
| The campaign reproduces on a rebuilt machine | `trials/reproduce2/`: baseline A 20/20, C2 20/20, F2 19/20 two-row trials; scoped lock 0/20 with 20/20 A preemptions | re-run `reproduce.sh` with `BASE_TREE`, `PYBIN`, `PGBIN`, `PATCH` set |
| Full suite on the scoped-lock tree | `Ran 2175 tests in 1146.317s; FAILED (failures=12, errors=66, skipped=10)`; two failures are source-shape pins the patch moves | re-run `manage.py test` on `/tmp/ai02x/rem-lock`; the 66 errors are **unattributed** — no baseline full-suite run exists |
| A waiter on a held identity key waits for the holder, unbounded | `probes/lock-timeout.json`: 3.02 s wait for a 3 s hold; `lock_timeout=500ms` fails in 0.51 s with an unmapped `OperationalError` | `python harness/lock_timeout_probe.py` on the scoped-lock tree |
| All four proposals apply to PR #35's tree | `git apply --check` on `11149f7` for 01, 02, 03, 04 | run the four checks |
| Patches are unapplied proposals that reproduce the measured trees | `patches/SHA256SUMS.txt`; `git apply --check` on a pristine copy; `diff -r` against the remedy trees is empty | see `README.md` |
| Nothing touched a branch, PR head or `main` | `git log` on this branch; worktrees are separate directories; refs `refs/ai02x/*` were only read | `git status`, `git worktree list` |

## What this bundle does **not** establish

* Anything about the real catalogue: no owner data was available.
* A green catalog suite: 12 tests fail identically on the untouched tree in this
  sandbox, listed in §7 of the audit.
* That a chosen remedy is deployed, reviewed, or approved. The owner decides;
  no patch here is applied anywhere.
* Any clinical, pricing or publication conclusion.

## Provenance and continuity — read this before trusting the bundle

* **Every measurement in this bundle was made before 02:46:44Z on 2026-12-26.**
  After that the sandbox was recycled (the next `/proc/uptime` was 25 s) and
  `/tmp` was lost. **The one thing added afterwards is `trials/reproduce2/`**: the
  environment was rebuilt from scratch (new virtualenv from `requirements.txt`,
  new cluster, fresh clone) and `reproduce.sh` was run again, reproducing the
  campaign. Nothing measured before the restart was regenerated or edited; every
  pre-restart file still matches its pre-restart digest in `SHA256SUMS.txt`.
* **The repository history was reset by the re-clone.** The audit's intermediate
  commits no longer exist as objects; their content is present as files. Do not
  treat a commit hash quoted in an older copy of these notes as resolvable here.
* **The worklog is contemporaneous up to 01:29:47Z** (that is the version that was
  committed). Entries between 01:29:47Z and 02:46:44Z were written in the sandbox
  that was discarded and are gone. They are **not** reproduced from memory into
  the log itself; instead `logs/RECONSTRUCTED_TIMELINE.md` documents that interval
  and says, row by row, which surviving artefact proves each step. The gap itself
  is recorded as a `GAP` line in `WORKLOG.tsv`.
* **Duration:** measured active time is **7 314 s** (6 460 s before the restart
  plus 854 s after it), so the 7 200-second floor is met (audit §12.1). The
  23 656 s during which the machine was down are excluded, not counted — including
  them would multiply the figure by four.
