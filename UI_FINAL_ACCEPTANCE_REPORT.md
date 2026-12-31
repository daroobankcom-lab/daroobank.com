# Final UI/UX & Frontend Acceptance — Stage-A Candidate

**Repository:** `daroobankcom-lab/daroobank.com`
**Branch:** `arena/81b003b2-daroobank-com`
**HEAD:** `7cb7d224c46e7dfbb9045e32f4ca3b4b1cbcf728`
**Tree:** `77c04afd34434867d3810c76c8652fe3d641b18a`
**Review mode:** read-only, synthetic data only. The candidate tree was
checked out detached at `/tmp/ui-acc-d` and never modified
(`git status --porcelain` empty at the end of the review). No commits,
pushes, merges, or publication were made to the candidate.

## Verdicts

- **LOCAL REVIEW: ACCEPTED WITH LIMITATIONS**
  (two non-blocking usability defects, D-UI-1 and D-UI-2 below; every
  functional, responsive, and automated-accessibility check passed)
- **PRODUCTION UI: NO-GO**
  Local synthetic UI testing cannot establish production readiness.
  The staff portal is also deliberately gated (`STAFF_PORTAL_ENABLED =
  DEBUG`, `daroobank/settings.py:11`), production data governance,
  hosting, and operational review are entirely outside this mission.

## F-1 Regression (AI-01)

PASS — live browser regression at all five widths: CSV-cancel without
explicit confirmation returns Persian HTTP 400
`برای لغو پیش‌نمایش باید تأیید کنید.` with no English
`Confirmation required` text. Source string confirmed at
`catalog/manual_views.py:398`.

## Environment

| Item | Value |
|---|---|
| Browser | Chromium `153.0.8010.0` (Playwright, headless) |
| Runtime | Node `v22.22.3` |
| Platform | Linux `6.1.158+ x64` (sandbox) |
| Framework | Django `5.2.20`, settings `daroobank.synthetic_test_settings`, `DAROOBANK_DEBUG=1` |
| Database | fresh synthetic PostgreSQL `daroobank_uiacc`, migrated cleanly from zero |
| axe-core | `4.14.1` |

## Evidence Summary

- Browser harness: **256 PASS / 0 FAIL**, exit 0
  (`UI_ACCEPTANCE_EVIDENCE/browser-ui.log`)
- axe: **35 page-width combinations, 0 violations**
  (`UI_ACCEPTANCE_EVIDENCE/axe.log`)
- Screenshots: 22 (`UI_ACCEPTANCE_EVIDENCE/shots/`)
- Widths covered everywhere: 320 / 390 / 768 / 1280 / 1440 px

## Results by Scope

1. **Homepage / navigation** — PASS. Persian RTL (`dir=rtl`), hero,
   search with IRC hint, four nav links; no horizontal overflow at any
   width. Navigation is simple links (no dropdown/modal exists to break).
2. **Search / filters** — PASS. Empty-query prompt, name search, IRC
   search, and no-match empty state verified at all widths. Unpublished
   draft names never appear in public results. (No filter selects exist;
   staff list filtering is status-based, see §9.)
3. **Product detail** — PASS. Specs (manufacturer, IRC, package) render;
   draft product detail is public 404; long Persian name renders in full
   with no overflow at 320 px.
4. **Price display / history** — PASS. See Price Agreement below.
5. **Manual create/edit** — PASS. Invalid create → Persian field errors,
   no traceback/500. Duplicate create → Persian alert naming the
   conflicting record (`رکورد مشابه دقیق یافت شد` + IRC), explicit
   acknowledgment required, then creates unpublished/unverified.
   Edit shows identity-comparison table; revision history renders
   human-readable values (no raw dict repr).
6. **CSV import** — PASS. Per-row preview (`آماده ساخت`,
   `تکراری دقیق؛ ساخته نمی‌شود`), whole-file Persian rejection for
   structurally invalid files (`مقدار ستون … معتبر نیست`), confirm is
   atomic, duplicate rows create nothing, cancel requires confirmation
   (F-1). Created rows are unpublished (`published=False`,
   `verified_at=None` in DB).
7. **Duplicate / identity resolution** — PASS. Exact-duplicate alert on
   create; IRC-swap with a third holder is refused with Persian message
   and no raw `IntegrityError`/table names; clean two-holder swap
   exchanges IRCs. Acknowledged duplicates remain unpublished, so they
   are never publicly exposed.
