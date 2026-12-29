# AI-02 Stage-A-D — owner decision register

Decisions a human owner has to make or accept before this stage can be called
integrated. Each entry states the decision, why it exists, the alternative that was
rejected, and the evidence that the implemented choice behaves as described. Nothing in
this file is decided by the agent: the "recorded" column says what the code does today,
not what the owner should prefer.

| ID | Decision | Implemented today | Rejected alternative | Evidence |
|---|---|---|---|---|
| S-1 | **Legacy rows are backfilled, not re-created.** A migration computes `irc_normalized` for rows that predate the guards, under the acknowledgement protocol, and records one evidence row per legacy duplicate. | migration `0014`; token `migration:legacy-projection-backfill`; idempotent | refuse to backfill and demand every legacy row be re-entered by hand (loses records, blocks adoption) | `LegacyBackfillTests` (legacy pair → one unacknowledged claim + one acknowledged claim + one evidence row; second run changes nothing); migration drill log |
| S-2 | **An acknowledged record is retained.** Because the evidence row cascades from the presentation row and the evidence is append-only, a presentation that has acknowledgement evidence cannot be deleted. | delete raises `23514` `catalog_ircacknowledgement_immutable` via the cascade | let the cascade delete the evidence (turns "append-only" into a word) | `AcknowledgementSemanticsTests.test_evidence_is_append_only`; fixture note in `catalog.test_quality_irc` |
| S-3 | **Identity packages get projection derivation and a census, not a uniqueness rule.** A package revision deliberately repeats its parent's code; the owner is shown the repeats instead of being blocked. | `0012` derives `irc_normalized`; `0013` adds `catalog_identitypackage_irc_census`; no unique index | apply the catalog's partial-unique rule to drafts (would invalidate revision history — explicitly forbidden by the mission) | `PackageRevisionIrcTests` (3 tests); census returns `(2 drafts, 1 editor, 1 revision link)` for a repeated code |
| S-4 | **`search_text` stays application-owned.** After a raw IRC edit, IRC *matching* sees the new code immediately (database-derived) but public *search* needs a `save()` or the repair tool (Python-derived). | two projections, two owners, documented | derive `search_text` in SQL too (it also folds synonyms, quantity and route; a second derivation would duplicate the model's rules and drift) | `catalog.test_projection_repair.test_identity_projection_is_immediate_and_search_projection_needs_the_repair` |
| S-5 | **The superuser boundary is documented, not claimed away.** | `AI02_STAGEA_ACK_PROTOCOL.md` §5, with measured probes | claim "the database cannot be bypassed" (false) | `SuperuserBoundaryTests`, `TruncateBoundaryTests` |
| S-6 | **The repair tool no longer writes the identity projection.** Its payload keeps the Stage-A shape unless something is deferred; statuses gain `projection_backfill_required` and a `ProjectionRepairConflict` refusal. | `catalog/projection_repair.py` | keep repairing `irc_normalized` (it would silently lose to the trigger and report a repair that did not happen) | `catalog.test_projection_repair*` (5 modules, 33 tests) |
| S-7 | **A code swap is an acknowledged, reviewed operation.** `swap_irc` requires a reason, locks both rows in primary-key order, writes two revisions, records evidence, and then clears both claims so the invariant is restored. | `catalog.manual_entry.swap_irc` | allow swaps implicitly by disabling the guard for one transaction (leaves a permanent exemption on two claims) | `SwapTests` (5 tests, including "the next unacknowledged duplicate is refused again") |
| S-8 | **Partial unique keys are inspected.** | `expected_partial_unique_indexes` / `missing_partial_unique_indexes`; `unsupported_unique_constraints` back to 0 | leave the registry index in the "unsupported declaration" bucket (the inspector would report `attention` for a deliberate design) | `AI02_STAGEA_SCHEMA_INSPECTION_POLICY.md`; both databases report `no_selected_issues` |
| S-9 | **The synonym bound is stated in normalized characters, at three layers.** | model `clean()`/`save()`, service `validate_synonyms` and `_replace_synonyms`, database trigger naming `catalog_synonym_normalized_length` | bound the raw term (a 12-character term can normalize to 216 characters) | `SynonymBoundTests` (3 tests, 6 boundaries each at model/clean/raw/bulk); probe `probes/n3-synonym-bound.json` 26/26 |
| S-10 | **One acknowledged duplicate still needs an acknowledgement for the *next* write.** Moving a code back onto a code another row holds requires a fresh acknowledgement even if the earlier claim was acknowledged. | trigger semantics; fixture repaired in `catalog.test_quality_irc` | treat an existing acknowledged claim as blanket permission (it would make one decision authorise every later write to that code) | `catalog.test_quality_irc.test_cursor_tampering_scope_expiry_and_anchor_changes` |
| S-11 | **The 200-character synonym and 80-character IRC bounds are also enforced for `COPY` and `bulk_create`.** | database triggers raise named constraints | rely on model validation only (bulk paths skip it) | `catalog.test_irc_stage_a_guards.SynonymBoundTests`, `ProjectionDerivationTests.test_projection_that_cannot_fit_is_refused_by_name` |

## Open questions the owner still has to answer

1. Which of two legacy rows sharing a code is the canonical record? The backfill keeps
   the first claim it sees unacknowledged and acknowledges the rest; the census tells
   the owner which rows are involved, but the business answer is theirs (S-1).
2. Is deleting a duplicate record ever needed operationally? Today it is refused while
   evidence exists (S-2). If it is needed, the decision is to allow deleting *both* the
   record and its evidence and to accept that the trail disappears with it.
3. Should package drafts gain an acknowledgement registry of their own (the `0013`
   census is the first half)? Deferred deliberately.
4. Should the inspector verify the *predicate text* of the partial index, not only its
   presence? That needs a translation from `Q` objects to SQL text that Django does not
   expose; the policy document states the gap.

## Status at the candidate (2026-12-29)

The Stage A-D code is now committed on `arena/dff1448a-daroobank-com` (commits `6f8e72c` …
`c1c8da0`, application subtrees byte-identical to tree `72e9d329`). **Every decision above is
still open.** Nothing in this round decided one, and no test asserts a preference:

* S-1 … S-11 are implemented as described in the table; "implemented today" is the behaviour a
  reviewer will find in the code, not an endorsement.
* The four questions at the end of the register are unanswered, and they block calling this stage
  integrated, not the code itself.
* Adding the code to a branch did not add authority to it. The candidate is review material.

The one thing that changed is that the cost of each choice is now measured rather than described:
`AI02_STAGEA_CANDIDATE_REPORT.md` §3-§5 record what the guard does under 16-way concurrency, after
a restore, and across a full migration down and up, and §5 states the boundary that remains.
