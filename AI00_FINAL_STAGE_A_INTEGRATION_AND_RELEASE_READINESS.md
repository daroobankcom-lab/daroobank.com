# AI-00 — Final Stage-A Integration and Release Readiness

**Author:** AI-00 — Principal Repository Integrator / Release Architect
**Mission evidence:** append-only worklog timestamps (UTC)
**Current `main`:** `ba774e87449e376fcf750c3feff8345403fa6edc`
**Candidate branch:** `arena/81b003b2-daroobank-com` (the fixed Arena session branch)
**Reconstructed code commit:** `5b97cb6295eff4b368895de184bf6e8700eaed8d`
**Reconstructed code tree:** `c20a698835be047f7084a81c39b41f8979a2b8a2`
**Validated final tree:** `see post-commit delivery identity`
**Session-branch delivery identity:** post-commit `AI00_DELIVERY_IDENTITY.json`

> **Scope and accessibility.** The earlier local commit `62f8e22fb7f4ba15027480ad9cce9ce4860eabb3`
> existed only in this sandbox at the accessibility check and was not present in `origin` heads or
> the GitHub commit API. It is retained only as historical local context, not as test evidence.
> This candidate was reconstructed in a fresh detached clone of the
> live `main` and isolated worktrees. The session cannot create a differently named branch; the
> fixed branch above is therefore the publication target. No PR was merged into `main`.

## 1. Current GitHub state

The refs and PR metadata were refreshed from GitHub during this mission. Standalone workflow
state is recorded as context, not as a substitute for exact-candidate tests.

| PR | State | Head SHA | Base | Mergeable / workflow state |
|---|---|---|---|---|
| #33 | OPEN | `8ad9b87f6b0b6749ca8a99e1292d8ed26e5372aa` | `main` | MERGEABLE / UNSTABLE; combined-status=pending; compose=failure (run 51157579091), django=failure (run 51157602537) |
| #34 | OPEN | `03e37edc37037e779313624a4fb27465ca4cd105` | `main` | MERGEABLE / CLEAN; combined-status=pending; compose=success (run 51160109276), django=success (run 51160109276) |
| #35 | OPEN | `11149f788bcf246b1414927642e75fe63195de6e` | `arena/327f0a81-daroobank-com` | MERGEABLE / CLEAN; combined-status=pending; compose=success (run 51701749257), django=success (run 51701749257) |
| #36 | OPEN | `7ccb0d7bc87eef31b5f146d388b170c52c8326f1` | `main` | MERGEABLE / CLEAN; combined-status=pending; compose=success (run 51676111669), django=success (run 51676111669), local-review=success (run 51676111669), windows-scripts=success (run 51676111669) |
| #37 | OPEN | `82b5805e1008b8dfff142ae05d604926fcf2fa8b` | `main` | MERGEABLE / UNSTABLE; combined-status=pending; compose=failure (run 51675742912), django=failure (run 51675749383) |
| #38 | OPEN | `c956d5694256c4ea27f0f91440ae3d32e264f733` | `main` | MERGEABLE / CLEAN; combined-status=pending; compose=success (run 51677251858), django=success (run 51677251858) |
| #39 | OPEN | `1ec73b9eeaa9f3419a63893dde347e6cac411b5d` | `main` | MERGEABLE / UNSTABLE; combined-status=pending; compose=failure (run 51254274241), django=failure (run 51254280921) |
| #40 | OPEN | `6dc171d6cc0f94f75a1897bf01aa63edc9637eb7` | `main` | MERGEABLE / UNSTABLE; combined-status=pending; compose=failure (run 51258976303), django=failure (run 51258976303) |
| #41 | OPEN | `93de190ff06630ddc5d08d702bf934a33e73ea66` | `arena/327f0a81-daroobank-com` | MERGEABLE / UNSTABLE; combined-status=pending; compose=failure (run 51695559885), django=failure (run 51695559885) |
| #42 | OPEN | `d66efef006666049fd9611c919a155f65b202ee2` | `arena/327f0a81-daroobank-com` | MERGEABLE / UNSTABLE; combined-status=pending; compose=failure (run 51767999469), django=failure (run 51767999469) |

