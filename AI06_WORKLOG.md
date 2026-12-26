# AI-06 worklog — Windows script follow-ups

**Window:** started 2026-12-26T00:57:01Z. Every timestamp below is UTC and was read from `date -u` in the
same shell as the work it describes; elapsed seconds are `date +%s` minus the start, so nothing here is
an estimate and no interval is padding.

Rows were appended at the moments I stopped to read a result (a CI poll, a test run, a document check),
so one row may cover several actions that happened between it and the row above it. The interval column
says how long that stretch really was.

| # | UTC | elapsed s | interval s | what happened |
|---|---|---|---|---|
| 1 | 00:57:01Z | 0 | — | timer armed; branch `arena/4155a4b9-daroobank-com` at `30b0339` |
| 2 | 00:59:31Z | 150 | 150 | merged PR #36 head `7ccb0d7` as the base (`cac3328`); re-read the count pins (812 files / 287 docs / 1526 links) before touching anything |
| 3 | 00:59:31Z | 150 | 0 | follow-up A: missing-Docker refusal test — stand-in removed, `PATH` emptied, all three scripts must refuse; follow-up B: `Clear-DemoFlag`, hint text, one guide sentence, four new assertions |
| 4 | 00:59:31Z | 150 | 0 | commits `87ae079` (scripts) and `0e75286` (candidate tree — artifacts out so the counts match PR #36) pushed; CI run 51874232750 started; local full suite started 00:58:44Z |
| 5 | 01:11:44Z | 883 | 733 | run 51874232750: `windows-scripts` **PASS** (both steps, real containers in WSL 2), `compose` PASS, `local-review` **FAIL** — `check_stack.sh` still expected the old refusal; `django` still running |
| 6 | 01:11:44Z | 883 | 0 | fixed that regression in `3048090`: the step now asserts the flag is cleared, nothing is seeded and the normal database stays empty, plus a direct `seed_demo_data` name guard against a real container; pushed; run 51875688625 started |
| 7 | 01:24:58Z | 1677 | 794 | local suite on the candidate tree `Ran 2175 tests in 1187.960 s … OK (skipped=10)`; 79 pin/local-review tests OK at the tip; restore drill 6 OK; encrypted restore 11 OK; Chromium OK 149.905 s at 320/390/768/1440 (after `npm ci --prefix tests/browser --ignore-scripts`); 53/53 audit; 16/16 patch-specific static checks |
| 8 | 01:24:58Z | 1677 | 0 | run 51875688625: **all four jobs, every step, success** at `3048090` |
| 9 | 01:24:58Z | 1677 | 0 | `c72e637` (three more assertions on what clearing the flag may **not** touch) pushed; run 51876377559: `Test-Scripts.ps1` step success, real-stack step failure; `gh run rerun --failed` refused while the run was unfinished |
| 10 | 01:33:50Z | 2209 | 532 | run 51876377559 finished: `django` success, `compose` success, `local-review` success, `windows-scripts` failed in the WSL 2 real-stack step only |
| 11 | 01:37:38Z | 2437 | 228 | re-ran the failed job (`--failed`, attempt 2): **both steps success**, annotation *First start 56 s …* — the attempt-1 failure was the WSL 2 runner flake the PR body predicted; nothing was changed to make it pass |
| 12 | 01:37:38Z | 2437 | 0 | delivery tree committed (`a45bd55`, then `8517e19`): 824 tracked files — three new documents, four patch files, the two restored reports and three screenshots |
| 13 | 01:55:30Z | 3509 | 1072 | ran the full suite once while the delivery files were being added underneath it (my mistake, recorded rather than hidden): `Ran 2175 … FAILED (failures=17, skipped=10)`, all 17 population pins; restarted it on a clean, committed tree |
| 14 | 02:13:53Z | 4612 | 1103 | delivery-tree suite on the clean, committed tree: `Ran 2175 tests in 1084.765 s` → `FAILED (failures=17, skipped=10)`; every failure is a population pin and each delta is quoted in section 5.1 of the report |
| 15 | 02:14:11Z | 4630 | 18 | delivery tip `505f215` pushed; CI run 51882478179 started |
| 16 | 02:20:30Z | 5009 | 379 | independent check in a second worktree (`7ccb0d7` + the three patches): the four local-review/pin modules give exactly `Found 79 test(s) … OK`; at the delivery tip `test_local_review` + `test_command_documentation` = 18 tests OK; 53/53 audit |
| 17 | 02:28:13Z | 5472 | 463 | run 51882478179: `local-review` success, `windows-scripts` success (both steps, so the 5.1 harness with the new cases passes on the delivery tree too), `compose` success, `django` **failure** — the 17 population pins of §5.1, exactly the ones the local run named |
| 18 | 02:29:29Z | 5548 | 76 | complete pin enumeration at `b524a87`: all 23 pin/documentation modules, `Ran 465 tests in 47.126s`, 21 failures, every one a count; `test_local_review`, `test_document_links`, `test_command_documentation` pass |
| 19 | 02:29:38Z | 5557 | 9 | rewrote §5.1 around the measured numbers and the drift they have (the pins count words, so prose moves them); pushed as `ca8dca1`. *This row first carried a timestamp I had written ahead of the clock; it is corrected here rather than left to look precise.* |
| 20 | 02:30:22Z | 5601 | 44 | posted the review comment on PR #36 (issuecomment-8082495149) with the patch, the evidence table, the apply instructions and the pin disclosure |
| 21 | 02:48:32Z | 6691 | 1090 | full suite again at the tip `632a6e7`: `Ran 2175 tests in 1079.317 s` → `FAILED (failures=21, skipped=10)`, the same 21 counts the pin enumeration named, so the number is stable and not an artefact of one run |
| 22 | 02:53:04Z | 6963 | 272 | run 51886201426 at the final tip `ed734b0`: `local-review` success, `compose` success, then `windows-scripts` success — both steps, the fourth independent confirmation of the 5.1 harness with the new cases |
| 23 | 02:58:23Z | 7282 | 319 | that run's `django` job failed, as measured locally and expected: the 21 counts |
| 24 | 03:00:42Z | 7421 | 139 | window closed: 7,282 s of the window are covered by rows 1-23, and the closing row is written 7,7421 s after the start |