8. **Persian validation/errors** — PASS. Empty-form errors, overlong IRC
   (`بیش از ۸۰ نویسه`), CSV column errors, swap refusal, and 403 denial
   page are all Persian and field-adjacent; no English/Python leakage
   observed in any exercised path.
9. **Staff access restrictions** — PASS. Anonymous → login redirect;
   viewer (view-only) create → Persian 403; adder can create but
   edit/swap → 403. No unauthorized publication action is exposed to
   these roles.
10. **Empty / loading / error / success states** — PASS. Search empty
    prompt + no-match state; submit sets `aria-busy="true"` and a
    `role=status` progress note (`site.js`); success redirects to detail
    with readable revision history; 404 page renders.

### Price Agreement (UI vs API vs DB truth)

- DB (ORM): exactly 2 published `PriceObservation` rows, package 1:
  `amount_rial=1234567` (2026-01-01), `1750000` (2026-06-01).
  Staged candidate `ui-price-3` = `9999999`, unpublished.
- Detail page shows `1,750,000` and `1,234,567`, plus raw source amount
  `1750000`; `/prices/` shows latest `1,750,000`; API
  `/api/v1/products/1/` returns the priced product (IRC
  `UIACC-PRICED-001`). `9,999,999` appears nowhere publicly.
  **Agreement: exact.**

### Responsive

No horizontal overflow on any exercised page at 320/390/768/1280/1440;
no truncated Persian text observed (including the long-name product and
CSV preview at 320 px); tables/forms remain usable. Two measured
mobile-ergonomics issues are recorded as defects below — overflow was
never the problem.

## Accessibility

**Automated (axe-core 4.14.1):** 35 combinations (7 pages × 5 widths),
**0 violations**. Note: the app's strict CSP (`script-src 'self'`)
blocks inline script injection, so axe was injected via CDP
`Page.addScriptToEvaluateOnNewDocument` (test-side only; the CSP itself
is a positive security signal). axe's default ruleset includes label,
landmark, and color-contrast checks over rendered content; "incomplete"
contrast items are not reported here and are not claimed as a manual
contrast audit.

**Manual:**
- Keyboard: first Tab stop is the skip link (`رفتن به محتوای اصلی` →
  `#main`); focus indicator is a `3px solid` outline — visible. Enter
  moves focus into main content. PASS.
- Semantics/RTL: `lang`/`dir=rtl`, landmarks, search input
  (`type=search`, `dir=auto`, `maxlength=120`). PASS via axe + DOM.
- Not performed: screen-reader pass, Firefox/WebKit engines, real
  iOS Safari (the D-UI-1 zoom behaviour is inferred from measured
  font-size, not observed on a device).

## Defects

| ID | Severity | Finding |
|---|---|---|
| D-UI-1 | **Medium** | Text inputs render at **12 px** (search, all widths) / **12 px** (staff filter, all widths); 13 px at ≥768. Below iOS Safari's 16 px threshold, iOS will auto-zoom on focus. Measured via `getComputedStyle`. Usability defect on mobile; no data/function impact. |
| D-UI-2 | **Low** | Nav link touch-target height **35 px** at 320/390 px (below the 44 px platform guideline; passes WCAG 2.5.8's 24 px minimum). |

No Critical or High defects. Proposed fixes are in the separate
`UI_PATCH_PROPOSAL.md` (outside the candidate tree, not applied).

## Security / Data Notes

- Synthetic data only (fabricated products, IRCs `UIACC-*`, example.org
  URLs). No real medicines, patient details, or production prices.
- `STAFF_PORTAL_ENABLED = DEBUG` (`daroobank/settings.py:11`): the staff
  portal does not exist in a non-debug deployment. This review ran with
  debug on solely to exercise staff UI locally; nothing here should be
  read as production-ready exposure.
- Strict CSP observed live (`script-src 'self'` with hash/nonce
  requirement) — positive.

## Limitations

Single engine (Chromium headless); no device lab; contrast = axe
automated only; screen-reader behaviour not exercised; production
hosting, TLS, real-data governance, and content approval are out of
scope. Local passes do not imply production readiness — hence
**PRODUCTION UI: NO-GO**.
