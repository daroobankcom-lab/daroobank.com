# Patch Proposal — Stage-A UI Acceptance (NOT applied)

This proposal is kept outside the candidate tree
(`arena/81b003b2-daroobank-com` @ `7cb7d22…`) per the read-only
acceptance mandate. It addresses the two defects recorded in
`UI_FINAL_ACCEPTANCE_REPORT.md`. It is a recommendation for a future,
separately reviewed change — nothing here was applied to the candidate.

## D-UI-1 (Medium): input font-size below the iOS auto-zoom threshold

Measured: public search input **12 px** at 320/390/768/1280/1440
(13 px at ≥768 in the harness metrics for the nav context), staff
filter input **12 px** at all widths. iOS Safari auto-zooms on focus
for inputs under 16 px, which disorients mobile users on the primary
search field.

Suggested CSS (in the candidate's stylesheet, e.g. `site.css`):

```css
/* Prevent iOS Safari auto-zoom: text inputs at >=16px on coarse pointers */
input[type="search"],
input[type="text"],
input[type="url"],
textarea,
select {
  font-size: 16px;
}

@media (min-width: 768px) {
  input[type="search"],
  input[type="text"],
  input[type="url"],
  textarea,
  select {
    font-size: inherit; /* optional: restore desktop density only >=768px */
  }
}
```

Better: apply `font-size: max(16px, <design size>)` so desktop styling
is unchanged while small screens meet the threshold.

Suggested regression (extend the existing browser smoke/a11y suite):
assert computed `font-size >= 16px` for the public search input and the
staff list filter input at a 390 px viewport.

## D-UI-2 (Low): nav touch targets below 44 px on mobile

Measured: nav link height **35 px** at 320/390 px. Passes WCAG 2.5.8
(24 px minimum) but below the 44 px Apple/Google guideline.

Suggested CSS:

```css
@media (max-width: 767px) {
  .main-nav a {
    min-height: 44px;
    display: inline-flex;
    align-items: center;
  }
}
```

Apply the same `min-height: 44px` treatment to other primary mobile
controls (submit buttons already measure ~49 px — no change needed).

## Expected impact

- No template, view, or behaviour changes; pure CSS.
- No Persian text, layout, or overflow regressions expected (both
  changes only increase control size/font on small screens).
- Re-run the 256-assertion acceptance harness + axe at 320/390 after
  applying, in a separate branch/commit, before any production claim.
