# 0244 — price the immutable-artifact gate over a workflow that produces no artifact

Date: 2026-11-29
Status: accepted
Suite: `daroobank/test_ci_supply_chain_plan.py` (22 tests, ~0.05 s, no database)

## Context

`docs/PHASE1_RELEASE_EVIDENCE.md` carries the *CI and supply chain* row with its development half
measured and its gate half open: *independent review, immutable production artifacts and image
digests, OS/transitive dependency review, staging/release gates and rollback*. The open cell
already states that CI produces no artifact at all, that all four base-image references
(`postgres:16` three times, `python:3.11-slim` once) are mutable tags, and that the only buildable
image is a development image destroyed inside the run. [ADR 0226](0226-ci-artifact-gate.md) pinned
that shape when it was written, and its nine tests still hold.

What ADR 0226 did not measure is the workflow as a graph and a budget: what each of the 22 steps
consumes and produces, which paths could fail open, what the hash negative control actually
proves, what `pip-audit --strict` covers and what it cannot see, how long a run takes against the
then-15-minute cap, and what each of the row's options would move if anyone chose it. Half of those
numbers only exist as timestamps in the Actions API and as exit codes from local re-runs; prose
that quotes them once goes stale silently.

The full measurement, with the eight decisions and six options, is in
[the CI and supply-chain plan](../CI_SUPPLY_CHAIN_PLAN.md). This record accepts that measurement
and these positions with it.

## Decision

Accept the plan as the measurement of record for the CI and supply-chain gate, and accept these
positions with it.

1. **The workflow is not edited.** `.github/workflows/checks.yml` keeps its 217 lines, its 22
   steps, its five SHA-pinned actions, its `contents: read` permission and its pair of
   `timeout-minutes: 30` — raised from 15 by the dated amendment ADR 0226 gained in flight — and
   this lane measures the budget and prices the raise as one lettered option.
2. **The gate stays open, and this record says so.** No artifact, no SBOM, no signature, no
   digest, no provenance, no registry, no release, no protected environment, no gate between jobs
   and no dependency automation exists; each absence is counted as 0 in the plan and pinned by
   this suite against the CI-deciding files.
3. **Numbers that belong to another record are quoted.** The workflow inventory belongs to
   [ADR 0226](0226-ci-artifact-gate.md) and `daroobank/test_ci_artifact_gate.py`; this suite reads
   those constants out of that file instead of keeping a second copy. The hash-mismatch wording
   belongs to pip, the lock-metadata disclaimer to `tools/check_lock_metadata.py`, and the
   rollback-adjacent migration answer to [ADR 0233](0233-database-migration-plan.md).
4. **The measured facts are re-runnable, and were re-run.** On 2026-11-29 the negative control
   exited 1 with its hash-mismatch marker, the lock-metadata check matched current PyPI metadata,
   the lock audit reported no known vulnerabilities and the npm audit found 0; the six-run budget
   table comes from the Actions API, not from memory.
5. **The root cause of the budget is named, not fixed.** The synthetic suite takes 650 s of the
   854 s `django` job; variance across six measured runs is 707–885 s with one cancellation at
   916 s, so the cap is priced as option F — which landed as PR #21 while this record was written.
6. **Independent review remains undefined and unimplemented.** Who reviews a workflow change, a
   digest bump or a promotion — and where that review is recorded — is one of the eight decisions
   the plan leaves to an owner; this record appoints nobody.
7. **The plan is a proposal.** Nothing is implemented: no workflow line, no dependency, no
   environment key, no action and no tool changed because these documents exist.

## Measured behavior

| Measurement | Result |
| --- | --- |
| Workflow inventory | 217 lines, `Development checks`, triggers exactly `push` and `pull_request`, 2 jobs, 22 steps (17 `run:`, 5 `uses:`), both `timeout-minutes: 30`, `contents: read` only, 0 job `permissions:`, 0 `needs:`, 0 `environment:`, 10 `::error::`, 35 `RUNNER_TEMP`, 1 `GITHUB_PATH`, 0 `GITHUB_OUTPUT`, 0 `GITHUB_ENV`, 1 `if: always()` |
| One run, end to end | run `46301345818` on `main` @ `d87d251`: `django` 854 s, `compose` 62 s, both green; the synthetic suite alone took 650 s, the Chromium tests 110 s, the restore drill 15 s, `pip-audit` 15 s |
| The CI budget | six measured `django` jobs: 712 s, 854 s, 707 s, 885 s, 742 s, and 916 s cancelled at the 900 s cap; spread 178 s (±2.5 minutes); no run of this branch was cancelled |
| Fail-open paths | `|| true` exactly 1 (guarded by `exit 1`), `set +e` exactly 2 (both re-exit their captured status), an unconditional `curl` re-check and a `test` on the volume probe — 0 steps fail open |
| The negative control | locally re-run 2026-11-29 21:19Z: exit 1, `THESE PACKAGES DO NOT MATCH THE HASHES` once, `ERROR: THESE PACKAGES DO NOT MATCH THE HASHES FROM THE REQUIREMENTS FILE.` |
| The lock checkers | `verify_runtime_lock` runs before the install and proves consistency only; `check_lock_metadata` (0 calls in CI) re-run 21:20:10Z: 7 and 2 releases checked, hashes match current PyPI metadata, *does not establish authenticity or safety* |
| The audits | `pip-audit --strict` twice and `npm audit` once; locally 21:20:18Z `No known vulnerabilities found`, `found 0 vulnerabilities`; `--strict` fails the audit when dependency collection fails on any dependency |
| What the audits cannot see | OS packages (0 container or OS scanners in CI), the base image's layers, advisories published after the service snapshot, the auditor's own unpinned installs (2 `pip install 'pip-audit==2.10.1'` without `--require-hashes`), the service container, the runner and the action SHAs' upstreams |
| The absent surface | `sbom`/`syft`/`cyclonedx`/`cosign`/`sigstore`/`attest`/`@sha256:`/`retention-days`/`id-token`/`ghcr`/`buildx`/`docker push`/`upload-artifact`/`GITHUB_OUTPUT` all 0 across the CI-deciding files; artifacts API 0, environments API 0, 1 file under `.github/`, 0 Dependabot or Renovate, 6 files under `tools/` |
| The only image | Dockerfile 10 lines, one stage, 0 `USER`, 0 `HEALTHCHECK`, `runserver`, `FROM python:3.11-slim` on line 2; compose builds `.` with no `image:` name; destroyed by `docker compose down -v` under `if: always()` |
| The build context | `.dockerignore` 22 lines, 19 patterns (4 environment, 2 template exceptions, 13 exclusions), exclusions after the exceptions; the compose probe proves 6 paths absent and 2 templates present |
| Base images | 4 mutable references at measured lines — workflow 13 and 80, compose 6, Dockerfile 2 — and 0 digests; digest-pinning needs registry access this sandbox does not have |
| Locks | `requirements.in` 4 lines, `requirements.txt` 94 lines / 7 pins / 78 hashes / 3 markers, `requirements-build.txt` 9 lines / 2 pins / 4 hashes, `package-lock.json` 298 lines / 22 `sha512-` entries |

