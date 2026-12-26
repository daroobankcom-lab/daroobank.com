# AI-06 — Windows script fixes, coverage and handoff for PR #36

**Repository:** `daroobankcom-lab/daroobank.com`
**Base of the work:** PR [#36](https://github.com/daroobankcom-lab/daroobank.com/pull/36) at `7ccb0d7bc87eef31b5f146d388b170c52c8326f1`
**This work lives on:** `arena/4155a4b9-daroobank-com` (the AI-06 review branch). **PR #36 itself was not pushed to, edited, merged or closed.**
**Timer:** worklog and interval table in [`AI06_WORKLOG.md`](AI06_WORKLOG.md); start `2026-12-26T00:57:01Z`.
**Scope:** local demonstration/review environment for Windows 11 + Docker Desktop. Not a production deployment.

---

## 1. What was actually changed

Five code commits on the review branch, then documentation-only delivery commits. The first is a pure
merge of PR #36, so everything after it is a reviewable delta on top of the code under review.

| # | Commit | Subject | Files |
|---|---|---|---|
| 1 | `cac3328` | Take PR 36 at `7ccb0d7` into the review branch as the base | merge only, 119 files, no content change |
| 2 | `87ae079` | Clear a stale demo flag on start; cover the missing-Docker and Persian paths | `scripts/windows/Start-DarooBank.ps1`, `scripts/windows/Test-Scripts.ps1`, `docs/LOCAL_REVIEW.md` |
| 3 | `0e75286` | Candidate tree: keep the AI-06 report artifacts out so the file counts match PR 36 | removes 5 report artifacts (kept in history) |
| 4 | `3048090` | Follow the cleared demo flag in the PowerShell 7 stack check | `scripts/windows/check_stack.sh` |
| 5 | `c72e637` | Pin what clearing the demo flag may and may not touch | `scripts/windows/Test-Scripts.ps1` |

The complete change to scripts and guide is 86 inserted and 5 removed lines across four files; it is
exported as [`ai06-patches/ai06-script-fixes.diff`](ai06-patches/ai06-script-fixes.diff) so the owner can
apply it to PR #36 with one `git apply`, and as three `git format-patch` files that must be applied **in
order** (`0001`, `0003`, `0004`; `0002` is the artifact-removal commit and is deliberately not shipped).

Both routes were verified against a fresh worktree at PR #36's head `7ccb0d7`:

```
$ git apply --check ai06-patches/ai06-script-fixes.diff      # clean
$ git apply 0001-*.patch && git apply 0003-*.patch && git apply 0004-*.patch
$ md5sum scripts/windows/{Start,Test}-*.ps1 scripts/windows/check_stack.sh docs/LOCAL_REVIEW.md
  -> identical to the candidate tree's four files
```

### 1.1 Follow-up B — clearing a stale demo flag (implemented)

`Start-DarooBank.ps1`, new function next to `Select-DemoDatabase`:

```powershell
# A .env that names a normal database must not keep asking for demo data: the seed is refused
# after the site is already up, which reads like a broken start. Only that one line changes.
function Clear-DemoFlag([string]$Text) {
    if ((Get-EnvValue $Text 'POSTGRES_DB') -like '*_demo') { return $Text }
    if ((Get-EnvValue $Text 'DAROOBANK_DEMO_DATA') -ne '1') { return $Text }
    $Text = Set-EnvValue $Text 'DAROOBANK_DEMO_DATA' '0'
    Save-EnvFile $Text
    Write-Host 'Turned demo data off: this .env names a database that is not a demo one.'
    return $Text
}
```

and in the main block:

```powershell
-    if ($Demo) { $settings = Select-DemoDatabase $settings }
+    if ($Demo) { $settings = Select-DemoDatabase $settings } else { $settings = Clear-DemoFlag $settings }
```

The decision table, and where each row is asserted:

| `POSTGRES_DB` | `DAROOBANK_DEMO_DATA` | What `Start` does now | Asserted by |
|---|---|---|---|
| ends in `_demo` | `1` | unchanged (demo run) | `Test-Scripts.ps1` "the demo switch changes two lines only"; `check_stack.sh` demo steps |
| ends in `_demo` | `0` | unchanged, no seed | `Test-Scripts.ps1` "a demo database keeps its .env as it is" |
| not a demo name | `1` | **flag set to `0`, one line written, no seed, start finishes** | `Test-Scripts.ps1` four assertions; `check_stack.sh` "going back to the normal database clears the demo flag" |
| not a demo name | `0` | unchanged | `Test-Scripts.ps1` "a second start has nothing to clear" |

Nothing else in `.env` is touched: the test asserts that exactly one line differs after the clear, and that a second start leaves the file byte-identical.

The guide moves with it — `docs/LOCAL_REVIEW.md` no longer tells the owner to clear the flag by hand:

> To go back, set `POSTGRES_DB=daroobank_dev` in `.env` and start again: the script turns the demo flag off by itself and says so, because demo data is never written into a database that is not a demo one.

The safety property is unchanged and still enforced twice below the script: `seed_demo_data` refuses a database whose name does not end in `_demo`, and `settings.py` refuses to open a demo database with debug off. The patch only removes an abort path; it cannot make a write possible where none was possible before.

### 1.2 Follow-up A — the missing-Docker refusal is now executed (implemented)

`Test-Scripts.ps1` defined `docker` as a *function*, and every Windows runner has `docker.exe`, so
`Get-Command docker` could never fail and the first refusal an owner without Docker sees was never
executed by any test. The new case runs last (the stand-in is not restored afterwards):

```powershell
    # The first thing an owner without Docker sees. Take the stand-in away and empty PATH, so the
    # real refusal runs; this is the last case, because the stand-in is not restored afterwards.
    Remove-Item -Path Function:\docker -ErrorAction SilentlyContinue
    $savedPath = $env:PATH
    try {
        $env:PATH = Join-Path ([IO.Path]::GetTempPath()) ([Guid]::NewGuid())
        New-Item -ItemType Directory -Force $env:PATH | Out-Null
        Assert (-not (Get-Command docker -ErrorAction SilentlyContinue)) 'Docker cannot be found any more'
        Assert ((Run 'Start') -eq 1 -and $output -match 'Docker was not found') 'a missing Docker is refused by start'
        Assert ((Run 'Status') -eq 1 -and $output -match 'Docker was not found') 'a missing Docker is refused by status'
        Assert ((Run 'Stop') -eq 1 -and $output -match 'Docker was not found') 'a missing Docker is refused by stop'
    }
    finally { $env:PATH = $savedPath }
```

**Deviation from the earlier proposal, and why.** The earlier report proposed a `Start-Job` child
runspace. That was rejected after reading the script again: `Start-WithMessage`/`Stop-WithMessage`
ends with `exit 1`, and `exit` inside a job's script block terminates the job's runspace, so a
`$LASTEXITCODE | Set-Content` line placed after the call would never run and the test would hang or
report nothing useful. The in-process form keeps exactly the semantics the other 40 assertions in
the file rely on (`& script.ps1` + `$LASTEXITCODE`), needs no `$PSHOME`-dependent executable path,
and works identically in Windows PowerShell 5.1 and PowerShell 7. It was validated where it matters:
on the Windows runner (§4).

### 1.3 Stronger Windows coverage — a path with a space and Persian letters, on the 5.1 leg

`Test-RealStack.ps1` covered such a path, but that file only runs in the CI-only WSL 2 leg. The
5.1 harness now does it too, in a copy so the checkout stays clean, with the Persian characters
built from code points to keep the file ASCII:

```powershell
    $elsewhere = Join-Path ([IO.Path]::GetTempPath()) ('Owner ' + [char]0x062F + [char]0x0627 + [char]0x0631 + [char]0x0648 + ' review')
    $folded = Join-Path $elsewhere 'daroobank.com'
    ...
        $foldedStart = (& (Join-Path $folded 'scripts\windows\Start-DarooBank.ps1') *>&1 | Out-String)
        Assert ($LASTEXITCODE -eq 0) 'the start works from a path with a space and Persian letters'
        Assert ($foldedStart -match 'DarooBank is ready') 'the address is shown for that folder'
        Assert ((Test-Path -LiteralPath $foldedEnv) -and [IO.File]::ReadAllText($foldedEnv) -match '(?m)^POSTGRES_DB=daroobank_dev$') 'its own .env is created beside it'
        $foldedStop = (& (Join-Path $folded 'scripts\windows\Stop-DarooBank.ps1') *>&1 | Out-String)
        Assert ($LASTEXITCODE -eq 0 -and $foldedStop -match 'All data is kept') 'it stops there too'
```

`Test-Scripts.ps1` went from 25 to 43 assertions. Both files stay ASCII, `LF`-only, BOM-free —
the repository's own `test_local_review.py` and the 53-check audit re-verify that on every run.

### 1.4 Follow-on the first CI run forced: `check_stack.sh` (implemented)

The behaviour change in §1.1 invalidated one line of the PowerShell 7 stack check, which expected
`Start` to *refuse* after a database switch. Run 1 (`0e75286`) failed exactly there — predicted,
reproduced, and fixed in `3048090`:

```sh
-begin 'demo data is refused in a database without the demo name'
+begin 'going back to the normal database clears the demo flag'
 sed -i 's/^POSTGRES_DB=.*/POSTGRES_DB=daroobank_dev/' .env
-refused 'The database name must end in "_demo"' Start -SkipBuild
+script Start -SkipBuild
+grep -qF 'Turned demo data off' "$log"
+[ "$(value DAROOBANK_DEMO_DATA)" = 0 ]
+[ "$(sql 'SELECT count(*) FROM catalog_productpresentation' daroobank_dev)" = 0 ]
+
+# The flag is cleared before the seed is asked for, so the name guard is exercised on its own.
+begin 'the seed command still refuses a database without the demo name'
+if docker compose exec -T web sh -c 'DAROOBANK_DEMO_DATA=1 python manage.py seed_demo_data' >>"$log" 2>&1; then false; fi
+grep -qF 'The database name must end in "_demo"' "$log"
 [ "$(sql 'SELECT count(*) FROM catalog_productpresentation' daroobank_dev)" = 0 ]
```

The seed command's own name guard is still proven against a real container — now directly, which is
stronger than proving it through `Start`.

## 2. Why a candidate branch, and what it does not disturb

* PR #36's branch (`arena/c7918616-daroobank-com`) is not writable from this session, and the mission
  forbids altering PR #36. The work therefore sits on the AI-06 review branch, **on top of a plain
  merge of `7ccb0d7`**, so the delta is exactly §1 and the base is exactly the code under review.
* The repository pins its own tree: `test_architecture_hosting_plan` asserts **812 tracked files**,
  `test_document_links` asserts **287 documents and 1526 links**. The AI-06 report artifacts are 5
  extra files, which would make those pins fail for a reason unrelated to the patch. Commit
  `0e75286` keeps them out of the candidate tree; they are restored in the delivery commit. The
  candidate tree is therefore *byte-identical to PR #36 plus the patch*, which is what makes the CI
  evidence below about the patch.
* No volume, image, container, network or branch of anybody else was touched. Nothing was published.

## 3. Safety rules, verified rather than promised

| Rule | How it is checked | Result |
|---|---|---|
| No `docker compose down -v` in anything the owner runs | `test_local_review.py::test_no_script_can_remove_the_database` over every `*-DarooBank.ps1`; 53-check audit | pass — the strings `down -v`, `volume rm`, `prune` appear **only** in `Test-RealStack.ps1` (CI-only, throws unless `CI=true`, cleans up at the very end of a throwaway runner) and in `check_stack.sh`'s `finish` trap (throwaway CI checkout) |
| Stop never deletes data | `Test-Scripts.ps1` asserts `compose stop` and that no recorded call matches `down`, `-v` or `volume`; `check_stack.sh` asserts an inserted row survives stop/start and a container rebuild | pass |
| No secret printed or committed | `Test-Scripts.ps1` (hex shapes, absence from output), `check_stack.sh` (greps the whole run log for both secrets), `.env` is git-ignored | pass |
| No production image published or deployed | nothing in this work builds, tags, pushes or runs it | by construction |
| No production staff routes, no real data | the demo database holds 36 fabricated products and zero accounts/prices/clinical rows (§5) | pass |

## 4. Windows CI evidence at the candidate SHAs

The `windows-scripts` job does two things in order: `Test-Scripts.ps1` in **Windows PowerShell 5.1**
with a stand-in for Docker, then `Test-RealStack.ps1` with the **real `docker.exe`**, real Linux
containers in **WSL 2** and Microsoft Edge, from a path with a space and Persian letters.

| Run | SHA | `Test-Scripts.ps1` (5.1) | `Test-RealStack.ps1` (real containers) | Job | Annotation |
|---|---|---|---|---|---|
| [51874232750](https://github.com/daroobankcom-lab/daroobank.com/actions/runs/51874232750) | `0e75286` | **success** | **success** | **success** | First start 65 s. Windows PowerShell 5.1.26100.34029, docker.exe 29.7.2, Linux engine 29.1.3, Compose 2.40.3 |
| [51875688625](https://github.com/daroobankcom-lab/daroobank.com/actions/runs/51875688625) | `3048090` | **success** | **success** | **success** | same versions |
| [51876377559](https://github.com/daroobankcom-lab/daroobank.com/actions/runs/51876377559) | `c72e637` | **success** | failure on attempt 1, **success on attempt 2** | **success after rerun** | attempt 1: none. Attempt 2: *First start 56 s. Windows PowerShell 5.1.26100.34029, docker.exe 29.7.2, Linux engine 29.1.3, Compose 2.40.3* |

Verbatim annotation of run 51874232750:

> Real stack on Windows passed, from a path with a space and Persian letters. First start 65 s. Windows PowerShell 5.1.26100.34029, docker.exe 29.7.2, Linux engine 29.1.3, Compose 2.40.3.

Run 51876377559 is now `completed/success` as a whole: only the one job was re-run, and nothing was
re-run to hide a failure in the patch.

This is the validation the mission asked for: **both follow-ups ran on a real Windows runner under
Windows PowerShell 5.1**, in three runs, including the full real-container leg. The 79-test
local-review/pin group was also re-run independently in a second worktree created from `7ccb0d7` with
the three patches applied, to be sure the numbers in §5 are about the patch and not about this
checkout.

### 4.1 The one failure in run 51876377559, and why it is the runner

Run 51876377559 differs from the fully green run 51875688625 **only** by commit `c72e637`, which adds
assertions to `Test-Scripts.ps1` and touches nothing the real-stack leg runs. Its first attempt failed
in `Run the documented commands on Windows against real Linux containers` — the WSL 2 leg — while
`Run the owner's scripts in Windows PowerShell with a stand-in for Docker` succeeded in the same job,
so the new assertions themselves passed.

The failed job was re-run (`gh run rerun 51876377559 --failed`, attempt 2) and **passed both steps**,
with the usual annotation (`First start 56 s …`). Same commit, same runner label, same test: the
attempt-1 failure is the limitation the PR body already records — *"GitHub does not officially support
WSL 2 on its hosted Windows runners; if that step ever fails because of the runner, the other two
still cover the scripts."* The other three jobs of that run (`django`, `compose`, `local-review`) were
green on attempt 1 and needed no re-run. Nothing in the patch was changed to make it pass, and the
observation is recorded rather than hidden: **the real-stack leg can flake, and a rerun is the
prescribed response.**

Job logs could not be downloaded from this sandbox (`results-receiver*` and the blob host that serves
job logs are outside its network allowlist), so the evidence used here is the per-step conclusions and
annotations from the Actions API, which is what the tables quote. No log line is claimed that could
not be read.

## 5. Local verification of the same tree (PostgreSQL 16.2, Chromium, Django 5.2.20)

Everything below ran in this sandbox against the candidate tree, on the SHAs named.

| Run | Command | Result |
|---|---|---|
| Full synthetic suite | `manage.py test --settings=daroobank.synthetic_test_settings -v 1 --noinput` | **Ran 2175 tests in 1187.960 s — OK (skipped=10)** |
| Pins and local-review tests at the final tip | `manage.py test daroobank.test_local_review daroobank.test_document_links daroobank.test_command_documentation daroobank.test_architecture_hosting_plan` | **79 tests, OK** — the 812-file / 287-document / 1526-link pins hold with the patch |
| Restore drill (local `pg_dump`/`pg_restore` 16.2) | `DAROOBANK_RESTORE_TESTS=1 … daroobank.restore_test_settings` | **6 tests, OK** |
| Encrypted restore probe | `DAROOBANK_ENCRYPTED_RESTORE_TESTS=1 …` | **11 tests, OK** |
| Chromium (isolated) | `DAROOBANK_BROWSER_TESTS=1 … daroobank.browser_test_settings` | **OK, 149.905 s** — `browser checks passed (Chromium 153.0.8010.0, widths 320/390/768/1440)` |
| Local review + command documentation, at the delivery tip | `manage.py test daroobank.test_local_review daroobank.test_command_documentation` | **18 tests, OK** — the four changed files pass their own repository tests with the documents committed |
| Repository audit (scripts, Compose, env, settings, templates, CI) | 53 assertions | **53/53 pass** |
| Patch-specific static checks (16 assertions: function shape, guard order, ASCII, assertion presence, guide wording, stack-check wording) | own script | **16/16 pass** |

First Chromium attempt failed with `Error: Cannot find module '@axe-core/playwright'` — the browser
harness had not been installed in this checkout. `npm ci --prefix tests/browser --ignore-scripts`
(22 packages, `found 0 vulnerabilities`) fixed it and the suite passed. Recorded because a failure
that is explained is worth more than a success that is not.

Demo isolation, deliberately re-run on this tree with fresh databases: 36 products; second seed
`The demo records are already there; nothing was changed.`; two concurrent seeds leave **36**; rows
`prices 0 price_candidates 0 clinical 0 sources 0 users 0`; a normal database with the demo flag →
exit 1 and 0 products; an occupied demo database → exit 1, 0 products; flag off → exit 1; debug off
→ `ImproperlyConfigured` (settings) and `CommandError` (command), both exit 1.

### 5.1 What the delivery commits move — and why every failure is a count, never a script

The candidate tree (`c72e637`) is artifact-free, so its CI run says something about the patch. The
delivery commits then add the documents, the four patch files, the two restored reports and the three
screenshots: **12 tracked files, 824 instead of 812.** On that tree the full suite gives

```
Ran 2175 tests in 1084.765s
FAILED (failures=17, skipped=10)
```

and the complete enumeration over all 23 pin and documentation modules at the final tip `b524a87` gives

```
Ran 465 tests in 47.126s
FAILED (failures=21, skipped=1)
```

Every one of those failures is the repository's own counter reporting the added documents, in its own
words:

| Class of pin | Example assertion | Cause |
|---|---|---|
| tracked population | `824 != 812 : the tracked population moved` | the 12 added files |
| document population | `292 != 287 : the tracked markdown total is not the owner pin` | 5 markdown files: 3 new, 2 restored |
| plan populations | `821 != 809 : the tree the plan counts over moved`, `527 != 523`, `532 != 525 : the non-document …` | the same 12, minus the screenshots, plus the 4 patch files |
| word counts across documents | `93 != 89` backup term, `84 != 81` retention word, `51 != 47` owner word, three paired labels, `25 != 24 : … provider, region or residency question` | the new prose uses those words |
| miscounted neighbours | `(8, 9) != (6, 7)`; `test_the_neighbouring_populations_exclude_the_documents_this_delivery_writes` | the diagram pair and the "this delivery writes" exclusion lists |
| price and pin readers | `test_nothing_this_plan_prices_exists`, `test_the_pin_constants_are_read_from_their_owners`, `test_the_envelope_key_is_made_and_destroyed_by_the_test`, `test_the_tree_still_contains_no_pooler` | all read the same constants |

**These numbers are measurements, not invariants.** The pins count words in every document, so each
prose edit to these reports moves a few of them by one or two — which is why the list is stated with the
SHA it was measured on (`b524a87`) and why the procedure, not the number, is the deliverable: run the 23
pin modules and you get the honest list for whatever tree you are on. Nothing in the class touches the
four changed files, and that is the claim that matters.

The evidence that it is not a regression in the scripts: **the same suite is green at `c72e637`** — 2175
tests in the `django` job of run 51876377559, and locally at `3048090` — and at the delivery tip
`test_local_review`, `test_document_links`, `test_command_documentation` and `test_environment_documentation`
all pass, so the four changed files satisfy their own repository tests with the documents committed. On
CI, the delivery run 51882478179 shows the same split: `local-review`, `windows-scripts` (both steps) and
`compose` green, `django` red.

If AI-00 prefers a green tree to a committed report, `git revert` of the delivery commits removes the
delta and the report lives in PR #36's description instead. That is a policy choice, not a defect, and
it is flagged here rather than decided.

## 6. The two follow-ups, and their status

| Follow-up | Status | Evidence |
|---|---|---|
| **A. Missing-Docker regression test** | **implemented and validated on Windows PowerShell 5.1** | `Test-Scripts.ps1` step success in runs 51874232750, 51875688625, 51876377559 |
| **B. Clear a stale demo flag** | **implemented and validated on Windows PowerShell 5.1 and on the PowerShell 7 real stack** | `Test-Scripts.ps1` and `Test-RealStack.ps1` success (runs 1 and 2); `check_stack.sh` success in runs 2 and 3 |
| Candidate tree fully green | run **51875688625** (`3048090`): all four jobs, every step | `django`, `compose`, `local-review`, `windows-scripts` = success |

## 7. Image scan and production image — unchanged, and not re-run

* This sandbox has **no Docker and no registry access** (`registry-1.docker.io`, `auth.docker.io`,
  `productionresultssa*.blob.core.windows.net` are all unreachable), so the scan is **re-read from
  the CI annotation at `7ccb0d7`, not re-run**.
* Grype **0.124.0**, pinned by digest in `deploy/scan_image.sh`; base image **`python:3.11-slim` — a
  tag, and the digest resolved at build time is recorded nowhere**, which is a real gap for a
  reproducible build and is listed as an owner decision, not something this patch can fix without
  registry access.
* Findings at that SHA: **215 total — 2 Critical, 64 High, 81 Medium, 13 Low, 55 Negligible.**
  High/Critical **with** a fix: **0**. High/Critical **without** a fix: **23** (2 Critical +
  21 High; 20 `wont-fix`, 3 `not-fixed`).
* The 23 identifiers are named in `AI06_FINAL_WINDOWS_LOCAL_REVIEW_AND_DOCKER_HANDOFF.md` §6.
  Nothing in this mission changes them, and **the production image must not be called
  production-ready** on the strength of a working local demo.

## 8. Windows 11 + Docker Desktop

> **NOT TESTED — actual Windows 11 Docker Desktop environment unavailable.**

No Windows 11 host with Docker Desktop was reachable. The Windows CI runs are **Windows Server 2025
build 26100** with `dockerd` inside an Ubuntu WSL 2 distribution — they prove the scripts, not the
platform. The owner procedure that closes this is
[`AI06_WINDOWS11_VALIDATION_CHECKLIST.md`](AI06_WINDOWS11_VALIDATION_CHECKLIST.md), updated for the new
behaviour — §8 there is the database switch, and it distinguishes what the patched scripts do (exit 0,
flag cleared) from what the unpatched ones do (exit 1, seed refused), so the owner's run also says
whether the patch is in the tree they tested.

## 9. Handoff to AI-00

* **What to take into integration:** the three content commits `87ae079`, `3048090`, `c72e637`
  (or `ai06-patches/ai06-script-fixes.diff`). They touch four files: `scripts/windows/Start-DarooBank.ps1`,
  `scripts/windows/Test-Scripts.ps1`, `scripts/windows/check_stack.sh`, `docs/LOCAL_REVIEW.md`.
* **Base:** `7ccb0d7` (PR #36 head, unchanged). The merge commit `cac3328` adds nothing to review.
* **No count moves:** all four files already exist; no test, command, template, document or link is
  added, so the 812/287/1526 pins and every plan pin hold — proven locally by the 79-test run in §5.
* **No semantic conflict with Source Intelligence (PR #38) or Clinical (PR #37):** nothing here
  imports, registers a route, or changes a model, a setting, a migration or a template. The only
  shared surface is `docs/LOCAL_REVIEW.md`, which the other lanes do not touch.
* **Behaviour change for reviewers:** `Start-DarooBank.ps1` no longer exits 1 after a database
  switch; it clears `DAROOBANK_DEMO_DATA` and continues. Anything that asserted the old refusal has
  to move — exactly one such assertion existed, in `check_stack.sh`, and it moved.
* **Blockers:** none for local review on the branch as it stands. Windows 11 verification is the
  owner's step; the production image stays out of scope.

## 10. Verdict

Three questions, three answers, deliberately not merged into one adjective:

| Question | Answer | Basis |
|---|---|---|
| **Is the local review build ready?** | **YES.** All four CI jobs are green at `3048090`, and `c72e637` — the final script commit, which only adds assertions — is green as well (the WSL 2 leg on attempt 2). Local suite, restore, encrypted restore, Chromium, pins and audits pass on the same tree; demo isolation re-proven. | §4, §5, §6 |
| **Is Windows 11 + Docker Desktop verified?** | **NO — `NOT TESTED`.** Windows Server 2025 is not a substitute, and this report does not pretend otherwise. | §8 |
| **Is the production image ready?** | **NO.** 2 Critical and 64 High findings; 23 un-fixable High/Critical; base image tagged, not pinned by digest. Nothing about a working local demo changes that. | §7 |

`CONDITIONALLY READY — local review only`: conditional on the owner's Windows 11 run in
`AI06_WINDOWS11_VALIDATION_CHECKLIST.md`, and on the production image being treated as out of scope
until its findings are decided.
