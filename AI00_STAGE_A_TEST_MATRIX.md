# AI-00 — Stage-A Test Matrix

## Environment and command shape

Python **3.11.2**, Django **5.2.20**, PostgreSQL **16.2**, hash-locked requirements, isolated
PostgreSQL socket `/tmp/ai00/stage-a-mission/pg/socket`, port **55432**, and synthetic test
settings. Every database was disposable. The full-suite command was:

```bash
export POSTGRES_DB=postgres POSTGRES_USER=postgres
export POSTGRES_HOST=/tmp/ai00/stage-a-mission/pg/socket POSTGRES_PORT=55432
export SYNTHETIC_TEST_KEY=stage-a-synthetic-only
export DAROOBANK_DEBUG=1 DAROOBANK_SECRET_KEY="${SYNTHETIC_TEST_KEY}" PYTHONHASHSEED=42
/tmp/ai00/stage-a-mission/venv/bin/python manage.py test --settings=daroobank.synthetic_test_settings -v 1 --noinput
```

## Results

| Scope | Exact commit/tree | Result |
|---|---|---|
| PR #36 exact head | `7ccb0d7bc87eef31b5f146d388b170c52c8326f1` / `e8da3074df66bdd2941ddec909616cece97ef3dd` | Ran 2175 tests in 1148.078s — OK (skipped=10) |
| Reconstructed code candidate | `5b97cb6295eff4b368895de184bf6e8700eaed8d` / `c20a698835be047f7084a81c39b41f8979a2b8a2` | Ran 2227 tests in 1235.578s — FAILED (skipped=10, failures=15) |
| Preflight report tree | preflight content; retained for failure provenance | Ran 2227 tests in 1260.518s — FAILED (skipped=10, failures=7) |
| Pre-final report tree | `62c1a8266740bade53e933d7d7b24ed962b56bdb` | Ran 2227 tests in 1209.457s — OK (skipped=10) |
| Final confirmation | final report tree; post-commit `AI00_DELIVERY_IDENTITY.json` | Ran 2227 tests — OK (skipped=10); log `candidate-full-final.log` |
| Focused catalog, permission, local review | reconstructed code candidate | Ran 105 tests in 43.283s — OK (skipped=0) |
| Populated rollback/reversibility | reconstructed code candidate | Ran 18 tests in 68.392s — OK (skipped=0) |
| Restore drill | reconstructed code candidate | Ran 6 tests in 21.943s — OK (skipped=0) |
| Encrypted restore and guard | reconstructed code candidate | Ran 11 tests in 11.277s — OK (skipped=0) |
| Chromium/RTL | reconstructed code candidate | Ran 1 tests in 150.157s — OK (skipped=0) |
| Intermediate sensitive report tree | pre-correction report tree; failures retained | Ran 494 tests in 62.796s — FAILED (skipped=1, failures=2) |
| Report-sensitive inventory/secrets | historical pre-final report tree | Ran 494 tests in 66.644s — OK (skipped=1) |
| Demo isolation assertions | reconstructed candidate working tree | 41 checks — PASSED (`candidate-demo-check.json`) |

## Failure register

The intermediate code-tree run had 15 recorded failures. Every test, subtest, assertion, source
location, and recorded category is preserved below; none is waived or relabelled as a pass. The
final full-suite register is separate so a later green run cannot erase the historical evidence.

### Intermediate code-tree failures

