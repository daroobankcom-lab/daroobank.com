# AI-05 — Pricing Security and Concurrency Results (executed this session)

All results below were **run** this session on PostgreSQL 16.2 / Django
5.2.20 (Tree A unless stated). Suites named are the project's own tests;
no test was modified to pass (pin corrections touched only plan-count
literals — see DB evidence doc).

## Suites executed

| Suite group | Tree | Result |
|---|---|---|
| `pricing` (all modules: pipeline, staff observations, concurrency, reviews, actor/stage rechecks, snapshot consistency, corrupt presentation, amount bounds…) + `test_staff_authorization_matrix` + `test_staff_inflight_price_observation_writes` + `test_staff_write_route_inventory` + `test_staff_csrf_gate` | A | **277 tests OK** (89.3s) |
| Same + `test_price_observation_publication` | C (reconstruction) | **334 tests OK** |
| Full suite | A ×2 | 2,219 OK / 10 skipped each |
| Full suite | B / C | 77 / 133 failures — all in plan/census suites (`test_*_plan`, document links, reversibility counts); zero failures in any pricing, authorization-matrix, CSRF-gate, publication, or in-flight suite |

## Control-by-control (mission §11 list)

1. **Unauthorized staff cannot create observations** — authorization matrix +
   denial-parity suites pass (A, C). Route requires active staff +
   `pricing.view_pricecandidate`; staging/promotion additionally require
   `pricing.add_pricecandidate`, rechecked in service after lock.
2. **Permission revoked before decision → denied** — `test_review_actor_recheck`,
   `test_stage_actor_recheck` pass.
3. **Revoked while waiting for lock → denied after acquisition** —
   `test_staff_inflight_price_observation_writes` passes on A and C;
   post-lock `recheck_actor` with full route permission set.
4. **Stale page cannot approve changed observation** — `expected_status` +
   `expected_decision` guards; stale-page tests in
   `test_staff_observations`/`test_observation_concurrency` pass.
5. **Changed package cannot reuse old evidence** — `_require_current_package`
   recomputes exact match under lock; package-mutation tests pass.
6. **Changed source cannot silently remain valid** — candidate integrity +
   value-by-value evidence comparison; corrupt-evidence tests pass.
7. **Decisions append-only** — model-level `save`/`delete` refusals; tests pass.
8. **Unauthorized direct action-endpoint call** — deny-by-default:
   anything but a single plain `submit` requires review permission, checked
   before record lookup; matrix tests pass.
9. **CSRF enforced** — `test_staff_csrf_gate` passes on A and C (on C after
   merging #36's unified-rejection expectation; token-less POSTs rejected
   identically on every staff route/shape).
10. **Method restrictions** — `require_POST` action/promote routes; 405
    classification tests pass.
11. **Concurrent approve/reject cannot both succeed; no duplicate decisions** —
    `pricing/test_observation_concurrency.py` +
    `test_latest_review_lock.py` (two-connection TransactionTestCase races)
    pass on A and C.
12. **Package change racing approval** — lock ordering
    observation→candidate→package with package rows locked in
    `_require_current_package`; concurrency suites pass.
13. **Anomaly with threshold disabled** — `PRICE_ANOMALY_THRESHOLD = None`;
    percentage code cannot fire, structural codes still flag and gate
    publication behind a visible reason; `test_pipeline` threshold tests pass.
    (No threshold was set or changed.)
14. **Malformed deep flag cannot crash staff view** — see below.

## Deep nesting / malformed data (HTTP-level, executed)

Probe test (archived at `.ai05work/test_ai05_probe_deepnest.py`, removed from
candidate tree after running): observation's `anomaly_reasons` overwritten via
raw SQL, then real HTTP GETs via test client asserting 200 on staff queue,
staff detail, and public `/prices/`:

- 10,000-deep nested array → 200/200/200
- 5,000-deep nested object → 200/200/200
- Mixed array, plain string, number, null, object shapes → 200
- Bogus `?status=` filter → 400 (not 500, no traceback)

4/4 probe tests OK on Tree A. Mechanism verified in code:
`FlagListField.from_db_value` catches `(ValueError, RecursionError)` → `None`;
`_anomaly_labels` maps non-list/non-string shapes to «نامشخص». Reachable only
by direct DB writes (application writes only flat known codes via
`detect_anomalies`). Responses expose no traceback/internal data
(`bad_request`/error pages are fixed templates).

## Concurrency method note

The project's concurrency suites use separate PostgreSQL connections with
real row locks (verified in A and C runs above). Inherited race evidence
(25 approve/reject + 15 publish rounds, 91 corruption shapes × 1,001 loads —
comments 8035856555/8048389170) was **not** re-run this session; the suites
that encode those scenarios were re-run and pass.
