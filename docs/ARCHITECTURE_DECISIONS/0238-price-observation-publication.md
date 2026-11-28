# 0238 — the price observation slice, and what approving and publishing a price records here

Date: 2026-11-28
Status: accepted
Suite: `daroobank/test_price_observation_publication.py` (42 tests, ~10 s, every one of them on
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
6. **Publication.** `templates/prices.html` lists approved-and-published observations with their
   five timestamps and their change line, bounded at 100 rows, and keeps the existing empty state
   while nothing is published.

Deliberately out of this slice: any staff route or management command for approval (the workflow
is reachable from Python and from the tests only), withdrawal, stale-data warnings, insurance
categories and plans, the `price_publication` supersedes chain, retention, and any access trace —
publication on the public page leaves no access trace, because nothing in this repository records
that a read happened, and that consequence is accepted here rather than hidden.

## Consequences

* `pricing/models.py` gains `PriceObservation` and `PriceObservationDecision` with six check
  constraints, one comparable-order index and every foreign key indexed;
  `pricing/approvals.py` is the only path out of draft; `daroobank/settings.py` gains the
  disabled `PRICE_ANOMALY_THRESHOLD`; `catalog/views.py` and `templates/prices.html` render the
  published rows; `pricing/migrations/0003_priceobservation_priceobservationdecision_and_more.py`
  applies, reverses and reapplies on PostgreSQL.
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

Filled below after the code, the suite and the documents existed: mutations applied one at a time
to a byte-identical backup of the tree (`sha256sum` manifest recorded before the first,
`sha256sum -c` re-verified after every restore, final check rc=0), each followed by a run of
`daroobank/test_price_observation_publication.py`, each run required to fail, the suite green
afterwards on two seeds.
