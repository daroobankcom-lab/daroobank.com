# AI05 Stage-A mission — append-only worklog
Timer start: see timer-start.txt (epoch 1798488143, monotonic_ns 15408329899).
- S-00: Stage-A baseline 3752aaeb = refs/heads/arena/81b003b2 tip; PR#39 head 1ec73b9 verified unchanged; main ba774e87.
- S-01: env rebuilt (Django 5.2.20 hash-locked from Stage-A requirements, PG16.2 socket /tmp/pgsock:55432).
- S-02: patches 1-5 re-extracted from PR#39 comments 8035856555/8048389170; SHA-256 5/5 EXACT vs manifest:
  P1 caefa9aa667a6554b61a5c18781c85750a7a400ac68fac8db135a6a985a5d210
  P2 c83f51cd4d71d899eff1bc6c640d7eb5ea54e7581a3c371beebe672b10db2a8e
  P3 4fdbfd8c6606f805f7c4af190bbfedce651f559b7055bb5bcbcd4400d56229ca
  P4 1462216a03f78800e5df0719efc97df7de95fefbf578c6133aa95e726091782a
  P5 05e51b21a2d74f31e73e409602739bc4ef4cbd38b28470151e2f41416a5f78ed
  Original full Patch-5 tree 9d0c38e3... remains UNRECOVERED (not claimed).
