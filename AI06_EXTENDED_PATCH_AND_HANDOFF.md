# AI-06 (extended) — transferring only the intended patch, and the handoff

**Repository:** `daroobankcom-lab/daroobank.com`
**PR #36 reviewed head (base):** `7ccb0d7bc87eef31b5f146d388b170c52c8326f1`
**AI-06 review branch:** `arena/4155a4b9-daroobank-com` (this session's only branch)
**Deliverable of this mission:** the four-file patch, applied to a clean worktree of the base, re-verified
from scratch — with the CI evidence, the count pins and every environment that could not be tested
named as such.

---

## 1. What was transferred, and what was deliberately not

The AI-06 review branch carries more than the fix: reports, a worklog, screenshots and patch exports.
None of that belongs in a delivery that must leave the repository's own counts untouched, so **only one
file was used**:

| Item | Value |
|---|---|
| Patch | `ai06-patches/ai06-script-fixes.diff` |
| Size | 10,394 bytes |
| SHA-256 | `4aec14bc47ebcd45840c78f1bde35e82e240040c31eee23056e80b0410eaea16` |
| Paths | exactly four, all intended (below) |
| Effect | 86 insertions, 5 deletions, no new or deleted files |
| Binary, mode, rename or symlink changes | **none** (`GIT binary patch`, `old mode`, `new mode`, `rename from`, `similarity`, `new file`, `deleted file`: 0 occurrences each) |

```
docs/LOCAL_REVIEW.md                  1 +-
scripts/windows/Start-DarooBank.ps1  13 ++-, 2 removed
scripts/windows/Test-Scripts.ps1     61 inserted
scripts/windows/check_stack.sh       11 ++-, 2 removed
```

Not transferred: `AI06_*.md`, `AI06_WORKLOG.md`, `ai06-evidence/*.png`, `ai06-patches/000*.patch`, and the
merge commit that brought PR #36 into the review branch. Those change the repository's pinned counts
(812 tracked files, 287 documents, 1526 links) for reasons that have nothing to do with the fix.

---

## 2. The clean base, the exact application, and the candidate tree

A disposable worktree was created from the base and nothing else:

```
$ git worktree add --detach /tmp/ai06b 7ccb0d7
HEAD is now at 7ccb0d7 Run the Windows stack check from a path with a space and Persian letters
$ git ls-files | wc -l          # 812
$ git ls-files '*.md' | wc -l   # 287
$ ls -d ai06-evidence AI06_*    # none: the tree holds no AI-06 artifacts
$ sha256sum ai06-script-fixes.diff
4aec14bc…aea16
$ git apply --check ai06-script-fixes.diff && echo CLEAN
CLEAN
$ git apply --verbose ai06-script-fixes.diff
Applied patch scripts/windows/Start-DarooBank.ps1 cleanly.
Applied patch scripts/windows/Test-Scripts.ps1 cleanly.
Applied patch scripts/windows/check_stack.sh cleanly.
$ git status --short
 M docs/LOCAL_REVIEW.md
 M scripts/windows/Start-DarooBank.ps1
 M scripts/windows/Test-Scripts.ps1
 M scripts/windows/check_stack.sh
$ git ls-files | wc -l          # still 812: no file was added
```

| Object | SHA |
|---|---|
| Base commit | `7ccb0d7bc87eef31b5f146d388b170c52c8326f1` |
| Base tree | `e8da3074df66bdd2941ddec909616cece97ef3dd` |
| Candidate commit (in the disposable worktree) | `0858f11637e198f1570b95470ceed98bd83ec50a` |
| **Candidate tree** | **`389d9a72d07d408367622e5a048869130f55549b`** |

Each of the four files after application is **md5-identical** to the file in the AI-06 candidate
(`c72e637`), and — stronger — **the whole candidate tree is byte-identical to `c72e637`'s tree**:

```
$ git rev-parse c72e637^{tree}
389d9a72d07d408367622e5a048869130f55549b
```

That equality is what makes the existing CI evidence *about this tree* rather than about a branch:
`c72e637` is the commit whose four jobs are green (see §5).

The application is also reproducible: a **second** clean worktree at `7ccb0d7`, with the same diff
applied, produced the same tree SHA `389d9a72…` again. The diff, not the worktree, determines the tree.

---

## 3. The four files, in one table

| File | Change | Why it is there |
|---|---|---|
| `scripts/windows/Start-DarooBank.ps1` | new `Clear-DemoFlag`, called when `-Demo` is absent | a `.env` that names a normal database while keeping `DAROOBANK_DEMO_DATA=1` used to bring the site up and then exit 1; now that one line becomes `0`, nothing is seeded and the start finishes |
| `scripts/windows/Test-Scripts.ps1` | +61 lines, 25 → **43** assertions | the missing-Docker refusal is finally executed (stand-in removed, `PATH` emptied); the stale-flag decision table; a full start/stop from a copy under `%TEMP%\Owner دارو review` on the 5.1 leg |
| `scripts/windows/check_stack.sh` | the "demo data is refused" step becomes "going back clears the flag" | PR #36's PowerShell 7 real-stack check asserted the old refusal; it now asserts the flag is cleared, the normal database stays empty, and exercises `seed_demo_data`'s name guard directly |
| `docs/LOCAL_REVIEW.md` | one sentence | the owner is no longer told to clear the flag by hand |

Nothing else in the repository changed: no model, migration, setting, route, template, test, pin or
command. `git apply --numstat` and the diff itself agree: 86 added lines, 5 removed, four files.

---

## 4. Verification that needs no Docker and no Windows

All of this ran on the candidate tree in this sandbox. Where PowerShell itself cannot run, the check
says so and verifies the layer below it instead.

### 4.1 The full Django suite, on the candidate tree

```
$ /tmp/venv/bin/python manage.py test --settings=daroobank.synthetic_test_settings -v 1 --noinput
Ran 2175 tests in 1205.472s
FAILED (failures=3, skipped=10)
```

and, after my two helper files were moved out of the worktree (see below), the same suite on the same
candidate tree:

```
Ran 2175 tests in 1192.459s
OK (skipped=10)
```

**The candidate tree is green.** 2175 tests, ten skipped for reasons the settings decide (opt-in switches
and platform), nothing failing.

The three failures in the first run were **mine, not the patch's**, and the way they were proved to be
mine is worth recording: the messages were `811 != 809` in three count pins. The counting function is

```python
SKIP_PARTS = ('.venv', '.cache', '.git', 'node_modules', '__pycache__', 'staticfiles', 'backups')
return [path for path in sorted(ROOT.rglob('*')) if ... not any(part in SKIP_PARTS ...)]
```

so it counts **every file in the worktree** except those seven directories — and the two helper scripts I
had written into the worktree (`demo_matrix.sh`, `e2e_local.sh`) were two extra files. They were moved to
`/tmp/ai06b-helpers/`, and the three modules then passed on their own:

```
$ manage.py test daroobank.test_ci_supply_chain_plan daroobank.test_database_connection_plan daroobank.test_secrets_access_plan
Ran 78 tests in 1.539s
OK
```

Practical consequence for the owner: **do not write scratch files into the repository when running this
suite.** `node_modules`, `__pycache__`, `staticfiles` and `backups` are ignored by the counter; anything
else is not.

### 4.1b A third full suite, on a cluster that did not exist 40 minutes earlier

The run in §4.9d–§4.9f ended like this, on the candidate tree, against the cluster built with `initdb`
at 10:48Z and nothing else:

```
Ran 2175 tests in 1187.979s

OK (skipped=10)
```

So the 2,175 tests pass on the cluster they were developed against **and** on one created from scratch,
which rules out any dependence on the state the first cluster had accumulated. Three full runs on the
candidate tree: `1205.472 s` (three self-inflicted failure-pin failures, fixed by moving helper scripts
out of the tree), `1192.459 s` (green), `1187.979 s` (green, new cluster).

### 4.2 The repository's count pins, on the candidate tree

The candidate tree keeps every count pin happy **without touching a pin or copying a report artifact**:
the twelve modules that count the tree, the documents, the links and the plan populations are part of the
2175-test run above, and they are the three that failed only while my helper files were in the worktree.
The numbers the candidate tree satisfies are the base's own, and each one was checked by hand as well
as by the tests:

```
tracked files (git ls-files)                     812
markdown: docs/*.md 286 + README.md 1            287
files the tree pins count                        809  = 812 - OWN_FILES (the plan, its ADR, its own test)
```

The patch adds no file, deletes none and renames none, so all three are unchanged by it.

This is the reconciliation the mission asks for: the pins are green *because the tree is what the pins
expect*, not because anything was edited to match.

The same modules on **this** branch, which carries the documents, fail **21 times**, always on a count:

```
Ran 433 tests in 48.486s
FAILED (failures=21, skipped=1)
294 != 287   the tracked markdown total
284 != 277   the document population behind the ownership counts
278 != 271
274 != 270   the code and configuration population
179 != 177   the retention line count
 26 !=  24   documents naming a provider, region or residency question
```

Measured at the branch tip `481e3ec` (826 tracked files, 294 documents). It is the reason the patch is
transferred and the branch is not: the documents a review branch carries are counted by the pins of the
tree they are not part of.

### 4.3 The demo guards the PowerShell path depends on — 13 checks, all passing

`demo_matrix.sh` drives the same commands with the same variables that `Start-DarooBank.ps1` uses, on a
throwaway database that is dropped at the end:

| Check | Result |
|---|---|
| `seed_demo_data` with no flag | exit 1, `Set DAROOBANK_DEMO_DATA=1 to ask for demo data.` |
| flag on, database `daroobank_reviewrun` | exit 1, `The database name must end in "_demo"` |
| flag on, database `ai06b_case` (name only mentions demo) | exit 1, same message |
| flag on, database `AI06B_UPPER_DEMO` | exit 1, same message — **this is the case the PowerShell `-like` cannot see**, see §7 |
| flag set to `2` | exit 1, `Set DAROOBANK_DEMO_DATA=1 …` |
| `migrate` + first seed | exit 0, `Added 36 fabricated products` |
| second seed | exit 0, `The demo records are already there; nothing was changed.` |
| products after two seeds | exactly **36** (no duplicates) |
| tables outside `catalog`/`sources` | empty — the only non-application rows are Django's own `auth.Permission` (72) created by `migrate` |
| `manage.py check` on the demo database | `no issues` |
| demo database with `DAROOBANK_DEBUG=0` | `ImproperlyConfigured: A demo database holds fabricated records and may only be opened in debug` |
| the normal databases | untouched, still present |
| the throwaway database | dropped |

Two facts learned while writing it, worth passing on: the refusal for a missing flag is *not* the same
message as the refusal for a non-debug process, and `require_nondebug_secret` rejects a key with fewer
than five distinct characters — a probe that reuses one character never reaches the demo guard.

### 4.4 The `.env` handling, simulated regex for regex — 16 shapes, 3 divergences

PowerShell is not installed here, so `Get-EnvValue`, `Set-EnvValue` and `Clear-DemoFlag` were copied
into Python with the same .NET regular expressions, and each case was compared with what Docker
Compose's own parser (`compose-spec/compose-go`, `dotenv/parser.go`, read through the GitHub API) hands
to the container.

| Case | Script reads | Compose gives | Outcome |
|---|---|---|---|
| shipped template | `daroobank_dev` / `0` | same | unchanged, 0 lines |
| stale flag after a switch back | `daroobank_dev` / `1` | same | **flag cleared, exactly 1 line** |
| demo database + flag | `daroobank_demo` / `1` | same | unchanged |
| demo database + flag `0` | `daroobank_demo` / `0` | same | unchanged |
| CRLF file (Notepad) | `daroobank_dev` / `1` | same | flag cleared, 1 line — the `\r` is preserved |
| no trailing newline | `daroobank_dev` / `1` | same | flag cleared, 1 line |
| spaces around the value (`= 1`) | `1` | `1` | flag cleared — Compose trims unquoted values too |
| BOM at the start | `daroobank_dev` / `1` | same | flag cleared |
| `daroobank_demo_old` | `/ 1` | same | flag cleared (matches Django's `endswith`) |
| **upper-case `DAROOBANK_DEMO`** | `/ 1` | same | **DIVERGES**: the script treats it as a demo database (PowerShell `-like` is case-insensitive), Django refuses it (case-sensitive `endswith`) |
| **quoted `DAROOBANK_DEMO_DATA="1"` on a demo database** | `"1"` | `1` | **DIVERGES**: the script does not seed, Compose enables demo data — a demo site with no demo rows |
| **`export ` prefix on a demo database** | `` / `` | `daroobank_demo` / `1` | **DIVERGES**: same silent outcome |

The three divergences all need a hand-edited `.env`; the shipped `.env.example` uses bare, unquoted,
lower-case names, and `Start-DarooBank.ps1` itself only ever writes `daroobank_demo`/`daroobank_dev`.
They are listed as follow-ups (§7), not as blockers, and none of them can write to a normal database.

### 4.5 PowerShell 5.1 compatibility, checked mechanically

`ps_lint.py` reads all six scripts and applies rules for constructs that exist in PowerShell 7 but not
in 5.1 (`??`, `?.`, ternary, `&&`/`||`, `-AsByteStream`, `-AsHashtable`, `-Parallel`, `Test-Json`, a
`Join-Path` call with three paths), the repository's own ASCII/LF/BOM rule, the destructive-command ban
for the three owner scripts, secret printing, and the assertion count.

```
scripts checked: 6
Test-Scripts.ps1 assertions: 43
no problems found
```

It was self-tested by injecting a `??` and a three-argument `Join-Path` into a copy: both were caught,
which is what makes the clean result worth anything. The 42/43 question that a naive line-anchored count
raises is settled: 43 calls plus one definition.

### 4.6 The guide against the scripts

`guide_check.py` verifies that every script the guide names exists, every switch it passes is a real
`[switch]` parameter, every row of the troubleshooting table is echoed by the scripts' own wording,
no copy-paste block contains a destructive command, and the guide describes the cleared flag.

```
scripts named by the guide: Start-DarooBank.ps1, Status-DarooBank.ps1, Stop-DarooBank.ps1
troubleshooting rows checked: 6
checks run: 14
the guide and the scripts agree
```

Self-tested by changing one troubleshooting row (`printer`): caught.

### 4.7 The harness's own expectations

`check_stack.sh` asserts seven strings — `There is no .env file`, `nothing answers`,
`it answers with an error (500)`, `.env is missing, but the database volume`, `Turned demo data off`,
`The database name must end in "_demo"` — and all seven exist verbatim in the scripts. The owner
scripts contain nine refusal messages; every one either names the next action or points at the message
above it.

Because `check_stack.sh` is bash, one part of it could be checked here without Docker: the new guard is
`if docker compose exec … seed_demo_data; then false; fi` under `set -euo pipefail`. Two throwaway
probes show it is fail-closed — if the seed ever *succeeded*, `set -e` ends the script with exit 1 and
the EXIT trap already names the step; when the seed refuses, the step continues.

### 4.8 Restore, encrypted restore, Chromium

| Run | Command | Result |
|---|---|---|
| Restore drill | `DAROOBANK_RESTORE_TESTS=1 … daroobank.restore_test_settings`, module `test_synthetic_restore` | **Ran 5 tests in 15.243 s — OK** |
| Encrypted restore drill | `DAROOBANK_ENCRYPTED_RESTORE_TESTS=1 …`, module `test_synthetic_encrypted_restore` | **Ran 2 tests in 5.416 s — OK** |
| Restore guard and rollback drill | `test_synthetic_restore_guard` (9 tests) and `test_populated_rollback_drill` (7) | part of the 2175-test run, not opt-in gated |
| Chromium, isolated suite | `DAROOBANK_BROWSER_TESTS=1 … daroobank.browser_test_settings` | **Ran 1 test in 154.466 s — OK**, packed Chromium at 320/390/768/1440 |
| Chromium, twice more for repeatability | the same command, back to back | **OK in 150.624 s**, **OK in 147.169 s** — three runs, three passes, no flake |
| Chromium, the local review build itself | `node tests/browser/local_review.cjs` against a real `runserver` on 127.0.0.1:8000 | **`Local review checks passed.`** |

A note on numbers: an earlier AI-06 report quoted "6 restore tests" and "11 encrypted restore tests".
Those came from a different module selection. What is true here, and was measured now, is 5 and 2 for
these two modules; the guard modules carry the other 16 and are part of the full suite.

### 4.9 The local review build without Docker — 13 checks

`check_stack.sh`'s `smoke` step runs the repository's browser smoke inside the containers. The same
smoke can be run against the same code without Docker, and it was: Django's development server on
`127.0.0.1:8000` over the local PostgreSQL 16.2, with the demo database seeded by the same code the
container runs.

```
ok   [migrate]   ok [seed]   ok [/prices/ answers 200]
ok   [demo banner on /]  [/about/]  [/search/]  [/search/?q=ساختگی]  [/prices/]  [/staff/login/]
ok   [/staff/ asks for a login (302)]   ok [an unknown address answers 404]   ok [36 demo products]
ok   [browser smoke (HTTP + Chromium at 390/1280)]
passed 13, failed 0
```

The smoke asserts what the guide promises the owner: the demo banner on every page, the fabricated
source link, the OpenAPI document, the static files, the 404 behaviour, the staff redirect, no console
error, no request to any host other than the local one, no sideways scrolling at 390 px, the Persian-digit
search opening the right product, and the unverified price sample. It passed without Docker, which means
the demo build is not merely "the container happened to work".

### 4.9b The demo content the guide promises, checked in the database

The guide and the owner checklist describe what a demo build shows. Each claim was read back from a
freshly seeded demo database (36 products, no price rows):

| Claim | Measured |
|---|---|
| 36 fabricated products | `products: 36`, all `published` |
| product codes `DEMO-0001…` | they are the **IRC** field, `DEMO-0001` … `DEMO-0036` |
| every product's source is `demo.example` | one distinct value: `https://demo.example/fabricated` |
| the source is labelled in Persian | one distinct value: `منبع ساختگی (دادهٔ نمایشی)` |
| the Persian search finds them | 36 of 36 names contain `ساختگی` |
| the sample price is not stored | `PriceObservation` rows: **0** |

The last row is the important one: the price page's `۱۱۱٬۰۰۰ ریال` sample is computed for the page and
never written, which is what the guide says and what the browser smoke asserts
(`.demo-price-sample` visible, no approved-looking observation).

This check also corrected one line of the owner checklist: it said "code `DEMO-0001`", and the field is
the IRC. The checklist is updated on the branch; nothing in the patch changed.

### 4.9c The outcome the patch promises, proven without PowerShell

`Clear-DemoFlag` is PowerShell, so the *decision* was simulated (§4.4) — but the *outcome* the owner
cares about can be produced and checked for real, on a throwaway normal database (`ai06b_after_clear`):

```
ok   [migrate the normal database]
ok   [the seed refuses with the flag cleared (exit 1)]
ok   [the refusal names the flag]
ok   [the normal database is still empty]
ok   [/prices/ answers 200 on the normal database]
ok   [no demo banner on a normal database]
ok   [still empty after the site served pages]
passed 7, failed 0
```

That is the whole claim of the patch in seven lines: after the flag is cleared, the site starts and
answers, the database it names stays empty, nothing is seeded, and the demo label does not appear. The
old behaviour — site up, then `STOPPED: The site runs, but the demo data was refused` and exit 1 — is
what the refusal in line 2 would have produced if `Start` still called the seed.

### 4.9d A cluster that did not exist an hour ago

Every database test in this report so far used the cluster that was already running. To check that
nothing depends on its state, a second cluster was created with `initdb` (PostgreSQL 16.2, socket in
`/tmp/pgdata2`, no TCP), and the whole path was repeated there:

* `migrate` applied every migration from nothing to the last one (13 apps, ending `staff_security.0002`);
* the seed **refused** a database called `ai06b_freshcluster` with the same message as always
  (`The database name must end in "_demo". No other database is ever changed.`);
* a database called `ai06b_fresh_demo` was created, migrated and seeded: **36 rows**, IRC `DEMO-0001`
  present, and a second run printed `The demo records are already there; nothing was changed.`;
* `manage.py check` reported no issues.

So the guards are properties of the code, not of the cluster — which is what the CI job's fresh
containers already suggested, checked here in a place the CI job does not reach.

### 4.9e A finding the fresh cluster produced: the database must be UTF-8, and nothing says so

The first attempt at §4.9d was made on a cluster created with `initdb` and no encoding flag, which
produced **`SQL_ASCII`**. The suite then failed almost everywhere, and `--failfast` gave the reason in
one line:

```
psycopg.errors.UntranslatableCharacter: unsupported Unicode escape sequence
DETAIL:  Unicode escape value could not be translated to the server's encoding SQL_ASCII.
```

Every Persian string — a review reason, a product name — cannot be stored in such a database. Grepping
`compose.yaml`, `deploy/`, both Dockerfiles, `daroobank/settings.py` and `docs/DEPLOYMENT.md` for
`encoding`, `utf8`, `lc_`, `locale` returns **nothing**: the project inherits the `postgres:16` image's
default (`UTF8`, `en_US.utf8`) and never states the requirement. On that default everything works; on a
database that was created by hand with another encoding, the first Persian write fails with an error that
mentions nothing an owner would recognise.

That is a documentation gap outside the four files this mission may touch, and it belongs in the
follow-up list (§7): one sentence in `docs/DEPLOYMENT.md` asking for a UTF-8 database, and optionally a
check at start-up. The cluster was then recreated with `-E UTF8 --locale=C.UTF-8` and the suite re-run;
the result is in §4.2.

### 4.9f The first fresh-cluster run was wrong, and why it is worth writing down

The first full suite on the new cluster ended `Ran 2175 tests in 1117.486s` /
`FAILED (failures=6, errors=13, skipped=10)`. None of the nineteen was the patch, and the way they
failed is instructive:

* thirteen of them are the migration probes, and every one refused with the same sentence —
  `RuntimeError: Migration probe requires a disposable isolated synthetic database.` The suite must be
  run with `--settings=daroobank.synthetic_test_settings`; the command used that day did not name it, so
  plain `daroobank.settings` was in force and `connection.creation` was Django's class rather than the
  isolated one (`daroobank/test_isolated_database_collision.py` says so in one line:
  `... is not an instance of <class 'daroobank.isolated_postgresql.creation.DatabaseCreation'>`);
* one failure was the deploy-check list moving by exactly one entry, `secret_key_shape`, because the
  shell had exported a valid `DAROOBANK_SECRET_KEY` and the check therefore passed where the test expects
  it to fail.

Two lessons, both of which apply to anything the owner reads here: the suite has a settings module it
must be run under, and it reads the environment. Neither is a property of the patch; both are properties
of an invocation. The corrected run is §4.2's third result.

### 4.13 A checker for this report's own numbers

The report quotes the patch's checksum and size, the candidate tree, 812 files, 287 documents, 43
assertions, 15 assertions, 15 steps, and the suite's counts. A small script re-derived each of them from
the artifacts (the patch file, the candidate worktree, `Test-Scripts.ps1`, `Test-RealStack.ps1`,
`check_stack.sh`, the suite log) and from the branch: **19 of 19 agreed**, including that the four changed
files are byte-identical in the branch and in the candidate. The checker itself had one bug — a regex
that missed an assertion written as `try { Assert … } finally { … }` and counted 42 — which is why the
count is 43 and not 42; the fix was to the checker, not to the harness or the report.

### 4.10 Dependencies, audited here

The environment has no registry for images but it does have PyPI, so the *Python* dependencies could be
audited for real, with a fresh advisory database:

```
$ pip-audit --version
pip-audit 2.10.1
$ pip-audit -r requirements.txt
No known vulnerabilities found
$ pip-audit -r requirements-production.txt
No known vulnerabilities found
$ pip-audit -r requirements-build.txt
No known vulnerabilities found
```

| File | Packages | Hash lines |
|---|---|---|
| `requirements.txt` | Django 5.2.20, asgiref 3.13.0, sqlparse 0.6.1, psycopg[binary] 3.3.9, psycopg-binary 3.3.9, typing-extensions 4.16.0, tzdata 2026.6 (win32) | 78 |
| `requirements-production.txt` | gunicorn 27.0.1 | 2 |
| `requirements-build.txt` | pip 26.3, setuptools 84.2.1 | 4 |

Every package line carries `--hash=sha256:` entries and both Dockerfiles install with
`--require-hashes`, so a tampered wheel cannot be installed by accident. **The operating system packages
are still unaudited here** — that is what Grype covers, and it needs the image.

### 4.11 The production configuration's own checks

`manage.py check --deploy` measured twice:

| Configuration | Warnings |
|---|---|
| the demo/debug settings | 7 — DEBUG on (W018), no TLS/HSTS (W004/W008/W012/W016), a short CI secret (W009), and W002 because `settings.py` adds `XFrameOptionsMiddleware` only when debug is off |
| `DAROOBANK_DEBUG=0` with a valid secret and hosts | **1** — HSTS (W004) only, which belongs to the edge that terminates TLS |

So the six deployment warnings are a property of the demo configuration, not of the production one. This
does not make the production image ready (§6, §8.4); it removes one class of doubt from the list.

### 4.12 Why none of this could touch a real database

Read while the suites ran, because it is the safety property the whole test story rests on
(`daroobank/isolated_postgresql/creation.py`):

* the test database name must match `test_daroobank_(synthetic|restore|browser)_<32 hex>`, or the run
  stops;
* `--keepdb` is refused, a name collision raises `42P04` handling that neither reuses nor drops the
  existing database, and `_clone_test_db` raises;
* teardown refuses any name it did not itself create, so a prefix match is not ownership.

That is why `daroobank_dev`, `daroobank_demo`, `daroobank_reviewrun` and the review volumes were never at
risk from these runs, and why the restore and browser drills could run alongside the full suite without
sharing a database: each one carries its own random suffix.

---

## 5. CI evidence, and why it is about this tree

| Run | Tree | `django` | `local-review` | `windows-scripts` | `compose` |
|---|---|---|---|---|---|
| 51875688625 | `3048090` = candidate minus the 15 assertion lines in `Test-Scripts.ps1` | success | success | success | success |
| 51876377559 | **`c72e637` = `389d9a72` = this candidate** | success | success | success (attempt 2; attempt 1 failed in the WSL 2 leg only) | success |
| 51882478179 | delivery tip (documents added) | failure — 17 count pins | success | success | success |
| 51884023849 | delivery tip | failure — count pins | success | success | success |
| 51886201426 | delivery tip | failure — count pins | success | success | success |

The Windows annotation from `c72e637`, attempt 2:

> Real stack on Windows passed, from a path with a space and Persian letters. First start 56 s. Windows PowerShell 5.1.26100.34029, docker.exe 29.7.2, Linux engine 29.1.3, Compose 2.40.3.

The delivery-tip failures are the repository's count pins, not the patch: the same suite is green on the
same code without the added documents (§5.1 of `AI06_FINAL_WINDOWS_SCRIPT_FIXES.md`). **No count was
"reconciled" by copying artifacts into a tree, and no pin was edited.**

---

### 5.1 One red step on this branch, and what its timings say

Nine document-only commits were pushed in quick succession while the handoff was written, and GitHub
started the runs in parallel on the same pool of Windows runners. One of them went red:

| Run | Commit | windows-scripts | started | ended |
|---|---|---|---|---|
| `51935662666` | `f08154d` | **success** | 10:37:02Z | 10:41:24Z |
| `51935909119` | `d88bf13` | **failure** | 10:39:21Z | 10:40:13Z |
| `51935942675` | `0dfa9d4` | **success** | 10:39:41Z | 10:43:55Z |

The red job died **52 seconds** into `Test-RealStack.ps1` (the step that boots real Linux containers in
WSL 2); the same step in the other two runs took about four minutes and passed. The four files under
review are byte-identical in all three commits (§9), so the difference cannot be the patch. Two WSL 2 Docker engines started on the same runner inside one another's window is the obvious candidate.

The queue then drained and four more runs finished, all with the same four files:

| Run | Commit | windows-scripts | duration |
|---|---|---|---|
| `51935942675` | `0dfa9d4` | success | 4 min 14 s |
| `51936932472` | `d2abc0f` | success | 4 min 31 s |
| `51937383291` | `74aa880` | success | 4 min 19 s |
| `51937389026` | `241d2a1` | success | 4 min 44 s |

**Seven runs of this job on this branch: six green, one red, and the red one is the 52-second outlier.**
The patch is therefore not the cause — but the red run is not hidden either: its log could not be
downloaded (the log endpoint answered `EOF`), so the name of the failing assertion is unknown and stays
unknown.

## 6. What still cannot be tested here

| Environment | Status | Evidence it is really untested |
|---|---|---|
| Windows 11 + Docker Desktop | **NOT TESTED** | no Windows host; CI is Windows Server 2025 with Docker Engine inside WSL 2, which the checklist explicitly refuses as a substitute |
| Windows PowerShell 5.1 on a real machine | **NOT TESTED locally**; covered by CI | `pwsh` and `powershell` are absent from this sandbox (`command -v pwsh` is empty) |
| Docker, Compose, containers | **NOT TESTED locally** | no `docker` binary; no registry access (`registry-1.docker.io`, `auth.docker.io` unreachable) |
| Production image rebuild and fresh scan | **NOT TESTED** | needs a registry for `python:3.11-slim` and the Grype database |
| Base image pinned by digest | **NOT DONE** | resolving a digest needs the registry; §8 gives the exact command for the owner |

---

## 7. Divergences and follow-ups (not applied)

The patch is delivered exactly as verified, so the following are recommendations with tests attached,
for the owner and AI-00 to decide:

1. **Case sensitivity.** `-like '*_demo'` and `-eq 'daroobank_demo'` are case-insensitive in PowerShell;
   `is_demo_name` in `daroobank/configuration.py` is `name.endswith('_demo')`. A hand-written
   `POSTGRES_DB=DAROOBANK_DEMO` therefore makes the script skip the flag clear *and* the seed, and Django
   refuses — the confusing exit 1 returns for that one spelling. One-line fix: `-clike` / `-ceq`, plus a
   `Test-Scripts.ps1` case using an upper-case name.
2. **`Get-EnvValue` is literal.** A quoted value (`DAROOBANK_DEMO_DATA="1"`) or an `export ` prefix is
   read with its quotes or not at all, while Compose unquotes and accepts `export`. A demo site then
   comes up with no demo rows. Suggested: strip a leading `export ` and surrounding quotes before use,
   with two new assertions.
3. **`.env` is written before Compose validates it.** `Clear-DemoFlag` and `Select-DemoDatabase` persist
   before `docker compose config --quiet`. If the settings are invalid, the owner's `.env` has already
   changed. Harmless (one line, no secret) but worth a comment in the guide.
4. **`check_stack.sh` greps a cumulative log.** `refused()` scopes its search to the lines the step
   produced; the new `grep -qF … "$log"` assertions rely on the phrase being unique in the whole log.
   They fail closed if it ever is not, but scoping them like `refused()` would be more precise.
5. **Log growth.** Neither Compose service sets a logging driver limit, so the demo's logs are unbounded
   JSON files while the stack runs. Not a defect for a review build; worth one line in the guide.
6. **The database encoding is undocumented.** §4.9e: on a database created with `SQL_ASCII`, the first
   Persian write fails with `UntranslatableCharacter`, and nothing in `compose.yaml`, `deploy/`, the
   Dockerfiles, the settings or `docs/DEPLOYMENT.md` mentions encoding. One sentence in
   `docs/DEPLOYMENT.md` ("the database must be UTF-8; the `postgres:16` image creates one") and,
   optionally, a `Database Feature` check at start-up would turn a puzzling error into a sentence.

---

## 8. Owner handoff

### 8.1 Apply the patch to PR #36

```
# from a clean checkout of daroobank.com at PR #36's head
git rev-parse HEAD                       # 7ccb0d7bc87eef31b5f146d388b170c52c8326f1
sha256sum ai06-script-fixes.diff         # 4aec14bc47ebcd45840c78f1bde35e82e240040c31eee23056e80b0410eaea16
git apply --check ai06-script-fixes.diff # silence means it applies
git apply ai06-script-fixes.diff
git status --short                       # exactly four modified files, nothing else
```

### 8.2 What to run afterwards

```
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\windows\Test-Scripts.ps1   # 5.1, any Windows
bash scripts/windows/check_stack.sh                                                   # pwsh 7 + real Docker
python manage.py test --settings=daroobank.synthetic_test_settings                    # the Django suite
```

The four jobs of `checks.yml` already do all of it on push. Expect `django`, `local-review`,
`windows-scripts` and `compose` green on the patched tree — the same result the candidate tree has.

### 8.3 Windows 11

`AI06_WINDOWS11_VALIDATION_CHECKLIST.md` is the procedure; §8 there is the database switch and shows
the patched and unpatched outcomes side by side, so the owner's run also proves which tree they tested.
Nothing in this mission changes the status: **Windows 11 + Docker Desktop remains NOT TESTED.**

### 8.4 The production image

The repository already pins tools by digest — `deploy/scan_image.sh` pins Grype as
`anchore/grype@sha256:1f1dad75…`, `deploy/check_image.sh` pins the nginx proxy — but both Dockerfiles
start from `FROM python:3.11-slim`, **a tag**. With registry access, the owner can close that:

```
docker pull python:3.11-slim
docker inspect --format '{{index .RepoDigests 0}}' python:3.11-slim    # python@sha256:…
# then: FROM python@sha256:… in Dockerfile and Dockerfile.production
docker build --quiet --file Dockerfile.production --tag daroobank-production-check .
sh deploy/scan_image.sh        # Grype 0.124.0, digest-pinned; fails on a fixable High/Critical
sh deploy/check_image.sh       # no secret in config or history, refuses DEBUG=1 and WEB_CONCURRENCY=0
```

Not done here: no registry access, no Docker. **The production image stays not production-ready**, on
the strength of the last scan (215 findings, 2 Critical, 23 unfixable High/Critical) and of the tag above.

### 8.5 The proxy: a tested example, no real host

`deploy/nginx.conf` and `deploy/check_proxy.sh` exist and CI runs them, and reading them shows what the
plan's item 3 already has: TLS 1.2/1.3, a separate loopback-only default server that answers unknown
hosts, static files served from the same image with `nosniff` and a five-minute cache, `/static/../etc/…`
refused and directory listing refused, plain HTTP redirected to HTTPS, every forwarded header
**overwritten** rather than passed through (`Host`, `X-Forwarded-Proto https`, an empty
`X-Forwarded-For`), a 64 KB body limit, 5 requests a second per address with a burst of 20, and an access
log that records the event but not the address, path or search term.

What is missing is not the configuration but the host, the certificate, and the owner's decision — and
that is exactly how `docs/PRODUCTION_DEPLOYMENT_PLAN.md` phrases it. Nothing in this mission changes it.

### 8.6 What the production plan itself still requires — and where today's evidence lands

`docs/PRODUCTION_DEPLOYMENT_PLAN.md` lists eight gaps in order. Reading them against what could be
measured here, without inventing anything:

| Plan item | Status after this mission |
|---|---|
| 1. `main` locks Django 5.2.19, which fails the dependency audit | **covered by this PR**: the candidate tree pins Django 5.2.20 and `pip-audit 2.10.1` reports no known vulnerabilities for all three requirement files (§4.10) |
| 2. the production image is built and scanned but 23 serious findings have no fix; nothing is published | **unchanged and not re-run**: no Docker, no registry (§6) |
| 3. static files need a real proxy | untouched — needs a host |
| 4. the staff portal is debug-only until a second factor exists | untouched — owner decision |
| 5. nothing retains or watches the logs | untouched; note that neither Compose service caps its log size (§7, item 5) |
| 6. the development stack connects as a superuser | untouched — CI proves the runtime role on synthetic data |
| 7. no scheduled or off-host backup | the restore drills still pass (§4.8), which is the *local* half of the rehearsal |
| 8. no monitoring and no named responder | untouched — owner decision |

None of this is a defect of the patch, and none of it is claimed as done. It is the honest line between
"the local review build works" and "the product can go live", and the plan already draws it.

### 8.7 For AI-00

Take the four-file diff on top of `7ccb0d7`. It moves no count: the candidate tree is 812 tracked files
and 287 documents before and after the patch, and the pin modules are green on it (§4.2). Do not merge
the review branch itself — it carries the reports and therefore the count deltas.

---

## 9. Verdict

| Question | Answer |
|---|---|
| Is the patch a faithful, minimal transfer of the AI-06 candidate? | **Yes** — one file, four paths, sha256 recorded, `git apply --check` clean, byte-identical result, tree equal to the CI-validated `c72e637`. |
| Is the local review build ready? | **Yes on the candidate tree**: four CI jobs green on that exact tree (`51876377559`), the Django suite green three times (the third on a cluster built from `initdb` during this mission), pins, restore, encrypted restore, Chromium twice and the demo guards re-proven. On this branch the same suite fails only the 21 count pins the documents move — §4.2. |
| Is Windows 11 + Docker Desktop verified? | **No — NOT TESTED.** |
| Is the production image ready? | **No.** Not rebuilt, not re-scanned, base image not pinned by digest. |

Worklog with UTC, epoch and monotonic elapsed seconds: `AI06EXT_WORKLOG.md` in this repository.

---

## 10. Appendix — the 43 assertions of the Windows harness

Every label is printed by `Test-Scripts.ps1` when it passes on the Windows runner. The ones
this mission's patch adds are **21–29** (the stale demo flag), **34–38** (the space-and-Persian
path) and **39–42** (the missing Docker).

1. a failing docker call is an exit code, not an exception
2. the checkout keeps Linux line endings
3. stop before the first start is refused
4. Windows containers are refused
5. a stopped Docker Desktop is reported
6. a volume without .env is refused
7. the address is shown
8. .env has no byte order mark and no carriage returns
9. the project name is kept in .env
10. random secrets replace every placeholder
11. no secret is shown
12. git ignores .env
13. validate, build, database, application
14. no temporary variable is left behind
15. a second start keeps .env
16. demo start succeeds
17. the demo switch changes two lines only
18. the demo database is created and filled
19. the database query reaches docker as one argument
20. the createdb command reaches docker as one argument
21. a normal database with a stale demo flag still starts
22. the stale demo flag is cleared
23. the reason is printed
24. nothing is seeded into a normal database
25. exactly one line of .env changed
26. a second start has nothing to clear
27. the second start leaves .env alone
28. a demo database with a cleared flag still starts
29. a demo database keeps its .env as it is
30. status reports a working site
31. stop never removes data
32. status reports a stopped site
33. a used port is reported
34. the copied checkout starts without .env
35. the start works from a path with a space and Persian letters
36. the address is shown for that folder
37. its own .env is created beside it
38. it stops there too
39. Docker cannot be found any more
40. a missing Docker is refused by start
41. a missing Docker is refused by status
42. a missing Docker is refused by stop
43. first start succeeds

---

## 11. Appendix — inspection of the Windows scripts (read line by line)

Nothing here could be executed, so it is read, not run; every claim is a statement about the text, and
the four CI passes are the only evidence that the text behaves as read.

### 11.1 The four pieces and what each one owns

| File | Functions / blocks | Owns |
|---|---|---|
| `Common.ps1` (62 lines) | `Stop-WithMessage`, `Get-DockerOutput`, `Assert-Docker`, `Assert-EnvFile`, `Get-PageStatus` | the three refusals every script shares (`no .env`, `Docker not found`, `engine not running`), the Docker call wrapper that stops 5.1 turning stderr progress into a fatal error, and the HTTP probe with `Proxy = $null` |
| `Start-DarooBank.ps1` (175) | `New-Secret`, `Get-EnvValue`, `Set-EnvValue`, `Save-EnvFile`, `Test-PortFree`, `Get-ProjectName`, `Initialize-EnvFile`, `Select-DemoDatabase`, **`Clear-DemoFlag`**, `Stop-WithLogs`, then one `try/finally` body | `.env` creation and the one-line edits, the port search, the Compose project name and volume guard, the build/start/seed sequence, the readiness poll |
| `Status-DarooBank.ps1` (25) | `param([int]$Lines = 30)`, one `try/finally` | `compose ps --all`, `compose logs --tail $Lines`, then a page probe: 0 → `nothing answers`, non-200 → `it answers with an error (N)`, both exit 1 |
| `Stop-DarooBank.ps1` (15) | one `try/finally` | `compose stop` only; never `down`, never a volume |

### 11.2 The order of operations in `Start`, which is where the patch sits

```
Assert-Docker                 -> refusal if docker is absent, the engine is down, containers are Windows,
                                 or "docker compose" is missing
Initialize-EnvFile            -> creates .env (random 96-hex secret, 24-hex password, free port, project
                                 name) or refuses: placeholders left, or a volume exists without .env
if ($Demo) Select-DemoDatabase else Clear-DemoFlag     <-- the patch
docker compose config --quiet -> refusal if the Compose file or .env is invalid
port check                    -> refusal if 8000 is taken by something else
build (unless -SkipBuild)     -> refusal with the -SkipBuild hint
compose up db --wait          -> refusal with logs; the patch's database switch happens before this
demo database creation        -> only with -Demo
compose up web
poll /prices/ until 200       -> refusal after 180 s with logs
seed_demo_data if the flag is 1  -> refusal; this is the branch the patch removes for a normal database
compose ps + the "ready" line
```

Two consequences that are worth naming:

* `Clear-DemoFlag` writes `.env` **before** `docker compose config --quiet`. If the Compose settings are
  invalid, the owner's `.env` has already had its one line changed. It is a single, non-secret line and
  the change is the one the owner asked for by switching databases, but it is not transactional.
* the seed guard reads the **in-memory** text returned by `Clear-DemoFlag`, not the file, which is why
  the stale-flag case cannot seed even if a later step failed to persist.

### 11.3 Each of the 43 assertions and the code path it covers

| # | Assertion | Covers |
|---|---|---|
| 1–2 | failing docker call is an exit code; LF checkout | `Get-DockerOutput` under 5.1; `.gitattributes` |
| 3–6 | stop before start refused; Windows containers; stopped Docker; volume without `.env` | `Assert-EnvFile`, `Assert-Docker`, `Initialize-EnvFile` volume guard |
| 7–14 | address shown; no BOM/CR; project name; secrets; no secret printed; git ignores `.env`; validate-build-db-web order; no temporary variable left | `Save-EnvFile`, `New-Secret`, `Get-ProjectName`, the Compose call order |
| 15–20 | second start keeps `.env`; demo start; two lines change; demo db created and filled; the two `sh -c` arguments arrive intact | `Clear-DemoFlag`'s absence of effect, `Select-DemoDatabase`, the 5.1 quoting case |
| **21–24** | **stale flag still starts; flag cleared; reason printed; nothing seeded** | **`Clear-DemoFlag` and the seed guard** |
| **25–27** | **exactly one line changed; a second start clears nothing; file byte-identical** | **the minimal-write property of the patch** |
| **28–29** | **a demo database with a cleared flag still starts and keeps its `.env`** | **the guard's first branch** |
| 30–33 | status works; stop removes nothing; status after stop; used port reported | `Status`, `Stop`, `Test-PortFree` |
| **34–38** | **copied checkout: starts, shows the address, writes its own `.env`, stops there** | **the space-and-Persian path, 5.1 leg** |
| **39–42** | **Docker cannot be found; start, status and stop each refuse** | **`Assert-Docker`'s first branch, now executed** |
| 43 | first start succeeds | the whole happy path |

### 11.4 The nine refusals, and what the owner is told

Every `Stop-WithMessage` either names the action (`Run "docker compose config --quiet"`, `Close that
program, then try again`, `add -SkipBuild`, `Put the old .env back`, `Run Start-DarooBank.ps1`) or points
at the message above it. Nine refusals, no dead ends — checked by reading, not by running.

### 11.5 What the three script harnesses together cover

| Harness | Where it runs | Size |
|---|---|---|
| `Test-Scripts.ps1` | `windows-scripts` job, Windows PowerShell 5.1, Docker replaced by a recording function | **43 assertions** |
| `Test-RealStack.ps1` | same job, real `docker.exe`, Linux engine in WSL 2, Microsoft Edge | **15 assertions** |
| `check_stack.sh` | `local-review` job, PowerShell 7 on Linux, real containers | **15 named steps** |

The two steps this mission's patch edits are steps 11 and 12 of `check_stack.sh` — "going back to the
normal database clears the demo flag" and "the seed command still refuses a database without the demo
name" — and both passed in every green run listed in §5.

