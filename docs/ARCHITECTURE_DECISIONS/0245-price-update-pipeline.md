# 0245 — controlled price-update pipeline: locked decisions, exception flags and a staff queue

Date: 2026-12-22
Status: development-only implementation; extends [ADR 0242](0242-price-observation-publication.md)
Suite: `pricing/test_pipeline.py`, `pricing/test_observation_concurrency.py`,
`pricing/test_staff_observations.py`, `daroobank/test_staff_inflight_price_observation_writes.py`

## Context

[ADR 0242](0242-price-observation-publication.md) implemented the observation
half of [PRICE_DATA_MODEL.md](../PRICE_DATA_MODEL.md) as service functions only:
no staff route, no command, and approval transitions that read, mutate and save
an observation without locking it, so two concurrent decisions on the same row
could both commit. The pipeline also had no exception handling beyond a
disabled-by-default percentage threshold, and `create_draft` trusted the
suggestion stored at staging time even after the package identity changed.
Staging itself was already safe: whole-file validation before any write,
exact normalized IRC + manufacturer + strength + dosage form + package
matching, and idempotent replay on `(source_url, source_record_id,
payload_sha256)`.

## Decision

1. **Locked transitions.** Every `pricing.approvals` transition runs inside
   one transaction on a `SELECT ... FOR NO KEY UPDATE` observation row (and, for
   draft creation, on the candidate row), re-verifying the actor against the
   database after the lock and re-checking the current status inside it.
   The decision row is written in the same transaction. Two concurrent
   approvals, submissions or publications of one observation therefore
   produce exactly one decision; a failed approval leaves the observation
   submitted with no decision and no verification time.
2. **Exact match re-verified at draft time.** `create_draft` recomputes
   `suggest_product(..., lock=True)` under the candidate lock and refuses a
   candidate whose stored suggestion no longer uniquely matches the current
   package, so a package identity that drifted since staging cannot be
   bound to a price.
3. **Exceptions, not silent replacements.** Approval records
   `anomaly_reasons` (`pricing/anomalies.py`) and sets `anomaly_flagged`
   from them: missing effective date, currency/category/unit change versus
   the latest approved observation of the same package, backdating, and a
   configured-threshold percentage change. A flagged observation may only
   be published with a recorded reason. The predecessor observation is
   never mutated.
4. **One promotion per candidate.** `pricing.pipeline.promote_accepted_candidate`
   turns only a candidate whose latest preliminary review accepted the
   suggestion into a draft; promoting again is refused and creates nothing.
   `run_authorized_price_import` wraps the existing authorized staging and
   requires an explicit rights attestation; a bad file stages nothing and
   deletes nothing.
5. **Staff queue.** Four debug-only routes under `pricing.view_pricecandidate`
   (`staff_price_observations`, `staff_price_observation_detail`,
   `staff_price_observation_action`, `staff_price_promote`): a pending/
   anomaly queue that also lists rejected matches, accepted-but-undrafted
   candidates and ambiguous/unmatched candidates, a detail page with the
   five timestamps and append-only decision history, one POST action route
   (submit/approve/reject/publish, with a stale-status conflict), and a
   confirmed promote action on the candidate detail page.

6. **Publication needs review permission now, not only at approval.** The
   action route requires `pricing.review_pricecandidate` for everything but one
   plain `submit`, before it looks the record up, and `publish` reads the
   account and the route's permissions again after the row lock. An approver
   whose permission or account was withdrawn since the approval, or while the
   request waited for the lock, is refused, and the row and its history stay
   unchanged. Submitting needs only the author's own active staff account.
7. **The package is matched again at every decision.** Approval and publication
   recompute the exact match with the package rows locked and refuse a package
   that was edited or is no longer unique. The stored source evidence must also
   still be intact, still carry its rights attestation, and agree with every
   value the observation copied from it, the price, currency, category, unit,
   dates and source included. That evidence row is locked until the decision
   commits. Promotion holds the candidate lock while it reads the latest
   review, needs `pricing.add_pricecandidate`, and refuses a package whose
   description differs from the one the reviewer accepted.
8. **A refused request says why.** A stale, malformed or conflicting request
   gets a 4xx page with the reason and, after a conflict, a link to the current
   state. The page sends the latest decision it showed, so a page opened before
   a rejection cannot decide on the version sent in afterwards. A flag list
   that cannot be decoded loads as unknown and needs a publication reason like
   any other flag; a reason of invisible characters only counts as blank. It no
   longer breaks the public price list. One row with malformed stored evidence
   or flag codes does not stop the queue from opening. The collection date
   compared with the source's publication date is the date in the project's own
   time zone, not in UTC.

## Consequences

* `pricing/migrations/0004_price_observation_anomaly_reasons.py` adds one
  `JSONField` column; no new table, no new constraint. The threshold
  setting stays disabled by default.
* `pricing/anomalies.py` and `pricing/pipeline.py` are new modules; the
  approval workflow is unchanged for single-threaded callers (all existing
  suites pass, with one test changed to stage against the real second
  package instead of bypass-writing `suggested_product`).
* Route inventories move from 63/48/46 to 67/52/50 and every pin that counts
  migrations, modules, templates or files moves with the tree; the
  authorization review is regenerated from the live resolver.
* `docs/PRICE_DATA_MODEL.md` and `docs/DEVELOPMENT_GUIDE.md` describe the
  pipeline as implemented, development-only and synthetic-only.

## Numbering note

Number 0245 is claimed on sibling branches too (PR #37 and PR #38 each carry
a different 0245 record). No AI-00 assignment was recorded on any PR, so
this branch keeps 0245 and the contiguous-numbering pins stay green; the
deterministic tie-break is PR order — #37 keeps 0245, #38 takes 0246 and
this record takes 0247. Renumbering here before the siblings merge would
leave a gap at 0245/0246 in this branch alone. **Before merge**, if #37 or
#38 lands first, renumber this record to 0247 (file, index entry, every
`0245-price-update-pipeline` reference) and confirm the assignment with
AI-00; the change is mechanical and no test logic depends on the number.

## Limitations

* **Still development-only and synthetic.** The staff portal is gated on
  `DEBUG`; no real source, price or source-rights assertion exists, and no
  scraping is implemented or authorized. Automatic updates mean: authorized
  files stage candidates; every price still needs an independent human
  review, approval and publication.
* **No withdrawal or supersession.** Publishing a newer observation does
  not retire an older published one; the public page lists published
  observations and the history is preserved, but "current price" selection
  remains policy work.
* **Anomaly flags are advisory.** A flagged observation is approved, not
  blocked; publication is the gated step. Threshold remains off until a
  baseline exists.
* **Locking is partial mitigation.** `recheck_actor` reads are unlocked
  (one lock order across services), so a credential change committed after
  the recheck still races the write, as documented in ADR 0191/0195.
* **An approved observation has no way back.** Only a submitted one can be
  rejected, so one whose approver left, or whose package changed, stays
  approved and unpublished until a policy for reopening it exists.
