# Handoff to AI-00 — AI-06 local runtime delivery

## 1. Baseline reconciliation (the seven differing blobs)

The seven files that differ from the Candidate baseline are **AI-06's own delivery patch**, not a
pre-existing divergence:

| Measured | Result |
|---|---|
| `git diff --stat 6142681 691b965 -- scripts/windows docs/LOCAL_REVIEW.md compose.yaml Dockerfile …` | **empty** — before my work every file I own was byte-identical to `691b965` |
| `git diff --stat 691b965 HEAD -- <same paths>` | **7 files, +251 / −27** — exactly the seven files I edited |

`compose.yaml` is unchanged in the final diff (see §3). Candidate tip is still
`691b965…` / tree `70fcf2ef…`, confirmed from GitHub just now; its CI run `52967913965` is 4/4 green.

## 2. What to apply

`ai06-local-delivery/ai06-windows-docker.patch` — 7 files, applies cleanly on a clean worktree at
`691b965` (`git apply --check` verified; tested tree `70fcf2ef…` + 7 files at `/tmp/integ106`).
Do **not** merge `arena/4155a4b9-daroobank-com` wholesale: it is based on `main` plus my earlier
audit commits and carries unrelated history.

`5a094bd` and `dcca043` must be read together: `5a094bd` added a `web` health check to
`compose.yaml`, `dcca043` reverted it because ADR 0237/0240 and
`test_monitoring_response_plan` / `test_architecture_hosting_plan` pin "one health check, on db".
The patch contains only the surviving work.

## 3. Content of the patch

| File | Change |
|---|---|
| `Common.ps1` | waits up to 60 s for a starting Docker engine (`DAROOBANK_STARTUP_WAIT_SECONDS`, CI sets 0); `Assert-RequiredEnvNames`; `.env` reader moved here |
| `Start-DarooBank.ps1` | required-name check; fail-fast (15 s + logs) when the app container exits during startup |
| `Status-DarooBank.ps1` | per-service state; distinguishes "still starting" from "nothing answers" |
| `Stop-DarooBank.ps1` | verifies shutdown, states that no data was removed |
| `Test-Scripts.ps1` | 4 new cases (missing name, engine late, engine never ready, container exits) |
| `Test-RealStack.ps1` | CI-only `down -v` refuses unless `CI=true` and cwd is under the temp folder |
| `docs/LOCAL_REVIEW.md` | step-by-step owner walkthrough, expected output, troubleshooting rows, ten-minute Windows 11 acceptance list |

`compose.yaml`, `Dockerfile`, `Dockerfile.production`, `.dockerignore`, `.env.example`,
`check_stack.sh` and `.github/workflows/checks.yml` are untouched.

## 4. Evidence, by environment

| Environment | What ran | Result |
|---|---|---|
| GitHub `local-review` (Ubuntu, pwsh 7, real Docker) | `check_stack.sh` | green, 156 s |
| GitHub `windows-scripts` (Windows Server 2025, PS 5.1, real `docker.exe`, WSL 2 engine, Edge) | `Test-Scripts.ps1`, `Test-RealStack.ps1` | green, 53 s + 177 s |
| GitHub `compose` (Ubuntu, real Docker) | `config --quiet`, `up --wait`, volume survives `down`/`up` | green, 37 s |
| **Windows 11 + Docker Desktop** | — | **not tested** (not available) |

Browser acceptance on the running Candidate (Chromium, `http://127.0.0.1:8000`): 6 widths × 9 pages
= 54 checks, 0 overflow, 0 non-200, 0 console errors, 0 failed requests, 58 internal links all
resolving, axe 26 runs / 0 violations. Data in `routes.json`, `responsive.json`, `screens/`.

## 5. The `django` job: what is and is not mine

- Red on this branch **before** my work (`52790923666` @ `6142681`) and after (`53016144116`,
  `53016928809`).
- Locally, the two pin modules yield **the same seven failing tests at `6142681` and at `HEAD`** —
  the list is in `FINAL_REPORT_FA.md` §J. They are document/tree-count pins driven by this branch's
  divergence from the Candidate.
- The same suite is **green on `691b965`** in CI, which is the authoritative evidence.
- I could not download the full `django` job log (the artifact host is unreachable from this
  sandbox), so I cannot enumerate every failing identifier from CI; the full synthetic suite run on
  the integrated tree did not finish in time (1,809 outcomes, no summary) and is **not** claimed as
  green.

## 6. Work items for you / other owners

1. **AI-00** — apply the patch to `691b965`, run the full CI, and un-skip the restore and browser
   steps that the red `django` job currently prevents.
2. **AI-00** — run the isolated restore and encrypted-restore drills independently on the integrated
   tree; AI-06 did not run them.
3. **AI-01** — one touch target measures 23 px on `/staff/prices/<pk>/` (WCAG 2.5.8 minimum 24).
4. **AI-03** — the clinical workflow requires three distinct accounts (author, reviewer, publisher);
   the owner guide must say so, or a documented local trio must be offered.
5. **AI-04** — the source-claim review UI offers `further_review` / `reject` / `defer`; explicit
   authorised / expired / revoked transitions are date-driven, not exposed as decisions.
6. **AI-05 / AI-03 / AI-04** — the seed deliberately ships 36 products and nothing else; demo prices,
   clinical drafts and source claims are created locally by the reviewer, not by the seed.

## 7. Safety

No `docker compose down -v`, no `docker volume rm`, no `prune`, no `.env` deletion, no database
reset was executed. The only destructive command in the repository remains guarded to throwaway CI
copies. No merge to `main`, no production change.
