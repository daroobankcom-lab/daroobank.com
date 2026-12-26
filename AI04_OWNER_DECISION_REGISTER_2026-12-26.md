# AI-04 owner decision register — 2026-12-26

No decision below has been made. Each is **pending owner approval**. Where the agent has a recommendation, it is marked as a suggestion only. Nothing here authorises a change.

| ID | Decision | Current state in the evidence | Options | Agent suggestion (not a decision) | Approval |
|---|---|---|---|---|---|
| D-01 | 6to4 (`2002::/16`) handling in SSRF fetch | Mocked tests cover the v3 special-use list; 6to4 embedded IPv4 handling is covered by the existing SSRF tests, not re-derived here | keep refused / allow for embedded public IPv4 | keep refused, the current default | PENDING |
| D-02 | Special-use IPv6 blocks in v3 (`3fff::/20`, `5f00::/16`, `2001:20::/28`) | Added in v3 because Python 3.11 reports them global. v2 missed them. | accept v3 list / expand list | accept v3 list, then re-audit against the IANA special-purpose registry | PENDING |
| D-03 | Numeric pin resolution on the merged tree (160 numeric hunks, PROVISIONAL) | Merged tree F fails 84 IDs, mostly count pins | pick PR #38 side / integration side / recount and re-pin | recount on the merged tree and re-pin each block with evidence | PENDING |
| D-04 | Docs prose hunks (20 PROVISIONAL-docs-deferred) | Deferred; integration prose not reviewed | choose each side per block | owner review of each block | PENDING |
| D-05 | `AppendOnlyRecord` does not block `QuerySet.update/bulk_update/delete` or raw SQL | No queryset write to the four append-only models found by AST scan. Guard is instance-level only. | enforce at DB (trigger/REVOKE) / document as limitation / add tests | add a DB-level guard or a test that the queryset path is refused, if the guarantee is wanted | PENDING |
| D-06 | `recheck_actor` unlocked sites (18 on PR #38 head; 23 on the merged tree) | Documentation says 30 sites, 7 locked. PR #38 head measures 25 sites, 7 locked. | accept unlocked / lock the rechecks / document | the documentation should name the tree it measures; lock decision is the owner's | PENDING |
| D-07 | Retention and deletion of staged `SourceCheckRow` and mutable `ExternalRecord` | Staging rows are deleted after apply by design. No retention period is stated (governance tests fail on the merged tree). | state a retention period / keep deleting / keep both | owner to state retention and whether staging deletion is compliant | PENDING |
| D-08 | 46-path merge owner | 46 paths, 207 hunks. Integration (`504e72ee`) and PR #38 (`c956d569`) are not yet merged by any approved owner | assign owner / defer | assign a named owner before any merge work | PENDING |
| D-09 | PR #36 disposition (AI-06 Windows/Docker follow-ups, `arena/4155a4b9`) | Not a PR of its own; 16 files vs `7ccb0d7`. No test references those files by name. | merge / close / keep open | owner decision; this agent did not touch PR #36 | PENDING |
| D-10 | Project migration count (21 integration vs 20 PR #38) | Conflict unresolved; PROVISIONAL | confirm the count on the merged tree | confirm on merged tree once resolved | PENDING |
| D-11 | Source Intelligence in Stage A | Excluded until patch published, reviewed, and validated on the integrated tree | keep excluded / include | keep excluded (mission constraint) | PENDING |
| D-12 | Migration rollback of `sources.0002` | Reversal drops 8 intelligence tables and their data. Forward restores schema, not data. | document as non-data-safe / add data-preserving rollback | owner to accept or require a data-preserving path before any deployment | PENDING |

Standing constraints (not decisions, but binding): no production-readiness claim, no Stage-A certification, no integration recommendation while SSRF or merge gaps are open, PR #38 unchanged, no merge to main, no force push.
