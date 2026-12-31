# AI-01 Final UI / Frontend / Browser Acceptance — Candidate `691b965`

**Repository:** `daroobankcom-lab/daroobank.com`
**Target branch:** `arena/81b003b2-daroobank-com`
**Exact HEAD:** `691b965b608b323a37ea6715bc5cf45e348f7606`
**Exact tree:** `70fcf2efc5e198215c31d91e21992f0d31183f6b`
(verified via `git ls-remote` + `FETCH_HEAD^{tree}` before testing; match)

**Mode:** independent, read-only. Detached clean worktree `/tmp/ui-acc2-d`
at the exact commit; candidate untouched (`git status --porcelain` empty
at start and end). Isolated synthetic PostgreSQL DB `daroobank_uiacc2`,
review server on unique port **8002**, synthetic data only
(fabricated `UIACC-*` products, example.org URLs; no real medicines,
patients, or production prices). This report does not supersede or
rely on the earlier acceptance of older SHA `7cb7d22`; the candidate
was re-verified and re-tested end-to-end (the code diff between the two
candidates was also inspected — see §4 context).

## Verdict

**ACCEPTED WITH LIMITATIONS** — suitable for the owner's local browser
review/demo. The §4 template change is correct and complete. Two
carried-over, non-blocking mobile usability defects (D-UI-1, D-UI-2)
remain measured-but-unfixed in this candidate; a verified patch file
is provided separately and was **not** applied.

**This is not production approval.** Local synthetic testing cannot
establish production readiness (staff portal remains
`STAFF_PORTAL_ENABLED = DEBUG`; hosting, real-data governance, and
operational controls are out of scope).

## Time Accounting (honest)

- Start (UTC): `2026-12-31T16:08:55Z` (after exact remote verification)
- Evidence complete (UTC): `2026-12-31T16:15:36Z`
- **Actual active duration: ≈ 7 minutes of measured wall-clock**
  (sandbox timestamps), covering: code diff inspection, environment
  build, migration, seeding, 392 browser assertions (3 harnesses),
  a 74-route × 5-role sweep, 49 axe combinations, DB verifications,
  patch generation/validation, and this report.

The mission's 120-minute target was **not** reached; the environment
executes tooling in seconds and no time was padded or fabricated.
Coverage objectives were completed as detailed below; items below
marked "not performed" remain genuinely outstanding rather than
claimed.

## Environment

| Item | Value |
|---|---|
| Browser | Chromium `153.0.8010.0` (Playwright headless, project `launch.cjs`) |
| Runtime | Node `v22.22.3`; Python venv Django `5.2.20` |
| Platform | Linux `6.1.158+ x64` (sandbox) |
| Settings | `daroobank.synthetic_test_settings`, `DAROOBANK_DEBUG=1` (local review only) |
| Database | fresh synthetic PostgreSQL `daroobank_uiacc2` (migrations incl. `0016_irc_normalizer_carriage_return` applied cleanly, exit 0) |
| Server | Django runserver `0.0.0.0:8002` (isolated, unique port) |
| axe-core | `4.14.1` |

Evidence (copied to `UI_ACCEPTANCE_691b965_EVIDENCE/`): `browser-a.log`
(256 PASS), `browser-b.log` (111 PASS), `browser-c.log` (25 PASS),
`route-sweep.log` + `route_sweep.json`, `axe-pub.log`, screenshots
(40 PNGs), harnesses, `UI_PATCH_691b965.diff`.

## §4 Specific Template Change — `templates/staff/ingestion_window.html`

Diff vs previous candidate `7cb7d22` inspected line-by-line: exactly
the six `<dd>` elements for **zone, start_local, end_local, start_utc,
end_utc, checked_at_utc** gained `class="staff-break"`; the seventh
(`crosses_midnight`, always short Persian بله/خیر) intentionally did not.

Browser verification (allstaff, 1280 + 320 px):

- DOM: 7 `dl.staff-definition dd`, **exactly 6 with `staff-break`** ✓
- CSS defined: `static/css/staff.css:284 .staff-break { overflow-wrap: anywhere; }` ✓
- CSS loaded on page: template has `{% block extra_styles %}` linking
  `css/staff.css`; rendered page contains the stylesheet link ✓
- Computed `overflow-wrap` on all six = `anywhere` ✓
- Long zone test (`zone=America/Argentina/Buenos_Aires`, 320 px):
  dd `scrollWidth == clientWidth` (114px), **no horizontal overflow**,
  value wraps ✓ (`staff-ingestion-longzone-320.png`)
