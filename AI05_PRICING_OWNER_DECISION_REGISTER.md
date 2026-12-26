# AI-05 — Pricing Owner Decision Register (all five OPEN)

No decision below was made by AI-05. No policy default was changed.
`PRICE_ANOMALY_THRESHOLD` remains `None` (disabled).

## Decision 1 — Approved price when approver leaves / package identity changes

- **Current code:** observation stays approved-unpublished (or submitted);
  `_require_current_package` refuses later decisions against drifted
  evidence with 409, but nothing reassigns, re-approves, or returns it to
  draft. Draft creation and approve/publish both recompute the exact
  package match under lock.
- **Docs/tests:** ADR 0242 lineage; stale-package guard tests pass. No
  owner rule recorded.
- **Implications:** integrity-safe (no silent carry-over) but operationally
  stuck items accumulate; workaround pressure toward duplicate staging.
- **Options:** (a) stay unpublished, new draft from new source revision;
  (b) reviewer may return to draft with recorded reason; (c) second
  reviewer may re-approve.
- **Consequences:** (a) cleanest trail, most rework; (b) one observation,
  new transition needs own locking/permission rules; (c) fastest, weakens
  approver chain.
- **Question for owner:** "When an approved-unpublished price's approver
  leaves or its package identity changes, should it (a) require a fresh
  draft, (b) be returnable to draft by a reviewer with a reason, or
  (c) be re-approvable by a second reviewer — and who may act?"

## Decision 2 — Reason required to publish a flagged price

- **Current code:** any reason with ≥1 visible character accepted
  (`_says_something`); invisible-only refused. Rejection requires 12–1000
  chars. No length/content rule for publish reasons.
- **Implications:** token reasons satisfy the gate; audit value low.
- **Options:** (a) keep any-visible-text; (b) 12–1000 chars like rejection;
  (c) fixed reason list + free text.
- **Consequences:** (a) frictionless, weakest accountability; (b) consistent,
  still boilerplate-able; (c) best reporting, list maintenance.
- **Question for owner:** "What must a flagged-publish reason contain —
  any visible text, 12–1000 characters, or a selection from a fixed list
  (plus optional free text)?"

## Decision 3 — Anomaly threshold baseline

- **Current code:** `PRICE_ANOMALY_THRESHOLD = None` in settings;
  `detect_anomalies` records structural codes (missing date, currency/
  category/unit change, backdated) and flags must give a publish reason;
  percentage-change code disabled (`threshold is not None` guard).
- **Implications:** no false positives, no jump protection; enabling
  without baseline trains rubber-stamping (compounds Decision 2).
- **Options:** (a) keep disabled; (b) collect approved-change baseline,
  then owner sets one value; (c) per-category values after (b).
- **Question for owner:** "Keep the threshold disabled until an
  approved-price baseline exists — and after what volume/period should a
  single vs per-category threshold be set, by whom?"

## Decision 4 — Stager authority over others' drafts

- **Current code:** author ≠ approver enforced (self-approval refused);
  but `staged_by` is not checked at approve/publish — a stager holding
  review permission may approve/publish another author's draft today.
  Publish still requires being the latest approver.
- **Implications:** evidence sourcer can also approve its promotion when a
  colleague authored the draft; four-eyes property weaker than it appears.
- **Options:** (a) allow as today; (b) forbid stager approving/publishing
  own-staged candidates' observations; (c) allow approve, require distinct
  publisher.
- **Consequences:** (a) staffing flexibility; (b) strongest separation, may
  block small teams; (c) split control.
- **Question for owner:** "May the person who staged a candidate approve or
  publish the resulting price when someone else authored the draft — or
  must stager/author/approver/publisher be distinct people?"

## Decision 5 — Public price after package change

- **Current code:** published observation stays public under the package's
  new strength/pack size after edits; can remain public for a package that
  no longer matches. Nothing hides/withdraws it; no staff queue surfaces it.
- **Implications:** public list can silently mislabel strength/pack —
  correctness/trust risk with no internal signal.
- **Options:** (a) leave public under new identity; (b) auto-hide pending
  re-review on identity-fingerprint change; (c) stay public but flag for
  staff review.
- **Consequences:** (a) stable, silent risk; (b) safest surface, needs
  re-review path, prices may flicker offline; (c) visible internally only.
- **Question for owner:** "If a package is edited after its price went
  public (or the package no longer exists as approved), should the price
  (a) stay public, (b) be hidden pending re-review, or (c) stay public but
  flagged for staff?"

## Register status

| # | Decision | Status | Blocking |
|---|---|---|---|
| 1 | Approver departure / package change | OPEN — owner | Integration review |
| 2 | Flagged-publish reason content | OPEN — owner | Integration review |
| 3 | Anomaly threshold baseline | OPEN — owner (keep disabled) | Enabling anomalies |
| 4 | Stager approve/publish authority | OPEN — owner | Integration review |
| 5 | Public price after package edit | OPEN — owner | Integration review |
