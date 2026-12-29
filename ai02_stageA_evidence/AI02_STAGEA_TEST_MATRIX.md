# AI-02 Stage-A-D — test reconciliation matrix

Date: 2026-12-28. Tree: `3752aaeb` + patches `05`–`11` (`regressions/patch-series-replay.log`
reproduces the tree the suite ran on, 0 differing paths). Logs: `suites/stageA-D-full.log`
(the first run, red) and `suites/stageA-E-green.log` (the final run, green).

## The two runs

| Run | Command | Result |
|---|---|---|
| baseline (`3752aaeb`) | `manage.py test --settings=daroobank.synthetic_test_settings` | **2227 tests, OK**, 10 skipped, 1082 s — `suites/baseline-stageA-full.log` |
| Stage-A-D, first run | same | **2255 tests, 66 failures, 12 errors**, 10 skipped, 1226 s — `suites/stageA-D-full.log` |
| Stage-A-D, final | same | **2255 tests, OK**, 10 skipped, 1265 s — `suites/stageA-E-green.log` |

The 28-test delta is `catalog.test_irc_stage_a_guards` (28 tests, all green). Nothing was
deleted, skipped or `xfail`ed to reach the green run; every one of the 78 red results is
accounted for below.

## Four categories, and the rule applied to each

| Category | Count | What it was | Rule applied |
|---|---|---|---|
| fixture-caused by the new invariant | 12 | a second `ProductPresentation` with a repeated IRC written without an acknowledgement: `pricing/test_comparisons.py`, `test_corrupt_presentation_matching.py`, `test_import_cache.py`, `test_import_irc_cache.py`, `test_workflow.py`, `pricing/tests.py`, `test_concurrency.py`, `daroobank/test_matching_projection_fetch.py` | the fixture says what it means through `catalog.testing_irc` (`duplicate_allowed`, `create_presentation`), so the write is acknowledged in its own transaction. The guard was **not** weakened, and no `IntegrityError` was converted into a skip |
| fixture-caused by the derived projection | 5 | a row with a stale `irc_normalized` produced by `QuerySet.update(irc=...)`, which the `0012` trigger now derives: `pricing/test_corrupt_presentation_matching.py`, `test_import_irc_cache.py`, `daroobank/test_actor_attribution_inventory.py` | the damaged row is written with `catalog.testing_irc.triggers_disabled()` — the only way such a row can exist, and the state a database migrated before `0012` still holds |
| count pin moved with the tree | 52 | models `31 → 33`, relations `40 → 43` (`42` base tables plus the `0013` census view), project migrations `21 → 26`, `catalog` migrations `10 → 15`, applied migrations `36 → 41`, test modules `256 → 257`, non-test modules `131/140 → 134/143`, tracked files `831 → 840`, `auth_permission` rows `80 → 88`, `recheck_actor` sites `23 → 24`, foreign keys `67 → 69`, columns/indexes/constraints `376/147/188 → 395/152/193`, `catalog` tables `15 → 18`, guard messages `38 → 40`, lookups `55 → 56` | each pin was set to the number the tree **derives**, and every document that quotes it was recounted, never the other way round. The owner suite is the single source: `test_backup_recovery_plan.PROJECT_MODEL_COUNT` and `MIGRATION_MODULES`, `test_database_connection_plan.TREE_FILE_COUNT`, `test_database_migration_plan.TEST_MODULE_COUNT`, read by `owner_constant` everywhere else |
| premise changed by the mechanism | 14 | the projection is now the database's (a synthetic repair writes `search_text` and **defers** `irc_normalized` to the trigger); a partial unique index is a shape the inspector supports (`catalog_ircholder_single_unacknowledged`); four migrations now legitimately create triggers; the acknowledgment evidence FK is `PROTECT`; the `catalog` and `contenttypes` cascades are longer; `RunSQL.noop` rather than `RunPython.noop` is the no-op reverse of a SQL data operation | the test states the new premise explicitly and pins it, so the change is visible in a diff rather than absorbed silently. Each such assertion carries the reason in a comment |

Two results are worth naming because they are **not** pin drift:

* `test_a_projection_repair_changes_two_fields_and_creates_no_row_anywhere` — the synthetic
  repair tool used to rewrite `irc_normalized`. Since `0012` that column is the database's, so
  the tool now reports it under `deferred` and refuses to write it. A stale projection is a
  **data** repair (`0014`), not a synthetic one. The test asserts both halves.
* `test_every_foreign_key_is_protect_and_deferrable` — the acknowledgement evidence FK is
  `PROTECT` (`0015`), and the registry row beside it stays `CASCADE`, because a claim follows
  its row while an acknowledgement is a decision. The suite now pins that exception by name
  (`REGISTRY_CASCADE = 1`) instead of asserting that no `CASCADE` exists anywhere.

## What was not done

* No test was removed, renamed to avoid collection, skipped, or marked expected-to-fail.
* No guard, trigger, constraint or index was dropped to make a fixture pass.
* No assertion was loosened to a range or to `assertIsNotNone`.

## The candidate runs (2026-12-29)

The numbers above were measured against the patch-replay worktree in the previous round. This
round re-ran everything against the committed candidate, on a rebuilt machine, from a re-fetched
base.

| Run | Tree | Result |
|---|---|---|
| first run of the replayed tree | detached worktree at `3752aaeb` + `05`–`11`, tree `72e9d329` | **2255 tests, 1 failure, 10 skipped, 1149 s** — `suites/stageA-D-candidate-run1-2026-12-29T0453Z-maxconn.log` |
| delivery run | application tree extracted from the branch (840 paths, identical to `72e9d329`) | **2255 tests, OK, 10 skipped, 1135 s** — `suites/stageA-D-candidate-final-2026-12-29T051745Z.log` |
| catalog app alone | same tree, `manage.py test catalog` | **481 tests, OK, 1 skipped, 231 s** — `suites/catalog-candidate-2026-12-29T053833Z.log` |
| run inside the branch (evidence checked out) | branch working tree | aborted and not quoted: `MeasuredNumberTests.test_the_tree_still_contains_no_pooler` counts **1115** files against the pinned **837**, because the pin counts the tree it is in and the evidence bundle is in it. This is why the delivery run uses the extracted application tree. |

The single failure is classified in `AI02_STAGEA_CANDIDATE_REPORT.md` §4: this round's cluster had
been started with `max_connections=200` for the 16-thread probes, and
`CatalogShapeTests.test_the_server_bounds_no_wait_and_configures_nothing` asserts that no
connection or capacity setting is configured away from its compiled default. The setting was
returned to `100` and the suite re-run; no test file, pin or assertion was touched to accommodate
it. The runtime was also corrected from Django 5.2.19 (a stale install) to the pinned 5.2.20 before
the authoritative run.

Nothing else moved: the 2255-test count, the 10 baseline skips and the 28-test Stage A-D delta are
the same as in the previous round, so the four failure categories above are still the complete
account of the red run and none of them reappeared.
