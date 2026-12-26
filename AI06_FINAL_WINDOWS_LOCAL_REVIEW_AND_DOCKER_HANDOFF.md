# AI-06 — final Windows 11 local-review and Docker handoff

**Repository:** `daroobankcom-lab/daroobank.com`
**PR under review:** [#36](https://github.com/daroobankcom-lab/daroobank.com/pull/36)
**Scope:** local demonstration/review environment for Windows 11 + Docker Desktop. **Not a production deployment.**
**Work window (UTC):** `2026-12-25T21:03:52Z` → `2026-12-25T21:24:24Z` (≈24 min wall clock, hard limit 110 min). Of that, ≈19 min was the 2,175-test suite running unattended in the background while the other checks ran; the only waiting in this review is that real test time. No capability was claimed without a command behind it.

---

## 1. Exact tested SHA and refs, re-fetched at the start of this review

| Ref | Value at start of review | How read |
|---|---|---|
| PR #36 head | `7ccb0d7bc87eef31b5f146d388b170c52c8326f1` | `gh pr view 36 --json headRefOid` |
| PR #36 state | `OPEN`, `MERGEABLE`, base `main` | `gh pr view 36` |
| `main` | `ba774e87449e376fcf750c3feff8345403fa6edc` | `git ls-remote origin main` |
| PR #34 head (Django 5.2.20) | `03e37edc37037e779313624a4fb27465ca4cd105` | `gh pr view 34` |
| Integration candidate | `arena/4bf334d0-daroobank-com` = `504e72ee9be77dff80b08ed49a4135af9f533210` | `git ls-remote origin` |
| PR #36 branch | `arena/c7918616-daroobank-com` = `7ccb0d7…` | `git ls-remote origin` |
| AI-04 review branch | `arena/review-ai04-20261225` = `9a998b5b8585e7da265019cca0327c43232c65d7` | `git ls-remote origin` |

The head is **unchanged** since the previous report: no new commits, no force-push, no rewrite. Verified on the exact files by MD5 in a **detached worktree** (`git worktree add --detach /tmp/pr36b 7ccb0d7`); the PR branch itself was never checked out, moved or pushed to, and no file in it was modified.

```
c912e90f769615c863af8062b1be2646  scripts/windows/Common.ps1
f1a6d5a018638087199611eb286b4233  scripts/windows/Start-DarooBank.ps1
527d76fe3435d414122c7bcd5c94c043  scripts/windows/Status-DarooBank.ps1
9b3f92172f0f071e6cbcc762d01b50c3  scripts/windows/Stop-DarooBank.ps1
87790259bac53cd4182153e64fe8c6eb  scripts/windows/Test-RealStack.ps1
bcaa75110315a122807770be83dcfd44  scripts/windows/Test-Scripts.ps1
f8da2cfe18053fa5d3dedeaf28b75cde  docs/LOCAL_REVIEW.md
961cfb2197ab26424d2572cb4300d6e9  compose.yaml
5c5a22c903a2f621b3d9850e8a0a4d15  .env.example
459c39b4e9c8513a5c4913c6f543ff27  daroobank/demo_data.py
```

## 2. CI at this SHA — every run, every job

Two runs exist for `7ccb0d7…`, and both are complete and green. No other run tests this commit.

| Run | Event | Created (UTC) | Result |
|---|---|---|---|
| [51676111669](https://github.com/daroobankcom-lab/daroobank.com/actions/runs/51676111669) | `pull_request` | 2026-12-24T22:11:40Z | **success** |
| [51676104200](https://github.com/daroobankcom-lab/daroobank.com/actions/runs/51676104200) | `push` | 2026-12-24T22:11:37Z | **success** |

Jobs of run **51676104200** (push) — every step `success`, none skipped or neutral:

| Job | Runner | Window (UTC) | Steps | Non-success steps |
|---|---|---|---|---|
| `windows-scripts` | `windows-latest` | 22:11:41 → 22:15:31 | 6 | 0 |
| `django` | `ubuntu-latest` | 22:11:44 → 22:29:26 | 22 | 0 |
| `local-review` | `ubuntu-latest` | 22:11:46 → 22:14:09 | 8 | 0 |
| `compose` | `ubuntu-latest` | 22:11:44 → 22:14:21 | 13 | 0 |

Jobs of run **51676111669** (pull request) — identical shape, all steps `success`:
`django` (159788388274, 15 m 21 s), `compose` (159788388331, 2 m 31 s), `local-review`
(159788388420, 2 m 24 s), `windows-scripts` (159788388035, 4 m 18 s).

The steps that matter for this mission, quoted from the job definitions in `checks.yml`:

* `django` → `Run synthetic tests on PostgreSQL` (`manage.py test --settings=daroobank.synthetic_test_settings`), `Run isolated synthetic restore drill`, `Run isolated synthetic encrypted restore probe`, `Audit resolved Python application dependencies` (`pip-audit --strict` over three lock files), `Audit browser test dependencies` (`npm audit`), `Run isolated synthetic Chromium tests`.
* `compose` → `Validate and start development stack`, `Build and probe the production image`, `Audit Python packages installed in both images`, `Scan the production image's system packages`, `Check volume survives normal shutdown`.
* `local-review` → `Run the owner's scripts on the real local stack` (`bash scripts/windows/check_stack.sh`, i.e. **PowerShell 7 on Linux against real containers**, with HTTP and Chromium checks).
* `windows-scripts` → `Run the owner's scripts in Windows PowerShell with a stand-in for Docker` (`Test-Scripts.ps1`), then `Run the documented commands on Windows against real Linux containers` (`Test-RealStack.ps1`).

Annotation emitted by the `windows-scripts` job at this SHA, verbatim:

> Real stack on Windows passed, from a path with a space and Persian letters. First start 66 s. Windows PowerShell 5.1.26100.34029, docker.exe 29.7.2, Linux engine 29.1.3, Compose 2.40.3.

`5.1.26100.34029` is **Windows Server 2025, build 26100**. The engine is `dockerd` installed inside an Ubuntu WSL 2 distribution and reached with the real `docker.exe`. That is **not** Docker Desktop and **not** Windows 11 — see §8.

## 3. Files inspected in this review (item 2 of the mission)

Read in full at `7ccb0d7` from the detached worktree, not from memory:

| Path | Result of inspect |
|---|---|
| `scripts/windows/Common.ps1` | 62 lines, ASCII, no BOM. `Stop-WithMessage` prints red and `exit 1`; `Get-DockerOutput` runs `docker` with `$ErrorActionPreference='Continue'` and stderr suppressed so PowerShell 5.1 does not turn a progress line into a fatal error; `Assert-Docker` checks binary → engine (`version --format '{{.Server.Os}}'`) → Linux mode → `compose version`; `Assert-EnvFile`; `Get-PageStatus` uses `[Net.WebRequest]` with `Proxy = $null`, 10 s timeout, no auto-redirect. |
| `scripts/windows/Start-DarooBank.ps1` | 164 lines. Generates 96-hex secret key and 48-hex DB password through `RandomNumberGenerator`; writes `.env` with `UTF8Encoding($false)`; refuses a `replace-with-` placeholder; refuses to create `.env` while the Compose volume exists (names it); picks a free `POSTGRES_PORT` from 5432; stores `COMPOSE_PROJECT_NAME`; `-Demo` rewrites exactly `POSTGRES_DB` + `DAROOBANK_DEMO_DATA`; port-8000 conflict check; `compose config --quiet`; `compose build`; `up -d --wait` for `db`; creates `daroobank_demo` via `createdb` only if the volume lacks it; `up -d web`; polls `/prices/` for 200 up to 180 s (that page reads the DB, so 200 also means migrations ran); runs `seed_demo_data` only when `DAROOBANK_DEMO_DATA=1`; never prints a secret; 8 refusal paths. |
| `scripts/windows/Status-DarooBank.ps1` | 25 lines. `compose ps --all`, `compose logs --tail N` (default 30), one HTTP GET on `/prices/`; exit 1 with "nothing answers" / "it answers with an error (N)"; **no state-changing command**. |
| `scripts/windows/Stop-DarooBank.ps1` | 15 lines. Requires Docker + `.env`, runs `docker compose stop` only, then states that all data is kept. Contains no `down`, no `-v`, no volume command. |
| `scripts/windows/Test-Scripts.ps1` | 121 lines, 25 assertions. CI-only by construction (refuses an existing `.env`). Defines `docker` as a *function* that forwards `@args` to a Python recorder, so the exact argument vector Windows PowerShell produces can be asserted (e.g. the quoted `psql -U $POSTGRES_USER …` and `createdb` strings arrive as single arguments). Covers Windows-container refusal, stopped-engine refusal, volume-without-`.env` refusal, first start, `.env` shape (no BOM, no CRLF, hex secrets, project name), secret non-disclosure, command ordering `config → build → up db → up web`, demo switch touching two lines only, `createdb`+`seed` exactly once, status OK, stop with no `down`/`-v`/`volume`, status exit 1 after stop, used-port refusal. **Gap:** the "Docker was not found" branch cannot be reached here (§7, item A). |
| `scripts/windows/Test-RealStack.ps1` | 75 lines, 15 assertions. Throws unless `$env:CI -eq 'true'` — it installs a WSL distribution, so it can never run on an owner's machine by accident. Runs the documented commands from a temp path with a space and Persian letters, asserts `compose port web 8000` is `127.0.0.1:8000`, 36 demo products, Chromium/Edge page checks, status exit 0 then 1, `.env` hash unchanged on a second start, secrets absent from the log, data intact after `compose down` + `-SkipBuild`. Cleans up with `down -v` **only** in the throwaway runner, at the very end. |
| `scripts/windows/check_stack.sh` | 133 lines, 38 assertions. PowerShell 7 on Linux with the real stack: refusals before first start, first non-demo start, `.env` hash stability, owner-probe row surviving the demo switch, demo counts 36/0/0/0, loopback-only (`compose port`, plus the host's own IP answering `000`), second start, stop/start persistence, new containers on the old volume, `check`/`migrate --check`/`makemigrations --check`, a database outage reported as `500` and healed, demo seeding refused in a non-demo database, a lost `.env` never replacing the volume password, data following `.env` when the folder is renamed (volume name from `compose config`), and no `Traceback`/`ERROR`/`CRITICAL` in the web log. |
| `docs/LOCAL_REVIEW.md` | 80 lines. Documents Start/Status/Stop, `-Demo`, `-SkipBuild`, `-Lines`, data-location rules, what the demo contains, staff-account creation, an 8-row troubleshooting table, and says in plain words that Docker Desktop and Windows 11 are **not** covered by any automated test. |
| `compose.yaml` | 45 lines, two services. `db` `postgres:16` with `pg_isready` healthcheck, `127.0.0.1:${POSTGRES_PORT:-5432}:5432`, named volume `postgres_data`; `web` built from the repository, `127.0.0.1:8000:8000`, `depends_on: service_healthy`, `restart: on-failure`; every required variable uses `${VAR:?}`. No healthcheck on `web` (readiness is the HTTP poll in Start). |
| `.env.example` | 28 lines. Documents every variable Compose reads (checked programmatically: 0 undocumented), including `DAROOBANK_DEMO_DATA=0` and the commented proxy/HSTS options. |
| `daroobank/settings.py` (dev/prod) | Debug-on defaults; `DEMO_DATABASE = is_demo_name(NAME)`; `raise ImproperlyConfigured` when a demo database is opened with debug off; `DEMO_DATA_ENABLED = DEBUG and DAROOBANK_DEMO_DATA == '1'`; non-debug requires a shaped secret (50–512 chars, ≥5 distinct, printable ASCII, not `django-insecure-`) and explicit hosts. |
| `daroobank/demo_data.py`, `seed_demo_data.py` | See §4. Guards, advisory lock, idempotency marker on `source_url`, occupied-database check over 8 models **and** the user model; the command refuses outside debug before touching the database. |
| `Dockerfile.production` | `python:3.11-slim`, hashed installs from three lock files, `collectstatic` at build with placeholder settings, `USER 10001`, code owned by root, `HEALTHCHECK` via `deploy/healthcheck.py`, `CMD` Gunicorn — **no migration at start, nothing published, nothing deployed**. |
| `deploy/gunicorn.conf.py` | Refuses `DAROOBANK_DEBUG=1` and `WEB_CONCURRENCY < 1` by name; `forwarded_allow_ips = ''`; no access log; structured stderr logging. |
| `deploy/check_image.sh`, `deploy/scan_image.sh` | Image probe (secrets in env/history, refusal of `DAROOBANK_DEBUG=1` and `WEB_CONCURRENCY=0`, least-privilege SQL role, redirects, search, 404, closed staff portal, no secret in logs) and the scan itself (§6). |

## 4. Demo isolation — re-run today on PostgreSQL 16.2

Environment of this run: Debian 12 sandbox, Python 3.11.2, Django 5.2.20, psycopg 3.3.9, **PostgreSQL
16.2** (matches `postgres:16`), four freshly created databases
(`daroobank_final_demo`, `daroobank_final_dev`, `daroobank_final_busy_demo`,
`daroobank_final_race_demo`). Exact outputs:

| # | Check | Command shape | Result |
|---|---|---|---|
| 1 | Migrations on a demo database | `migrate --noinput` | ok |
| 2 | First seed | `seed_demo_data` | `Added 36 fabricated products.` — count **36** |
| 3 | Re-seed is idempotent | `seed_demo_data` again | `The demo records are already there; nothing was changed.` — count **36** |
| 4 | No price, clinical text, source claim or account | ORM count | `prices 0 price_candidates 0 clinical 0 sources 0 users 0` |
| 5 | Concurrent seeds | two `seed_demo_data` processes at once on an empty demo database | one `Added 36 fabricated products.`, one `The demo records are already there; nothing was changed.`, final count **36** (advisory lock holds) |
| 6 | Normal database + demo flag | `POSTGRES_DB=daroobank_final_dev DAROOBANK_DEMO_DATA=1 seed_demo_data` | **exit 1**, `The database name must end in "_demo". No other database is ever changed.`, that database still holds **0** products |
| 7 | Occupied demo database | demo database with one account | **exit 1**, `This database already holds other records, so nothing was added.`, products **0** |
| 8 | Demo flag off | demo name, `DAROOBANK_DEMO_DATA=0` | **exit 1**, `Set DAROOBANK_DEMO_DATA=1 to ask for demo data.` |
| 9 | Debug off, demo database, settings | `DAROOBANK_DEBUG=0` + demo name | **exit 1**, `ImproperlyConfigured: A demo database holds fabricated records and may only be opened in debug` (raised while settings load, before any query) |
| 10 | Debug off, seed command | `DAROOBANK_DEBUG=0 … seed_demo_data` | **exit 1**, `CommandError: Demo data is for the local review build. DAROOBANK_DEBUG is not 1.` |

Loopback binding, three independent observations:

* `compose.yaml` publishes `127.0.0.1:8000:8000` and `127.0.0.1:${POSTGRES_PORT:-5432}:5432` — checked
  programmatically over the parsed YAML: every published port starts with `127.0.0.1:`.
* The development image itself binds `0.0.0.0:8000` *inside* its container, which is unreachable
  from off-host because the only published host address is loopback (CI asserts
  `docker compose port web 8000` = `127.0.0.1:8000` and that the runner's own IP answers `000`).
* Measured here: a `runserver` bound to `127.0.0.1:8011` showed exactly one socket,
  `LISTEN 0 10 127.0.0.1:8011` (`ss -ltnp`). A request to the sandbox's own interface address
  `169.254.0.21:8011` was answered by the sandbox's port forwarder with `400`, not by the
  application — an artefact of this host, not of the project, and the reason the project's own CI
  checks the socket/`compose port` rather than a proxy.

## 5. Script-by-script test matrix

Legend — **CI-Win**: `windows-scripts` job (Windows Server 2025, PowerShell 5.1). **CI-PS7**:
`local-review` job (`check_stack.sh`, PowerShell 7, real containers). **Static**: 53-assertion
conformance audit re-run at this SHA (`53/53 pass`). **Local**: executable in this sandbox?

| Behaviour | Start | Status | Stop | Covered by | Result |
|---|---|---|---|---|---|
| Refuses when `.env` is absent (Status/Stop) | — | ✓ | ✓ | CI-Win (`Test-Scripts.ps1`), CI-PS7 | pass |
| Refuses Windows containers, stopped engine, missing `docker compose` | ✓ | ✓ | ✓ | CI-Win (stand-in returns `windows`/no engine) | pass |
| **Refuses a missing `docker` binary** | ✓ | ✓ | ✓ | **none** — `docker` is a function in `Test-Scripts.ps1`, a real binary on the runners | **untested (gap A)** |
| Refuses a volume that exists without `.env`, and names it | ✓ | — | — | CI-Win, CI-PS7 | pass |
| Creates `.env` with random secrets, no BOM, no CRLF | ✓ | — | — | CI-Win (asserts hex shapes, first byte `#`, no `\r`), CI-PS7 | pass |
| Refuses `replace-with-` placeholders | ✓ | — | — | Static (code), not exercised | pass (by inspection) |
| Never prints a secret | ✓ | ✓ | ✓ | CI-Win (recorder log), CI-PS7 (`grep` of the run log), Static | pass |
| Port 8000 in use → refusal | ✓ | — | — | CI-Win (binds a listener on 8000) | pass |
| Picks a free `POSTGRES_PORT` | ✓ | — | — | Static; CI-PS7 starts with the default port | pass (by inspection) |
| `config --quiet` → `build` → `up db` → `up web` ordering | ✓ | — | — | CI-Win asserts the recorded order | pass |
| Waits for a DB-reading page (200) before declaring ready | ✓ | — | — | CI-PS7 (start/restart), CI-Win (starts a real `http.server`) | pass |
| Creates `daroobank_demo` only when the volume lacks it | ✓ | — | — | CI-Win (exact argument vector), CI-PS7 | pass |
| Seeds only with `DAROOBANK_DEMO_DATA=1` | ✓ | — | — | CI-Win (exactly one `seed_demo_data` call), CI-PS7 | pass |
| `-Demo` changes exactly two `.env` lines | ✓ | — | — | CI-Win (byte comparison) | pass |
| Rejects a wrong database name in demo mode | ✓ | — | — | CI-PS7 (`refused 'The database name must end in "_demo"'`) | pass |
| Second start keeps `.env` and the data | ✓ | — | — | CI-Win (file equality), CI-PS7 (sha256 + row counts), CI-Win-real (hash + 36 products) | pass |
| `-SkipBuild` starts the last image | ✓ | — | — | CI-PS7, Test-RealStack | pass |
| Path with spaces and Persian characters | ✓ | ✓ | ✓ | Test-RealStack (temp dir `Owner دارو\daroobank.com`) | pass (Windows Server) |
| Status reports a working site, exit 0 | — | ✓ | — | CI-Win, CI-PS7, Test-RealStack | pass |
| Status reports a stopped site / DB outage, exit 1 | — | ✓ | — | CI-Win, CI-PS7 (`it answers with an error (500)`), Test-RealStack | pass |
| Status changes nothing | — | ✓ | — | Static (only `ps`, `logs`, one GET) | pass |
| Stop keeps volume and data, exit 0 | — | — | ✓ | CI-Win (no `down`/`-v`/`volume` in the recorded calls), CI-PS7 (row survives) | pass |
| Stop is refused before the first start | — | — | ✓ | CI-Win | pass |
| Data follows `.env` when the folder is renamed | ✓ | — | — | CI-PS7 (`compose config` volume name + `volume inspect`) | pass |
| Repeated start/stop cycles | ✓ | ✓ | ✓ | CI-PS7 (start → stop → start), Test-RealStack (start → stop → status → start) | pass |
| Owner scripts never contain `down -v`, `volume rm`, `prune` | ✓ | ✓ | ✓ | `test_local_review.py::WindowsScriptTests`, Static | pass |
| Scripts stay ASCII (PowerShell 5.1 ANSI reading) | ✓ | ✓ | ✓ | `test_local_review.py`, Static | pass |

**Capabilities this sandbox does not have, stated once and not worked around:** no `docker`
binary, no Docker daemon, no PowerShell (`pwsh`/`powershell`), no Windows, no container registry
access, no Grype. Therefore **no PowerShell script was executed here** and **no container was
built or run here**. Every PowerShell/Compose result in this matrix is CI evidence at the same
SHA plus static reading; nothing in this report claims otherwise.

## 6. Production image scan — what was re-read, what could not be re-run

**The scan could not be re-run in this sandbox** (no Docker to build or save the image, and no
registry access: `registry-1.docker.io` and `auth.docker.io` both fail from here). It was
therefore re-read from the scan step of the `compose` job **at the exact SHA**, which is the most
recent authoritative run of this tooling against this tree:

| Field | Value | Source |
|---|---|---|
| Scan tool | **Grype 0.124.0**, pinned by digest `anchore/grype@sha256:1f1dad75…f71da2` | `deploy/scan_image.sh` |
| Vocabulary | current, downloaded on every run (`GRYPE_DB_CACHE_DIR=/tmp/db`) | `deploy/scan_image.sh` |
| Image | `daroobank-production-check`, built by `deploy/check_image.sh` from `Dockerfile.production` | `Dockerfile.production` |
| Base image | **`python:3.11-slim`** — a *tag*, not a digest; the digest resolved at build time is not recorded anywhere in the repository or in the CI annotation | `Dockerfile.production` |
| Detected distro | `debian 13.8` | CI annotation (check run 159788388331) |
| Total findings | **215** | CI annotation |
| Critical / High / Medium / Low / Negligible | **2 / 64 / 81 / 13 / 55** | CI annotation |
| High+Critical **with** a fix | **0** — the script exits 1 if any exists, and the step passed | `deploy/scan_image.sh` logic + job conclusion |
| High+Critical **without** a fix | **23** (2 Critical, 21 High) — 20 `wont-fix`, 3 `not-fixed` | CI annotation, counted |

The 23 unfixed High/Critical identifiers, exactly as CI named them:

* **Critical (2, all `not-fixed`)**: `CVE-2026-151128`, `CVE-2026-151129` — `perl-base 5.40.1-6+deb13u1`.
* **High (21)**: `CVE-2025-69720` (ncurses), `CVE-2026-102010` (gcc-14 runtime: `gcc-14-base`,
  `libgcc-s1`, `libstdc++6`), `CVE-2026-119373`, `CVE-2026-119374`, `CVE-2026-119379`,
  `CVE-2026-119586`, `CVE-2026-154739`, `CVE-2026-154740` (all `libsqlite3-0`),
  `CVE-2026-120664` (`libssl3t64`, `openssl`, `openssl-provider-legacy`), `CVE-2026-146837`,
  `CVE-2026-146838` (`libc6`, `libc-bin`), `CVE-2026-54369`, `CVE-2026-54370` (`libacl1`),
  `CVE-2026-76642`, `CVE-2026-78408`, `CVE-2026-78409`, `CVE-2026-78410` (util-linux family),
  `CVE-2026-148636`, `CVE-2026-82560`, `CVE-2026-9538`, `CVE-2026-95619` (`perl-base`).
  States: 19 `wont-fix` + `CVE-2026-148636` `not-fixed`; the three `not-fixed` overall are the two
  Criticals plus `CVE-2026-148636`.

Interpretation, stated carefully:

* The **production image is not production-ready** and no local demo result changes that. It has
  never been published or deployed; nothing here pushes it.
* Nothing High or Critical is *fixable* today: the base tag has moved past every fixed finding, so
  the remaining 23 are Debian's own unfixed reports (`wont-fix`/`not-fixed`). The remedy is a
  decision, not a rebuild: accept them, or move to a smaller base (distroless/`-slim` without perl,
  with the runtime packages trimmed).
* The **local review build is unaffected**: it runs the *development* image (`Dockerfile`), with
  debug on, loopback-only, throwaway data, and is never exposed off the machine.

## 7. The two known follow-ups

Both live in `scripts/windows/*.ps1`, which this sandbox **cannot execute** (no PowerShell), and
both would need a session on `arena/c7918616-daroobank-com` to land. The mission allows a patch
"only if it is isolated and fully testable"; on this host neither can be executed at all, so:

### A. Regression test for "Docker is not installed"

* **Status: not applied, not testable here.** `Test-Scripts.ps1` defines `docker` as a *function*,
  so `Get-Command docker` always succeeds and the first refusal in `Common.ps1` never runs; the
  Windows runners always have `docker.exe`, so `Test-RealStack.ps1` cannot reach it either. It is
  the very first message a brand-new owner without Docker sees.
* **Proposed test** (append inside the existing `try { }` block of `Test-Scripts.ps1`, after the
  "used port" assertion). `Start-Job` runs in a fresh runspace, so the `docker` function above is
  **not** inherited; an empty `PATH` removes `docker.exe`. Written for Windows PowerShell 5.1 —
  no `Start-Process -Environment`, which only PowerShell 7.4 has:

```powershell
    # The first thing a new owner without Docker sees. A job has its own runspace, so the
    # docker function above is not inherited; an empty PATH removes docker.exe as well.
    $empty = Join-Path ([IO.Path]::GetTempPath()) ([Guid]::NewGuid())
    New-Item -ItemType Directory $empty | Out-Null
    $marker = Join-Path $empty 'exit.txt'
    $job = Start-Job -ScriptBlock {
        param($dir, $bare, $marker)
        Set-Location $dir
        $env:PATH = $bare
        $env:PSModulePath = $bare
        & (Join-Path $dir 'scripts\windows\Start-DarooBank.ps1') *> (Join-Path $bare 'out.txt')
        $LASTEXITCODE | Set-Content $marker
    } -ArgumentList $root, $empty, $marker
    $job | Wait-Job | Out-Null
    $job | Receive-Job
    Remove-Job $job
    Assert ((Get-Content $marker) -eq '1') 'a missing Docker executable is refused with exit code 1'
    Assert ((Get-Content (Join-Path $empty 'out.txt') -Raw) -match 'Docker was not found') 'the refusal names Docker'
```

  It must be run on the real Windows runner before it is trusted: `Start-Job` behaviour on a
  hosted runner, and `docker.exe` presence, cannot be reproduced in a Linux sandbox — which is
  exactly why it is not applied blind from here.
* **Risk of the change:** none to the shipped scripts; it adds an assertion only.

### B. Clearing `DAROOBANK_DEMO_DATA` when switching back from the demo database

* **Status: not applied, not testable here.** Today, changing only `POSTGRES_DB` from
  `daroobank_demo` back to `daroobank_dev` leaves `DAROOBANK_DEMO_DATA=1`. The result is *safe*
  (the name guard refuses — proven in §4 row 6) but confusing: the site comes up, then `Start`
  exits 1 with "the site runs, but the demo data was refused". `docs/LOCAL_REVIEW.md` tells the
  owner to change both lines.
* **Proposed minimal change** in `Start-DarooBank.ps1`, after the existing
  `Select-DemoDatabase` function and in the main block:

```powershell
# A .env that names a normal database must not keep asking for demo data: the seed
# would be refused after the site is already up, which reads like a broken start.
function Clear-DemoFlag([string]$Text) {
    if ((Get-EnvValue $Text 'POSTGRES_DB') -like '*_demo') { return $Text }
    if ((Get-EnvValue $Text 'DAROOBANK_DEMO_DATA') -ne '1') { return $Text }
    $Text = Set-EnvValue $Text 'DAROOBANK_DEMO_DATA' '0'
    Save-EnvFile $Text
    Write-Host 'Turned demo data off: this .env names a database that is not a demo one.'
    return $Text
}
```

  and in the main block, replacing the single line
  `if ($Demo) { $settings = Select-DemoDatabase $settings }`:

```powershell
    if ($Demo) { $settings = Select-DemoDatabase $settings } else { $settings = Clear-DemoFlag $settings }
```

  The later `if ((Get-EnvValue $settings 'DAROOBANK_DEMO_DATA') -eq '1')` then skips the seed, so
  the start completes with exit 0. The mirror assertion belongs in `Test-Scripts.ps1` next to the
  existing demo assertions:

```powershell
    # Only the database line changed: the demo flag must not survive it.
    $mixed = (Get-Content $envPath -Raw).Replace('POSTGRES_DB=daroobank_demo', 'POSTGRES_DB=daroobank_dev')
    [IO.File]::WriteAllText($envPath, $mixed, (New-Object Text.UTF8Encoding $false))
    Clear-Calls
    Assert ((Run 'Start' @{SkipBuild = $true}) -eq 0) 'a normal database with a stale demo flag still starts'
    Assert ((Get-Content $envPath -Raw) -match '(?m)^DAROOBANK_DEMO_DATA=0$') 'the stale demo flag is cleared'
    Assert (-not @(Get-Calls | Where-Object { $_ -match 'seed_demo_data' })) 'no seed is attempted'
```

  plus one sentence in `docs/LOCAL_REVIEW.md` (§ "Start") saying the flag is cleared automatically.
* **Risk of the change:** small and bounded — it writes one line of `.env`, only when the database
  name is not a demo name and the flag is `1`, and it removes an abort path rather than adding
  behaviour. It changes a documented instruction, so the guide, the test and the script must move
  together. Not applied from a sandbox that cannot run a single line of PowerShell.

## 8. Windows 11 + Docker Desktop — status

> **NOT TESTED — actual Windows 11 Docker Desktop environment unavailable.**

* This sandbox is Debian 12 with no Docker, no PowerShell and no Windows; the network allowlist
  excludes `release-assets.githubusercontent.com` (so even PowerShell 7 could not be fetched) and
  the container registries.
* The CI `windows-scripts` job is **Windows Server 2025 build 26100** with an Ubuntu WSL 2
  distribution's `dockerd` behind the real `docker.exe`. It exercises the scripts, the Compose
  file, the documented commands and a Persian/spaced path — and it is **not** Docker Desktop, and
  **not** Windows 11. It is not accepted as a substitute here.
* The only remaining authority on Windows 11 + Docker Desktop is the owner's own workstation,
  following §9 below.

## 9. Windows 11 manual procedure — copy/paste for the owner

Everything below is safe: it creates one Docker volume, starts two containers, stops them, and
ends with cleanup that touches **only** this project's own resources. It never runs
`docker compose down -v`.

### 9.1 Capture the environment (paste the output into the review record)

```powershell
# 1. Windows version and build
Get-ComputerInfo | Select-Object WindowsProductName, WindowsVersion, OsBuildNumber, OsArchitecture

# 2. Docker Desktop, Docker Engine and Compose
docker version
docker compose version

# 3. PowerShell
$PSVersionTable | Format-List

# 4. WSL 2 and the Docker Desktop engine
wsl --status
wsl --list --verbose
docker context ls
```

Expected: `docker version` shows a `Server` section with `OS/Arch: linux/amd64` (if it prints
`Server: ERROR` the engine is not running), `wsl --status` reports version 2, and
`wsl --list --verbose` shows `docker-desktop` on VERSION 2.

### 9.2 Use a path with spaces and Persian characters

```powershell
$root = Join-Path $env:USERPROFILE 'داریو بانک\daroo review'
New-Item -ItemType Directory -Force $root | Out-Null
git clone https://github.com/daroobankcom-lab/daroobank.com.git (Join-Path $root 'daroobank.com')
Set-Location (Join-Path $root 'daroobank.com')
git checkout arena/c7918616-daroobank-com
git rev-parse HEAD          # must print 7ccb0d7bc87eef31b5f146d388b170c52c8326f1
```

### 9.3 First start with fabricated data

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\windows\Start-DarooBank.ps1 -Demo
```

Expect: `Created .env with new random secrets…` (never the values), the build, then
`DarooBank is ready: http://127.0.0.1:8000`.

### 9.4 Check the demo build in the browser

1. Open <http://127.0.0.1:8000>. A **red banner** must be visible at the top of every page, in
   Persian and English.
2. Search for `ساختگی` — 36 fabricated products over two pages.
3. Open one product: `DEMO-0001`, source `https://demo.example/…`.
4. Open <http://127.0.0.1:8000/prices/>: one sample row, `۱۱۱٬۰۰۰ ریال`, labelled
   `مبلغ ساختگی، تأییدنشده`.
5. Confirm the demo contains no accounts, prices or clinical text (§4 row 4).

### 9.5 Confirm it is reachable from this computer only

```powershell
docker compose port web 8000            # must print 127.0.0.1:8000
docker compose port db 5432             # must print 127.0.0.1:<POSTGRES_PORT>
(Get-NetIPAddress -AddressFamily IPv4 | Where-Object IPAddress -notlike '127.*').IPAddress |
  ForEach-Object { "$_ -> " + (try { (Invoke-WebRequest "http://$_`:8000/" -TimeoutSec 3).StatusCode } catch { 'refused' }) }
```

Every non-loopback address must report `refused`.

### 9.6 Status, with secrets redacted

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\windows\Status-DarooBank.ps1
```

Paste the output only after redacting, e.g.:

```powershell
(Get-Content .env) -replace '(?m)^(DAROOBANK_SECRET_KEY|POSTGRES_PASSWORD)=.*', '$1=<redacted>' |
  Set-Content .env.redacted
```

**Never** paste `.env` itself. The scripts themselves print no secret — worth confirming: search
the status output for the two values from `.env` and expect no match.

### 9.7 Stop, restart, and prove the data survived

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\windows\Stop-DarooBank.ps1
powershell -ExecutionPolicy Bypass -File .\scripts\windows\Status-DarooBank.ps1   # expect exit code 1
docker volume ls                                                                   # the project volume still exists
powershell -ExecutionPolicy Bypass -File .\scripts\windows\Start-DarooBank.ps1 -SkipBuild
# browser: the same 36 products are still there, and .env was not rewritten
Get-FileHash .env
powershell -ExecutionPolicy Bypass -File .\scripts\windows\Status-DarooBank.ps1   # expect exit code 0
```

Record the two status exit codes (`$LASTEXITCODE`) — they are the point of the run.

### 9.8 Final cleanup that destroys nothing unrelated

```powershell
# Stop this project's containers; keeps the volume, the .env and the data.
powershell -ExecutionPolicy Bypass -File .\scripts\windows\Stop-DarooBank.ps1

# Inspect what this project owns before deciding anything:
docker compose ps -a
docker compose config --format json | ConvertFrom-Json | ForEach-Object { $_.volumes }
docker volume ls
```

Only if the review data is genuinely disposable, and only for this project, the owner may run
`docker compose down --volumes` **in the project folder** — an explicit, deliberate act that
deletes exactly one named volume (`<COMPOSE_PROJECT_NAME>_postgres_data`). `docker system prune`,
`docker volume prune` and Docker Desktop's "Clean / Purge data" are **out** of scope: they reach
other projects' containers, images and volumes. If in doubt, leave the volume; it costs disk, not
safety.

### 9.9 What to send back

1. The §9.1 output (Windows build, Docker Desktop, Engine, Compose, PowerShell, WSL 2, context).
2. The `git rev-parse HEAD` line.
3. The first-start output, redacted as in §9.6.
4. The two status exit codes from §9.7.
5. The `docker compose port` lines from §9.5.
6. One screenshot of the home page with the red banner.

## 10. Browser and restore results in this review

| Run | Command | Result |
|---|---|---|
| Isolated Chromium suite | `DAROOBANK_BROWSER_TESTS=1 manage.py test daroobank.test_browser --settings=daroobank.browser_test_settings` | **1 test, OK, 173.081 s** — `browser checks passed (Chromium 153.0.8010.0, widths 320/390/768/1440)`; the only axe line is a manual-review `color-contrast` notice on a decorative `aria-hidden` span |
| Restore drill | `DAROOBANK_RESTORE_TESTS=1 manage.py test daroobank.test_synthetic_restore daroobank.test_backup_recovery_plan.StaleArchiveReplayTests --settings=daroobank.restore_test_settings` with **local `pg_dump`/`pg_restore` 16.2** | **6 tests, OK, 21.731 s** |
| Encrypted restore probe | `DAROOBANK_ENCRYPTED_RESTORE_TESTS=1 manage.py test daroobank.test_synthetic_encrypted_restore daroobank.test_synthetic_restore_guard --settings=daroobank.restore_test_settings` | **11 tests, OK, 13.834 s** |
| Full suite, CI-shaped | `manage.py test --settings=daroobank.synthetic_test_settings -v 1 --noinput` | **Ran 2175 tests in 1139.909 s — OK (skipped=10)** (run during this review, at this SHA) |
| Static conformance audit | 53 assertions over the scripts, Compose, `.env.example`, settings, templates, CI wiring | **53/53 pass** |
| `npm audit` of the browser harness | `npm ci --prefix tests/browser --ignore-scripts` | `added 22 packages … found 0 vulnerabilities` |
| Demo build over HTTP and in Chromium | `node tests/browser/local_review.cjs` against the running demo server | **`Local review checks passed.`** — 12 screenshots written (6 pages × 390/1280 px) |
| RTL/banner sweep, 4 widths | own script: 6 pages × 390/768/1024/1440 | **24/24 renders pass** — every page `dir=rtl`, `lang=fa`, banner visible with `background-color: rgb(122, 31, 31)`, **0 px** horizontal overflow, no console error, no response ≥ 400 |

The browser rows above were re-run **during this review** against this SHA's tree (the sweep and the
harness both resolved `tests/browser/launch.cjs` inside the `7ccb0d7` worktree), so they do not
depend on the earlier pass.

## 11. Verdict

> **CONDITIONALLY READY — for local review on this machine's stack, with Windows 11 unproven.**

**What is proven at `7ccb0d7…`:** the demo build seeds 36 fabricated products idempotently and
concurrency-safely; every guard refuses with exit code 1 and writes nothing; a normal database and
an occupied demo database are both refused; a demo database cannot be opened with debug off; the
application and database are published on loopback only; 2,175 tests pass on the isolated runner
with restore, encrypted restore and Chromium green; 4/4 CI jobs green on the exact SHA, including
the owner's scripts under Windows PowerShell 5.1 with real containers and a Persian/spaced path;
53/53 static conformance checks pass.

**What is not proven, and is not claimed:** Windows 11 with Docker Desktop (§8 — `NOT TESTED`);
any PowerShell or Compose execution inside this sandbox (§5); a fresh local re-run of the image
scan, and the base image digest (§6); and a production-appropriate security posture for
`Dockerfile.production`, which carries **2 Critical and 64 High findings, 23 of them unfixed**, and
must not be described as production-ready on the strength of a local demo.

**Why "conditionally" and not "ready":** the single decision that remains is the owner's Windows 11
run in §9. Once its six artefacts come back clean, this PR is ready for local review as it stands;
the two follow-ups in §7 are quality improvements, not blockers.

---

### Timestamps

* Review start: `2026-12-25T21:03:52Z`
* Review end: `2026-12-25T21:24:24Z`±1 min (stamped just before the final delivery commit)
* Active work: ~24 minutes of 110 allowed; ≈19 min of it was the full suite running in the background (started 21:04:43Z, finished 21:24:01Z) while the rest of the checks ran in parallel.