- LTR values: all six values wrapped in `<bdi dir="ltr">`; datetimes
  and zone remain correctly ordered/readable inside RTL layout ✓
- No unintended regression: page renders default plan, refresh-stable,
  invalid zone → Persian error, equal start/end → Persian
  «نباید برابر باشند» ✓

Related candidate change (also regression-tested): `catalog/views.py`
`prices()` now additionally requires the package to pass
`is_public_presentation()` — see F-03 below.

## Route Coverage (74 routes: 15 public, 59 staff)

Full sweep executed as 5 principals (anon, allstaff, price-reviewer,
catalog-owner, viewer) with pk=1 substitution; no route returned 5xx
or leaked internals (`Traceback`/`IntegrityError` absent everywhere).

Status-code summary:

| Role | 200 | 302→login | 403 | 404 | 405 |
|---|---|---|---|---|---|
| anon | 12 | 57 | 0 | 4 | 1 |
| ui-allstaff | 44 | 0 | 0 | 18 | 12 |
| ui-price-reviewer | 22 | 0 | 36 | 4 | 12 |
| ui-owner | 21 | 0 | 37 | 4 | 12 |
| ui-viewer | 17 | 0 | 41 | 4 | 12 |

Notes: 404s are object-missing (no clinical/product-candidate pk1 in
synthetic DB) or the opt-in health probes (below); 405s are
POST-only endpoints correctly refusing GET (logout, review, publish,
promote, observation action, manual cancel, clinical rereview/withdraw).

Per-route table in Appendix A.

## Viewport Matrix

320 / 390 / 768 / 1280 / 1440 px executed for: homepage, search
(empty/results/no-match), priced + unpriced + long-name detail,
prices index, about, 404, manual list/create/edit/CSV/swap flows,
F-1 regression (all widths). Staff broad pages (workspace, products,
prices queue, observations, sources, quality, identity, clinical
lists, receipts) at **320 + 1280**; ingestion window at 320 + 1280;
detail refresh at 1440. **No horizontal overflow anywhere**; no
truncated Persian text observed; pagination exercised on receipts
(`?page=2`, `?page=999999`, bad `kind` → Persian 400); refresh/
back-navigation stable on detail and ingestion pages.

## Functional Flows Exercised in Browser (evidence-backed)

- **F-1 (CSV cancel without confirmation):** Persian HTTP 400 at all
  widths; **cancel with confirmation** clears the preview and returns
  to a clean import form (no success wording — INFO note below).
- **F-03 (public price visibility):** synthetic trap created —
  `PriceObservation(status=published, amount=555000111)` attached to
  the *draft* package. Public `/prices/` excludes it at 320 + 1280 px;
  draft detail + API still 404; eligible latest price still shown.
  **PASS** (this is the `views.py` hardening working as intended).
- **Price workflow UI end-to-end:** stager uploads fabricated CSV via
  `/staff/prices/import/` (action=stage, rights attested) → candidate
  appears in reviewer queue → detail shows sid/amount → reviewer
  submits `decision=reject` with Persian reason → DB row
  `PriceCandidateReview(decision=reject)` verified by ORM. ✓
- **Manual catalog:** invalid→Persian field errors; exact-duplicate→
  alert+acknowledge→unpublished create; edit comparison table;
  overlong IRC→Persian; swap third-holder refusal (Persian, no raw
  SQL names) and clean swap; CSV preview/confirm/atomicity,
  duplicate rows create nothing. ✓
- **Source claim:** created via `/staff/sources/new/` UI (attestations
  checked) → detail + review-inspection pages load. ✓
- **Ingestion inspector:** defaults, long-zone wrap, invalid-zone and
  equal-times Persian errors. ✓
- **Receipts:** list/detail/manifest inspection load; bad `after` →
  Persian 400 page. ✓
- **Downloads:** price/product sample CSVs return 200 attachments
  with synthetic content. ✓
- **Auth:** login labels bound (`for=id_username/id_password`);
  logout ends session (→ home; protected pages redirect to login). ✓
- **Clinical:** list/inspection pages load for privileged role;
  **no clinical content was enabled or created** and no crawling was
  performed, per constraints. ✓

## Persian RTL / Typography

`dir=rtl` everywhere; Vazirmatn; Persian labels/validation throughout;
Latin IRCs, amounts (`1,750,000`, raw `1750000` source amount), dates
(`2026-06-01`), and zone names stay legible via `<bdi dir="ltr">` /
`dir=auto` inputs; long Persian product name and 320 px CSV preview
render fully; mixed Persian/English buttons (CSV) align correctly.
Minor INFO: public `/prices/` renders `data-record="<source_record_id>"`
on published observations (synthetic ids here) — source metadata, not
staff identity; flagged for owner awareness, not classified a defect.

