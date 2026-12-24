# 0245 — typed clinical statements with checked sources, recorded reviewer qualifications, content expiry and stated corrections

Date: 2026-12-22, audited 2026-12-23, technical review 2026-12-23, governance check and hardening 2026-12-24
Status: development-only implementation; extends [ADR 0243](0243-clinical-editorial-publication-lifecycle.md)
Suite: `clinical/test_statement_governance.py`

## Context

[ADR 0243](0243-clinical-editorial-publication-lifecycle.md) separated author, reviewer and publisher
and made releases immutable. Four gaps remained:

1. A monograph was one free-text field. Indications, contraindications, dosage and the rest could not
   be told apart, and no single claim could be traced to its own source.
2. Any account holding `review_clinicaldraft` could approve clinical content. Nothing recorded that
   the person was a pharmacist or physician.
3. Overdue content stayed public indefinitely, and nobody was told a re-review was due.
4. A replaced version gave no reason, so readers could not tell a corrected error from an update.

The staff draft forms also dropped the chosen interaction status: a draft submitted as
`known_interaction` was stored as `not_assessed`.

## Decision

1. **Typed statements.** `ClinicalStatement` rows belong to one draft version and one of seven
   sections: indication, contraindication, warning, adverse effect, interaction, dosage, special
   population. Each has one evidence status:

   | Status | Meaning | Text | Needed for approval |
   |---|---|---|---|
   | `not_assessed` | nobody looked | forbidden | no citation allowed |
   | `unknown` | looked, not answered | forbidden | — |
   | `incomplete_evidence` | not enough to conclude | required | one citation |
   | `verified_finding` | sourced finding | required | one supporting citation, source confirmed |
   | `verified_negative` | sourced negative finding | required | as above, and no contradicting citation |

   The database rejects a gap that carries text, so an unassessed item cannot hold a claim. Dosage can
   only be a gap or a `verified_finding`. Dosage and special-population statements must name the
   population; an interaction must name the other substance.
2. **Traceability.** `ClinicalStatementCitation` binds a source and its exact location to one
   statement. `ClinicalCitationCheck` records that a qualified reviewer, who wrote none of that
   evidence, opened the source: `confirmed`, `mismatch` or `inaccessible`. A recorded mismatch blocks
   approval, publication and reaffirmation. Statements, citations and checks enter the evidence
   fingerprint, so any later change voids an earlier approval.
3. **Reviewer qualification.** `ClinicalReviewerQualification` is an append-only list of grants and
   revocations with a profession, a basis and an end date of at most 730 days. It needs the new
   `manage_clinicalqualification` permission, and nobody can record their own. Approving a draft,
   checking a source and reaffirming a publication need a current entry. Publishing needs the approving
   reviewer's entry to be current still, and approving or publishing needs the same of everyone who
   confirmed a source for that version. An entry ending later does not hide a published version. Raising a concern (reject, defer, `revision_needed`,
   `withdraw_recommended`) never needs one.
4. **Expiry.** Content more than 90 days past its re-review date leaves the detail page, the API and
   search until it is reaffirmed or replaced. Up to then it stays public with the overdue label.
5. **Notices.** `python manage.py record_clinical_review_notices` appends one `due_soon` (30 days),
   `overdue` or `expired` notice per publication and due date, shown at `/staff/clinical/notices/`. It
   is safe to repeat. No scheduler is installed and no message is sent.
6. **Corrections.** Replacing a live version requires `correction` or `update` and a public note. A
   revision can carry chosen statements forward; their source checks are not carried, and citations
   found to mismatch are dropped. Anyone who wrote an earlier version or its statements cannot check,
   approve, publish or reaffirm the revision, so the first writer of a claim cannot return as its
   independent reviewer. Drafts without typed statements keep the narrower ADR 0243 rule.
7. **Public output.** The page and API list all seven sections and say so where nothing was recorded.
   Search also matches interaction counterparts and populations. Staff identities, check notes and
   private reasons are not exposed. The published profession is the one recorded when the review was
   approved. A monograph without typed statements says that its sections were not assessed separately
   (`sections_notice` in the API).
