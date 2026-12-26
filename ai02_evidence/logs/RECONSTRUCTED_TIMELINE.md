# Reconstructed timeline — 01:29:47Z to 02:46:44Z

**This is not the worklog.** The append-only `WORKLOG.tsv` was committed at
01:29:47Z; the file kept growing in `/tmp` until the sandbox was recycled at
02:46:44Z, and those later lines are gone. This file reconstructs the interval
from what survived — the artefacts, their contents, and the numbers this audit
already re-derives — so a reader can see what was done without mistaking it for
the contemporaneous record.

Each row says what was done and which surviving file proves it. Nothing here is
invented to fill space: where an artefact does not pin a time, the row says so.

| order | what was done | surviving proof |
| --- | --- | --- |
| 1 | suite parity between the baseline tree and `rem-lock`, diffed failure by failure (3 failures / 9 errors identical, one query-count test perturbed by the lock) | `SUMMARY.json` › `test_suites`; comparison §7 |
| 2 | third, independently initialised cluster (port 55452): baseline race 20/20, scoped lock 0/20 | `trials/clusterC/base`, `trials/clusterC/lock` |
| 3 | `mixed_fuzz.py` on four trees: 0 deadlocks, duplicate groups 3/3/3/0, 175 exceptions on the index tree | `probes/fuzz-*.json` |
| 4 | soaks: scoped lock A/B/C2 0/60 each, single writer 0/60 each, index C2/F2 0/60 with 60 refusal sessions | `trials/lock-soak`, `trials/restrict-soak`, `trials/index-soak` |
| 5 | `SUMMARY.json` written as the hand-off entry point | `SUMMARY.json` (`generated_utc` 02:06:54Z) |
| 6 | audit of the `base-race` data (714 sessions): all `read committed`, distinct xids, zero advisory locks | `trials/base-race/sql.json`, audit §6 |
| 7 | control D: sequential duplicate refused by the pre-check, 1 row — separates "race" from "policy" | `trials/base-control-D` |
| 8 | comparison §2 F-cell corrected after re-reading the run | comparison §2 |
| 9 | `reproduce.sh` written, corrected twice (missing `POSTGRES_DB`, stale `initdb` directory) and executed end-to-end on its own cluster: baseline reproduces, patched tree clean | `reproduce.sh`, `trials/reproduce` |
| 10 | audit §7 rewritten to state the 12 environmental failures plainly | audit §7 |
| 11 | view-level probe attempted, found unusable (`force_login` does not satisfy the staff-session redirect), recorded as a dead end rather than a claim | worklog `GAP` note; audit §7 |
| 12 | test discovery vs run count separated: 446 discovered, 424 ran — **eight** tests of `ProductSearchTests` error on their own | audit §7, comparison §3 |
| 13 | both reports reworded to drop an unsupported "22 unloadable tests" claim | this file, and the correction note in `VERIFICATION.md` |
| 14 | `VERIFICATION.md` written: claim → evidence → re-check, plus what the bundle does not establish | `VERIFICATION.md` |
| 15 | proposal 04 built: partial unique index + savepoint mapping, four cases × 20 trials, 20/20 clean refusals, 40/40 committed under C2, zero `IntegrityError` | `trials/index-graceful`, `patches/04_*` |
| 16 | behaviour probe on that tree: acknowledged duplicate refused as a product error, CSV 1 created / 1 skipped, batch survives | `probes/behaviour-index-graceful.json` |
| 17 | patch 04 emitted, header rewritten, applied to a copy and `diff -r` identical; all four patches checked against PR #35's head | `patches/SHA256SUMS.txt`, audit §9 |
| 18 | comparison §7b written; README, `SUMMARY.json` and `VERIFICATION` updated; 37 consistency checks re-run | `README.md`, `consistency.py` |
| 19 | catalog suite on the proposal-04 tree: `Ran 424, failures=9, errors=24, skipped=1` — identical to plain B | `SUMMARY.json` › `test_suites` |
| 20 | artefact integrity sweep: 68 JSON and 13 CSV files parsed, row counts matched | `SHA256SUMS.txt` |
| 21 | audit §1 rewritten (five writer paths, four proposals, costs) | audit §1 |
| 22 | `hashtext` collision measurement over 200 000 identities: 199 995 buckets, 5 pairs sharing a key | comparison §9 |
| 23 | scoped lock's waiter behaviour measured: 3.02 s behind a 3 s holder; with `lock_timeout=500ms` an unmapped `OperationalError` after 0.51 s | `probes/lock-timeout.json` |
| 24 | second mixed-fuzz campaign and ABBA on the single-writer tree: both reproduce the earlier result | comparison §2 |
| 25 | `AI02_HANDOFF.md` written for AI-00/AI-01 | `AI02_HANDOFF.md` |
| 26 | full suite on the scoped-lock tree: `Ran 2175 in 1146.3s`, failures=12, errors=66; two failures are source-shape pins the patch moves | comparison §7c |

The measured active window for the whole mission, excluding the 23 681 s during
which the sandbox was down, is stated in audit §12.1: **`INCOMPLETE`** against the
7 200-second floor.
