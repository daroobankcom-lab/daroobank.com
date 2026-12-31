# 0242 — the price observation slice, and what approving and publishing a price records here

Date: 2026-11-28
Status: accepted
Suite: `daroobank/test_price_observation_publication.py` (48 tests, ~10 s, every one of them on
synthetic PostgreSQL data, one of which reverses and reapplies the pricing migration)

## Context

[ROADMAP.md](../ROADMAP.md) lists the phase-3 deliverable as *"Package-level observations,
approved histories, pricing admin and manually authorized imports; verify currency/units and
timestamps."*, and [PRICE_DATA_MODEL.md](../PRICE_DATA_MODEL.md) says *"A local CSV staging slice
exists, but no verified prices, approval workflow or public pricing system exists."* — a sentence
that was true until this slice and that this record forces the document to amend. The same
document sets the rules this slice had to satisfy verbatim: *"Store original decimal amount and
declared currency separately from a canonical exact integer or fixed-precision **Iranian rial**
amount."*, *"Retain source effective date (nullable if not stated), source publication date,
collection time, verification time and DarooBank publication time separately."*, *"A previous
amount and percentage are calculated only against a prior comparable approved observation for the
same package/category/unit/currency and consistent effective ordering."*, and *"New package
candidates require reviewer approval."* [PRODUCT_REQUIREMENTS.md](../PRODUCT_REQUIREMENTS.md)
states what a public page owes a reader: *"Public prices show product/package, category, amount
and currency, effective date if known, verification time, source and freshness. Distinguish
unavailable/stale/conflicting from a verified price. Preserve history."*
[DATABASE_SCHEMA.md](../DATABASE_SCHEMA.md) proposes the table shape the slice implements in
narrow form: *"`price_observation(package_id, source_id, source_record_id, source_amount,
source_currency, canonical_rial, category, unit, effective_at, published_at, collected_at,
verified_at, verification_status, source_revision)`"*, and
[GAP_ANALYSIS.md](../GAP_ANALYSIS.md) recorded the page this slice changes as
*"`templates/prices.html` transparently unavailable"*.

What publication costs in this repository is also measured and must be stated rather than
discovered later: the release evidence says *"No component records that a read happened"*, and
[ADR 0221](0221-no-read-audit.md) and [ADR 0227](0227-read-audit-plan.md) carry the measurement —
`LOGGING` is empty, no module imports `logging`, no table can hold an access record, and sweeping
every route creates no row. Publishing prices on a public page therefore leaves no access trace.

What existed before this slice was staging and preliminary identity triage only:
`pricing.PriceCandidate` with its `PriceCandidateReview`, a conditional comparison of staged
revisions in the development-only staff portal, and a public page that showed the empty state.

## Decision

Implement the narrow vertical slice, in the form of the documents quoted above, as
`pricing.PriceObservation`, `pricing.PriceObservationDecision`, `pricing/approvals.py`, one
pricing migration, and the public price page:

1. **Package, provenance and amounts.** An observation belongs to the evidence-identified package
   the candidate was suggested against, and copies the source name, URL, record ID and payload
   revision from the staged candidate. The original decimal amount (validated exact — a source
   figure the conversion cannot represent exactly is refused, never rounded) and the declared
   currency stay separate columns from the canonical exact integer Rial amount.
2. **Five timestamps, five columns.** `source_effective_date` (nullable when the source does not
   state it), `source_published_date`, `collected_at`, `verified_at` and `published_at` are five
   separate columns; approval sets only verification, publication sets only publication, and an
   unknown effective date is never filled from collection time.
3. **Approval workflow.** Draft → submitted → approved → published, each transition recorded by an
   append-only decision row that cannot be edited or deleted. The author submits; a reviewer who
   is a different account and holds `pricing.review_pricecandidate` approves or rejects; rejection
   returns the row to draft; only the approving reviewer publishes.
4. **Comparable predecessor or nothing.** Approval computes the previous amount, the percentage
   change and the predecessor link only against an approved or published observation of the same
   package, category, unit and currency with a strictly earlier effective date; the percentage is
   exact decimal arithmetic presented half-up to two decimals. Without a predecessor all three
   columns stay NULL together — a database constraint refuses a partial triple — and the page
   renders «مشاهده قبلی قابل مقایسه وجود ندارد», never zero and never a percentage against
   nothing. Equal or unknown effective dates are not ordered.
5. **Configured threshold and a verification step.** The anomaly threshold is the
   `PRICE_ANOMALY_THRESHOLD` setting, `None` (disabled) by default, so no threshold is invented
   before a baseline exists; a flagged change may only be published with a recorded reason.
   `verification_problems` checks currency, exact conversion, controlled category and unit, and
   timestamp consistency before approval.
6. **Publication.** `templates/prices.html` lists approved-and-published observations whose
   package still passes the current public-catalog eligibility checks, with their five timestamps
   and their change line, bounded at 100 rows, and keeps the existing empty state while nothing
   eligible is published; hiding an ineligible row changes neither its status nor its decisions.

Deliberately out of this slice: any staff route or management command for approval (the workflow
is reachable from Python and from the tests only), withdrawal, stale-data warnings, insurance
categories and plans, the `price_publication` supersedes chain, retention, and any access trace —
publication on the public page leaves no access trace, because nothing in this repository records
that a read happened, and that consequence is accepted here rather than hidden.

## Consequences

* `pricing/models.py` gains `PriceObservation` and `PriceObservationDecision` with six check
  constraints, one comparable-order index and every foreign key indexed;
  `pricing/approvals.py` is the only path out of draft; `daroobank/settings.py` gains the
  disabled `PRICE_ANOMALY_THRESHOLD`; `catalog/views.py` and `templates/prices.html` render
  the published rows that remain publicly eligible;
  `pricing/migrations/0003_priceobservation_priceobservationdecision_and_more.py` applies,
  reverses and reapplies on PostgreSQL.
* `docs/PRICE_DATA_MODEL.md` amends its opening claim and extends its implemented-staging
  section; `docs/DATABASE_SCHEMA.md`, `docs/ERD.md` and `docs/TESTING_STRATEGY.md` name the
  implemented form; `docs/CHANGELOG.md` carries the entry; the data-model row of
  `docs/PHASE1_RELEASE_EVIDENCE.md` carries the slice and the no-access-trace consequence in its
  evidence cell while every sentence the migration and connection records put there stays
  verbatim, because their suites pin them.
* `daroobank/test_price_observation_publication.py` pins the model shape, the workflow, the
  comparison rule, the five timestamps, the threshold, the page, the migration's reverse and this
  record's text; `pricing/tests.py` carries four end-to-end tests from staged candidate to
  published page.
* Global pins move with the tree and were recounted from failing assertions on this branch:
  two tables, one migration, one suite, one record and their document and link counts.

## Limitations

* **Synthetic and local only.** Every amount in this tree is fabricated for tests; no real price,
  no real source and no real currency amount is involved, and nothing here establishes pricing
  accuracy of any kind.
* **No operator surface.** Approval and publication are service functions exercised by tests;
  there is no staff route, no command and no interface, so an operator cannot yet run the
  workflow without code. Building that surface moves route and command pins and is unpriced here.
* **Publication leaves no access trace.** The public page serves approved prices while the
  repository records no read at all — no log, no row, no counter — so who saw a price, and
  whether any price was seen, is unknowable from this application. Any deployment that publishes
  needs that trace decided elsewhere (ADR 0221, ADR 0227).
* **The threshold is off.** `PRICE_ANOMALY_THRESHOLD` defaults to `None`; no baseline has been
  measured, so no change is flagged unless an operator configures a number this record does not
  invent.
* **Ordering is strict and simple.** Comparison uses effective-date order only: equal or unknown
  effective dates produce no comparison, backdated rows measure against strictly earlier
  predecessors, and no conflict-resolution or withdrawal policy exists yet.
* **The package is a development record.** `catalog.ProductPresentation` is a synthetic, limited
  package record; identity verification, source rights and qualified review remain the open gates
  this repository has not closed.

## Red checks

After the record, the plan and the neighbouring patches existed, twenty-four mutations were
applied one at a time to the tree, each followed by a run of
`daroobank/test_price_observation_publication.py` and each required to fail. The tree was held
byte-identical throughout: a `sha256sum` manifest of all 766 tracked files was written before the
first mutation, `sha256sum -c` returned rc=0 after every restore, and the suite was green at both
ends, before the first mutation and after the last restore. Every mutation went red.

Two mutations went green on the first sweep, and each was a defect in the suite rather than a bad
mutation, so the suite was strengthened and the sweep re-run. The author-as-reviewer mutation
passed because the author account lacked the reviewer permission, so a missing permission refused
before the author rule could; the author now holds view and review so the rule itself must be what
refuses. The missing source publication date mutation passed because the undated candidate also
failed the source integrity comparison, whose `ReviewConflict` is a `ValueError` wrapped as an
`ObservationConflict` before the date guard is reached; the test now blanks the date in the
column, in `source_fields` and in the payload digest, so the guard is the only refusal. The
second sweep: all twenty-four red.

1. `pricing/approvals.py`: the comparable query ordered equal effective dates too —
   `test_equal_or_unknown_effective_dates_are_never_ordered`.
2. `pricing/approvals.py`: approve let the author pass the author check —
   `test_the_author_never_reviews_or_rejects_or_publishes_their_own_observation`.
3. `pricing/approvals.py`: reject left the row submitted —
   `test_rejection_returns_to_draft_and_the_author_can_resubmit`.
4. `pricing/approvals.py`: the percent rounded half-down — seven tests errored, led by
   `test_a_prior_comparable_observation_gives_an_exact_previous_amount_and_percent`.
5. `pricing/approvals.py`: publish dropped the approving-reviewer check —
   `test_only_the_approving_reviewer_publishes`.
6. `pricing/approvals.py`: a flagged anomaly published without a reason —
   `test_a_configured_threshold_flags_the_change_and_gates_publication_on_a_reason`.
7. `pricing/approvals.py`: `create_draft` stopped requiring a source publication date —
   `test_a_candidate_without_a_package_or_rights_or_account_never_becomes_a_draft`.
8. `pricing/models.py`: the source effective column was removed — the system check refuses the
   model outright (models.E012: the comparable index refers to the nonexistent field).
9. `pricing/models.py`: `previous_amount` gained a silent zero default — twenty-four tests
   errored, led by `test_without_a_comparable_predecessor_the_answer_is_null_not_zero`.
10. `pricing/models.py`: the comparison constraint was renamed —
    `test_the_constraints_and_the_comparable_index_exist`.
11. `pricing/models.py`: the comparable order index was renamed —
    `test_the_constraints_and_the_comparable_index_exist`.
12. `pricing/models.py`: decision rows became deletable —
    `test_decision_rows_cannot_be_edited_or_deleted`.
13. `pricing/models.py`: decision rows became editable —
    `test_decision_rows_cannot_be_edited_or_deleted`.
14. `daroobank/settings.py`: the anomaly threshold setting was removed —
    `test_the_anomaly_threshold_is_a_disabled_setting_not_a_hardcoded_number`.
15. `catalog/views.py`: the page rendered unapproved observations too —
    `test_only_approved_and_published_observations_are_rendered`.
16. `templates/prices.html`: the no-comparable phrase became a zero —
    `test_no_comparable_renders_the_phrase_and_never_a_zero_percentage`.
17. `templates/prices.html`: the exact percent line was dropped —
    `test_a_comparable_published_change_renders_its_exact_percent`.
18. `pricing/migrations/0003`: the migration created a renamed table — the suite dies loading
    the model (ValueError: Related model 'pricing.priceobservation' cannot be resolved).
19. `docs/ARCHITECTURE_DECISIONS/0242-price-observation-publication.md`: a source quotation
    lost a word — `test_the_record_quotes_each_source_in_both_documents`.
20. `docs/CHANGELOG.md`: the entry title was renamed —
    `test_the_changelog_entry_is_on_top_with_exactly_one_changes_paragraph`.
21. `docs/ARCHITECTURE_DECISIONS/README.md`: the index bullet was renamed —
    `test_the_record_is_listed_in_the_index_in_number_order`.
22. `docs/PHASE1_RELEASE_EVIDENCE.md`: the record link was dropped —
    `test_the_data_model_evidence_row_carries_this_slice_and_stays_open`.
23. `docs/PRICE_DATA_MODEL.md`: the model name was replaced —
    `test_the_neighbour_documents_name_the_slice`.
24. `docs/TESTING_STRATEGY.md`: the suite path was renamed —
    `test_the_neighbour_documents_name_the_slice`.
