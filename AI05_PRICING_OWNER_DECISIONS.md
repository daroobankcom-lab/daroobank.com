# AI-05 — Pricing Owner Decisions (all OPEN — none selected by AI-05)

Preserved from `AI05_PRICING_OWNER_DECISION_REGISTER.md` (prior mission);
wording clarified only where noted. `PRICE_ANOMALY_THRESHOLD` remains `None`.

## 1. Approval validity after approver departure or package change
- **Current:** approved-unpublished stays stuck; drifted package identity
  refuses publish/approve (409) via `_require_current_package`; no reassign/
  return-to-draft path.
- **Options:** (a) fresh draft from new source revision; (b) reviewer
  returns to draft with reason; (c) second reviewer re-approves.
- **Consequences:** (a) cleanest trail, rework; (b) new transition to
  specify/lock; (c) fastest, weakens approver chain.
- **Question:** "If the approver leaves or package identity changes, must a
  fresh draft be staged, may a reviewer return it to draft with a reason,
  or may a second reviewer re-approve — and who may act?"

## 2. Flagged-price publication reason
- **Current:** any visible-text reason accepted (≥1 letter/number/punct);
  invisible-only refused; rejections need 12–1000 chars.
- **Options:** (a) keep any-visible; (b) 12–1000 chars; (c) fixed list +
  free text.
- **Question:** "What must a flagged-publish reason contain — any visible
  text, 12–1000 characters, or a fixed-list selection plus free text?"

## 3. Anomaly threshold (`PRICE_ANOMALY_THRESHOLD`)
- **Current:** `None` disabled; structural codes still flag and gate
  publication; percentage code cannot fire.
- **Options:** (a) keep disabled; (b) baseline first, then owner sets one
  value; (c) per-category after (b).
- **Question:** "Keep disabled until an approved-price baseline exists —
  after what volume/period, single or per-category, set by whom?"
  (No threshold invented by AI-05.)

## 4. Stager authority
- **Current:** author≠approver enforced; stager (`staged_by`) unchecked —
  a stager with review permission may approve/publish another author's
  draft; publish requires latest approver.
- **Options:** (a) allow; (b) forbid stager approving/publishing own-staged
  candidates; (c) approve allowed, publisher must differ.
- **Question:** "May the stager approve/publish another person's draft —
  or must stager/author/approver/publisher be distinct people?"

## 5. Already-public price after package change
- **Current:** stays public under new strength/pack size; can remain public
  for a non-matching/gone package; no flag/queue.
- **Options:** (a) stay public; (b) auto-hide pending re-review on identity
  fingerprint change; (c) stay public + staff flag.
- **Question:** "After a package edit, should a public price (a) stay,
  (b) be hidden pending re-review, or (c) stay but be flagged for staff?"

Status: all five **OPEN — repository owner**. Pricing technical validation
does not decide them; integration of Pricing should not proceed on assumed
answers.
