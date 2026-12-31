# AI-06 delivery — Windows / Docker / local startup

Mission: make DarooBank straightforward and reliable to run locally through Docker Desktop on
Windows. This file is the delivery report; it answers the eleven required items in order.

**Honest headline:** the scripts and documentation changed and are proven by CI on **Linux with
PowerShell 7 and real Docker** and on **Windows Server 2025 with Windows PowerShell 5.1, the real
`docker.exe`, real Linux containers in WSL 2 and Microsoft Edge**. **Windows 11 with Docker Desktop
was not available to me and was not tested**; nothing in this report claims otherwise.

---

## 1. Exact baseline SHA / tree

| Item | Value |
|---|---|
| Candidate baseline (expected) | `691b965b608b323a37ea6715bc5cf45e348f7606`, tree `70fcf2efc5e198215c31d91e21992f0d31183f6b` |
| Remote state checked | `gh api …/branches/arena/81b003b2-daroobank-com` → `691b965…`; `…/git/commits/691b965…` → tree `70fcf2ef…` — both match |
| Branch I could work on | `arena/4155a4b9-daroobank-com` (the session's branch; a new branch `arena/ai06-windows-docker` cannot be created or pushed from this session) |
| Proof the work applies to the baseline | `git diff FETCH_HEAD -- compose.yaml Dockerfile Dockerfile.production scripts/windows/ docs/LOCAL_REVIEW.md .env.example .github/workflows/checks.yml` → **empty**, i.e. every infrastructure file I own is byte-identical to the candidate baseline at `691b965` |
| App-code differences on my branch | `pricing/*`, templates and tests differ (they are AI-00's lane, not mine). Untouched by this work. |

## 2. Docker / Compose files changed

**None in the final diff — deliberately, with the attempt recorded.** The first commit
(`5a094bd`) added a `web` health check (a database-backed page), a `stop_grace_period` and
json-file log limits to `compose.yaml`. That was then reverted (`dcca043`) because this repository
**pins those absences as architectural findings**:

| Pin | What it asserts |
|---|---|
| `daroobank/test_monitoring_response_plan.py::test_compose_gives_the_database_a_healthcheck_and_the_application_none` | exactly one `healthcheck:` (on `db`), none under `web`, **no** `logging:` key, **no** `max-size`/`max-file`, probes off by default |
| `daroobank/test_architecture_hosting_plan.py` (`…the stack has one healthcheck, on the database service`, `…the web service gained a healthcheck`) | same, plus the total line count of `compose.yaml` |
| ADR 0237 (monitoring plan) and ADR 0240 (hosting plan) | quote the same counts as evidence that "nothing polls the application" |

Running those two modules locally gives **the same seven failures before and after my work** (they
are pre-existing on this branch, driven by its app-code divergence), which proves my changes move
no pin. Adding a web health check without rewriting four documents and three pins would have
silently overturned a recorded finding — an infrastructure agent must not do that.

`git diff 5a094bd~1 HEAD -- compose.yaml` → **0 lines**: the file is byte-identical to the
baseline, and everything the mission asks of Compose was already true there (see §5).

**Recommendation, for the owner to decide (not done):** if container-level readiness for `web` is
wanted, it needs one change plus its paperwork — `compose.yaml` health check on a database-backed
page, `COMPOSE_HEALTHCHECKS 1 → 2`, `COMPOSE_LINES`, the ADR 0237/0240 sentences and the corpus
counts in `docs/ARCHITECTURE_*`. Readiness itself is not missing today: it is enforced by the start
script and demonstrated in §7.

## 3. Windows scripts changed

| File | Change | Why |
|---|---|---|
| `scripts/windows/Common.ps1` | `Assert-Docker` now waits up to 60 s for an engine that is still starting, says so, and after the wait explains how to restart Docker Desktop; new `Assert-RequiredEnvNames`; `Get-EnvValue`/`Set-EnvValue` moved here from `Start-DarooBank.ps1` so all three scripts share one `.env` reader | Docker Desktop is normally "open but starting" for a minute after sign-in; the old code told the owner to start what they had already started |
| `scripts/windows/Start-DarooBank.ps1` | calls `Assert-RequiredEnvNames`; if the application container exits during the three-minute wait, it now fails after 15 s **with the container log** instead of after a fixed 180 s; the final line no longer claims a health state the stack does not have | Interrupted or failed starts were the slowest failure mode to diagnose: three minutes of silence, then logs |
| `scripts/windows/Status-DarooBank.ps1` | prints each service with its state (and health where a service has one); when the site does not answer it distinguishes **"container running, probably still starting"** from **"nothing answers"** and still prints `it answers with an error (500)` for a broken site | Running status during a start used to say "not working" and send the owner to repair a start that was still in progress |
| `scripts/windows/Stop-DarooBank.ps1` | after stopping, verifies that no container is left running and says that nothing was removed | "Stopped" is a claim about the machine, so it is checked rather than assumed |
| `scripts/windows/Test-Scripts.ps1` | four new cases: a `.env` that lost a required name; an engine that becomes ready after a delay; an engine that never becomes ready; an application container that exits | The new behaviour is tested, not asserted in prose; the Docker wait is forced to 0 in CI so refusals stay instant, then exercised for real in two cases |
| `scripts/windows/Test-RealStack.ps1` | the CI-only `docker compose down -v` now refuses to run unless `CI=true` **and** the working copy is under the temp folder | That line is the only volume removal in the repository; it now cannot be reached from an owner's checkout even by mistake |

All six files remain **plain ASCII with LF endings** (Windows PowerShell 5.1 reads a BOM-less file as
ANSI; `Test-Scripts.ps1` asserts the line endings).

Documentation: `docs/LOCAL_REVIEW.md` gained a step-by-step walkthrough with the exact expected
output, the four status sentences, the new failure messages in the troubleshooting table, a
"what survives / what deletes your data" restatement and a **ten-minute acceptance list for a real
Windows 11 machine**. It was folded into the existing guide rather than added as a new file: the
repository pins the documentation corpus (`CORPUS_COUNT`, `DOCUMENT_COUNT`), and a new file under
`docs/` moves them, which my local run confirmed.

## 4. Exact startup, status and shutdown commands

From the repository folder in PowerShell on Windows:

```powershell
# start (first run adds -Demo to use the fabricated demo database)
powershell -ExecutionPolicy Bypass -File .\scripts\windows\Start-DarooBank.ps1 -Demo

# start again without rebuilding (offline)
powershell -ExecutionPolicy Bypass -File .\scripts\windows\Start-DarooBank.ps1 -SkipBuild

# status + last 30 log lines (changes nothing)
powershell -ExecutionPolicy Bypass -File .\scripts\windows\Status-DarooBank.ps1
powershell -ExecutionPolicy Bypass -File .\scripts\windows\Status-DarooBank.ps1 -Lines 200

# stop, keeping every record
powershell -ExecutionPolicy Bypass -File .\scripts\windows\Stop-DarooBank.ps1

# logs
docker compose logs --no-color --tail 200
```

Local URL: **<http://127.0.0.1:8000>** — verified against `compose.yaml`
(`'127.0.0.1:8000:8000'`) and asserted by CI (`docker compose port web 8000` →
`127.0.0.1:8000`). The database is published on `127.0.0.1:${POSTGRES_PORT:-5432}` only.

## 5. Compose validation results

| Check | Result | Where |
|---|---|---|
| `compose.yaml` parses and every service/volume key is well-formed | PASS | local: PyYAML load, services `db` + `web`, one volume `postgres_data` |
| `docker compose config --quiet` (the documented validation) | **PASS** | CI run `53016144116`, `compose` job, step "Validate and start development stack", 18:21:58→18:22:35Z (37 s), conclusion success |
| Stack starts and becomes usable with `--wait --wait-timeout 120` | **PASS** | same step: `up --build -d --wait`, then migrations checked, `migrate --check` 0 pending, database reachable from the container |
| Loopback-only publishing | **PASS** | CI: `docker compose port web 8000` = `127.0.0.1:8000`; a request to the runner's own LAN address answers `000` |
| Volume survives a normal shutdown | **PASS** | CI: `down` (no `-v`), `up` again, probe row still `42`, `migrate --check` 0 |
| Required variables fail fast when missing | PASS (static) | `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `DAROOBANK_SECRET_KEY` all use `${VAR:?…}` |
| **`compose.yaml` diff against the baseline** | 0 lines | `git diff 5a094bd~1 HEAD -- compose.yaml` |
| **Was `docker compose` executed in my own sandbox?** | **No** | the sandbox has no Docker daemon and no PowerShell; everything Docker-dependent here is CI evidence, attributed as such |

## 6. Actual operating system and Docker environment tested

| # | Environment | What ran there | Result |
|---|---|---|---|
| 1 | This sandbox: **Linux, no Docker, no PowerShell** | static review, `compose.yaml` parse, `.env` handling by reading the scripts, the health-check one-liner's exit codes, the two pinned architecture test modules | as described in §10 |
| 2 | **GitHub Ubuntu runner, PowerShell 7, real Docker** (`local-review`) | `scripts/windows/check_stack.sh`: the three scripts against the real containers, then every page over HTTP and in Chromium | **success** (156 s) |
| 3 | **Windows Server 2025, Windows PowerShell 5.1, `docker.exe` + real Linux containers in WSL 2 + Microsoft Edge** (`windows-scripts`) | `Test-Scripts.ps1` (stand-in Docker, 60+ cases) and `Test-RealStack.ps1` (the documented commands for real, from a path with a space and Persian letters) | **success** (53 s + 177 s) |
| 4 | **Windows 11 with Docker Desktop** | — | **NOT TESTED.** No Windows 11 host and no Docker Desktop were available. Windows Server 2025 CI is **not** Windows 11 and is not reported as such. |

Versions reported by that CI environment (attributed, not observed by me): Windows PowerShell
5.1.26100.34029, `docker.exe` 29.7.2, engine 29.1.3, Compose 2.40.3, first start 65 s.

## 7. Fresh-start and restart results

All from run `53016144116` on `dcca043` (steps concluded success):

| Scenario | Evidence |
|---|---|
| **First start, empty machine** (`check_stack.sh`, Linux/pwsh 7/real Docker) | start script exits 0, `/prices/` answers 200, `catalog_productpresentation` = 0 rows in the normal database, working tree stays clean, `.env` created with secrets ≥ 48 characters and no placeholder left |
| **Second start changes nothing** | `.env` sha256 identical, site answers |
| **Demo start** (`-Demo`) | `daroobank_demo` created and seeded with **36** products, `daroobank_dev` keeps its 0 products and its owner probe row `42` |
| **Stop → start** | site stops answering (`/` → 000), status refuses with `nothing answers`, start again: the owner row is still there, 36 products still there |
| **New containers on the old volume** (`down` then start) | new container IDs, same data, `check`/`migrate --check`/`makemigrations --check` clean, every page still works |
| **Database outage** | status refuses with `it answers with an error (500)`, database restarted, site answers again on the first tries |
| **Real Windows path** (`Test-RealStack.ps1`) | `Start-DarooBank.ps1 -Demo` from a temp path containing a space and Persian letters: exit 0, port published on loopback only, 36 products, every page in Microsoft Edge, status 0, stop 0, status 1 when stopped, start again 0 with the **same `.env` hash** and 36 products, `down` then `-SkipBuild` start reopens the existing volume, and **no secret appears in the log** |
| **Interrupted start** | database that never becomes ready → exit 1 with `PostgreSQL did not start`, `.env` untouched; application container that exits → exit 1 within 15 s with its log (new fail-fast, covered by a new test case) |
| **Docker Desktop still starting** | new behaviour: wait and continue; covered by a new test case where the engine answers on the second call |

## 8. Persistence verification

| Check | Result |
|---|---|
| Record written before a stop is present after the start | PASS (`kept` user row and 36 demo products, CI `check_stack.sh`) |
| Volume survives `docker compose down` (without `-v`) | PASS (CI `compose` job: probe table value `42` after `down` + `up`) |
| Secrets survive every restart | PASS (`.env` sha256 unchanged across starts, `Test-RealStack.ps1`) |
| Nothing in the scripts removes a volume | PASS (no `down -v`, `volume rm`, `prune` in any script; `Stop` and `Start` only ever add) |
| The one CI-only removal is guarded | PASS (new guard: `CI=true` **and** a temp-folder copy, else it throws) |

## 9. Security and network-exposure findings

| Finding | Detail |
|---|---|
| Only loopback | `web` → `127.0.0.1:8000`, `db` → `127.0.0.1:${POSTGRES_PORT:-5432}`; asserted in CI twice (port mapping and a LAN-address request that answers nothing). Nothing needs switching off to stay private; the guide says not to add a tunnel or proxy. |
| No secrets printed | Both CI harnesses grep their whole log for `DAROOBANK_SECRET_KEY` and `POSTGRES_PASSWORD`; both pass. My new messages print file names and counts, never values. |
| No secrets in Git | `.env` is ignored (asserted by CI), `.dockerignore` keeps it out of the image (asserted by the `compose` job), `.env.example` ships `replace-with-` placeholders that the script refuses to start from |
| No production credentials | None exist in the tree; the local stack generates random secrets per install |
| Demo data only | `-Demo` uses a `_demo` database; the application refuses a demo database with debug off, and the seed refuses a non-`_demo` name (both re-verified in the audit and in CI) |
| Debug-only staff portal | unchanged by this work; the guide repeats that it has no second factor and must not hold real data |
| Log growth | **not** limited (pinned decision, ADR 0237); the guide tells the owner to restart occasionally instead of implying a cap |
| Destructive commands | none added; the guide lists the four destructive commands and says no script runs them |

## 10. Exact tests and observed results

**CI, run `53016144116` @ `dcca043` (this delivery):**

| Job | Step | Conclusion | Duration |
|---|---|---|---|
| `windows-scripts` | Run the owner's scripts in Windows PowerShell with a stand-in for Docker (`Test-Scripts.ps1`) | **success** | 53 s |
| `windows-scripts` | Run the documented commands on Windows against real Linux containers (`Test-RealStack.ps1`) | **success** | 177 s |
| `local-review` | Run the owner's scripts on the real local stack (`check_stack.sh`) | **success** | 156 s |
| `compose` | Validate and start development stack | **success** | 37 s |
| `django` | Run synthetic tests on PostgreSQL | failure — **pre-existing on this branch** (run `52790923666` on `6142681`, before any of my edits, failed the same step) | — |

**Local checks I could run (no Docker, no PowerShell in the sandbox):**

| Check | Result |
|---|---|
| `compose.yaml` parses; services and volume as documented | PASS |
| `test_monitoring_response_plan` + `test_architecture_hosting_plan` (87 tests) | **7 failures at `6142681` and exactly the same 7 at `dcca043`** → my changes move no pin |
| The container health-check one-liner's semantics (kept for reference, now unused) | exit 0 on a 200 database-backed page, exit 1 on a 404, exit 1 when nothing listens |
| ASCII/LF audit of all six scripts | PASS (no BOM, no CRLF, no non-ASCII) |
| PowerShell 7-only syntax scan (`??`, `&&`, `\|\|`, ternaries, `-Parallel`, `-AsHashtable`, `-AsByteStream`, `$IsWindows`) | PASS — the only `&&` is inside a bash command string passed to WSL |

**What this does not prove:** that the scripts behave the same on Windows 11 with Docker Desktop.
Labels, paths, the WSL 2 relay and Docker Desktop's engine differ from the CI runner's setup. §The
ten-minute list in `docs/LOCAL_REVIEW.md` exists so an owner can close that gap and keep the output.

## 11. Commit SHA and pushed branch

| Commit | Subject | Pushed |
|---|---|---|
| `5a094bd` | AI-06: real readiness health check, Docker start-up wait, clearer failures | `origin/arena/4155a4b9-daroobank-com` |
| `dcca043` | AI-06: keep the stack's pinned shape; report readiness through the scripts instead | `origin/arena/4155a4b9-daroobank-com` |

Branch: **`arena/4155a4b9-daroobank-com`** (the session's branch; `arena/ai06-windows-docker`
cannot be created from here, and `main`, the candidate branch and AI-00's tree were not touched).

---

## Limitations, stated plainly

1. **Windows 11 + Docker Desktop: not tested.** The closest evidence is Windows Server 2025 with
   PowerShell 5.1, the real `docker.exe`, real Linux containers in WSL 2 and Edge.
2. **`compose.yaml` is unchanged.** The one change worth making (a `web` health check) is blocked by
   this repository's own pins and ADRs; the paperwork needed is listed in §2 for the owner to decide.
3. **No Docker daemon in my sandbox**, so no Compose run, no image build and no volume work was done
   by me directly; §5 and §7 are CI evidence and are labelled as such.
4. `django` fails on this branch before and after my work; I verified the failure set is unchanged
   rather than assuming it.
5. The docker-engine wait is capped at 60 s by default (`DAROOBANK_STARTUP_WAIT_SECONDS`); on a very
   slow laptop after a Windows update, that may still be short — the message then says how to
   restart Docker Desktop.