8. **Overall interaction status.** In a version with typed statements, "no interaction" needs a checked
   negative interaction statement, and "known interaction" cannot stand beside interaction statements
   none of which is a finding. Drafts without typed statements keep the ADR 0243 rule. A revision form
   that omits the status is refused when the earlier version had one.
9. **Frozen evidence.** Every public read recomputes the fingerprint of each frozen statement, citation
   and reference and compares the set with the approved evidence, so changing the stored copy hides it
   even if the publication's own fingerprint is recomputed.
   The main text, title, reference, audience and interaction status are compared with the approved draft
   on staff pages, before a version is replaced or reaffirmed, and by the notice command. Public reads
   cannot make that comparison, because a public database role must not read drafts.
10. **Compatibility.** Existing rows are not rewritten. New fields enter a fingerprint only when set,
   so earlier publications still verify and stay public. Approvals recorded before this change have no
   qualification and cannot be published until the approval is repeated.

## Rejected

* **Database triggers against updates.** Existing tests tamper through `.update()` to prove that reads
  fail closed, and the data-governance suite pins zero triggers. Immutability stays in the model
  layer, with fingerprints detecting a bypass.
* **Splitting existing free text into sections.** That would invent a classification nobody reviewed.
* **Checking sources automatically.** A fetched page cannot establish that a claim is supported.

## Consequences

* Five models and tables, one permission, one migration and six staff routes are added. No public
  route is added.
* Reading a draft's evidence takes three queries instead of two. Typed statements with citations add up
  to three more, and on a revision one per earlier version plus two, up to 50 versions.
* A qualification entry records that a colleague checked someone. It does not query a licensing body.
* The seven sections, the two accepted professions, 90 days of grace, 30 days of notice and 730 days of
  qualification validity are proposals. The owner has not approved them; the options are in
  [the policy memo](../CLINICAL_POLICY_DECISIONS.md).
* The patient group and the other substance are free text on every statement, including a gap. Software
  cannot tell a group name from a reassuring sentence, so the independent reviewer has to.
* A revision keeps its subject. A wrong subject needs a withdrawal and a new draft, which starts at
  version 1 without a link to the withdrawn one.
* A direct SQL write, or `QuerySet.update()`, still bypasses the model guards. Public reads hide a changed
  row, but not one whose unkeyed fingerprints were recomputed to match; staff pages then mark it invalid,
  and a publisher can still withdraw it. A fingerprint keyed with a secret held outside the database would
  close this on public pages. It needs decisions about key storage, rotation and restore, so it is not
  included. Someone who can rewrite every related table can still forge a consistent chain.
* Withdrawing a qualification works for an account that was deactivated or lost its permission, and such
  an account stays on the qualification page while it has an entry. A new recognition still needs an
  active staff account.
* Three behaviors are left for the owner, in the policy memo: an unreleased approval by someone who has
  since left still counts while their entry runs, an approval from before a withdrawal counts again once a
  new entry is recorded, and one person may both check a source and approve the version.
* A mismatch recorded after publication does not hide the published version by itself. It blocks
  reaffirmation, and withdrawing the version remains a person's decision.
* A source recorded as `inaccessible` after publication blocks neither reaffirmation nor the public page, and
  rejecting the draft of a published version does not hide that version. Both are left for the owner.
* Reads look at the newest 50 periodic reviews and always at the newest reaffirmation, because that one sets
  the due date. Before 2026-12-24, 50 later concerns pushed it out and restored the date chosen at publication.
* Staff pages say whether an altered version is still public. They used to say it was hidden in every case.
* Hardening of 2026-12-24. No limit, period, role or approval rule changed.
  * Approving, checking a source, releasing and reaffirming lock the entries of the people they rest on
    until they commit, and recording an entry takes the same locks. Before, a decision could be stored after
    the entry it rested on had been withdrawn. Accounts are not locked, so account changes never wait.
  * Every write rechecks its actor after the last lock it can wait for. Before, a permission withdrawn during
    that wait was missed. The recheck stays a point-in-time read, with the limits in ADR 0195 and ADR 0197.
  * Reaffirming locks the draft, as a release does. Before, a mismatch could be stored between the source check
    and the commit.
  * Locks are taken in one order: draft and its evidence, entries by primary key, subject, publication.
    Eight writers mixing every operation on synthetic data for 100 seconds caused no deadlock. By stored times, 14
    decisions followed the withdrawal of their entry with the earlier code, and none with this one. That load test
    is not part of the suite.
  * A review date close to the last date the software can represent, which only a direct database write can
    store, no longer stops search and the monograph page with an error.
  * Staff pages say when a version stays public although an altered periodic review makes them call it
    inconsistent, and when the newest check found a source inaccessible.
  * Search results carry a recorded concern in the same words as the monograph page, never its reason. The
    public page dates the statement that a source was opened and checked.