| Test / subtest | Source | Assertion | Recorded category |
|---|---|---|---|
| `daroobank.test_api_permissions_plan.UrlSurfaceAndPermissionBoundaryTests.test_recheck_sites_logging_and_management_command_gates` | `daroobank/test_api_permissions_plan.py:515` | AssertionError: 23 != 22 | authorization inventory drift after AI-01 permission gate |
| `daroobank.test_architecture_hosting_plan.OwnershipTests.test_the_documents_that_say_there_is_no_owner_are_pinned` | `daroobank/test_architecture_hosting_plan.py:1237` | AssertionError: 277 != 278 : the document population behind the ownership counts moved | inventory/pin drift |
| `daroobank.test_architecture_hosting_plan.RelationTests.test_the_document_totals_move_by_exactly_this_delivery` | `daroobank/test_architecture_hosting_plan.py:1307` | AssertionError: 287 != 288 : the tracked markdown total is not the owner pin plus the root report | inventory/pin drift |
| `daroobank.test_architecture_hosting_plan.RelationTests.test_the_neighbour_pins_this_delivery_moves_are_updated` | `daroobank/test_architecture_hosting_plan.py:1329` | AssertionError: 824 != 825 : tracked files stopped matching the connection suite TREE_FILE_COUNT + 3 | inventory/pin drift |
| `daroobank.test_backup_operating_service_plan.CustodyTests.test_the_envelope_key_is_made_and_destroyed_by_the_test` | `daroobank/test_backup_operating_service_plan.py:1255` | AssertionError: 271 != 272 | inventory/pin drift |
| `daroobank.test_backup_operating_service_plan.PinRecountTests.test_the_neighbouring_populations_exclude_the_documents_this_delivery_writes` | `daroobank/test_backup_operating_service_plan.py:1579` | AssertionError: 177 != 178 : the retention lines the governance suite counts moved by something other than the two clauses this delivery appends | inventory/pin drift |
| `daroobank.test_backup_operating_service_plan.TreePopulationTests.test_the_document_counts_the_plan_quotes_are_reproducible — subtest label='a backup term'` | `daroobank/test_backup_operating_service_plan.py:782` | AssertionError: 89 != 90 : the count of documents with a backup term moved | inventory/pin drift |
| `daroobank.test_backup_operating_service_plan.TreePopulationTests.test_the_document_counts_the_plan_quotes_are_reproducible — subtest label='an owner word'` | `daroobank/test_backup_operating_service_plan.py:782` | AssertionError: 47 != 48 : the count of documents with an owner word moved | inventory/pin drift |
| `daroobank.test_backup_operating_service_plan.TreePopulationTests.test_the_tracked_population_is_what_the_plan_says` | `daroobank/test_backup_operating_service_plan.py:742` | AssertionError: 824 != 825 : the tracked population moved | inventory/pin drift |
| `daroobank.test_ci_supply_chain_plan.PinReadingTests.test_the_pin_constants_are_read_from_their_owners` | `daroobank/test_ci_supply_chain_plan.py:507` | AssertionError: 821 != 822 | inventory/pin drift |
| `daroobank.test_data_governance_plan.DataGovernancePlanTests.test_no_document_states_a_retention_period_for_a_governance_record` | `daroobank/test_data_governance_plan.py:903` | AssertionError: 177 != 178 : the retention line count moved: 177 | inventory/pin drift |
| `daroobank.test_data_governance_plan.DataGovernancePlanTests.test_nothing_this_plan_prices_exists` | `daroobank/test_data_governance_plan.py:1197` | AssertionError: 287 != 288 : the tracked .md total is not the docs/ total plus the root documents, minus the six documents this delivery writes and added records | inventory/pin drift |
| `daroobank.test_data_governance_plan.DataGovernancePlanTests.test_the_documents_promises_are_counted — subtest phrase='qualified'` | `daroobank/test_data_governance_plan.py:1008` | AssertionError: 12 != 13 : the documents that say 'qualified' changed: 12 | inventory/pin drift |
| `daroobank.test_database_connection_plan.MeasuredNumberTests.test_the_tree_still_contains_no_pooler` | `daroobank/test_database_connection_plan.py:519` | AssertionError: 821 != 822 : the tree the plan counts over moved; recount it from the tree | inventory/pin drift |
| `daroobank.test_secrets_access_plan.NeighbourTests.test_the_counts_the_pins_state_are_the_counts_the_tree_has` | `daroobank/test_secrets_access_plan.py:1151` | AssertionError: Tuples differ: (287, 244, 1526, 821, 256) != (287, 244, 1526, 822, 256) | inventory/pin drift |

### Preflight full-suite failures (retained; not waived)

