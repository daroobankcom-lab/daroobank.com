# AI05 continuation mission 2026-12-26T09:51:09Z — append-only worklog

Timer: epoch 1798278669, monotonic_ns 15074113174 (see timer-start.txt).

- 09:51Z rebuilt wiped /tmp: 5 patch payloads re-extracted, SHA-256 5/5 match (patch-shas.txt).
- Fetched AI-01 Candidate B 0d5be257... (tree 38c05aca...) + AI-02 evidence 79c91d05...
- Built CB+P (Candidate B + patched PR#39 via documented recipe): tree 2dfa3722..., commit e75e884...
  pricing/ identical to patched A0; catalog/ unchanged vs Candidate B; 1 staff_price_observation_action route.
- CB+P focused suites OK; mutation probes 5/5 OK (evidence mutation, attestation withdrawal,
  stale token, duplicate promotion refused; deep-nest JSONB -> HTTP 200).
- CB+P FULL: 2,282 tests, 78 failures/10 skipped, 0 pricing.* (treeCBP-full.log).
- A pin corrections recreated (/tmp/pinfixA.py, lost in wipe): A-candidate tree 7be7c56e... reproduced.
- A-candidate FULL fresh: 2,219 OK/10 skipped, exit 0 (treeA-cand-full.log).
- B-base reproduced byte-exact via handoff recipe: tree 96016dd3...
- B extended pin corrections (v1-v6 series, /tmp/pinfixB*.py context): pin suites 105 OK.
  Tree f49e00c5... labelled B-extended (historical B-candidate 77e65486 pinfix resolved only
  77->75 failures; extended corrections go beyond it and are labelled, not conflated).
- C-extended R-C3 built: B-extended + PR#36 (7ccb0d7) ours-side + P5 + CSRF hand-merge:
  tree 7d26350b... Focused pricing+CSRF 263 OK.
- CB+P fresh PG: 37 applied / 40 tables / 377 cols; 1 leaf/app; pricing 0001-0004.
- CB+P pricing.0004 populated drill EXECUTED: ['backdated'] -> rollback drops column,
  anomaly_flagged retained True; re-forward anomaly_reasons=[] (data loss, not loss-free).
- CB+P failure reconciliation: 78 records = B-candidate 70 unique + 3 (2x secrets_access,
  1x backup_operating test_no_migration_was_added), 0 pricing.*. Manifest classes cover all.
- B-extended + C-extended FULL suites launched in background (logs treeBext-full.log,
  treeCext-full.log); results appended when complete.
- B-extended FULL [executed]: 2,253 tests, 52 failures/10 skipped, 0 pricing.* (treeBext-full.log).
- C-extended FULL [executed]: 2,298 tests, 120 failures (105 unique)/10 skipped, 0 pricing.* (treeCext-full.log).
- B-base FULL fresh [executed]: 2,253 tests, 77 failures/10 skipped; failing set identical
  to prior preserved log (72 unique) — 76-vs-77 discrepancy resolved (77 unmodified, 75 candidate).
- A-candidate FULL run2 [executed]: 2,219 OK/10 skipped exit 0 (treeA-cand-full2.log). A x2 green.
- PR#39 head re-verified 1ec73b9...; main ba774e87... Nothing pushed to either.
- Deliverables committed to arena/9833dbe6-daroobank-com (45a8d8a + final report commit).
utc=2026-12-26T11:51:26.156148+00:00
epoch=1798285886
monotonic_ns=7232070682296
elapsed_s=7216
start_epoch=1798278669
start_monotonic_ns=15074113174
