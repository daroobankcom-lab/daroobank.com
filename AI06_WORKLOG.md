# AI-06 worklog — PowerShell follow-ups and Windows coverage (append-only)

Timer start: 2026-12-26T00:57:01Z (monotonic seconds via `date +%s`)

| # | UTC | elapsed s | activity |
|---|---|---|---|
| 1 | 00:57:01Z | 0 | session start, timer armed |
| 2 | 00:59:31Z | 150 | merged PR 36 (7ccb0d7) into the review branch as base; inspected the count pins (812 files / 287 docs / 1526 links) |
| 3 | 00:59:31Z | 150 | patch B: Clear-DemoFlag in Start-DarooBank.ps1 (+ hint text), guide sentence, four new assertions in Test-Scripts.ps1 |
| 4 | 00:59:31Z | 150 | patch A: missing-Docker refusal test (stand-in removed, PATH emptied) + full start/stop from a copied checkout under a space+Persian folder |
| 5 | 00:59:31Z | 150 | candidate commits cac3328, 87ae079, 0e75286 pushed; CI run 51874232750 started; local synthetic suite started 00:58:44Z |
| 6 | 01:11:44Z | 883 | run 51874232750 at 0e75286: windows-scripts PASS (both steps; Test-Scripts.ps1 with the new cases, real containers in WSL 2), compose PASS, local-review FAIL (check_stack.sh still expected the old refusal), django running |
| 7 | 01:11:44Z | 883 | fixed check_stack.sh for the cleared flag (+ direct seed-command guard) in commit 3048090, pushed; run 51875688625 started |
| 8 | 01:24:58Z | 1677 | local synthetic suite on the candidate tree: Ran 2175 tests in 1187.960 s, OK (skipped=10) |
| 9 | 01:24:58Z | 1677 | 79 pin/local-review tests OK at the final tip; 53/53 audit; 16/16 patch-specific static checks |
| 10 | 01:24:58Z | 1677 | restore drill 6 OK; encrypted restore 11 OK; Chromium 1 OK (149.9 s, 320/390/768/1440) after installing the browser harness in this checkout |
| 11 | 01:24:58Z | 1677 | run 51876377559 (c72e637): Test-Scripts.ps1 step success, real-stack step failure (WSL 2 leg); rerun refused while the run is unfinished |
| 12 | 01:33:50Z | 2209 | run 51876377559 finished: django success (2175 tests on CI), local-review success, compose success, windows-scripts failure in the WSL 2 real-stack step only |
| 13 | 01:33:50Z | 2209 | reran the failed windows-scripts job of 51876377559 to test whether it is the documented WSL 2 flake |
