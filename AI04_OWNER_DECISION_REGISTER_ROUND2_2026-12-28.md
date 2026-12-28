# AI-04 owner decision register — round 2 (2026-12-28)

Keeps the twelve prior decisions D-01 to D-12 (IDs unchanged) and records what this round measured.
Every row is **PENDING owner approval**. Agent notes are suggestions only. No row authorises a change.

Standing limits for every row: no crawling, no restricted source, no real personal or health data, no external ingestion, no publication of unapproved source findings. Synthetic fixtures and mocked sources only.

| ID | Decision | Round-2 evidence (this tree: PR #38 `c956d569` + v3 + guard 0003) | Options | Agent suggestion (not a decision) | Approval |
|---|---|---|---|---|---|
| D-01 | 6to4 (`2002::/16`) in SSRF fetch | Edge matrix: public 6to4 `2002:808:808::` is refused. Existing pin `test_six_to_four_policy_is_unchanged_public_6to4_stays_refused`. | keep refused / allow embedded public IPv4 | keep refused (current default) | PENDING |
| D-02 | Special-use IPv6 blocks `3fff::/20`, `5f00::/16`, `2001:20::/28` | v3 adds them; 31/31 focused tests pass; edge matrix agrees on all three. Mocked resolver only. | accept v3 list / extend list | accept, then re-audit against the IANA special-purpose registry | PENDING |
| D-03 | Numeric pins on the merged tree | Conflict register: **117 numeric-only blocks** of 163 (by marker count). Each pin is a measurement from one of two snapshots. | recount per pin on the merged tree / choose one side / defer | recount each pin with its measurement command, one block at a time; no global substitution | PENDING |
| D-04 | Docs prose conflicts | Part of the 163 blocks: 12 doc paths. Not resolved. | per-block owner review | owner review of each block | PENDING |
| D-05 | `AppendOnlyRecord` does not stop `QuerySet.update/bulk_update/delete` or raw SQL | AST scan: no queryset write to the four append-only models in `sources/intelligence`. Queryset writes exist on non-append-only tables: `SourceCheck`, `SourceCheckRow`, `ExternalRecord`. Raw SQL not scanned exhaustively. No DB trigger exists. | DB trigger / REVOKE UPDATE,DELETE / document limitation | owner choice; this round did not add a trigger | PENDING |
| D-06 | `recheck_actor` sites and locking | PR #38 head: 25 sites, 7 `lock=True` (matches the project pin). Merged/review: 30 sites, 7 locked, 23 unlocked. | accept unlocked / lock / document per tree | docs should name the tree counted | PENDING |
| D-07 | Retention and deletion of staging and source records | Staged `SourceCheckRow` rows are deleted after apply or supersede (`checks.py`). No retention period, purge job, or retention field exists. `ExternalRecord` is mutable current state. | state retention period / keep deletion rule / both | owner to set a period and confirm deletion is compliant | PENDING |
| D-08 | Owner of the 46-path merge | 46 unmerged paths reproduced: 34 test files and 12 docs. **0 application code or migration conflicts.** | name an owner | assign a named owner before merge work | PENDING |
| D-09 | PR #36 disposition (AI-06 Windows/Docker follow-ups) | AI-06 docs/scripts on PR #38 + v3: 24 unique failing IDs (count and tree pins). Not validated. | merge / close / keep open | owner decision | PENDING |
| D-10 | Project migration count (21 vs 20) | **Measured (file count per tree):** main 19; PR #38 20 (adds `sources/0002`); integration 21 (adds `catalog/0009`, `catalog/0010`). Round 2 adds `sources/0003`: PR #38 side becomes 21. A correct merge has 22 (catalog 10 + sources 3). | confirm 22 on the merged tree | confirm count after merge is built | PENDING |
| D-11 | Source Intelligence in Stage A | Excluded. No publication path for findings exists (`checks.py`: applying "publishes nothing"). | keep excluded / include | keep excluded | PENDING |
| D-12 | Reverse migration of `sources.0002` | **Round 2 changed this.** Control without guard: populated row is silently lost on reverse. Migration `0003` refuses reverse while any intelligence table has rows, tested red/green. Empty reverse still works. | accept refusal policy / require data-preserving export before any reverse / accept loss | accept refusal; a data-preserving path needs its own approved design | PENDING |

## Not authorised by this round

Crawling; use of any restricted source; collection of real personal or health data; external data ingestion; publication of unapproved source findings. No production readiness claim. No Stage A recommendation.
