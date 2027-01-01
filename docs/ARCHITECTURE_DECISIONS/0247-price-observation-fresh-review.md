# 0247 — fresh review of a price observation without reusing an old approval

Date: 2027-01-01
Status: development-only implementation; extends [ADR 0245](0245-price-update-pipeline.md)
Suite: `pricing/test_re_review.py`, `pricing/test_observation_concurrency.py`,
`pricing/test_staff_observations.py`, `daroobank/test_price_observation_publication.py`

## Context

ADR 0245 already locks each observation transition, rechecks the actor after the
lock, recomputes the exact package match, and keeps append-only decisions. Its
limitation is explicit: an approved observation had no way back when its
approver left or its package changed. The existing publication checks also
validate the current candidate and copied observation values, but an approval
does not carry a cycle identity or a snapshot of the evidence it approved.

This record extends that behavior for synthetic price observations only. It
does not reopen PR #39, select a production pricing policy, authorize a real
source, or change the anomaly threshold.

## Decision

1. **A fresh cycle needs a fresh decision.** An approved, unpublished
   observation can be returned to `submitted`. The request's JSON snapshot
   records `re_review_request=True`, the next `review_cycle`, its reason,
   actor, timestamp, and the previous approval; the observation exposes
   `re_review_required` and `review_cycle` as derived properties rather than
   duplicate mutable columns. A new approval is mandatory before publication;
   the old approval remains unchanged and cannot be published after the cycle
   starts. Account status, staff status, and review permissions are checked
   again in the transaction. A different eligible reviewer is supported, and
   any eligible reviewer still cannot publish unless that reviewer owns the
   latest approval.
2. **Current evidence and package identity are validated, not inherited.** The
   approval snapshot identifies the exact candidate payload and package
   fingerprint, including IRC and package identity. Publication compares the
   current locked evidence and unique exact match with that snapshot. A fresh
   approval explicitly refreshes changed copied provenance only after the
   current evidence and match validate; it never silently reuses the old
   evidence. Legacy empty-snapshot approvals retain the old current-row checks
   and fail closed when those checks fail.
3. **History and concurrency remain append-only and serialized.** The existing
   observation row lock and expected-decision token serialize competing
   decisions. Cycle metadata and JSON `previous_decision_id` references connect
   requests and fresh approvals without editing or deleting any historical row
   or adding another foreign key. Concurrent requests or approvals produce one
   winning transition; stale approval tokens are refused, and a repeated
   publication attempt cannot create a second publication decision.
4. **A flagged publication needs a meaningful reason; the threshold stays
   off.** Empty, whitespace-only, and invisible-only explanations are refused.
   A reason needs a letter or number in any script but has no invented minimum
   character count, and the cleaned reason is stored on the publication
   decision. `PRICE_ANOMALY_THRESHOLD` remains `None` until a validated baseline
   and an owner decision exist.

## Consequences

* `pricing/migrations/0007_priceobservationdecision_review_snapshot.py` adds
  one append-only decision JSON field for cycle, lineage, and evidence/package
  snapshots. Cycle state is derived from that history; no observation columns,
  new table, or historical decision rewrite is needed.
* The existing observation action route and its five action choices remain;
  a separate re-review form uses that route. The detail page displays cycle
  and traceability information in the existing history.
* `pricing/test_re_review.py` and the fresh-cycle cases in
  `pricing/test_observation_concurrency.py` cover the normal flow, revoked or
  inactive approvers, identity and evidence drift, transactional rechecks,
  races, stale tokens, safe retries, justification validation, and the disabled
  threshold.
* The owner register records the four requested decisions as branch
  implementation scope, not as production approval or a reversal of the
  excluded PR #39 history.

## Limitations

* This is development-only synthetic behavior. No real medicine, price, source,
  deployment, or automatic publication is authorized.
* Actor rechecks retain ADR 0195's documented partial race mitigation; they are
  not durable revocation or a substitute for database row locking of account
  changes.
* Legacy empty snapshots cannot prove which evidence an old approval saw. They
  are allowed to publish only when all existing current-evidence and exact
  package checks pass; otherwise a fresh cycle is required.
* The anomaly threshold remains disabled. Meaningful-reason validation is not
  a clinical, legal, or pricing accuracy review.
