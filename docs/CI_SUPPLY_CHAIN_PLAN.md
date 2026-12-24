# The CI and supply-chain plan: what one run leaves behind, and what an artifact gate would cost

`docs/CI_SUPPLY_CHAIN_PLAN.md` prices the *CI and supply chain* row of
`docs/PHASE1_RELEASE_EVIDENCE.md`; its open cell, quoted verbatim in [Requirements](#requirements)
below, is what this plan measures against.
[ADR 0244](ARCHITECTURE_DECISIONS/0244-ci-supply-chain-plan.md) records what this document says
and what it measures. The row's development cell already names the half that exists and
[ADR 0226](ARCHITECTURE_DECISIONS/0226-ci-artifact-gate.md) pins it; this plan prices the half
that does not.

This document is a **proposal**. It has no owner and no approval, so it must not be read as a
decision, and it must not treat a green run of a development workflow as a release. Its prices are
counted from the pins and files below, not prototyped: no workflow line, no dependency, no
environment key, no action and no tool was added or changed to write it.
**Nothing is implemented.** No new header, no new workflow, no new environment variable, no new
dependency, no new control and no new command exists in this tree because of this file. The
measurements were taken from the
checked-in files, from the GitHub Actions API for completed runs, and from local re-runs of the
audits this workflow performs on 2026-11-29; the temporary probe that collected them has been
deleted.

## What is true today, measured

Counted on this tree by parsing the files CI decides from, by reading the steps and timestamps of
completed runs, and by re-running the audits locally. They are pinned by
`daroobank/test_ci_supply_chain_plan.py`, beside the inventory that
`daroobank/test_ci_artifact_gate.py` already holds; counts that suite owns are read out of its
file rather than copied.

### The workflow's shape

* **`.github/workflows/checks.yml` is 251 lines: 4 jobs, 31 steps, 23 `run:` steps and 8 `uses:`
  references.** The jobs are `django`, `local-review`, `windows-scripts` and `compose`; every step is one of `- name:`, `- uses:`,
  `- run:` or `- if:`, matched at its six-space indent; all carry `timeout-minutes`, 30 or 20.
* **Every action reference is pinned.** The eight `uses:` lines resolve to three distinct actions —
  `actions/checkout` four times, `actions/setup-python` twice, `actions/setup-node` twice — each a
  40-character commit SHA with a version comment (`# v7.0.1`, `# v7.1.0`, `# v7.1.0`), and all
  checkout steps set `persist-credentials: false` (4 occurrences).
* **Permissions and triggers are minimal.** Exactly one top-level permission: `contents: read`;
  0 job-level `permissions:` blocks. The triggers are `push` and `pull_request` only, with no
  `release:`, `workflow_dispatch`, `schedule:`, `tags:` or `branches:` key above the permissions
  line. There is 1 `if:` condition in the file — `if: always()` on the final cleanup step.
* **There is no gate to join to.** 0 `environment:` keys on any job and 0 `needs:` edges: the two
  jobs start in parallel and neither waits for the other or runs in a protected environment.
* **Exports are job-local.** 0 `GITHUB_OUTPUT`, 0 `GITHUB_ENV` and 1 `GITHUB_PATH` (the
  `pg16-tools` shim directory, appended inside the `django` job only, and no later job reads it).
  The workflow emits 10 `::error::` annotations and refers to `RUNNER_TEMP` 37 times; the word
  `docker` appears 16 times.

### What one run produces

* **Window and outcome.** On run `46301345818` (push to `main` at `d87d251`, both checks green)
  the `django` job ran 854 s (14m14s) and the `compose` job 62 s, in parallel, conclusion
  `success`.
* **The `django` job, step by step (measured from the run's step timestamps):** job setup 1 s,
  service containers 19 s, checkout 5 s, setup-python 5 s, runtime-lock check 0 s, hash-pinned
  install 4 s, the negative control 1 s, configuration checks 4 s, the synthetic suite 650 s, the
  client shim 1 s, the isolated restore drill 15 s, the encrypted restore probe 11 s, the
  `pip-audit` step 15 s, setup-node 5 s, `npm ci` 2 s, `npm audit` 1 s, the Chromium tests 110 s,
  container stop 1 s. Everything this job writes goes to `$RUNNER_TEMP` (logs, audit virtual
  environments, the client shim) except the one `>> "$GITHUB_PATH"` line.
* **The `compose` job, step by step:** job setup and checkout about 2 s, the build-context probe
  step 0 s, stack build and health 31 s, image package audit 8 s, volume-survival check 8 s,
  teardown 10 s. Its probe step writes 14 files into the workspace itself — `.env`, `.env.local`,
  `context-probe.dump`, and sentinel or example files under `.cache/`, `backups/`, `node_modules/`
  and `tests/browser/` — all inside the ephemeral checkout, none uploaded.
* **The development image is built by `docker compose up --build`**, which builds `compose.yaml`'s `web`
  service from `build: .` with no `image:` key, so the image exists only under the compose
  project's default name on the runner. The last step runs `docker compose down -v` under
  `if: always()`, removing the containers, the network and the named `postgres_data` volume in
  the same run that created them.
* **Nothing is uploaded.** The workflow contains 0 `upload-artifact` and 0 `download-artifact`
  steps, 0 `docker push` and 0 `ghcr` references, and the repository's artifacts API reports a
  `total_count` of 0. There is no tag, no release and no signature step.

### The CI budget, measured

The `django` job's duration on every run the row's price depends on, read from the Actions API
(`started_at` to `completed_at` of the `django` job):

| Run | Event / head | django job | Result |
| --- | --- | --- | --- |
| `46281764183` | push, `main` @ `af87390` | 712 s (11m52s) | success |
| `46301345818` | push, `main` @ `d87d251` | 854 s (14m14s) | success |
| `46296342125` | pull_request, `arena/08ee64b8` | 707 s (11m47s) | success |
| `46259964569` | pull_request, `arena/08ee64b8` | 885 s (14m45s) | success |
| `46287558429` | pull_request, `arena/5e788713` | 742 s (12m22s) | success |
| `46280367934` | push, `arena/5e788713` | 916 s (15m16s) | cancelled at the cap |

Successful runs span 707–885 s against the `timeout-minutes: 15` (900 s) cap in force when they
were measured — a spread of 178 s, about ±2.5 minutes around the mean — and one push was cancelled
at 916 s when the job hit that cap. No run of this branch was cancelled. While this plan was being
written PR #21 raised both timeouts to 30, so option F below has landed; the variance it bought
headroom for is unchanged: a slower runner still turns a green run red without tree changes.

### What each step consumes and produces, and which could fail open

* **Ordered inputs.** `tools.verify_runtime_lock` reads `requirements.in` against
  `requirements.txt` and runs *before* the install step; the install then resolves the hash-pinned
  lock; the negative control runs before any test reads the environment; `npm ci` consumes
  `tests/browser/package-lock.json` before `npm audit` and the Chromium suite.
* **Step outputs are disposable.** Every log, audit virtual environment and probe file lands in
  `$RUNNER_TEMP` or the ephemeral checkout; the single `GITHUB_PATH` append is visible only to
  later steps of the `django` job; no step writes `GITHUB_OUTPUT` or `GITHUB_ENV`, so nothing a
  later step or job could gate on exists.
* **The two softeners are both guarded.** `|| true` appears exactly 1 time — on
  `tools.report_synthetic_test_failures` inside the synthetic-tests step, whose branch ends in an
  explicit `exit 1`, so a red suite stays red; `set +e` appears exactly 2 times — the restore
  drill captures `$?` and re-exits it (`exit "$result"`), and the image audit captures
  `audit_status` and re-exits it. After the health-check loop an unconditional `curl -fsS`
  re-runs, and the volume check compares the queried value to `42` with `test`.
* **Measured conclusion: 0 steps fail open today.** Every path that can swallow a status
  re-raises it in the same step, and the only conditional annotation is `if: always()` on
  teardown, which cannot turn a failed job green.

### The hash negative control and the two lock checkers

* **The negative control is exact.** The step writes
  `printf 'Django==5.2.20 --hash=sha256:%064d\n' 0` — a 64-zero digest — into
  `$RUNNER_TEMP/bad-hash.txt`, runs `pip download --require-hashes` against it, requires that
  command to fail, and requires the log to contain `THESE PACKAGES DO NOT MATCH THE HASHES`.
  Re-run locally in the same shape on 2026-11-29 at 21:19Z: exit code 1, the marker found exactly
  once, error text `ERROR: THESE PACKAGES DO NOT MATCH THE HASHES FROM THE REQUIREMENTS FILE.`
  What it proves is narrow and sufficient: pip refuses an artifact whose bytes do not match the
  lock's hash. It does not prove the lock's hashes are the right ones.
* **`tools/verify_runtime_lock.py` proves consistency, not authenticity.** Its own summary: it
  will "Fail when a direct runtime pin and the checked-in artifact lock diverge", and it "is not
  a full requirements parser or a supply-chain authenticity verifier". The workflow runs it before
  anything is installed.
* **`tools/check_lock_metadata.py` compares the checked-in hashes with current PyPI metadata,
  read-only.** Re-run locally on 2026-11-29 at 21:20:10Z it reported
  `requirements.txt: checked 7 releases`, `requirements-build.txt: checked 2 releases` and
  `Hash sets match current PyPI metadata; this does not establish authenticity or safety.`
  The workflow never calls it (0 occurrences).

### What pip-audit --strict covers, and what it cannot see

* **Two strict audits and one npm audit run.** The workflow installs `pip-audit==2.10.1` twice —
  once against the three locks, once against `pip list` frozen from inside each built image —
  and passes `--strict` both times; `npm audit --audit-level=info` runs once against
  `tests/browser/package-lock.json` (298 lines, 22 `sha512-` integrity entries). Re-run locally on
  2026-11-29: the lock audit at 21:20:18Z printed `No known vulnerabilities found` and exited 0 in
  17 s; the npm audit printed `found 0 vulnerabilities` and exited 0.
* **`--strict` means the audit fails closed, not that it is complete.** pip-audit's own help:
  *"fail the entire audit if dependency collection fails on any dependency (default: False)"* — a
  dependency whose metadata cannot be collected turns the step red instead of silently skipping.
* **What it covers:** the Python distributions named in the three locks, matched by name and
  version against the PyPI vulnerability service at run time; separately, the Python distributions
  installed in the development and production images; separately again, the npm tree.
* **What it cannot see.** (1) OS packages: `pip-audit` reads none. `deploy/scan_image.sh`
  runs Grype on the production image instead, and fails on a high or critical finding that has a
  fix. The `postgres:16` service image is still never scanned. (2) The base image's own layers: the image audit
  reads `pip list` from the running container, so anything outside site-packages is invisible.
  (3) Transitive metadata the lock does not carry: the audit matches the *resolved version*, not
  the artifact's bytes, so a hash-correct build of a vulnerable version is still reported only if
  the advisory service knows that version; advisories published after the service's snapshot are
  invisible until the next run. (4) The auditor itself: both `pip install 'pip-audit==2.10.1'`
  invocations are unpinned by hash (0 `--require-hashes` on them), so the scanner's own
  dependencies resolve fresh on every run. (5) The service container's packages, the runner's
  toolchain and the five action SHAs' upstreams.

### The supply-chain surface that does not exist

* In the files that decide what CI runs and what the images contain (`.github/workflows/checks.yml`,
  both Dockerfiles, `deploy/check_image.sh`, `deploy/scan_image.sh`, `compose.yaml`, `tools/*.py`): `sbom` 0,
  `syft` 0, `cyclonedx` 0, `cosign` 0, `sigstore` 0, `attest` 0, `@sha256:` 0 besides
  the nginx and Grype tool images, `retention-days` 0, `id-token` 0, `ghcr` 0, `buildx` 0,
  `docker push` 0, `docker tag` 0, `upload-artifact` 0, `download-artifact` 0, `GITHUB_OUTPUT` 0, `packages:` 0, `image digest` 0.
* **`.github/` holds exactly 1 file** — `.github/workflows/checks.yml` — and the repository
  contains 0 Dependabot or Renovate configuration files, so nothing proposes an update to the five
  action SHAs or the five base-image tags.
* **No release surface anywhere.** The environments API reports `total_count: 0` (no protected
  environment, no required reviewers), the artifacts API reports `total_count: 0`, there is no
  `release:` trigger, no registry reference, no provenance attestation and no
  dependency-automation pull request.

### The build context and the development image

* **`.dockerignore` is 22 lines with 19 patterns.** Four environment patterns (`.env`, `.env.*`,
  `**/.env`, `**/.env.*`) with two template exceptions (`!.env.example`, `!**/.env.example`)
  come first, then the exclusion groups — `.git`, `.venv`, `.cache`, `backups`, `node_modules`,
  `**/node_modules`, `__pycache__`, `*.pyc`, `staticfiles`, `*.dump`, `**/*.dump`, `*.backup`,
  `**/*.backup` — kept last so the exceptions cannot re-include them. The compose job's probe step
  proves the boundary live: 6 paths must be absent from the built image and the 2 example
  templates must be present.
* **The Dockerfile is 10 lines, one stage, three layers.** `FROM python:3.11-slim`; a `RUN` that
  installs `requirements-build.txt` then `requirements.txt`, both with `--require-hashes`; then
  `COPY . .` — which, after `.dockerignore`, still brings the source tree, `docs/`, `tests/`,
  `templates/` and `.github/` into the image. 0 `USER` directives (the container runs as root),
  0 `HEALTHCHECK`, `EXPOSE 8000`, and a `CMD` that waits for the database, migrates and serves
  through `runserver`. Its own first line says it: `# Development image; not a hardened production
  deployment.`
* **Why a root-owned development image cannot be promoted.** It has no user, no health check, no
  separation between build and runtime, no tag (the compose `web` service has `build: .` and no
  `image:` key), it carries the test and CI trees, it migrates on boot, and the run that built it
  destroys it. Promotion would mean shipping this filesystem as production, which the first line
  of the file refuses.

### The five base-image references, and what digest-pinning each requires

| Reference | Location | Count |
| --- | --- | --- |
| `postgres:16` | `.github/workflows/checks.yml` line 13 (service container) | 1 |
| `postgres:16` | `.github/workflows/checks.yml` line 80 (`pg_dump`/`pg_restore` shim) | 1 |
| `postgres:16` | `compose.yaml` line 6 (the `db` service) | 1 |
| `python:3.11-slim` | `Dockerfile` line 2 and `Dockerfile.production` line 3 (`FROM`) | 2 |

All five are mutable tags and 0 carry `@sha256:`, so two runs of the same commit can build
different images. Pinning each requires: a machine with registry access to resolve the tag once
(`docker manifest inspect postgres:16`, which this sandbox cannot reach — outbound network here
is limited to GitHub, PyPI and npm); writing the 64-hex digest into all four places; moving all
three `postgres:16` references together, or a run can still mix a service container and a shim
client of different versions; a documented refresh process when upstream retags; and the
deliberate update of the pins that currently measure the tags as mutable — `MUTABLE_IMAGES` and
the `@sha256:` absence in `daroobank/test_ci_artifact_gate.py`, the image references in
`daroobank/test_backup_recovery_plan.py`, and this plan's suite. Option B prices that change;
this lane does not make it.

## Requirements

The gate's open cell in `docs/PHASE1_RELEASE_EVIDENCE.md`, quoted verbatim — this plan's suite
pins each sentence in this plan and in that row:

1. *independent review, immutable production artifacts and image digests, OS/transitive
   dependency review, staging/release gates and rollback*
2. *CI produces no artifact at all: nothing is uploaded, tagged, pushed, described by an SBOM or
   signed, no step exports a value a later gate could read, no job waits on another or runs in a
   protected environment*
3. *all five base-image references (`postgres:16` three times, `python:3.11-slim` twice) are
   mutable tags rather than digests, so the same commit can build a different image*
4. *CI builds a development image and an undeployed production image, and destroys both inside
   the run*
5. *CI success is not a security certification.*

The development cell of the same row already pins the half that exists, and this plan prices
against it unchanged:

6. *pins all five action references to 40-character commit SHAs with their versions commented*
7. *installs both hash-pinned lock files with `--require-hashes` behind a negative control that
   requires pip to reject a zeroed hash*
8. *audits the resolved dependencies and the built image with `pip-audit --strict`*

`docs/DEPLOYMENT.md` states the release gate this row implements the first half of:

9. *Pin and scan dependencies and base images, generate SBOM where practical, run
   tests/migrations on staging and validate rollback compatibility.*

and [ADR 0226](ARCHITECTURE_DECISIONS/0226-ci-artifact-gate.md) records what the existing suite
then proved — that CI *outputs annotations and temporary files and nothing else*.

## Candidate approach and decisions required

The measured starting point is a 251-line workflow of 4 jobs and 31 steps whose eight action
references are SHA-pinned, whose locks are hash-pinned and negatively controlled, and which
produces 0 artifacts, 0 exports, 0 environment gates and 0 digests across 5 mutable base-image
references, at 707–885 s per `django` job against the cap then in force (900 s, now 1800 s).
Everything below is contingent on the decisions it names, and none of them is answered here.

1. **What is the immutable artifact here — a wheel, an image digest, or an explicit decision that
   neither exists — and who approves a promotion?** Today CI produces no artifact at all, so the
   first decision is the unit a gate would hold, and who signs off when it moves.
2. **Who signs it, and with what key?** `cosign`, `sigstore` and `id-token` each occur 0 times;
   keyless signing needs an OIDC token (`id-token: write`), which would widen the workflow's only
   permission, and a held key needs custody nobody has named. Both the signing act and the
   verification act are undecided.
3. **Which digest source is authoritative?** The registry's digest at pin time (written into the
   four references), a checked-in digest file reviewed in a pull request, or a digest resolved
   again on every run — each answers a different question about drift, and today none exists.
4. **What would a staging gate check that the development checks do not?** The development jobs
   test a source tree and a disposable development image; a staging gate would have to run against
   the artifact being promoted (not a fresh checkout), against a staging database with migrations
   applied in production order, with the SBOM and signature verified, and with a human approval —
   none of which exists: 0 `environment:`, 0 `needs:`, 0 exported values, 0 artifacts.
5. **What does rollback mean for an artifact that was never published?** There is no digest to
   re-pull and no release to re-point: rollback today can only mean `git revert` plus a rebuild,
   which produces a *different* artifact from the old bytes; database rollback is a separate
   question already priced in [ADR 0233](ARCHITECTURE_DECISIONS/0233-database-migration-plan.md),
   and no run of this pipeline performs either.
6. **Who performs the independent review, and where is it recorded?** Nothing in `.github/`
   records a review, an approval or a protection rule: there is no `CODEOWNERS`, no environment
   with required reviewers, and a workflow change is reviewed (if at all) like any other diff.
7. **How are OS and transitive dependencies reviewed, and on what cadence?** The locks cover the
   Python and npm trees and both audits fail closed, and CI scans the
   production image's OS packages, but not `postgres:16`'s; the auditor's own dependencies are unpinned, and nothing proposes an update when
   a new advisory lands.
8. **Who owns headroom at the new cap?** PR #21 raised both timeouts to 30 while this plan was
   in flight — option F's two pins already moved; unassigned is who decides the next raise.

## Options and what each costs

Prices are counted from the pins and files above, not prototyped.

| Option | What changes | Price, counted | What it still does not answer |
| --- | --- | --- | --- |
| **A. Keep CI as development checks and document that no artifact exists** | nothing — this plan and [ADR 0244](ARCHITECTURE_DECISIONS/0244-ci-supply-chain-plan.md) are the documentation | 0 workflow lines, 0 actions, 0 environment keys and 0 dependencies move; the 217/22/17/5 inventory, `contents: read`, both audits and the negative control stay exactly as measured | all seven decisions above, and whether a pipeline that produces no artifact can satisfy a gate that asks for one |
| **B. Pin the five base-image references by digest** | `checks.yml` lines 13 and 80, `compose.yaml` line 6, `Dockerfile` line 2 and `Dockerfile.production` line 3 each carry `@sha256:…` | the workflow is read by six suites, so each pin is recounted from its own assertion message: `MUTABLE_IMAGES` and the `@sha256:` absence in `test_ci_artifact_gate.py`, the image references in `test_backup_recovery_plan.py`, the switch documents in `test_environment_documentation.py`, plus this plan's suite; no lock, permission or trigger line moves | who refreshes the digests when upstream retags (decision 3), whether a digest-pinned *development* image changes anything for a release that does not exist, and this sandbox cannot resolve a digest without registry access |
| **C. Add an SBOM step** | new step(s) in `checks.yml` generating an SBOM for the locks, the image or both | `STEP_COUNT` and `RUN_STEP_COUNT` move in `test_ci_artifact_gate.py`; `sbom`, `syft` and `cyclonedx` become failures that suite deliberately pins as absent; the step's output would need somewhere to live, and nothing uploads today | which tool, which scope, where the SBOM is stored, who reviews it, and whether a generated file nobody reads is the row's "where practical" |
| **D. Add a signed artifact and a release gate** | build and push an image (or upload a wheel), sign it, export a digest, add a promoting job with `environment:` and `needs:`, and verify before deploy | moves nearly every absence this record prices: `upload-artifact`, `ghcr`, `docker push`, `cosign`, `sigstore`, `attest`, `id-token`, `packages:`, `environment:`, `needs:` and `GITHUB_OUTPUT` all leave 0, the `permissions` block widens beyond `contents: read`, and `USES_COUNT` gains the actions that do the work — plus a registry, key custody and reviewers that do not exist | what is signed with which key, which digest source is authoritative, who the reviewers are, what staging checks, and what rollback points at (decisions 1–6) |
| **E. Declare immutable artifacts out of Phase 1 scope** | the evidence row stops asking for artifacts, digests, review, gates and rollback | the row's five requirement quotes — pinned by this suite — must be rewritten in place, `docs/DEPLOYMENT.md` drops the gate sentence quoted above, and ADR 0226's context sentence stops matching its source | who accepts a pipeline with no artifact, no digest and no gate, which is a decision for an owner and not for this file |
| **F. Raise `timeout-minutes` (priced; landed while this plan was in flight)** | both jobs' `15` become `30` | the true cost was exactly two pins moving in the same delivery, and it was paid: `daroobank/test_ci_artifact_gate.py` line 113 pins the pair as `['30', '30', '20', '30']`, and ADR 0226 keeps its measured table (*\"each `timeout-minutes: 15`\"*) under a dated amendment naming the raise; the 217-line count and every other pin stayed put. The measured case it was raised against: 707–885 s successful, one run cancelled at 916 s | whether a slower cap hides a slowdown instead of fixing one, and what the runner's own variance does at the new cap |

## Required behavior before any release gate

1. **The unit of promotion is defined** — a wheel, an image digest, or an explicit decision that
   neither exists — and it is produced by a step whose output later jobs read through
   `GITHUB_OUTPUT` or an uploaded artifact.
2. **All five base-image references carry digests** — both `checks.yml` occurrences, the compose
   `db` service and both Dockerfiles' `FROM` — refreshed by a documented process, so a run cannot
   resolve a different image than the one that was reviewed.
3. **An SBOM exists for the reviewed scope** and a human has reviewed it; generation, storage and
   cadence are named, not assumed from the row's "where practical".
4. **A signature exists and the deployer verifies it**, with key material, verification step and
   failure behavior written down before the first signed build.
5. **The promoting job runs in a protected environment** with required reviewers, waits on the
   jobs it depends on through `needs:`, and reads a value those jobs actually exported.
6. **Rollback is defined and rehearsed** — what is rolled back (the digest, the commit, or the
   migrations, and in which order), by whom, with the evidence recorded where a release review can
   find it — knowing that an artifact that was never published cannot be re-pulled.
7. **Independent review is recorded** for every workflow change, every digest or lock bump and
   every promotion: who reviewed, when, and against which measurements.
8. **OS packages are scanned** — the base images and the service container, not only site-packages
   — or the row's OS half is explicitly deferred by an owner.

## Verification before any enablement

- Re-derive every count in this document from the checked-in files rather than trusting it: the
  251-line workflow's 4 jobs, 31 steps, 23 `run:` steps, 8 SHA-pinned `uses:` references, the
  single `contents: read` permission, the push/pull_request triggers, the one `if: always()`, the 30, 30, 20 and
  30-minute timeouts, 0 `environment:` keys, 0 `needs:`, 0 `GITHUB_OUTPUT`, 0 `GITHUB_ENV`, 1
  `GITHUB_PATH`, 10 annotations, 37 `RUNNER_TEMP` references and 16 `docker` invocations.
- Re-read a completed run's step timestamps and re-run both audits locally: the 854 s and 62 s
  jobs of run `46301345818`, the six-run duration table above, the negative control's exit code 1
  with its hash-mismatch marker, `No known vulnerabilities found` from the lock audit and
  `found 0 vulnerabilities` from the npm audit.
- Re-count the locks and the absences: 94 lines and 7 pins and 78 hashes in `requirements.txt`,
  4 lines in `requirements.in`, 9 lines and 4 hashes in `requirements-build.txt`, 298 lockfile
  lines with 22 `sha512-` entries, 5 mutable base-image references with 0 digests, 1 file under
  `.github/`, 6 files under `tools/`, and 0 occurrences of every SBOM, signature, digest, push,
  retention and export token in the CI-deciding files.
- Run `daroobank/test_ci_supply_chain_plan.py`, `daroobank/test_ci_artifact_gate.py`,
  `daroobank/test_document_links.py`, `daroobank/test_backup_operating_service_plan.py` and
  `daroobank/test_price_observation_publication.py`, `daroobank/test_release_notes_structure.py`,
  and take every global pin this plan moves from their failure messages instead of from this
  document.
- Confirm that no workflow line, dependency, environment key, action, SBOM generator or signing
  tool has appeared while this plan claims none has, and re-run that confirmation after any later
  edit to this file or its record.
