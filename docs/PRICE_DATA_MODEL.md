# Price data model and publication rules

A local CSV staging slice exists, and a narrow development-only slice now turns one staged candidate into an approved, published `pricing.PriceObservation`; the wider approval workflow, insurance and conflict-resolution model below remains proposed. `pricing.PriceCandidate` is a source assertion for later review, not an approved price; staged amounts are never shown on public pages. Only an observation a reviewer other than its author approved and then published reaches the public price page, and because nothing in this repository records that a read happened (ADR 0221, ADR 0227), a published price leaves no access trace. The development-only staff portal offers bounded comparison of staged revisions and a conditional exact Rial difference; these are not verified price history or evidence of a trend.

## Identity, categories and units

Price belongs to an evidence-identified **package**, not a name, ingredient or brand. Observation records source record and revision, source ownership, category, amount, currency, measurement unit (package, tablet, mL, etc.), dates and review status. Categories are controlled and source-defined: official consumer, retail, manufacturer, wholesale, unit, insurance coverage, copayment or explicitly `unknown`. Do not compare different categories, package sizes, dosage forms, makers, strengths, units or eligibility conditions. Insurance amounts additionally require plan and applicable validity/eligibility.

## Currency and precision

Store original decimal amount and declared currency separately from a canonical exact integer or fixed-precision **Iranian rial** amount. When the source explicitly states Toman, 1 Toman = 10 Rial for display conversion; convert exactly using decimal arithmetic, never binary floats. Display currency and denomination explicitly; do not infer currency from language, number magnitude or country. If decimal source precision cannot be represented exactly in canonical units, reject for review rather than rounding silently. Undeclared/ambiguous units or currency block publication. Preserve the original source figure and transformation version.

## Time and history

Retain source effective date (nullable if not stated), source publication date, collection time, verification time and DarooBank publication time separately. Never substitute crawl time for an unknown effective date. Append a new observation on a meaningful source change; retain the raw source/revision where legally permitted. Approval and publication are distinct append-only decisions. Select current price only from an explicitly approved, not withdrawn publication eligible as of the query time; if effective date is unknown, show “effective date unknown” and do not silently order it as if it were effective on collection. Define conflict resolution through human approval; unresolved conflict is not current verified price.

A previous amount and percentage are calculated only against a prior comparable approved observation for the same package/category/unit/currency and consistent effective ordering. `difference = new - old`; `percent = 100 * difference / old` using decimal arithmetic and a documented presentation rounding rule. If the previous amount is zero or absent, percentage is unavailable. Backdated corrections and equal/unknown effective dates must be reviewed, not blindly inserted into a misleading timeline.

## Controls

New package candidates require reviewer approval. Incoming price changes require matching presentation, declared unit/currency and source evidence; configure an anomaly threshold only after baseline analysis (no invented threshold). Suspicious changes, conflicting sources or unusual price changes require review. No missing source row means discontinuation. On stale data, keep the last approved record with timestamp and an explicit stale warning; freshness windows are source/category-specific policy, not guessed globally. Manual correction is a separate sourced decision and never erases the original observation.

## Implemented candidate staging (development only)

`pricing.PriceCandidate` retains source name/URL/record ID, the selected validated input fields and their content hash, original amount/currency, exact integer Rial conversion, category/unit, optional effective/source-publication dates, collection timestamp and an optional **suggested** presentation. Repeated identical source URL + record ID + payload hashes do not duplicate; changed payloads create new candidate rows. The tool does not delete or alter earlier rows, but the database does not enforce immutability against direct edits. Rights, source verification, product identity, review and publication are not established by an operator flag or by this table.

`stage_price_csv` defaults to dry run; `--commit` requires an operator assertion of collection/storage rights. Full-file validation precedes a transaction; a bad row cannot produce a partial file import. Only normalized exact IRC plus manufacturer, strength, form and package can yield a suggestion. Duplicate exact candidates are ambiguous, as is a same-IRC candidate set exceeding 100 records; a changed catalog record can make an earlier suggestion stale; the listing command computes a fresh comparison. Fuzzy names cannot attach or publish a price. All candidates still require human review and cannot be displayed publicly by existing views. Command-line staging records no account, writes no import receipt and no receipt items, and is not gated on debug mode, so its candidates can never be reviewed in the portal and appear in no import inventory; the web route records the operator, a receipt and one item per row ([attribution gap plan](ATTRIBUTION_GAP_PLAN.md)). Full process and file format: [development guide](DEVELOPMENT_GUIDE.md).

`pricing.PriceObservation` is the narrow implemented form of the observation half of this document: it belongs to the suggested package the candidate matched, copies the source name, URL, record ID and payload revision, keeps the original decimal amount and declared currency separate from the canonical exact integer Rial amount, and keeps the five timestamps — source effective (nullable when the source does not state it), source publication, collection, verification and DarooBank publication — as five separate columns that no step collapses. `pricing.PriceObservationDecision` is append-only submit, approve, reject and publish history: the author may never approve or reject their own observation, rejection returns the row to draft, and only the approving reviewer publishes. A previous amount and percentage change appear only when approval found a prior comparable approved observation for the same package, category, unit and currency with a strictly earlier effective date; all three columns then move together, and without a predecessor all three stay NULL, which the page renders as «مشاهده قبلی قابل مقایسه وجود ندارد» rather than as zero. The anomaly threshold is the `PRICE_ANOMALY_THRESHOLD` setting, disabled by default, so no threshold is invented before a baseline exists. `templates/prices.html` lists approved-and-published observations with their five timestamps and their change line ([ADR 0242](ARCHITECTURE_DECISIONS/0242-price-observation-publication.md)).

The controlled update pipeline ([ADR 0245](ARCHITECTURE_DECISIONS/0245-price-update-pipeline.md)) locks every approval transition on the observation row and re-verifies the actor inside the lock, so concurrent decisions produce exactly one decision; `create_draft` re-verifies the exact package match under the candidate lock. Approval additionally records `anomaly_reasons` — missing effective date, currency/category/unit change against the latest approved observation of the same package, backdating, and a configured-threshold percentage change — and a flagged observation may only be published with a recorded reason; the predecessor observation is never mutated. `pricing.pipeline.promote_accepted_candidate` turns only a candidate whose latest preliminary review accepted the suggestion into a draft, and retrying a promotion returns the same draft; authorized imports stage candidates only, validate the whole file before writing, and never delete or replace existing observations. The debug-only staff queue (`staff_price_observations`) lists pending and anomaly-flagged updates together with rejected matches, accepted-but-undrafted candidates and ambiguous/unmatched candidates.

## Anomaly threshold decision (owner decision required)

`PRICE_ANOMALY_THRESHOLD` is disabled by default (`None`), and this document
recommends keeping it disabled until a baseline exists. The other anomaly
checks — missing effective date, currency/category/unit change, backdating —
need no threshold and already flag exceptions for human review. The
percentage threshold only adds value once the distribution of
`change_percent` over approved comparable predecessors is known: the
recommended next step is to collect that distribution (per category if it
varies, one global value otherwise) and have the owner pick a value from
the observed distribution, for example a high percentile of ordinary
changes, rather than a round number guessed in advance. Enabling the
threshold is then a one-setting change; detection code already treats
`None` as "never flag" and any configured value as an absolute percentage
bound. Until the owner decides, no value is invented in code or
configuration, and a large percentage change is recorded and reviewable but
not flagged.
