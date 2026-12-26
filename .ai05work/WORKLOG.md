# AI-05 Extended Mission Worklog (UTC)
- Mission start: 2026-12-25T18:15:54Z
- Sandbox: Python 3.11.2, 2 cores, 3.8GiB RAM, 20G disk free.
- 18:17:19Z W3 env: venv Django 5.2.20 (PR34 reqs) OK; pgserver PG16.2 binaries; cluster recreated UTF8, socket /tmp/pgsock:55432. First tests pass.
- 18:17:19Z W1: re-verify trees in /tmp/wt (P1+P3 committed e3a9828, tree 70d37a01) and /tmp/wt-int (96016dd3).
- 18:20:08Z W9 pins: live schema 35 migs/38 tables/356 cols (pins said 34/355). Replay reproduced FAIL 35!=34 twice. Fixed pins in 7 files (backup/mfa/audit/migration plans + 3 docs) to measured 356/35; backup group 71 OK; opt-in replay 24 OK (restore_test_settings).
- 18:20:08Z W2 Patch5 reconstruction attempts.
- 18:20:41Z W13 drill: ai05drill populated (1 pkg/cand/obs/decision); rollback 0004 OK (rows survive, column dropped, data in column lost -> [] on re-forward); makemigrations --check clean both states; pg_dump/restore OK.
- 18:20:41Z W12 deepnest HTTP probe on Tree A: 4 tests OK (10k array, 5k dict, mixed shapes, bogus filter 400). Probe archived to .ai05work/, removed from tree.
- 19:24:19Z W14 Tree B full suite: 2253 tests, FAILED failures=77 skipped=10 (1280s). Resolves 76v77 -> 77. No pricing-suite failures (1 subtest hit is migration-chain census).
- 19:24:19Z W9 Tree B pins: live 37 migs/40 tables/377 cols. Corrected CURRENT_SCHEMA family 376/36 -> 377/37 + MIGRATION_MODULES 21->22 + docs. Backup replay passes; remaining group failures are integration census (docs 284v285 etc.), left for integration owner.
- 19:24:19Z W2 Patch5: original payload recovered+SHA verified; applies cleanly on 7ccb0d7 & cbbd360 variants; full original tree 9d0c38e3 NOT reproduced (5 attempts documented). Tree C reconstruction (cbbd360, ours-side, csrf theirs, staff_views+P5) = tree 364a0161, commit 7b3571d5 (local only).
2026-12-25T20:20:41Z mission finish; elapsed >=7200s verified
