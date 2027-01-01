# AI-03 Final Clinical and Test-Isolation Audit — target 691b965

Target: `691b965b608b323a37ea6715bc5cf45e348f7606` ("Complete AI-00 local-demo Candidate integration")
Clean clone: `/home/user/ai08/clean` (detached at target). Scope: local-demo only.
Window: started 2026-12-31T16:09:48Z; last recorded action 17:37:17Z (about 88 minutes active; suite finished 17:35:14Z).

## Verdict: PASS WITH LIMITATIONS (local-demo scope)

## Evidence

| Check | Result | Artifact |
|---|---|---|
| Canonical suite (`manage.py test --settings=daroobank.synthetic_test_settings -v 1 --noinput`) | Ran 2400 tests, OK, skipped 10, SUITE_RC=0 | `/home/user/ai08/serial_canon.log` (start 2026-12-31T17:07:16Z; end 2026-12-31T17:35:14Z (first observed 17:37:17Z)) |
| Dynamic boundary matrix (scratch, untracked, not committed) | All public and staff checks as expected; zero private-text leaks | `/home/user/ai08/matrix_run2.json` (run 1 invalid: pk collision) |
| Q09 qualification lifecycle on PR #37 head `82b5805e` (scratch, not committed) | See Mission B item 1; behaviour reproduced | `/home/user/ai08/q09_scratch.log` |
| Static: no statement/qualification models; migrations 0001–0003; staff views guarded; public read-only; staff/dev routes gated by DEBUG | Confirmed | clean clone |
| Static: demo seed creates only fabricated products (`فرآوردهٔ ساختگی`, `demo.example` URL) | Confirmed | `daroobank/demo_data.py` |

## Scratch-run contamination (not a target defect)

- Plain-run 1 (with my scratch matrix file in the clone) reported 9 failures: pinned file-count tests moved from 262→263 and 856→857 because of the untracked file, plus one inventory test that found the string `AI08_MATRIX_OUT` inside it. The scratch file was moved to `/home/user/ai08/scratch_quarantine/`. The 8 affected modules then passed on the clean tree (171 tests, OK).
- Plain-run 2 (clean tree, no `--settings`) reported 4 failures and 13 errors. Cause: the isolated-DB guard correctly refused to run probes against `test_daroobank_ai08`, because the suite expects the `daroobank.synthetic_test_settings` backend (CI's documented command). Not a target defect. Superseded by the canonical run.
- Earlier serial run on the SQL_ASCII cluster is not citable (`serial_full_ABORTED_SQL_ASCII.log`).

## Mission A — Clinical boundary (public/staff)

- Published monograph (public): 200, no private leaks.
- Unpublished draft (pk 3): 404 on `/clinical/3/` and `/api/v1/clinical/3/`.
- Withdrawn publication (pk 2): 404.
- Staff: anonymous, inactive, outsider blocked (302/403). Plain staff 403 on all routes. Author, reviewer, publisher, viewer: role-appropriate 200/403.
- POST cross-role: all 403. CSRF-less POSTs: 403. `STAFF_PORTAL_ENABLED=False`: 404 on all staff routes.
- Public serializer exposes only the cited reference's author (source metadata), no staff usernames.

## Mission B — Owner-decision items

1. **Qualification revival (PR #37 head `82b5805e`, not `691b965`).** Scratch scenario: a reviewer approves a draft, the qualification is withdrawn (publish refused with DraftConflict, no publication created), then the qualification is re-recognised, and the **old approval publishes** successfully. The code does not require a fresh approval after re-recognition. Whether this is intended is an owner decision. Not verified against the target.
2. **Synthetic labelling on public pages.** Public monograph shows the author-supplied `scope_notice`; there is no hard-coded synthetic badge. Staff templates carry hard-coded "محتوای آزمایشی" labels. Owner should decide whether public pages must carry a fixed label.
3. **`synthetic_ack`.** Required on draft, publish and related forms. `clinical/inspection.py` documents its checks as technical clues, not evidence verification. Not a verification claim.

## Mission C — Concurrency and stray-DB reproduction: NOT RUN

- Concurrent run and stray-test-DB reproduction on `daroobank_ai08` were not executed (time budget). The canonical run includes the cluster-wide probe-scan tests (`daroobank/test_migration_reversibility.py:261`, `daroobank/test_deployment_readiness.py:239`) and they passed. This does not prove the absence of stray databases under concurrency.

## Mission D — Fixture review (static only)

- Demo seed (`daroobank/demo_data.py`): fabricated products and sources, reserved `demo.example` domain. Acceptable for local demo.
- Restore fixture (`daroobank/synthetic_restore_fixture.py`): disposable-name guard is documented as an additional guard only, not proof of disposability. Opt-in drill only.
- No real-looking personal identifiers found in JSON fixtures in the scanned set.

## Limitations

- Mission C not run (concurrency, stray DB).
- Restore and browser suites (`restore_test_settings`, `browser_test_settings`) not run; they require the Docker-based `pg_dump` setup in CI.
- Q09 finding applies to PR #37 head, not to target `691b965`.
- Public synthetic labelling depends on author text.
- Local-demo scope only; no production claim.

## Not done
- Mission C concurrent/stray-DB reproduction.
- Restore/browser suites.
- Owner decisions for Mission B items (listed above, not decided).