## Accessibility

**Automated (axe-core 4.14.1):** public 7 pages × 5 widths = 35 combos
**0 violations**; staff 7 pages × 2 widths (login, ingestion, manual
list, prices queue, price detail, observations, source-new) = 14
combos **0 violations**. Strict CSP (`script-src 'self'`) blocked
inline injection, so axe was injected via CDP (test-side only).
axe's default ruleset covers labels/landmarks/contrast over rendered
content; "incomplete" contrast items are not claimed as a manual audit.

**Manual (actually performed):**
- Keyboard: skip-link first (`رفتن به محتوای اصلی` → `#main`, Enter
  moves focus in); 34-stop Tab walk on ingestion page is logical
  (nav → staff links → logout → start → end → zone → submit) with a
  **visible `3px solid` outline at every stop**. ✓
- Touch targets: staff buttons 52–56 px at 320 ✓; public submit
  49–51 px ✓; **nav links 35 px at 320/390** → D-UI-2.
- Loading state announces via `aria-busy` + `role=status` ✓.
- Hover: computed style of first nav link unchanged on hover (INFO,
  cosmetic only). No `<dialog>` elements exist in templates (native
  confirms are server-side forms).

**Not performed (explicitly):** screen-reader pass (none available in
sandbox), Firefox/WebKit engines, real iOS Safari device (D-UI-1's
zoom is inferred from measured 12px computed font-size), instrumented
contrast measurement. Smoke/automated passes are **not** WCAG
certification.

## Security / UI Boundary

- Anonymous → login redirect on all 57 protected GETs ✓
- Permission matrix coherent (viewer=catalog-view only; owner lacks
  pricing/sources/clinical/products; reviewer lacks catalog) ✓
- Draft/unpublished data absent publicly (detail/API 404, search
  exclusion, F-03 trap exclusion, staged 9,999,999 never rendered) ✓
- No staff usernames on public pages (grep-verified; only synthetic
  `data-record` source ids, noted above) ✓
- Error bodies leak nothing (no tracebacks/SQL names in any swept or
  browsed response; Persian denial/error pages) ✓
- Health probes 404 by design when `DAROOBANK_HEALTH_PROBES_ENABLED`
  is unset (`settings.py:13`, opt-in fail-closed) — not a defect ✓

## Defects

| ID | Sev | URL / scope | Viewport | Finding | Blocks demo? |
|---|---|---|---|---|---|
| D-UI-1 (carried, re-measured) | Medium | `/`, `/search/`, staff manual filter | all (worst ≤390) | Text inputs compute to **12px** (staff filter at every width) → iOS Safari auto-zoom on focus. Expected ≥16px on coarse pointers. | No |
| D-UI-2 (carried, re-measured) | Low | global nav | 320/390 | Nav link height **35px** (< 44px guideline; passes WCAG 2.5.8 24px minimum). Expected min-height 44px on mobile. | No |

No Critical/High defects found. INFO observations (not defects):
silent CSV-cancel success (preview simply clears); no hover style
change on primary nav link; `data-record` source ids on public prices.

### Patch (separate, NOT applied)

`UI_PATCH_691b965.diff` — append-only CSS overrides in `site.css`
(coarse-pointer 16px search input; ≤767px nav `min-height:44px`;
coarse-pointer 16px staff filter inputs in `staff.css`), addressing
D-UI-1/D-UI-2.

- SHA-256: `f5eaddfd14d2d18c9a303fedcf4045644a500718b0808c19953f92fd42dc3857`
- Verified with `git apply --check` against the exact candidate
  (exit 0); candidate tree remained clean afterwards.
- Reproduction for both defects: open `/` at 320px in Chromium,
  read `getComputedStyle(document.querySelector('input[name=q]')).fontSize`
  → `12px`; nav link `getBoundingClientRect().height` → `35`.

## Limitations

Chromium-only; no device lab or screen reader; contrast = axe
automated only; staff broad pages sampled at 2 widths (320/1280)
rather than all five; clinical content intentionally not exercised
beyond page loads; ~7-minute measured duration vs 120-minute target
(disclosed above — coverage completed, clock not padded).

## Appendix A — Route Table