## Red checks

Nineteen, each applied alone and restored from a backup; the catching test is named:

1. A `schedule:` key joins the triggers — `test_the_workflow_inventory_is_pinned`.
2. One action ref goes back to a tag — `test_every_action_reference_is_a_pinned_sha`.
3. A job gains an `environment:` — `test_no_job_is_gated_or_protected`.
4. A job gains a `needs:` edge — `test_no_job_is_gated_or_protected`.
5. An eleventh `::error::` annotation appears — `test_the_workflow_inventory_is_pinned`.
6. A step writes `GITHUB_OUTPUT` — `test_nothing_in_ci_gains_absent_machinery`.
7. The service image becomes digest-pinned —
   `test_the_four_base_images_are_mutable_tags_at_measured_lines`.
8. The runtime lock gains a package line — `test_the_locks_are_counted_as_measured`.
9. The runtime lock loses a hash line — `test_the_locks_are_counted_as_measured`.
10. The Dockerfile gains a `USER` — `test_the_only_buildable_image_is_development_only`.
11. The compose web service gains an `image:` name —
    `test_the_only_buildable_image_is_development_only`.
12. The `.env` exclusion leaves `.dockerignore` —
    `test_the_build_context_is_excluded_as_measured`.
13. The plan stops stating the 854-second job — `test_the_plan_states_the_measured_run`.
14. The record is renumbered — `test_the_record_is_numbered_and_dated`.
15. The changelog entry gains a second `**Changes:**` —
    `test_the_changelog_entry_has_one_changes_paragraph_directly_under_it`.
16. The record leaves the index — `test_the_record_is_listed_in_the_index`.
17. The evidence row loses a requirement phrase —
    `test_the_open_cell_quotes_and_the_deployment_gate_are_pinned`.
18. The `django` timeout stops reading 30 — `test_the_workflow_inventory_is_pinned`.
19. The restore drill's guarded exit becomes `exit 0` — `test_the_softeners_are_guarded`.

## Consequences

- **The budget is a measured fact now.** 707–885 s against the 900 s cap then in force, one
  cancellation at 916 s, 650 s of it the synthetic suite: a slower runner turns a green run red
  with no change to the tree, and option F's two pins — the gate suite's `['30', '30']` and ADR
  0226's measured table under its amendment — have since moved together in PR #21.
- **Adding a real gate will break these pins on purpose.** An artifact step, a registry push, an
  SBOM generator, a signing step, a digest-pinned base image, a staging `environment:` or a
  `GITHUB_OUTPUT` export each fails a test here and in ADR 0226's suite; the change and the two
  records have to move together.
- **The dependency half stays exact and the artifact half stays absent.** Hash-pinned locks, the
  negative control, the pre-install lock check and two strict audits run on every push; nothing
  is uploaded, signed, digested or gated, and CI success remains what the row says it is: not a
  security certification.
- **The blind spots are written down where a later owner will find them.** OS packages, base
  image layers, advisory freshness and the auditor's own supply chain are named in the plan, so
  "we run pip-audit" stops being an answer to a question about OS and transitive review.

## Limitations

- **Textual parsing, like the suite beside it.** Indentation and key spelling are part of the
  contract; a semantically identical workflow written differently moves the pins. A YAML parse
  would need a dependency the exact runtime lock does not carry.
- **Run timings are observations, not guarantees.** Six runs on GitHub-hosted runners cannot
  bound the seventh; the plan records the spread rather than a promise, and one of the six was
  cancelled rather than completed.
- **Local re-runs prove behavior, not environment.** The negative control, the lock-metadata
  check and the audits were re-run on 2026-11-29 from this sandbox; the audits depend on live
  advisory services, and a later run can differ where this one was green.
- **Only this repository's CI is measured.** A registry policy, an external pipeline, a manual
  procedure or a hosting-provider control could implement part of the gate elsewhere; nothing
  here would see it, and this suite has no network access at test time.
- **The gate is still open.** This record measures the gap and prices the six options; it
  implements none of them. An immutable artifact, its digest, its signature, its SBOM, its
  staging environment and its reviewer all remain unbuilt and unowned.