- S-03: Stage-A pricing state observed: migrations 0001-0003 only, no anomaly_reasons, staff_views 2x bad_request (pre-P3 + #36 labels refactor present).

## S-04 recount completion (schema/staff/backup-operating families)
- utc=2026-12-28T21:40:00Z epoch=1798491600 monotonic_ns=15408329899 (approx markers; entries appended at execution time)
- Measured candidate schema on fresh canddb after Archive->Snapshot rename: tables 41, columns 380, indexes 149, inventory constraints 191, FKs 68, applied 39, pricing migrations 6.
- Renamed PriceObservationAnomalyReasonsArchive -> ...Snapshot in pricing/models.py + migrations 0004/0005 (PROTECT FK, dropped archived_at); makemigrations --check clean.
- Recount batches A-D across CURRENT_SCHEMA pins (4 suites), reversibility inventory, catalog cascades (contenttypes 33 / auth 31), populated-rollback drill (fixture gained snapshot row; POPULATED 32 tables/39 rows; blocked-plan order now pricing 0006,0005,0004...), document_links (ADR 245, SUITE_LINE 35, LINK 1533), MFA/secret module+route pins (142/260/73), docs prose literals (41 tables/380 cols/149 idx/191 constr/68 FK/39 applied/24 modules; 4 unapplied pricing migrations at 0002).
- Staff families: matrix ROUTES 52->56 (+4 pricing observation routes), shape counts (viewer 31, POST 11, pk routes 33); shared fixture build_object_rows extended with a genuinely promoted synthetic observation (staged candidate dated + digest recomputed, separate reviewer accepts exact package, promote_accepted_candidate); CSRF gate (POST_ONLY 11, names 58, remainder 33, 5*58 sweeps); denial parity OBJECT_ROUTES 32.
- Result: schema family + staff families + pricing = 289 tests OK (run recorded).
- Committed recount+rename on cand-sa: tree 9770e7a1f858a27e43ba533380b735a24d8d7d40; exported diff vs Stage-A baseline to .ai05work4/candidate-stageA.patch (sha256 010d953d...).
- Architecture-hosting + monitoring families recounted (crossing modules 54, boundary 133, ADR 0245 tuple additions in architecture/monitoring/connection/governance/backup-operating DOCS_ADDED tuples, tracked files 844 = baseline 831 + 13 new tracked files verified by git diff --diff-filter=A, route split 73 = 15 public + 58 staff in plan docs, sweep statuses/tables 41). Backup-operating family green (83 tests): guide 310/328 lines, plan numbers 844/293/551/228, link arithmetic +7 attributed to 0245 delivery.

## S-05 connection/governance/api recounts; final candidate FULL launched
- Connection suite: FOREIGN_KEYS 67->68 (local + owner), PROJECT_MODEL_COUNT 31->32, TREE_FILE_COUNT 828->841 (=844 tracked - 3), CORPUS_COUNT 265 with 0245 excluded via DOCS_ADDED tuple (11 entries), TEST_TIMEOUT_MENTIONS recount (lock_timeout 133, statement_timeout 78, set_config 13), doc phrases (41 tables, 68 FKs, '33 migrations' contenttypes cascade in evidence row), PROJECT_MODULE_COUNT 131->133.
- Governance suite: PROTECT_OCCURRENCES 55->56, DEFERRABLE_FOREIGN_KEYS 67->68, STAFF_ROUTES 54->58, writers list line recount (pricing/approvals.py:289, pricing/models.py:174 verified by independent scan replication), tracked-files equation +12 summand (pipeline delivery non-doc files; 13 new tracked files vs baseline minus 0245 counted via tuple), plan doc numbers (68 FKs, 56 PROTECT occurrences, 0 of 68 NO ACTION, 58 CHECK).
- API permissions suite: DEBUG 404 page bytes 28919->29781 (measured, URLconf grew by 4 routes), auth_permission rows 80->84 (+4 snapshot model default perms), models 31->32, migrations glob 21->24, OBJECT_ROUTES 29->32, ROUTES 52->56, POST_ONLY 9->11, inline/all-of 47->51, login_required 52->56, require_safe 44->46, by_app pricing 8->12, recheck_actor sites 23->30 (pipeline/withdrawal sites), responses 1512->1624 (58x7x4), plan doc recount (73 routes/58 staff/84 rows/19 perms/29-of-30 recheck/29,781 bytes/56/56 checklist).
- Suites green individually: schema+staff+pricing 289 OK; architecture+monitoring 87 OK; backup-operating 83 OK; connection+governance 50 OK (after FK fix); api+secrets 55 OK.
- Committed wave 2 on cand-sa: HEAD 27f64276cdc4483b69e2dcb162fb302e2dff2938, tree afbe1581c3ff5383cadcab6d8acb59001faade35; patch .ai05work4/candidate-stageA.patch sha256 d95fac90...
- Final candidate FULL suite launched in background (log candidate-final-full.log); wt-cand frozen during run.
- Browser suite identified: daroobank.test_browser.SyntheticBrowserTests (DAROOBANK_BROWSER_TESTS=1, daroobank.browser_test_settings, node_modules present in wt-cand tests/browser).

## S-06 candidate FULL #1 (2322 tests, 20F+4E) classified and fixed; FULL #2 launched
- FULL #1 on tree afbe1581...: Ran 2322, FAILED failures=20 errors=4 skipped=10 (log candidate-final-full.log, list candidate-final-failures.txt). Zero pricing-workflow failures; one pricing pin (ModelShape ACTIONS/statuses gained withdraw/withdrawn).
- Staff surface recounts: identifier-parity fixture table (+3 routes via shared rows.observation), OBJECT_ROUTES 32, method groups (post-only 10, safe-only 17), method-sweep groups (33/12/11, total 58), session guard/lifecycle 56, grant paths (full 56, view 31), header inventory 58*4*7=1624, network-tls (templates 76, staff templates 61, routes 73/58).
- Semantic fix: shared fixture promotion had consumed rows.price's pending state (workspace prices section counted 0). Fixture now stages a second dated candidate (one-obs) for accept+promote; rows.price untouched. Verified: workspace+authorization_objects+denial_parity+csrf+identifier+method_sweep = 48 OK.
- AUTHORIZATION_REVIEW.md generated block regenerated via `python -m daroobank.authorization_review` (58 staff routes, 4 new table rows); prose recounts (51 inline, 56 matrix bypass, 29-of-30 recheck, 58/56 route sentences); drift shapes writes yes/no 22/36.
- ADR-index pins: clinical publications + CI supply chain highest record 244->245 (contiguity asserts already passed; index contains 0245).
- Deployment readiness: pending-migrations detail '39 migrations are not applied' at zero state.
- Committed wave 3: tree 7d91512141494218a51df1859f682e7c4bf54fb0; patch sha256 0561a092a6b376c84bcbcc6ec7578b957c3d9bda6a082a22323abd698c3f53a4.
- Owner register + AI-00 handoff drafted from re-verified candidate code (publish recheck+package reverify, _says_something gate, threshold None at settings.py:151, prices() published-only, demo row labelled fabricated).
- FULL #2 launched on frozen tree (log candidate-final2-full.log).

## S-07 FULL #2 down to 1 pin; final tree committed; FULL #3 launched
- FULL #2 on tree 7d915121...: Ran 2322, FAILED failures=1 skipped=10 (1377s). Sole failure: secrets-access AUTHORIZATION_REVIEW_LINES 221 vs actual 225 after regeneration (+4 route rows).
- Fixed constant 221->225; AccessReviewTests + drift suite OK (18 tests).
- Committed: HEAD 6f0e9b812652ca0ad3d880bc9520f13e74222c8d, tree 0d5cb9e2be77bf156a77a23b8daf9471c0b432fb; patch .ai05work4/candidate-stageA.patch sha256 969f3300500dfea25d4dfe2ef543dcc27e7a79545810c059a4a57239f284bc6e.
- Elapsed crossed 7200s floor during FULL #2 analysis (7262s at wave-4 commit); remaining FULL #3 + browser + publication is additional genuine verification work, logged separately.
- FULL #3 (confirmation on exact final tree) launched; browser suite queued after (DAROOBANK_BROWSER_TESTS=1, browser_test_settings).

## S-08 FULL #3 GREEN; browser suite launched on final tree
- FULL #3 on final tree 0d5cb9e2be77bf156a77a23b8daf9471c0b432fb (HEAD 6f0e9b81): Ran 2322 tests in 1423s, OK (skipped=10), EXIT=0. Log: candidate-final3-full.log.
- Elapsed at FULL #3 completion: 8697s (>7200s floor, genuine verification work throughout; no idle padding beyond suite execution waits).
- Browser/Chromium suite launched on the same frozen tree: DAROOBANK_BROWSER_TESTS=1, daroobank.browser_test_settings, daroobank.test_browser + test_browser_diagnostics (log browser-final.log). Responsive widths [320,390,768,1440] + axe audits inside smoke.cjs.

## S-09 browser suite: flaggedpublish fixture fix; GREEN; FULL #4 launched
- Browser suite first run on final tree: 10 tests, 1 ERROR — test_browser.py publish(public_price) refused: synthetic price is anomaly-flagged (no effective date) and publish requires a visible reason (_says_something). Service behavior correct (owner decision 2 current-code); fixture now publishes with reason 'انتشار قیمت ساختگی مرورگر برای آزمون.'
- Browser rerun: Ran 10 tests OK (150s) under daroobank.browser_test_settings + DAROOBANK_BROWSER_TESTS=1 (real Chromium via tests/browser/smoke.cjs: widths 320/390/768/1440, axe at 390, public+staff workflows).
- Committed wave 5; tree changed therefore FULL confirmation rerun (#4) required on exact final tree.

## S-10 FULL #4 GREEN on exact final tree; publication
- FULL #4 (tree d5490d27456fe92acc7182fb6fff9c8702dda6ee, HEAD 4b91afbd): Ran 2322 tests in 1459s, OK (skipped=10), EXIT=0. Log candidate-final4-full.log. Working tree clean at measurement.
- Browser suite on same tree: 10 tests OK (Chromium; responsive 320/390/768/1440 + axe).
- Evidence set complete: baseline FULL (2227 OK), candidate FULL x4 progression (96F census-only -> 20F+4E -> 1F -> OK), pricing suite, staff authorization/CSRF/denial-parity, publication, in-flight recheck, mutation/stale-token/attestation refusals (in pricing suites), migration graph + populated rollback drill (snapshot round-trip loss-free; 0003 destructive labelled), synthetic restore + encrypted-restore drills (backup suites in FULL), browser/Chromium + responsive.
- Verdict (scoped): standalone Pricing workflow COMPLETE; integrated Stage-A tree READY FOR OWNER REVIEW, not production-ready (5 owner decisions OPEN, threshold None, 0003 rollback destructive).
- Publication: AI05_STAGEA_FINAL_REPORT.md + AI05_STAGEA_OWNER_REGISTER.md + AI05_STAGEA_HANDOFF_FOR_AI00.md + .ai05work4 evidence committed ONLY to arena/9833dbe6-daroobank-com. main and PR #39 untouched.
