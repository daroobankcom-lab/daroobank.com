# AI-05 Stage-A — Pricing Owner Decision Register (all five OPEN)

No decision below was made by AI-05. No policy default was changed.
`PRICE_ANOMALY_THRESHOLD` remains `None` (disabled). All "current code"
statements were re-verified against the Stage-A candidate tree
(`pricing/approvals.py`, `pricing/pipeline.py`, `daroobank/settings.py`,
`pricing/anomalies.py`) during this mission.

## Decision 1 — Approved price when approver leaves / package identity changes

- **Current code:** observation stays approved-unpublished (or submitted);
  `_require_current_package` (`pricing/approvals.py:141`) refuses later
  decisions against drifted evidence; draft creation and publish both
  recompute the exact package match under lock (`suggest_product(...,
  lock=True)`; `publish` calls `_require_current_package` after the
  post-lock recheck, `pricing/approvals.py:373`). Nothing reassigns,
  re-approves, or returns it to draft.
- **Options:** (a) stay unpublished, new draft from new source revision;
  (b) reviewer may return to draft with recorded reason; (c) second
  reviewer may re-approve.
- **Question for owner:** "When an approved-unpublished price's approver
  leaves or its package identity changes, should it (a) require a fresh
  draft, (b) be returnable to draft by a reviewer with a reason, or
  (c) be re-approvable by a second reviewer — and who may act?"

## Decision 2 — Reason required to publish a flagged price

- **Current code:** publish accepts any visible reason
  (`_says_something`, `pricing/approvals.py:66`) when flagged
  (`anomaly_flagged or anomaly_reasons != []`, line 366); invisible-only
  refused. Rejection and withdrawal require 12–1000 chars
  (`valid_review_reason`). No length/content rule for publish reasons.
- **Options:** (a) keep any-visible-text; (b) 12–1000 chars like
  rejection/withdrawal; (c) fixed reason list + free text.
- **Question for owner:** "What must a flagged-publish reason contain —
  any visible text, 12–1000 characters, or a selection from a fixed list
  (plus optional free text)?"

## Decision 3 — Anomaly threshold baseline

- **Current code:** `PRICE_ANOMALY_THRESHOLD = None`
  (`daroobank/settings.py:151`); `pricing/anomalies.py` records structural
  codes (missing date, currency/category/unit change, backdated) without
  any numeric threshold; percentage-change detection stays disabled
  behind the `threshold is not None` guard. Flagged observations still
  require a publish reason (Decision 2).
- **Options:** (a) keep disabled; (b) collect approved-change baseline,
  then owner sets one value; (c) per-category values after (b).
- **Question for owner:** "Keep the threshold disabled until an
  approved-price baseline exists — and after what volume/period should a
  single vs per-category threshold be set, by whom?"

## Decision 4 — Stager authority over others' drafts

- **Current code:** author ≠ approver enforced; publish additionally
  requires actor == the approver of record
  (`pricing/approvals.py:362`); but `staged_by` is not consulted at
  approve/publish — a stager holding review permission may approve (and
  then publish) another author's draft today.
- **Options:** (a) status quo; (b) stager may never approve drafts derived
  from own staged candidates; (c) stager may review but not publish.
- **Question for owner:** "May the account that staged a candidate
  approve or publish the resulting observation when someone else authored
  the draft — or must staging and approval always be different people?"

## Decision 5 — Public price behaviour after package edits

- **Current code:** public list shows the observation's stored package
  snapshot fields (published-only filter in `catalog/views.py:prices`);
  a later package edit does not retroactively change or hide a published
  price; withdrawal is the only removal path (reviewer≠author, reason
  12–1000, post-lock recheck).
- **Options:** (a) keep stored snapshot until withdrawn/superseded;
  (b) hide automatically when package identity drifts; (c) show with a
  "package changed since publication" notice.
- **Question for owner:** "After a package is edited, should its
  published price (a) stay as published, (b) disappear until re-verified,
  or (c) stay with a visible drift notice?"

## Standing constraints honoured by this mission

- Synthetic prices are never presented as real; the demo sample row is
  visibly labelled fabricated («مبلغ ساختگی است… هیچ‌کس آن را بررسی،
  تأیید یا منتشر نکرده است»).
- No real crawling or external contact; disposable synthetic PostgreSQL
  only.
- Populated rollback to `pricing 0003` is destructive (snapshot table
  dropped) and is labelled as such; the loss-free boundary is the
  `0005`↔`0004` round trip.
- `main` and PR #39 untouched; work published only on the AI05 review
  branch.