* Reversing migration `0004` deletes statements, citations, source checks, qualification entries and notices for
  good. Versions released with typed statements are then hidden, also after applying it again; older versions
  stay readable. Measured on 2026-12-24 with a database filled by the previous code. Take a backup first, and
  review this change in a database of its own.
* A public search reads every periodic review of up to 150 candidates. Only a reviewer can add one, so the
  number is not limited in software.
* An address that matches no route, such as `/clinical/abc/`, gets the plain 404 without the `no-store` and
  `noindex` headers that every real clinical route sends. It contains no clinical data.
* A replaced, withdrawn or expired address still returns a plain 404 with no pointer to a newer version.
* The subject remains free text and is not linked to the catalog.
* The workflow is still for synthetic data only.

## Red checks

Each single-change mutation below was applied and broke the named test in
`clinical/test_statement_governance.py`:

* a claim no longer needs a confirmed source check: `test_claim_needs_a_supporting_citation_with_a_confirmed_source_check`
* a recorded mismatch no longer blocks: `test_recorded_mismatch_and_ignored_contradiction_block`
* a verified negative ignores contradicting citations: `test_recorded_mismatch_and_ignored_contradiction_block`
* a gap may stand beside an answer: `test_one_subject_cannot_be_unknown_and_answered_or_positive_and_negative`
* the overall "no interaction" status ignores unassessed pairs: `test_overall_interaction_status_must_agree_with_pairwise_statements`
* a gap may carry text: `test_gap_statuses_carry_no_text_and_claims_need_it`
* a published version accepts new evidence: `test_published_version_accepts_no_new_statement_or_citation`
* a contributor may check their own source: `test_independence_of_author_contributor_checker_and_publisher`
* earlier writers count as independent: `test_the_first_writer_of_a_carried_statement_cannot_return_as_its_reviewer`
* approval needs no qualification: `test_expired_or_revoked_reviewer_cannot_approve_check_or_reaffirm`
* people may record their own qualification: `test_nobody_records_their_own_and_only_managers_record`
* an expired qualification stays current: `test_expired_or_revoked_reviewer_cannot_approve_check_or_reaffirm`
* publication ignores a lost qualification: `test_qualification_lost_between_approval_and_publication_blocks_release`
* a source checker may publish: `test_independence_of_author_contributor_checker_and_publisher`
* content never expires: `test_expired_content_leaves_every_public_read_until_reaffirmed`
* search still returns expired content: `test_expired_content_leaves_every_public_read_until_reaffirmed`
* the detail read still returns expired content: `test_expired_content_leaves_every_public_read_until_reaffirmed`

Added by the audit of 2026-12-23:

* a frozen statement's text, or the frozen evidence set, is not compared: `test_tampered_snapshot_fails_closed_even_with_a_recomputed_fingerprint`
* a frozen extra reference is not compared: `test_frozen_extra_reference_is_bound_to_the_approved_evidence`
* the profession comes from the current entry: `test_public_profession_is_the_one_held_when_the_review_was_approved`
* an approval may carry another person's entry, at release or in the stored chain: `test_an_approval_cannot_rest_on_someone_elses_qualification`
* a lost qualification of a source checker is ignored, at approval or at release: `test_source_check_stops_counting_when_the_checkers_qualification_ends`
* an entry ends a day early or a day late: `test_qualification_covers_its_last_day_and_not_the_next`
* an altered entry stays current: `test_tampered_entry_is_not_current`
* the overall status needs no matching statement: `test_overall_interaction_status_needs_its_own_checked_statement_in_a_typed_version`
* an omitted interaction status is reset: `test_a_revision_never_drops_the_interaction_status_silently`
* an overridden mismatch is hidden from staff: `test_an_overridden_mismatch_stays_visible_to_staff`
* the missing-sections warning is empty: `test_monograph_without_typed_statements_reports_no_sections`