| Test / subtest | Source | Assertion | Recorded category |
|---|---|---|---|
| `daroobank.test_backup_operating_service_plan.TreePopulationTests.test_the_paired_counts_are_reproducible — subtest label='an owner and an archive word'` | `daroobank/test_backup_operating_service_plan.py:795` | AssertionError: Tuples differ: (10, 11) != (8, 9) | inventory/pin drift |
| `daroobank.test_local_review.DemoSettingsTests.test_a_demo_database_cannot_be_opened_outside_debug` | `daroobank/test_local_review.py:108` | AssertionError: 'may only be opened in debug' not found in 'Traceback (most recent call last):\n  File "<string>", line 1, in <module>\n  File "/tmp/ai00/stage-a-mission/venv/lib/python3.11/site-packages/django/conf/__init__.py", line 81, in __getattr__\n    self._setup(name)\n  File "/tmp/ai00/stage-a-mission/venv/lib/python3.11/site-packages/django/conf/__init__.py", line 68, in _setup\n    self._wrapped = Settings(settings_module)\n                    ^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "/tmp/ai00/stage-a-mission/venv/lib/python3.11/site-packages/django/conf/__init__.py", line 166, in __init__\n    mod = importlib.import_module(self.SETTINGS_MODULE)\n          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "/usr/lib/python3.11/importlib/__init__.py", line 126, in import_module\n    return _bootstrap._gcd_import(name[level:], package, level)\n           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "<frozen importlib._bootstrap>", line 1206, in _gcd_import\n  File "<frozen importlib._bootstrap>", line 1178, in _find_and_load\n  File "<frozen importlib._bootstrap>", line 1149, in _find_and_load_unlocked\n  File "<frozen importlib._bootstrap>", line 690, in _load_unlocked\n  File "<frozen importlib._bootstrap_external>", line 940, in exec_module\n  File "<frozen importlib._bootstrap>", line 241, in _call_with_frames_removed\n  File "/tmp/ai00/stage-a-mission/candidate/daroobank/settings.py", line 27, in <module>\n    SECRET_KEY = require_nondebug_secret(SECRET_KEY)\n                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File "/tmp/ai00/stage-a-mission/candidate/daroobank/configuration.py", line 15, in require_nondebug_secret\n    raise ImproperlyConfigured(\'DAROOBANK_SECRET_KEY must be a non-debug secret with a supported shape.\')\ndjango.core.exceptions.ImproperlyConfigured: DAROOBANK_SECRET_KEY must be a non-debug secret with a supported shape.\n' | inventory/pin drift |
| `daroobank.test_secrets_access_plan.EntropyTests.test_an_entropy_floor_would_change_no_verdict_in_this_tree — subtest floor='100 bits'` | `daroobank/test_secrets_access_plan.py:727` | AssertionError: 4 != 3 : the plan quotes how many literals a 100-bit floor catches | synthetic secret-literal inventory drift |
| `daroobank.test_secrets_access_plan.EntropyTests.test_an_entropy_floor_would_change_no_verdict_in_this_tree — subtest floor='150 bits'` | `daroobank/test_secrets_access_plan.py:727` | AssertionError: 9 != 8 : the plan quotes how many literals a 150-bit floor catches | synthetic secret-literal inventory drift |
| `daroobank.test_secrets_access_plan.EntropyTests.test_an_entropy_floor_would_change_no_verdict_in_this_tree — subtest floor='200 bits'` | `daroobank/test_secrets_access_plan.py:727` | AssertionError: 9 != 8 : the plan quotes how many literals a 200-bit floor catches | synthetic secret-literal inventory drift |
| `daroobank.test_secrets_access_plan.EntropyTests.test_an_entropy_floor_would_change_no_verdict_in_this_tree — subtest floor='3.5 bits per character'` | `daroobank/test_secrets_access_plan.py:734` | AssertionError: 3 != 2 | synthetic secret-literal inventory drift |
| `daroobank.test_secrets_access_plan.EntropyTests.test_nine_key_literals_exist_and_exactly_one_is_accepted` | `daroobank/test_secrets_access_plan.py:687` | AssertionError: Items in the first set but not the second: 'synthetic-only' : a key literal was added, removed or reworded; the plan quotes all nine | synthetic secret-literal inventory drift |

### Intermediate sensitive-tree failures (retained; not waived)

| Test / subtest | Source | Assertion | Recorded category |
|---|---|---|---|
| `daroobank.test_backup_operating_service_plan.PinRecountTests.test_the_neighbouring_populations_exclude_the_documents_this_delivery_writes` | `daroobank/test_backup_operating_service_plan.py:1579` | AssertionError: 190 != 185 : the retention lines the governance suite counts moved by something other than the two clauses this delivery appends | inventory/pin drift |
| `daroobank.test_data_governance_plan.DataGovernancePlanTests.test_no_document_states_a_retention_period_for_a_governance_record` | `daroobank/test_data_governance_plan.py:903` | AssertionError: 190 != 185 : the retention line count moved: 190 | inventory/pin drift |

### Final full-suite failures

No final failure register was recorded; see the final full-suite result above.

## Skips and unexecuted checks

The historical and preflight full runs report **10 skips**; the final run's skip count is shown in
its row. Skips are not passes. Restore, encrypted-restore, and Chromium checks were run explicitly with their
opt-in settings as shown above. The search-index benchmark and actual Windows 11/Docker Desktop
verification remain unexecuted. No Docker/container scan or production deployment was performed.
The intermediate `SQL_ASCII` run was aborted and is not counted as a valid suite result.
