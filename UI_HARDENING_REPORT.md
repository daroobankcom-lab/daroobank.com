# AI-01 UI Hardening — Delivery Report

## 1. Baseline (verified before any work)

- Branch: `arena/81b003b2-daroobank-com`
- Commit: `691b965b608b323a37ea6715bc5cf45e348f7606`
- Tree: `70fcf2efc5e198215c31d91e21992f0d31183f6b`
- Verified by `git ls-remote` + `rev-parse <sha>^{tree}` on
  2026-12-31; exact match. Work done in isolated worktree
  `/tmp/ui-hard-d` on branch **`arena/ai01-ui-hardening`** (created
  from the baseline). Integration branch and `main` untouched.
- Environment: fresh synthetic DB `daroobank_uihard`, server port 8003,
  Chromium 153.0.8010.0 / Node v22.22.3 / Django 5.2.20, synthetic data only.

## 2. Modified files and reasons (3 files, CSS + 1 template string)

Baseline measurements (320–1440px, touch emulation ≤768px) confirmed
both reported issues and found them slightly wider than reported:

| # | File | Change | Reason (measured) |
|---|---|---|---|
| 1 | `static/css/site.css` | `.search-form input`: mobile-media `12px → 16px`; new `@media (pointer: coarse)` guard `16px` over the 13px base | Search input computed **12px ≤700px, 13px ≥768px** → iOS Safari auto-zoom on focus at every width. |
| 2 | `static/css/site.css` | `.hero-grid` mobile column `1fr → minmax(0, 1fr)` | **Regression guard for #1:** at 16px the input's min-content widened the grid column to 364px inside a 324px container at 360px (hero text clipped at edge). Proven by inline-style A/B (12px → column 324px). |
| 3 | `static/css/site.css` | Mobile `.main-nav a`: `min-height:44px; display:inline-flex; align-items:center` (+ separate post-WCAG-block `@media (max-width:700px)` rule so it wins the cascade over the existing 24px-minimum block) | Nav links measured **35px** at 320/360/390px (< 44px touch guideline). |
| 4 | `static/css/site.css` | Mobile `.header-cta`: `min-height:44px` | Same class of defect found during measurement: CTA button **39px** at ≤390px. |
| 5 | `static/css/site.css` | `:root --muted: #697f7b → #526e68` | Token hygiene: the 4.27:1 value was already overridden later in the file by `#526e68` (5.54:1, verified live). Aligning the token removes a dead, failing-contrast definition; **zero visual change**. |
| 6 | `static/css/staff.css` | `.staff-filter` select/numeric-input: coarse-pointer `font-size:16px; min-height:44px`; button `min-height:44px` | Same iOS-zoom class (12px) + sub-44px filter button (button measured 44px after fix; input 16px/48px). |
| 7 | `static/css/staff.css` | `.manual-filter-form` input/select: coarse-pointer `16px; min-height:44px` | Measured **12px at every width** on the manual catalog filter. |
| 8 | `templates/partials/search_form.html` | Placeholder shortened to `نام دارو، شرکت یا IRC` | At the required 16px, the long placeholder clipped mid-phrase at 320–360px; shorter hint (modes still listed under the form). No test asserts the old string (verified by grep). |

No backend, schema, permission, pricing-rule, or test files changed.
Desktop (non-touch) rendering is pixel-unchanged: all font/min-height
increases are scoped to `pointer: coarse` or `max-width: 700px`.

## 3. Before / after screenshots

In `ui-hardening-evidence/shots-before/` and `shots-after/`:
`home-360`, `home-1024`, `search-results-360`, `detail-360`,
`manual-list-360`, `ingestion-360` (before/after pairs), plus
`home-ph-320` (after, placeholder). Layout structure is preserved;
mobile nav/CTA rows are taller (44px targets), hero text wraps within
the container at every width (element-level overflow scan: none).

## 4. Widths and workflows actually tested

Widths: **320, 360, 390, 768, 1024, 1440** (touch emulation ≤768).
Pages/workflows: home, search (+results), priced detail, prices
index, staff login, manual catalog list (filter), manual create form,
ingestion window, catalog quality (staff-filter controls).
Element-level overflow scan (any element extending past viewport,
absolutes excluded) at 320/360/768/1024 on home/detail/manual-list:
**none**. Long Persian text (long-name product), Latin IRCs/dates in
`<bdi>`, and long zone name (`America/Argentina/Buenos_Aires` in the
prior acceptance; hero min-content case above) verified without overflow.

## 5. Accessibility results

- axe-core 4.14.1 (CDP injection; strict CSP blocks inline scripts):
  **46 page-width combos, 0 violations** after changes
  (public 7 pages × 6 widths + staff 2 pages × 2 widths). Before:
  also 0 on the public set (35 combos in prior acceptance) — no new
  violations introduced.
- Project canonical suite (`daroobank.test_browser`, smoke.cjs)
  reports pre-existing color-contrast **incomplete/manual-review**
  notes for the decorative `.header-cta > span[aria-hidden]` — marked
  incomplete by axe, not a violation; unchanged by this diff.
- Contrast (computed): brand on white 5.01:1; effective muted
  `#526e68` 5.54:1 on white / 5.31:1 on background — AA pass.
- Touch targets after: nav 44px, CTA 44px, staff filter button 44px,
  numeric input 48px, staff buttons 52–56px (unchanged).
- Focus/keyboard: no focus rules were modified; canonical smoke
  suite (which exercises keyboard/focus paths) passes. A dedicated
  34-stop Tab walk was verified in the preceding acceptance on the
  same templates and is not re-claimed as re-run here.

## 6. Exact commands and results

Custom measurement harness (before: 56 PASS / **11 FAIL** → after:
**67 PASS / 0 FAIL**), `/tmp` copy with base `http://127.0.0.1:8003`:

```
node measure.cjs before   # MEASURE_BEFORE TOTAL=67 FAIL=11
node measure.cjs after    # MEASURE_AFTER  TOTAL=67 FAIL=0 (final)
```

Project suites (isolated test DBs):

```
DAROOBANK_BROWSER_TESTS=1 python manage.py test daroobank.test_browser \
  --settings=daroobank.browser_test_settings
# Ran 1 test in ~150s — OK (smoke.cjs workflows + axe), on final tree

python manage.py test catalog.test_manual_workflow_ui \
  --settings=daroobank.synthetic_test_settings
# Found 22 test(s) — OK
```

`tests/browser/local_review.cjs` was **not** run: it targets the demo
stack (`demo_database` banner + port 8000) which this synthetic
environment does not provide; not forced.

## 7. Limitations / untested environments

- Chromium only (project launcher). **No Firefox, WebKit, or real
  iOS device testing.** iOS auto-zoom fix is verified by computed
  font-size ≥16px under coarse-pointer emulation, not on a device.
- No screen-reader pass performed.
- Staff broad pages spot-checked at the widths above; full 74-route
  sweep was performed in the preceding acceptance on this baseline
  (CSS-only diff since; permissions/routes untouched).
- Not production readiness: demo-grade local verification only.

## 8. Commits / branch

- Code branch: `arena/ai01-ui-hardening` (from `691b965`), pushed.
- This report + evidence are committed on the same branch
  (`ui-hardening-evidence/`), and mirrored to the session branch.
- Final SHAs are reported in the delivery message.
