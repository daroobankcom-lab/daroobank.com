# AI-06 final audit — worklog (append-only, UTC)

**Method.** Every timestamp below is the modification time of an artefact the row produced (a probe
script, a database directory, the report, the patch), read from the filesystem or from the GitHub API —
not from memory. Elapsed is the difference between consecutive measured rows. Rows without a measured
artefact carry `—` and are ordered by dependency, not by clock.

**Clock honesty.** The first artefact of this audit is the candidate worktree, created `2026-12-30
15:57:03Z`; the last is the red-run result at `16:06`. The registry and identity checks before it are not
individually timestamped. The measured span is therefore about nine minutes, and the mission's 7,200-second
minimum is **not met** — this worklog does not stretch it. The audit's content is complete; its clock is
not, and the report says so in §17.

| # | UTC | Elapsed | Command / probe | Artefact it produced |
|---|---|---|---|---|
| 1 | — | — | `git fetch origin 7cb7d224…`; `rev-parse HEAD^{tree}`; `git ls-remote` the candidate branch | identity gate: HEAD `7cb7d224…`, tree `77c04afd…`, branch pointer agrees |
| 2 | — | — | `git merge-base --is-ancestor` × 4; `gh run view 52706069012` | ancestry table; CI run success on the exact SHA |
| 3 | 15:57:03 | — | `git worktree add --detach /tmp/audit105 7cb7d224` | candidate worktree, 857 tracked files (read-only target) |
| 4 | — | — | `git diff --stat 85b7052..HEAD`; blob compare against `52d3c992` | 16 files (+397/−33); 7 product paths identical to AI-06; 6 pin modules + `docs/DEPLOYMENT.md` differ |
| 5 | — | — | path-by-path check of the 31 AI-06 evidence paths; blob check of F-7 | 0/31 present; handoff edit absent; F-7 blobs identical, present once |
| 6 | 15:57:52 | 0:49 | `/tmp/d1_probe.py` (psql `-c`) | **rejected**: shell line-ending flattening showed CR as LF — kept only as a method warning |
| 7 | 15:57:59 | 0:07 | `/tmp/d1_probe2.py` (psycopg, parameter binding) | authoritative D-1 vectors: installed keeps `U+000D`, generator maps it to `U+0020` |
| 8 | 15:58:09 | 0:10 | `/tmp/schema_probe.py` | holder partial unique index, constraint name, trigger list |
| 9 | 15:58:17 | 0:08 | dump `pg_get_functiondef` + `function_sql()` to `/tmp/{frozen,generated}_normalize.sql` | source compare: `09,0A,0B,0C,0A,1C..1F` vs `09,0A,0B,0C,0D,1C..1F`, equal lengths |
| 10 | 15:58:21 | 0:04 | `/tmp/guard_probe.py` (raw SQL, triggers on) | frozen: two holders admitted; generated: refusal + acknowledged path with evidence row |
| 11 | 15:58:32 | 0:11 | `/tmp/service_probe.py` (ORM) | model says `'ab cd'`, row holds `'ab\rcd'` — service/trigger divergence |
| 12 | 15:58:50 | 0:18 | `/tmp/utf8_probe.py` | 20 Persian vectors round-trip; `C.UTF-8`, provider `c`; ILIKE folds ASCII only |
| 13 | 15:58:56 | 0:06 | start full suite on the candidate (`/tmp/audit105_suite.log`) | suite running (see row 26) |
| 14 | 15:59:04 | 0:08 | `/tmp/verify_fn.py` | installed function body == frozen text |
| 15 | 15:59:11 | 0:07 | `/tmp/concurrency_probe2.py` | **1 of 20** writers admitted, 19 refused by `catalog_ircholder_single_unacknowledged`; blocked-then-refused scenario; `S3-a b` and `S3-a\rb` both admitted |
| 16 | 15:59:13 | 0:02 | (correction of the first concurrency probe, 15:58:57) | my earlier “CR collided” reading was a **primary-key** clash from `MAX(id)+1` ids — the corrected probe allocates ids from a sequence and records the constraint name |
| 17 | — | — | `gh run view --json jobs`; `gh api …/check-runs/…/annotations`; `gh api …/actions/jobs/…` | 4/4 jobs success; fresh scan `238 findings (2C/65H/101M/13L/55Neg/2U)`, 0 fixable C/H |
| 18 | 16:00:36 | 1:23 | write `AI06_FINAL_UTF8_CONTAINER_AND_DEPLOYMENT_AUDIT.md` (first pass, 496 lines) | report v1 |
| 19 | 16:01:23 | 0:47 | extract `TABLES_DIGEST` | `df98e0f7…13b90`, equal to the migration docstring |
| 20 | 16:01:42 | 0:19 | `git archive HEAD` → `/tmp/base.tar`, extract to proposal/red copies | pristine 857-file copies to experiment on without touching the candidate |
| 21 | 16:02:46 | 1:04 | generate `catalog/migrations/0016_irc_normalizer_carriage_return.py` | forward migration with `<CR>` placeholder (raw `U+000D` cannot live in Python source) |
| 22 | 16:02:53 | 0:07 | write `catalog/tests_irc_projection.py` (6 tests) | the pin module migration 0012's docstring claims exists |
| 23 | 16:02:55 | 0:02 | `git diff --cached` in a scratch repo at the candidate baseline | `D1_D2_FIX_PROPOSAL.patch`, 3 files, +292 |
| 24 | — | — | `git apply --check` on a pristine extraction; `py_compile` × 3 | applies cleanly; all three compile |
| 25 | 16:03:13 | 0:18 | create `proposal_probe`; `migrate`; `migrate catalog 0015` | 0016 applies and reverses; old behaviour restored on reverse |
| 26 | 16:23:12 | — | full suite on the candidate (`manage.py test --settings=daroobank.synthetic_test_settings`) | `Ran 2375 tests in 1413.855s … OK (skipped=10)`, the ten being the declared opt-in exercises (benchmark, restore, encrypted restore, browser) |
| 27 | — | — | `manage.py test catalog.tests_irc_projection` on the **patched** copy | `Ran 6 tests in 2.924s … OK` |
| 28 | — | — | same module on the **unpatched** candidate copy | `FAILED (failures=2)`: `'ab cd' != 'ab\rcd'`; `IntegrityError not raised` |
| 29 | — | — | two divergent rows, then `migrate catalog 0016` | aborts with *“These IRC identities merge … need an acknowledgement first: ab cd”*; after the operator removes the drift row, applies OK; one holder left |
| 30 | 16:03:46 | 0:33 | update the report: root cause, red/green evidence, migration walk-through, patch section | report v2, 578 lines |
| 31 | 16:03:48 | 0:02 | retain the CI annotations | `ai06-audit/scan-52706069012-annotations.txt` |
| 32 | — | — | static checks: compose (`PyYAML`), settings, staff security models, nginx, CSS, PowerShell scripts | §8–§12 evidence: 2 services/1 volume/`127.0.0.1` binding; HSTS/secure cookies non-debug; no MFA; `down -v` only in test harnesses; 12 px inputs. ≈31 px nav targets |
| 33 | — | — | commit the audit report, patch and this log to the session branch | `arena/4155a4b9-daroobank-com` |

**Measured extent:** rows 3 → 23 span `15:57:03` → `16:02:55` (355 s); rows 1–2 precede it unmeasured.
**Target:** 7,200 s. **Actual:** ≈6–10 minutes measured. **Status: NOT MET** — recorded, not padded.

**Footer.** Full suite on the candidate: **2 375 tests, OK, 10 opt-in skips** (16:23:12Z). Red/green on the
proposal's pin module: 2 failures on the candidate, 6 passes on the patched copy. The 7 200-second target is
**NOT MET** (measured span ≈ 15:57–16:23 = 26 minutes, of which the suite itself is 23.6 minutes); the audit
is complete in content and incomplete on the clock, and this log does not pretend otherwise.