Additional handoff refs: AI-01 report branch `arena/c0126a95-daroobank-com` at
`681958037b70198e90c969f973a8f476fd752a6b`; AI-06 report branch
`arena/4155a4b9-daroobank-com` at `8a72ef1a90ef70df77b3d8c4ee757fcf2edd03b4`.
The historical integration branch remains `arena/4bf334d0-daroobank-com` at
`504e72ee9be77dff80b08ed49a4135af9f533210`; it was not merged wholesale because it carries
content outside this Stage-A scope.

## 2. Included and excluded work

| PR / lane | Decision | Reason |
|---|---|---|
| #34 | **INCLUDED** | Complete 10-file Django 5.2.20 dependency-security change; hash-locked lock retained. |
| #40, #41 | **INCLUDED through #42/#35** | Ancestry verified; their commits are not applied a second time. |
| #42 | **INCLUDED** | Final catalog hardening; only the additional `d66efef` commit is new relative to #35's ancestry. |
| #35 | **INCLUDED** | AI-01 normalized IRC projection and the required `0009 → 0010` migration relationship. |
| #36 | **INCLUDED after exact-head gates** | 2,175-test exact-head suite and real demo isolation passed before merging; AI-06's four-file script patch is included. |
| #37 Clinical | **EXCLUDED** | F-1, Q09, 14 unapproved owner decisions, and `clinical.0004` reverse data loss remain unresolved. |
| #38 Source Intelligence | **EXCLUDED** | Multicast/NAT64 patch is not published and the 46-path integrated reconciliation is not certified; the frozen preview had 111 pin/documentation failures. |
| #39 Pricing | **EXCLUDED** | AI-05's final audit says not certified; five owner decisions remain open and Patch 5's full tree is unreproducible. |
| #33 / historical non-catalog content | **NOT MERGED** | Only the three AI-01 catalog conflict resolutions were taken; historical pricing/clinical/docs content was not carried in. |

## 3. Commit DAG and merge order

| Step | Operation | Source SHA | Result commit | Result tree | Merge base | Files | Conflicts |
|---|---|---|---|---|---|---|---|
| 0 | base live main | `ba774e87449e376fcf750c3feff8345403fa6edc` | `ba774e87449e376fcf750c3feff8345403fa6edc` | `bfcd2f4887616ae720849a4448eb35e6bfd8493e` | n/a | 0 | none |
| 1 | PR #34 Django 5.2.20 | `03e37edc37037e779313624a4fb27465ca4cd105` | `06952c4393ad90b3feb9e6afdc099a95c0e6a80d` | `9a8e1c8b4ba2d679150568c1696703f5c3dfc466` | `ba774e87449e376fcf750c3feff8345403fa6edc` | 10 | none |
| 2 | PR #35 catalog/AI-01 | `11149f788bcf246b1414927642e75fe63195de6e` | `ee0e521c8b1a9bc6d3ac9ad9e6078d9357472455` | `8454bff5a585297b16ae85dd1b7daa61680b3b27` | `ba774e87449e376fcf750c3feff8345403fa6edc` | 71 | requirements.txt |
| 3 | PR #42 catalog/AI-02 final | `d66efef006666049fd9611c919a155f65b202ee2` | `cd69f4db42d4a39e27247838fb7be56053f13150` | `cfafcd61f1506f817362b14f28030273782d17dc` | `93de190ff06630ddc5d08d702bf934a33e73ea66` | 3 | none |
| 4 | PR #36 local review | `7ccb0d7bc87eef31b5f146d388b170c52c8326f1` | `d96d8d2963e36c5c52a76f7c4bfa264b0df94949` | `fbf8278018f54b31605d40effdf138f6a6d38a8c` | `ba774e87449e376fcf750c3feff8345403fa6edc` | 117 | 16 inventory/prose files |
| 5 | AI-01 three catalog conflict resolutions | `0d5be257cebd2bdee3e5a82df56a828ee2e2efe5` | `ea979c49f1d06ced4cfd929b58f5274e3010d1f0` | `ea578a616f71c3246ef192d602b24e0d02953243` | `n/a (patch)` | 3 | three previously conflicted catalog files |
| 6 | AI-06 Windows script fixes | `c72e637be4169c38bc401a0f71e09391fbe65885` | `5b97cb6295eff4b368895de184bf6e8700eaed8d` | `c20a698835be047f7084a81c39b41f8979a2b8a2` | `n/a (patch)` | 4 | none |