Added by the technical review of 2026-12-23:

* released main text is not compared with the approved draft: `test_main_text_title_and_reference_are_bound_to_the_approved_draft`
* the approved draft's own fingerprint is not recomputed: `test_text_altered_in_both_the_draft_and_the_release_is_still_refused`
* the notice command skips the comparison: `test_main_text_title_and_reference_are_bound_to_the_approved_draft`
* the review's own draft hash or date is not compared: `test_a_stored_release_keeps_the_review_date_and_version_that_were_approved`
* a reaffirmation may lack an entry or carry another person's: `test_a_reaffirmation_cannot_skip_or_borrow_a_qualification`
* a source check may carry another person's entry: `test_a_source_check_cannot_rest_on_someone_elses_qualification`
* an approval may omit the evidence fingerprint although statements exist: `test_an_approval_that_names_no_evidence_is_refused_when_statements_exist`
* a departed reviewer's entry cannot be found or withdrawn: `test_someone_who_lost_the_account_or_the_permission_can_still_be_withdrawn`
* the reaffirmation form is offered to an earlier writer: `test_an_earlier_writer_is_not_offered_the_reaffirmation_form`

Added by the governance check of 2026-12-24:

* later concerns push the reaffirmation that set the date out of view, on the detail page or in search: `test_later_concerns_never_bring_back_the_date_chosen_at_publication`
* staff are told that a public altered version is hidden: `test_staff_are_told_whether_an_altered_release_is_still_public`
* a write service checks neither before nor inside its transaction for its own permission: `test_every_clinical_write_needs_its_own_permission_and_view_on_the_server`
* a withdrawn or replaced version stays readable: `test_withdrawing_a_replacement_does_not_bring_the_old_version_back`
* an unconfirmed source is accepted: `test_a_version_whose_sources_are_not_confirmed_never_becomes_public`
* a note, basis or unpublished statement is added to a public page: `test_no_private_marker_reaches_a_public_route` in `daroobank/test_public_route_privacy_matrix.py`

In `clinical/test_concurrency.py`, removing the lock each one names broke:

* the draft lock: `test_two_stale_statement_additions_create_only_one`
* the draft and evidence locks: `test_two_opposite_source_checks_keep_only_the_first`
* the draft, evidence and review locks: `test_release_holds_the_draft_until_it_commits`
* the reviewer's account lock: `test_two_managers_cannot_both_change_one_reviewers_qualification`
* the publication lock: `test_two_reaffirmations_extend_the_due_date_once`
* the entry locks: `test_a_source_check_and_the_end_of_its_checkers_entry_are_ordered` and the same test for an approval, a release and a reaffirmation
* the draft lock when reaffirming: `test_a_mismatch_waits_for_a_reaffirmation_that_already_read_the_sources`

Moving the actor recheck back in front of the last wait broke `test_a_permission_withdrawn_while_a_write_waits_for_the_draft_is_noticed`
and its counterparts for an entry and a subject. The one for a publication guards an order that was already right.

Systematic pass of 2026-12-24: each of the 102 refusal conditions in the publication, statement, source-check,
qualification and draft-review services was switched off alone. The four main clinical suites missed 36 of them.
`WriteGuardTests` and `test_input_bounds_and_stale_history` now cover the ones that decide a write: stale pages,
malformed identifiers, review-date limits, replaced versions, altered rows and a chain too long to check. No
application code changed. The clinical tests now catch 97 of the 102. Of the other five, three only skip needless work
and two repeat, at publication, a rule that creating or approving the draft already enforces.

The hardening of 2026-12-24 also added `test_staff_never_read_hidden_while_an_altered_periodic_review_keeps_a_release_public`,
`test_one_impossible_review_date_never_takes_public_search_down`, `test_search_results_carry_the_same_concern_as_the_detail_page`,
`test_an_outcome_recorded_after_release_reaches_staff_and_the_public_claim_stays_dated` and
`test_every_decision_counts_the_last_day_of_the_entry_and_not_the_next`.