| URL | Name | Anon | Allstaff | Reviewer | Owner | Viewer |
|---|---|---|---|---|---|---|
| `/health/live/` | `health_live` | 404 | 404 | 404 | 404 | 404 |
| `/health/ready/` | `health_ready` | 404 | 404 | 404 | 404 | 404 |
| `/` | `home` | 200 | 200 | 200 | 200 | 200 |
| `/search/` | `search` | 200 | 200 | 200 | 200 | 200 |
| `/api/v1/search/` | `search_api` | 200 | 200 | 200 | 200 | 200 |
| `/api/v1/openapi.json` | `openapi_document` | 200 | 200 | 200 | 200 | 200 |
| `/products/<int:pk>/` | `presentation_detail` | 200 | 200 | 200 | 200 | 200 |
| `/api/v1/products/<int:pk>/` | `presentation_api` | 200 | 200 | 200 | 200 | 200 |
| `/clinical/<int:pk>/` | `clinical_monograph_detail` | 404 | 404 | 404 | 404 | 404 |
| `/api/v1/clinical/` | `clinical_search_api` | 200 | 200 | 200 | 200 | 200 |
| `/api/v1/clinical/<int:pk>/` | `clinical_monograph_api` | 404 | 404 | 404 | 404 | 404 |
| `/prices/` | `prices` | 200 | 200 | 200 | 200 | 200 |
| `/about/` | `about` | 200 | 200 | 200 | 200 | 200 |
| `/staff/` | `staff_workspace` | 302 | 200 | 200 | 200 | 200 |
| `/staff/login/` | `staff_login` | 200 | 200 | 200 | 200 | 200 |
| `/staff/logout/` | `staff_logout` | 405 | 405 | 405 | 405 | 405 |
| `/staff/operations/window/` | `staff_ingestion_window` | 302 | 200 | 200 | 403 | 403 |
| `/staff/operations/imports/` | `staff_import_receipts` | 302 | 200 | 200 | 403 | 403 |
| `/staff/operations/imports/<int:pk>/` | `staff_import_receipt_detail` | 302 | 200 | 200 | 403 | 403 |
| `/staff/operations/imports/<int:pk>/inspection/` | `staff_import_manifest_inspection` | 302 | 200 | 200 | 403 | 403 |
| `/staff/clinical/` | `staff_clinical_drafts` | 302 | 200 | 403 | 403 | 403 |
| `/staff/clinical/inspection/` | `staff_clinical_inspection` | 302 | 200 | 403 | 403 | 403 |
| `/staff/clinical/publications/` | `staff_clinical_publications` | 302 | 200 | 403 | 403 | 403 |
| `/staff/clinical/publications/<int:pk>/rereview/` | `staff_clinical_publication_rereview` | 302 | 405 | 405 | 405 | 405 |
| `/staff/clinical/publications/<int:pk>/withdraw/` | `staff_clinical_publication_withdraw` | 302 | 405 | 405 | 405 | 405 |
| `/staff/clinical/publications/<int:pk>/` | `staff_clinical_publication_detail` | 302 | 404 | 403 | 403 | 403 |
| `/staff/clinical/new/` | `staff_clinical_create` | 302 | 200 | 403 | 403 | 403 |
| `/staff/clinical/<int:pk>/lineage/` | `staff_clinical_lineage` | 302 | 404 | 403 | 403 | 403 |
| `/staff/clinical/<int:pk>/revise/` | `staff_clinical_revise` | 302 | 404 | 403 | 403 | 403 |
| `/staff/clinical/<int:pk>/references/new/` | `staff_clinical_reference_create` | 302 | 404 | 403 | 403 | 403 |
| `/staff/clinical/<int:pk>/reviews/inspection/` | `staff_clinical_review_inspection` | 302 | 404 | 403 | 403 | 403 |
| `/staff/clinical/<int:pk>/review/` | `staff_clinical_review` | 302 | 405 | 405 | 405 | 405 |
| `/staff/clinical/<int:pk>/publish/` | `staff_clinical_publish` | 302 | 405 | 405 | 405 | 405 |
| `/staff/clinical/<int:pk>/` | `staff_clinical_detail` | 302 | 404 | 403 | 403 | 403 |
| `/staff/sources/` | `staff_sources` | 302 | 200 | 403 | 403 | 403 |
| `/staff/sources/dates/` | `staff_source_date_inspection` | 302 | 200 | 403 | 403 | 403 |
| `/staff/sources/new/` | `staff_source_create` | 302 | 200 | 403 | 403 | 403 |
| `/staff/sources/<int:pk>/reviews/inspection/` | `staff_source_review_inspection` | 302 | 404 | 403 | 403 | 403 |
| `/staff/sources/<int:pk>/review/` | `staff_source_review` | 302 | 405 | 405 | 405 | 405 |
| `/staff/sources/<int:pk>/` | `staff_source_detail` | 302 | 404 | 403 | 403 | 403 |
| `/staff/catalog/identity/` | `staff_identity_list` | 302 | 200 | 403 | 403 | 403 |
| `/staff/catalog/identity/new/<str:kind>/` | `staff_identity_create` | 302 | 200 | 403 | 403 | 403 |
| `/staff/catalog/identity/package/<int:pk>/revise/` | `staff_identity_revise` | 302 | 404 | 403 | 403 | 403 |
| `/staff/catalog/identity/package/<int:pk>/review/` | `staff_identity_review` | 302 | 405 | 405 | 405 | 405 |
| `/staff/catalog/identity/<str:kind>/<int:pk>/lineage/` | `staff_identity_lineage` | 302 | 404 | 403 | 403 | 403 |
| `/staff/catalog/identity/<str:kind>/<int:pk>/correction/` | `staff_identity_revise_component` | 302 | 404 | 403 | 403 | 403 |
| `/staff/catalog/identity/<str:kind>/<int:pk>/` | `staff_identity_detail` | 302 | 404 | 403 | 403 | 403 |
| `/staff/catalog/quality/` | `staff_catalog_quality` | 302 | 200 | 403 | 200 | 200 |
| `/staff/catalog/quality/<int:pk>/irc/` | `staff_catalog_quality_irc` | 302 | 200 | 403 | 200 | 200 |
| `/staff/catalog/manual/` | `staff_catalog_manual_list` | 302 | 200 | 403 | 200 | 200 |
| `/staff/catalog/manual/new/` | `staff_catalog_manual_create` | 302 | 200 | 403 | 200 | 403 |
| `/staff/catalog/manual/import/` | `staff_catalog_manual_import` | 302 | 200 | 403 | 200 | 403 |
| `/staff/catalog/manual/import/cancel/` | `staff_catalog_manual_import_cancel` | 302 | 405 | 405 | 405 | 405 |
| `/staff/catalog/manual/swap/` | `staff_catalog_manual_swap` | 302 | 200 | 403 | 200 | 403 |
| `/staff/catalog/manual/<int:pk>/edit/` | `staff_catalog_manual_edit` | 302 | 200 | 403 | 200 | 403 |
| `/staff/catalog/manual/<int:pk>/` | `staff_catalog_manual_detail` | 302 | 200 | 403 | 200 | 200 |
| `/staff/products/` | `staff_products` | 302 | 200 | 403 | 403 | 403 |
| `/staff/products/import/` | `staff_product_upload` | 302 | 200 | 403 | 403 | 403 |
| `/staff/products/import/sample/` | `staff_product_sample` | 302 | 200 | 403 | 403 | 403 |
| `/staff/products/<int:pk>/reviews/inspection/` | `staff_product_review_inspection` | 302 | 404 | 403 | 403 | 403 |
| `/staff/products/<int:pk>/review/` | `staff_product_review` | 302 | 405 | 405 | 405 | 405 |
| `/staff/products/<int:pk>/` | `staff_product_detail` | 302 | 404 | 403 | 403 | 403 |
| `/staff/prices/` | `staff_prices` | 302 | 200 | 200 | 403 | 403 |
| `/staff/prices/import/` | `staff_price_upload` | 302 | 200 | 403 | 403 | 403 |
| `/staff/prices/import/sample/` | `staff_price_sample` | 302 | 200 | 403 | 403 | 403 |
| `/staff/prices/<int:pk>/reviews/inspection/` | `staff_price_review_inspection` | 302 | 200 | 200 | 403 | 403 |
| `/staff/prices/<int:pk>/review/` | `staff_price_review` | 302 | 405 | 405 | 405 | 405 |
| `/staff/prices/<int:pk>/` | `staff_price_detail` | 302 | 200 | 200 | 403 | 403 |
| `/staff/prices/observations/` | `staff_price_observations` | 302 | 200 | 200 | 403 | 403 |
| `/staff/prices/observations/<int:pk>/` | `staff_price_observation_detail` | 302 | 200 | 200 | 403 | 403 |
| `/staff/prices/observations/<int:pk>/action/` | `staff_price_observation_action` | 302 | 405 | 405 | 405 | 405 |
| `/staff/prices/<int:pk>/promote/` | `staff_price_promote` | 302 | 405 | 405 | 405 | 405 |
| `/robots.txt` | `robots` | 200 | 200 | 200 | 200 | 200 |
| `/sitemap.xml` | `sitemap` | 200 | 200 | 200 | 200 | 200 |