The AI-01 file patch source is Candidate B `0d5be257cebd2bdee3e5a82df56a828ee2e2efe5`;
its later report tip is `681958037b70198e90c969f973a8f476fd752a6b`. The AI-06 code patch
source is `c72e637be4169c38bc401a0f71e09391fbe65885`; its later report tip
`8a72ef1a90ef70df77b3d8c4ee757fcf2edd03b4` is not the code source and was not merged.
Source parents and already-included commits are recorded explicitly in the manifest.

The complete machine-readable manifest, including every changed path, parent, source tree,
conflict path, and patch digest, is `AI00_STAGE_A_MERGE_AND_CONFLICT_MANIFEST.csv`.
The catalog chain is `catalog 0008 → 0009_manual_entry → 0010_identitypackage_irc_normalized`.
The migration blobs are `d3c58cb535c4aa3d61f0a2d09665c23122f8a016` and
`29a0f65cb43cb3c52d23450798765495bfacae1e`, respectively.

## 4. Migration graph and schema evidence

On the reconstructed code tree, Python 3.11.2, Django 5.2.20, and PostgreSQL 16.2 were used:

- `manage.py check`: no issues; `makemigrations --check --dry-run`: no changes detected.
- Fresh disposable migration: 36 applied migrations; schema inspection: `no_selected_issues`,
  40 tables, 376 columns, 67 foreign keys, 63 unique keys, 43 CHECK constraints, 75 field
  indexes, and 7 named indexes.
- MigrationLoader: 36 nodes, one leaf per app, no conflicts or cycles. Catalog's sole leaf is
  `0010_identitypackage_irc_normalized`.
- Populated rollback/reversibility: **Ran 18 tests in 68.392s — OK (skipped=0)**. This includes the two
  catalog-side rollback tests retained by the AI-01 resolution.
- Restore drill: **Ran 6 tests in 21.943s — OK (skipped=0)**; encrypted restore/guard:
  **Ran 11 tests in 11.277s — OK (skipped=0)**.

Rollback is destructive by design: reversing `0009`/`0010` drops their columns/tables. Use only
disposable databases; a populated backup is required before any real rollback.

## 5. Test matrix and failure register

Environment for the synthetic runs: Python 3.11.2, Django 5.2.20, PostgreSQL 16.2 on an isolated
Unix socket at port 55432, `PYTHONHASHSEED=42`, disposable databases, and
`daroobank.synthetic_test_settings` unless another settings module is named.

| Gate | Exact tree / scope | Result |
|---|---|---|
| PR #36 exact-head acceptance | `7ccb0d7bc87eef31b5f146d388b170c52c8326f1` | Ran 2175 tests in 1148.078s — OK (skipped=10) |
| Focused catalog/permission/local review | reconstructed code tree | Ran 105 tests in 43.283s — OK (skipped=0) |
| Full synthetic suite — intermediate code tree | `5b97cb6295eff4b368895de184bf6e8700eaed8d` | Ran 2227 tests in 1235.578s — FAILED (skipped=10, failures=15) |
| Full synthetic suite — preflight report tree | preflight content; retained for failure provenance | Ran 2227 tests in 1260.518s — FAILED (skipped=10, failures=7) |
| Full synthetic suite — pre-final report tree | `62c1a8266740bade53e933d7d7b24ed962b56bdb` | Ran 2227 tests in 1209.457s — OK (skipped=10) |
| Full synthetic suite — final confirmation | final report tree; post-commit `AI00_DELIVERY_IDENTITY.json` | Ran 2227 tests — OK (skipped=10); log `candidate-full-final.log` |
| Intermediate sensitive report tree | pre-correction report tree; failures retained | Ran 494 tests in 62.796s — FAILED (skipped=1, failures=2) |
| Report-sensitive inventory/secrets suites | historical pre-final report tree | Ran 494 tests in 66.644s — OK (skipped=1) |
| Demo isolation assertions | reconstructed candidate working tree | 41 checks — PASSED (`candidate-demo-check.json`) |
| Chromium/RTL | reconstructed code tree | Ran 1 tests in 150.157s — OK (skipped=0) |
| Dependency and runtime gates | final candidate | passed: pip check, runtime lock validation, pip-audit --strict; audit log `candidate-pip-audit-final-pre.log` |

