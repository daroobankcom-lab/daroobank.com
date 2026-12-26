# AI-06 — Windows 11, Docker Desktop and local-review delivery: final handoff

**Mission:** continue, verify and hand off the Windows/Docker local-review build carried by PR #36.
**Author:** AI-06 (continuation session).
**Date:** 2026-12-25.
**Report status:** complete as far as this sandbox allows; the two limits are named in §2 and §9.

---

## 1. What was verified, and against which exact commit

| Item | Value |
|---|---|
| PR | [#36](https://github.com/daroobankcom-lab/daroobank.com/pull/36) — open, not draft, mergeable |
| Head branch | `arena/c7918616-daroobank-com` |
| Head SHA verified | **`7ccb0d7bc87eef31b5f146d388b170c52c8326f1`** (`7ccb0d7`) — unchanged since the previous AI-06 report, no force-push, no new commits |
| Base | `main` at `ba774e87449e376fcf750c3feff8345403fa6edc` |
| Commits in PR | 22 (`git rev-list --count ba774e8..7ccb0d7`) |
| Files in PR | 119 (`gh pr diff 36 --name-only \| wc -l`) |
| Review comments / issue comments on PR #36 | 0 reviews, 0 comments — no reviewer feedback is outstanding |
| CI at this SHA | push run **51676104200** and pull-request run **51676111669**: all four jobs green (§8) |

The PR head was re-read from GitHub, not assumed: `gh pr view 36` reports `headRefOid
7ccb0d7bc87eef31b5f146d388b170c52c8326f1`, identical to the SHA named in the mission. The
branch is mergeable and carried no reviewer feedback.

## 2. Authorization — the one thing this session could not do

**This session is branch-restricted to `arena/4155a4b9-daroobank-com`, which was branched
from `main` at `ba774e8` and does not contain PR #36.** The platform rules for this session
allow commits and pushes to that branch only: no switching, creating or pushing to any other
branch, and no rebase, force-push, `reset --hard`, `clean -fd`, or merge/close of any PR.

PR #36 lives on `arena/c7918616-daroobank-com`. That branch therefore **could not be
extended from here**, and this report is delivered on the session branch plus as a comment on
PR #36. Nothing was pushed anywhere else, nothing was force-pushed, no history was rewritten,
and no file belonging to PR #36 was modified. The verification below was done in a **detached
worktree at `7ccb0d7`** (`git worktree add --detach`), which creates no branch and changes no
existing one.

Practical consequence: **no new code was committed to PR #36 in this session.** The audit
below found no defect in the AI-06 surface that would have required one; the two optional
improvements and the one documentation nuance are written out in §10 so that whoever does hold
the branch can apply them in minutes. If the owner wants those applied by an AI session, that
session must be opened on `arena/c7918616-daroobank-com`.

## 3. Existing work on PR #36 vs. what is new here

### Existing (read, not rewritten)

Sections 11 and 12 of the PR body carry the local-review delivery; the AI-06 files are:

| File | Lines | Role |
|---|---|---|
| `scripts/windows/Common.ps1` | 62 | shared refusals, Docker probe, HTTP status probe |
| `scripts/windows/Start-DarooBank.ps1` | 164 | `.env` creation, Compose validation, build, start, readiness wait, demo switch |
| `scripts/windows/Status-DarooBank.ps1` | 25 | read-only status: `compose ps`, logs, one HTTP GET |
| `scripts/windows/Stop-DarooBank.ps1` | 15 | `docker compose stop` only |
| `scripts/windows/Test-Scripts.ps1` | 121 | Windows PowerShell 5.1 run with a recording stand-in for `docker` |
| `scripts/windows/Test-RealStack.ps1` | 75 | CI-only: real `docker.exe`, Linux containers in WSL 2, Edge |
| `scripts/windows/check_stack.sh` | 133 | PowerShell 7 on Linux against real containers, HTTP + Chromium |
| `docs/LOCAL_REVIEW.md` | 80 | the owner's guide |
| `daroobank/demo_data.py` | 62 | fabricated products, guards, advisory lock |
| `daroobank/management/commands/seed_demo_data.py` | 21 | command wrapper |
| `templates/partials/demo_price_sample.html`, `static/css/demo.css`, `templates/base.html` | 8 / 15 / 4 | the red banner and the unverified sample price |
| `tests/browser/local_review.cjs`, `tests/browser/launch.cjs` | 99 / 38 | HTTP + Chromium check of the running build |
| `.github/workflows/checks.yml` (`local-review`, `windows-scripts` jobs) | +39/−5 | CI wiring |

Nothing in that set was rewritten, renamed or reordered. No file in PR #36 was edited.

### New in this session (verification only)

1. An independent static conformance audit — 53 assertions over the four scripts, `compose.yaml`,
   `.env.example`, `settings.py`, the demo module, the templates and the CI wiring: **53/53 pass** (§7).
2. A real PostgreSQL 16.2 stack stood up in this sandbox (`pgserver`, unix socket), with
   `migrate`, `seed_demo_data`, the three guard refusals, concurrent seeding, and the
   occupied-database refusal executed for real (§5).
3. A real Django development server plus the repository's own Chromium suite
   (`tests/browser/local_review.cjs`, passed) and an independent 4-width RTL sweep — 24 page
   renders, all Persian/RTL, banner visible, zero horizontal overflow, no console or network
   errors (§6).
4. The repository's own test suite in this sandbox (§7) and the CI evidence at the exact SHA (§8).
5. A refreshed reading of the container scan and of the Windows runner versions from the CI
   annotations for this SHA (§8, §9).

## 4. Environment actually used (exact)

| Component | Version / status |
|---|---|
| Sandbox OS | Debian GNU/Linux 12 (bookworm), kernel `6.1.158+`, x86_64, 2 vCPU, 3 GB RAM |
| Python | 3.11.2 |
| Django | 5.2.20 (from `requirements.txt` with hashes) |
| psycopg | 3.3.9 (binary), server **PostgreSQL 16.2** (matches `postgres:16`) |
| Node / npm | v22.22.3 / 10.9.8 |
| Chromium | packaged `@sparticuz/chromium` 153.0.0 through `playwright-core` 1.65.1 |
| **Docker CLI / daemon** | **not installed in this sandbox** (`docker: command not found`) |
| **PowerShell (`pwsh`, `powershell`)** | **not installed in this sandbox** |
| Windows 11 + Docker Desktop | **not available** |
| `trivy` / `grype` | not installed |

The sandbox network allowlist (github.com, api.github.com, codeload, npm, PyPI) does **not**
include `release-assets.githubusercontent.com` or the Docker registry, so the PowerShell 7
tarball, the Grype/Trivy binaries and any container image were unreachable here:
`curl …/powershell-7.7.1-linux-x64.tar.gz` fails with `SSL_ERROR_SYSCALL`, and `gh run view
--log` fails against `results-receiver.actions.githubusercontent.com`. That is why §9 records
`NOT TESTED` for the local execution of the PowerShell scripts and of Docker, and why the
PowerShell/Docker evidence in this report is CI-based, quoted from the annotations and step
conclusions of run 51676111669 rather than from a log I could read.

## 5. Demo isolation — proven on a real PostgreSQL database

All of the following ran against PostgreSQL 16.2 in this sandbox. Database names, row counts
and exit codes are the actual outputs.

| Claim | Test | Result |
|---|---|---|
| The demo database is a separate database | created `daroobank_local_demo` beside `daroobank_reviewrun`; listing shows both | PASS |
| Seeding creates 36 fabricated products | `manage.py seed_demo_data` → `Added 36 fabricated products.`; `ProductPresentation.objects.count()` → 36 | PASS |
| Re-seeding is idempotent | second run → `The demo records are already there; nothing was changed.`; count stays 36 | PASS |
| Nothing is written twice even under a race | two `seed_demo_data` processes started concurrently on an empty demo database → one `Added 36`, one `…already there…`; final count **36** (the `pg_advisory_xact_lock` holds) | PASS |
| No price, clinical text or account is created | after seeding: `PriceObservation 0`, `PriceCandidate 0`, `ClinicalDraft 0`, `SourceClaim 0`, `auth_user 0` | PASS |
| The normal database is never touched | with `DAROOBANK_DEMO_DATA=1` and `POSTGRES_DB=daroobank_reviewrun`, seed exits **1** with `The database name must end in "_demo". No other database is ever changed.`; `daroobank_reviewrun` still holds **0** products | PASS |
| Debug-off demo invocation is rejected (command) | `DAROOBANK_DEBUG=0 … manage.py seed_demo_data` → exit 1, `Demo data is for the local review build. DAROOBANK_DEBUG is not 1.` | PASS |
| Debug-off demo invocation is rejected (settings, before any query) | `DAROOBANK_DEBUG=0` with `POSTGRES_DB=daroobank_local_demo` → `ImproperlyConfigured: A demo database holds fabricated records and may only be opened in debug` | PASS |
| The opt-in flag is required | demo database name + `DAROOBANK_DEMO_DATA=0` → exit 1, `Set DAROOBANK_DEMO_DATA=1 to ask for demo data.` | PASS |
| A demo database that already belongs to somebody is refused | demo database with one account → exit 1, `This database already holds other records, so nothing was added.`; products still 0 | PASS |
| The banner is on every reachable page | HTTP sweep on the live demo server: `/`, `/about/`, `/search/`, `/search/?q=ساختگی`, `/prices/`, `/staff/login/`, `/products/1/` → all 200 with `class="demo-banner"` | PASS |
| The banner is *absent* on a normal database | `DemoLabelTests` (`test_local_review.py`, 11 tests) run locally: OK | PASS |
| The sample price is fabricated, unverified and not stored | `/prices/` renders `۱۱۱٬۰۰۰ ریال` with `مبلغ ساختگی، تأییدنشده` inside `demo-price-sample`; the row is absent from `pricing_priceobservation` (count 0); the ordinary "no unverified or fabricated price is shown" paragraph is suppressed only in demo mode | PASS |
| Demo data supports a second result page | `/api/v1/search/?q=ساختگی` → 30 rows + `next_cursor`; page 2 → 6 rows, `next_cursor: null` (36 = 30 + 6) | PASS |
| Fabricated provenance is unmistakable | every row: `name_fa` contains `ساختگی`, `source_name` contains `ساختگی`, `source_url` starts `https://demo.example/` (reserved, never resolves), IRC prefix `DEMO-` | PASS |

**Known, documented nuance:** in debug the site's own error templates are not used — Django's
technical 404 page is — so a wrong address shows an English "Page not found" without the banner.
`docs/LOCAL_REVIEW.md` lists this under "If something goes wrong" as expected behaviour. In
non-debug the site's fixed Persian error pages would be used, but a demo database cannot be
opened in non-debug at all (§5 above), so the two never meet. It is not a safety gap: the
banner's contract is the *database name*, and a demo database can only ever be served in debug.

## 6. Browser, RTL and responsive evidence (real Chromium, real server, real demo database)

Server: `manage.py runserver` on the demo database, `127.0.0.1:8000`, Django 5.2.20.
Browser: packaged Chromium (headless) through the repository's own `tests/browser/launch.cjs`.

**Repository suite** — `node tests/browser/local_review.cjs` → `Local review checks passed.`
That check covers: search API finds a demo product; the banner on `/`, `/about/`, `/search/`,
the search results, the product page, `/prices/` and `/staff/login/`; the product API carries the
`demo.example` source; `/api/v1/openapi.json`; `site.css`, `site.js` and `Vazirmatn.woff2` served;
404 for an unknown page and an unknown product; `/staff/` redirecting to the login; and each page
rendered in Chromium at 390 px and 1280 px with no failed request, no console error and no
cross-host request. Screenshots were written for all six pages at both widths.

**Independent 4-width sweep** (this session) — 6 pages × 4 widths = **24 renders**:

| Width | Pages | `dir`/`lang` | Banner visible (computed style `rgb(122, 31, 31)`) | Horizontal overflow |
|---|---|---|---|---|
| 390 px | `/`, `/about/`, `/search/`, `/search/?q=…`, `/prices/`, `/staff/login/` | `rtl` / `fa` | yes, on all 6 | 0 px |
| 768 px | same 6 | `rtl` / `fa` | yes, on all 6 | 0 px |
| 1024 px | same 6 | `rtl` / `fa` | yes, on all 6 | 0 px |
| 1440 px | same 6 | `rtl` / `fa` | yes, on all 6 | 0 px |

No page produced a console error or a response ≥ 400 in the sweep. Persian headings render
right-to-left with the Vazirmatn face; the banner keeps its Persian sentence first and its
English sentence in `<span lang="en" dir="ltr">`, so the bidi run does not break at mobile
width. Screenshots of the home page at 390 px and 1280 px and of `/prices/` were inspected
visually, not only asserted.

## 7. Test suites run locally in this sandbox

| Run | Command | Result |
|---|---|---|
| Full suite, the way CI runs it | `manage.py test --settings=daroobank.synthetic_test_settings -v 1 --noinput` | **Ran 2175 tests in 1143.441 s — OK (skipped=10)** |
| Demo/local-review tests | `manage.py test daroobank.test_local_review` | **11 tests, OK** (0.310 s) |
| Isolated restore drill | `DAROOBANK_RESTORE_TESTS=1 manage.py test daroobank.test_synthetic_restore daroobank.test_backup_recovery_plan.StaleArchiveReplayTests --settings=daroobank.restore_test_settings` (local `pg_dump`/`pg_restore` 16.2 on `PATH`) | **6 tests, OK** (20.9 s) |
| Encrypted restore probe | `DAROOBANK_ENCRYPTED_RESTORE_TESTS=1 manage.py test daroobank.test_synthetic_encrypted_restore daroobank.test_synthetic_restore_guard --settings=daroobank.restore_test_settings` | **11 tests, OK** (11.9 s) |
| Isolated Chromium suite | `DAROOBANK_BROWSER_TESTS=1 manage.py test daroobank.test_browser --settings=daroobank.browser_test_settings` | **1 test, OK** (146.6 s) — `browser checks passed (Chromium 153.0.8010.0, widths 320/390/768/1440)` |
| Browser suite against the live demo server | `node tests/browser/local_review.cjs` | passed |
| Static conformance audit | 53 assertions (§3) | **53/53 pass** |
| Full suite, plain settings (for attribution only) | `manage.py test` | 2175 tests, 1146.313 s, **FAILED (failures=6, errors=13, skipped=10)** — see below |

The 2175/OK figure matches the number in the PR body for this SHA (`Ran 2175 tests in
1036.787s`, `OK (skipped=10)`) on a completely different machine, database and clock — the count
is genuinely this tree's, not copied from another PR. The one axe line the Chromium suite prints
(`color-contrast` on `.header-cta > span[aria-hidden="true"]`) is a *manual-review* notice on a
decorative, `aria-hidden` span, and the suite still passes; it is not a failure.

The ten skips are the same opt-in exercises CI runs under their own settings: the restore drill
(6), the encrypted restore probe (11, counting the guard tests that always run), the Chromium
suite (1) and a search-index benchmark that neither CI nor this sandbox runs (the local
PostgreSQL build has no `pg_trgm`). All of them were executed here with their own settings and
passed (table above), except the benchmark.

The plain-settings run is **not** a regression report: the isolated exercises in this repository
run through `daroobank/isolated_test_runner.py`, which creates a fresh
`test_daroobank_synthetic_<32 hex>` database. Started with plain settings, those suites raise
`RuntimeError: Migration probe requires a disposable isolated synthetic database` in `setUp`
(13 errors and 3 failures), and one further failure
(`catalog.test_projection_repair_stdin`) fails on exactly that database name. Two more
(`daroobank.test_deployment_readiness`, `daroobank.test_monitoring_response_plan`) read the live
environment and differ because this sandbox exported a `DAROOBANK_SECRET_KEY`. The same SHA is
green in CI, where the suite is started with `--settings=daroobank.synthetic_test_settings`
and without those variables — which is why the CI-shaped run above is the one that counts.

## 8. CI evidence at `7ccb0d7` (exact run IDs)

| Run | Event | Conclusion |
|---|---|---|
| [51676111669](https://github.com/daroobankcom-lab/daroobank.com/actions/runs/51676111669) | `pull_request` | success — 4/4 jobs |
| [51676104200](https://github.com/daroobankcom-lab/daroobank.com/actions/runs/51676104200) | `push` | success — 4/4 jobs |

Jobs of run 51676111669 (job IDs from `gh api …/runs/51676111669/jobs`):

| Job | Runner | Duration | Conclusion | AI-06-relevant steps |
|---|---|---|---|---|
| `django` (159788388274) | `ubuntu-latest` | 15 m 21 s | success | full suite on the isolated runner, both restore drills, both dependency audits, Chromium |
| `compose` (159788388331) | `ubuntu-latest` | 2 m 31 s | success | validate + start development stack, build and probe the production image, package audit in both images, **scan the image's system packages**, "volume survives normal shutdown" |
| `local-review` (159788388420) | `ubuntu-latest` | 2 m 24 s | success | `bash scripts/windows/check_stack.sh` — the owner's scripts with **PowerShell 7 on Linux against real containers**, HTTP and Chromium |
| `windows-scripts` (159788388035) | `windows-latest` (Windows Server 2025) | 4 m 18 s | success | the scripts in **Windows PowerShell 5.1** with a stand-in for Docker; then the documented commands with **real `docker.exe`, Linux containers in WSL 2 and Microsoft Edge** |

Quoted verbatim from the `windows-scripts` check-run annotation at this SHA:

> Real stack on Windows passed, from a path with a space and Persian letters. First start 66 s.
> Windows PowerShell 5.1.26100.34029, docker.exe 29.7.2, Linux engine 29.1.3, Compose 2.40.3.

What that annotation establishes, and what it does not:

* Established: `Start-DarooBank.ps1 -Demo` → ready in 66 s from a path containing a space and
  Persian letters; `docker compose port web 8000` → `127.0.0.1:8000`; 36 demo products;
  `Status` exit 0 then, after `Stop`, exit 1; `Start` again reuses the same `.env` (same hash) and
  the same volume; a rebuilt container on the old volume still sees 36 products; no secret from
  `.env` appears in the run log; `Stop-DarooBank.ps1` never removes data.
* Not established: Docker Desktop. The engine was `dockerd` installed inside an Ubuntu WSL 2
  distribution, driven by the real `docker.exe`. The Windows version is **Windows Server 2025
  build 26100** (PowerShell `5.1.26100.34029`), not Windows 11.

## 9. Windows 11 + Docker Desktop: NOT TESTED

> **NOT TESTED — actual Windows 11 Docker Desktop environment unavailable.**

No Windows 11 machine with Docker Desktop was reachable from this session, and this sandbox has
neither Docker nor PowerShell (§4). The nearest evidence is the `windows-scripts` job above:
real `docker.exe`, real Compose 2.40.3, real Linux containers in WSL 2, real Microsoft Edge,
Windows PowerShell 5.1 — on Windows Server 2025. Docker Desktop's own components (its WSL 2
integration, its file-sharing for the build context, "Switch to Linux containers", its volume
lifecycle) are therefore still unproven on the owner's target platform.

Owner-side confirmation is cheap and is listed in §12. Until it is done, no statement in this
report should be read as "verified on Windows 11".

## 10. Findings, gaps and optional improvements

Nothing found is a defect in the shipped behaviour; the audit's 53 assertions and the CI runs
found no broken invariant. Four items are worth recording.

1. **(Coverage gap, low risk) The "Docker was not found" branch is never executed by a test.**
   `Assert-Docker` refuses with an actionable message when `Get-Command docker` returns nothing,
   but `Test-Scripts.ps1` always defines a `docker` function, so `Get-Command` always succeeds
   and the branch cannot run there; on the Windows runners `docker.exe` exists, so
   `Test-RealStack.ps1` cannot exercise it either. This is the first thing a brand-new owner
   without Docker would see. Suggested test (needs the PR branch): run
   `Start-DarooBank.ps1` in a child `powershell` whose `PATH` is replaced by an empty directory
   and whose `PSModulePath` is empty, and assert exit 1 plus `Docker was not found`. The code
   path itself is three lines and correct by inspection.
2. **(UX, optional) Switching back from demo mode needs two manual `.env` edits.** The guide
   says to set `POSTGRES_DB=daroobank_dev` and `DAROOBANK_DEMO_DATA=0`. An owner who changes only
   the database name gets a *safe* but confusing outcome: the site starts, then `Start` runs
   `seed_demo_data`, the name guard refuses, and `Start` exits 1 with "the site runs, but the demo
   data was refused". No wrong write happens. Optional hardening: in `Select-DemoDatabase` (or a
   new branch of `Initialize-EnvFile`), when `POSTGRES_DB` does not end in `_demo`, set
   `DAROOBANK_DEMO_DATA=0` and say so. Would need one line of script plus a line in
   `Test-Scripts.ps1` and a sentence in `docs/LOCAL_REVIEW.md`.
3. **(Documentation nuance, not a bug) Debug 404 pages carry no banner.** In debug Django serves
   its own technical page, so the demo banner is absent there; the guide says so under
   "If something goes wrong". The safety property is unaffected — the banner follows the
   database name, and a demo database cannot be opened outside debug.
4. **(Platform limitation, already documented in the PR) `postgres:16` is a tag, not a digest**,
   and the `windows-scripts` job relies on WSL 2 on a GitHub-hosted runner, which GitHub does not
   officially support. Both are deliberate; the two other CI legs still cover the scripts if the
   WSL 2 leg ever goes red.

## 11. Container image vulnerability status (refreshed at `7ccb0d7`)

Taken from the `compose` job's scan annotation at run 51676111669 (check run 159788388331), i.e.
the scan that ran on this exact SHA — not copied from an older report:

> Image scan: **debian 13.8, 215 findings: Critical 2, High 64, Low 13, Medium 81, Negligible 55**

The findings that have no fix, named by the job:

* **2 Critical, `[not-fixed]`** — `CVE-2026-151128`, `CVE-2026-151129` in `perl-base 5.40.1-6+deb13u1`.
* **21 High without a fix** — `[wont-fix]` for `CVE-2025-69720` (ncurses), `CVE-2026-102010`
  (gcc-14 runtime), four sqlite3 CVEs, `CVE-2026-120664` (openssl/libssl3t64), two glibc CVEs,
  two libacl CVEs, three util-linux CVEs; `[not-fixed]` for `CVE-2026-148636` and
  `CVE-2026-9538`/`CVE-2026-82560` (perl-base).

So the previously reported "2 critical, 21 high, Debian system packages without a fix" is
**reproduced** on the current head, and the total picture is wider than that line suggested: 64
High findings in total, 21 of them without a fix. The scan is of the **production** image
(`Dockerfile.production`); it is not part of the local review build. **The production image must
not be called secure or production-ready.** For the local review build this is an accepted,
documented risk: debug off, loopback only, throwaway data, never exposed.

## 12. Remaining owner actions

1. **Prove Windows 11 + Docker Desktop once, by hand** (§9). On the target Windows 11 machine:
   `docker version`, `docker compose version`, `$PSVersionTable.PSVersion`, `wsl --status`; then
   `Start-DarooBank.ps1 -Demo` → open `http://127.0.0.1:8000` → `Status-DarooBank.ps1` →
   `Stop-DarooBank.ps1` → `Status-DarooBank.ps1` (expect exit 1). Record the five version lines
   and the two exit codes.
2. **Accept or reject the image CVEs** (§11) before any production decision; they are unrelated
   to local review.
3. **Decide on the two optional items in §10** (missing-Docker test, demo switch-back). Both need
   a session opened on `arena/c7918616-daroobank-com`.
4. **Do not run `docker compose down -v`, `docker volume rm` or Docker Desktop's "Clean / Purge
   data"** against a review environment whose data matters; the owner scripts never do, and the
   guard in `test_local_review.py` keeps it that way.

## 13. Handoff to AI-00 (integration)

* **PR #36 head:** `7ccb0d7bc87eef31b5f146d388b170c52c8326f1` on `arena/c7918616-daroobank-com`,
  base `main`, mergeable, 4/4 CI green, no reviewer feedback. **Unchanged by this session.**
* **Required dependencies:** none at runtime for the local review build beyond `postgres:16` and
  the repository's own image; the section-12 files touch `templates/base.html`,
  `templates/prices.html`, `daroobank/settings.py`, `daroobank/context.py`, `.env.example`,
  `compose.yaml`, `.github/workflows/checks.yml`, `tests/browser/*`, `docs/*` and the new
  `scripts/windows/*` tree.
* **Semantic conflicts with Source Intelligence (PR #38):** none in the AI-06 surface. There is
  no shared Python module: the demo path adds `daroobank/demo_data.py`, one management command,
  one template partial, one stylesheet and one context key (`demo_database`). A merge conflict can
  only be textual, in `templates/base.html`, `daroobank/settings.py`, `daroobank/context.py`,
  `.env.example`, `compose.yaml`, `checks.yml` and the count-pin tests.
* **Count pins that move because of section 12** (from the PR body, and still the numbers this
  audit saw): tracked files 796 → 812, test modules 253 → 254, markdown files/links 286/1520 →
  287/1526, templates 69 → 70, management commands 12 → 13 (refusing outside debug 6 → 7),
  `.env.example` + Compose variables 12 → 13, `checks.yml` 222 → 251 lines and 2 → 4 jobs and
  24 → 31 steps, `settings.py` 145 → 151, `compose.yaml` 44 → 45. Merging `7ccb0d7` with
  integration `504e74e` conflicted in 19 files, 17 of them count pins or plan documents.
* **No merge was performed and none should be performed by AI-06.** PR #36 remains an independent
  Stage-A component; the AI-04 preview does not contain it (`git merge-base --is-ancestor`
  check by AI-04).
* **Blockers:** Windows 11 + Docker Desktop not proven (§9); production-image CVEs unresolved
  (§11). Neither blocks a *local review* of the demo build.

## 14. Verdict

> **CONDITIONALLY READY FOR LOCAL REVIEW**

Why ready: the local-review build starts, serves and stops by the three documented commands; the
demo database is separate, idempotent, and provably cannot be written into the normal database;
the banner is on every reachable page in Persian and in English; the site is loopback-only; the
scripts print no secret and never destroy data; 4/4 CI jobs are green at the exact head, including
the scripts under Windows PowerShell 5.1 with real containers, and the full suite on the isolated
runner; and this session re-proved the demo isolation, the guards and the browser behaviour on a
real PostgreSQL 16.2 and real Chromium.

Why conditional:

1. **Windows 11 + Docker Desktop is `NOT TESTED`** — the target platform itself is unproven, and
   only the owner can close that.
2. **This session could not commit to PR #36** (§2); the two optional improvements in §10 are
   described, not applied.
3. **The production image is not production-ready** (2 Critical / 64 High findings, 21 High and
   2 Critical without a fix). Irrelevant to local review, decisive for anything else.

Not claimed anywhere in this report: production readiness, Docker Desktop correctness, Windows 11
correctness, or PowerShell/Docker execution inside this sandbox.