The intermediate full run's 15 failures are preserved below, including subtests. Their recorded
categories are provenance, not a waiver or a claim that they were functional failures. The final
confirmation row is the acceptance result; skipped tests are never counted as passes. If the final
run has failures, its complete register is included separately below.

### Historical intermediate-code failure register (15 entries)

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

### Preflight full-suite failure register (retained; not waived)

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

### Final full-suite failure register

No final failure register was recorded; see the final full-suite result above.

The first PR #36 attempt used an accidentally `SQL_ASCII` disposable cluster and was stopped;
its log is retained as an environment failure, not a product result. The valid UTF-8 rerun is
the 2,175-test row above. Two inspection-command API mistakes during graph probing were corrected
by using `MigrationLoader.detect_conflicts()`; the final graph result is the one reported above.

## 6. Security and container results

- Hash-locked Python dependencies install successfully. Final-candidate gate evidence: passed: pip check, runtime lock validation, pip-audit --strict; audit log `candidate-pip-audit-final-pre.log`.
  The audit is a Python dependency audit only; it is not a container or production-image scan.
- No Docker daemon, PowerShell, registry access, or fresh container scan is available in this
  sandbox. No production image is published or deployed.
- AI-06's quoted scan remains **215 findings: 2 Critical, 64 High, 81 Medium, 13 Low, 55
  Negligible**, with 23 High/Critical without a fix. The production image is **not ready**.
- Source Intelligence remains excluded; its multicast/NAT64 residual is not claimed fixed.
- Browser execution passed with Chromium 153.0.8010.0 at 320/390/768/1440. Axe manual-review
  notices are disclosed in the log and are not represented as automatic passes.

## 7. Windows/Docker and local-review status

PR #36's exact head `7ccb0d7bc87eef31b5f146d388b170c52c8326f1` has successful `local-review`,
`compose`, `django`, and `windows-scripts` check runs. The AI-06 source commit
`c72e637be4169c38bc401a0f71e09391fbe65885` is recorded separately in the handoff; its reported
Windows Server 2025/PowerShell 5.1/WSL 2 evidence is not represented as a fresh test of the
integrated candidate. **Windows 11 + Docker Desktop is NOT TESTED**; Windows Server 2025 with
WSL 2 is not a substitute. The owner must perform the Windows 11 checklist before calling that
platform verified.

The local review build is demo-only. Start/Status/Stop commands and data-preservation rules are
in `AI00_LOCAL_REVIEW_HANDOFF.md`. The throwaway CI cleanup scripts contain destructive volume
commands and must never be run against a review environment whose data matters.

## 8. Outstanding owner decisions and exclusions

1. **Catalog concurrency:** 31/31 deterministic and uninstrumented cross-session duplicate
   reproductions remain documented by AI-01/AI-02. No uniqueness constraint, index, or lock was
   added. Until the owner chooses a remedy, manual catalog creation is **single-writer only**;
   concurrent multi-user catalog writes are not certified safe.
2. **Permission model:** the AI-01 resolution retains the historical CHANGE gate for creating
   already-verified/published records. The owner must confirm that model and the decision to
   land only the three catalog resolutions rather than historical integration content.
3. **Clinical:** F-1, Q09, all 14 owner decisions, and the `clinical.0004` data-loss risk remain
   unapproved; #37 stays excluded.
4. **Source Intelligence:** publish and test the multicast/NAT64 patch and complete the 46-path
   reconciliation before reconsidering #38.
5. **Pricing:** all five AI-05 owner decisions and Patch 5 reproducibility remain open; #39 stays
   excluded.
6. **Windows/production:** Windows 11 Docker Desktop verification and production-image remediation
   remain owner actions.
7. **Missing handoff artifacts:** requests were posted on PRs #37, #38, #39, and #42 for the
   referenced AI-02/AI-03/AI-04/AI-05 files. Available PR comments are the interim evidence; no
   missing content was invented.

See `AI00_OWNER_DECISIONS_AND_EXCLUSIONS.md` for the complete register.

## 9. Final verdict

**PENDING — no final verdict authorized**

A green synthetic suite is not production readiness. The candidate remains local-review only,
with the single-writer restriction, excluded lanes, unrun platform checks, and production-image
findings explicitly preserved.
