# AI-05 — Patch 5 Recovery and Tree Reconstruction

## Original payload: RECOVERED and SHA-verified

Patch 5 was extracted from PR #39 comment 8048389170 (base64+xz block
`BEGIN-5`). SHA-256 = `05e51b21a2d74f31e73e409602739bc4ef4cbd38b28470151e2f41416a5f78ed`
— matches the authoritative manifest exactly. This is the original payload,
not a re-creation.

The prose in 8035856555/8048389170 says Patch 5 replaces "three"
`HttpResponseBadRequest` calls. **The diff itself contains five replacements**
— verified by inspection this session:

| # | Site | Before | After |
|---|---|---|---|
| 1 | `price_candidates` invalid filter | `HttpResponseBadRequest('Invalid filter.')` | `bad_request(request)` |
| 2 | `price_review` candidate vanished | `HttpResponseBadRequest('Candidate no longer exists.')` | `bad_request(request)` |
| 3 | `price_observations` invalid filter | `HttpResponseBadRequest('Invalid filter.')` | `bad_request(request)` |
| 4 | `price_observation_action` observation vanished | `HttpResponseBadRequest('Observation no longer exists.')` | `bad_request(request)` |
| 5 | `price_promote` candidate vanished | `HttpResponseBadRequest('Candidate no longer exists.')` | `bad_request(request)` |

Plus: remove `HttpResponseBadRequest` from the `django.http` import; add
`from daroobank.error_views import bad_request`; move `CATEGORY_LABELS`/
`UNIT_LABELS` to the `.models` import (deleting the local dicts). One file:
`pricing/staff_views.py`. The "three" in prose is stale (it predates Patch 3
adding two more call sites); **the verified diff governs**.

Behaviour check: `daroobank.error_views.bad_request` returns HTTP 400 with the
fixed Persian controlled page (`error_page.html`, no request/account/DB data
echoed). Status preserved (400); body changes from plain English strings to
the controlled page — a security improvement (no internal detail), consistent
with #36's error-view design. Verified at runtime: bogus-filter request returns
400 on Tree A (pre-P5 path) and Tree C pricing/csrf suites pass post-P5.

## Exact base on which Patch 5 was generated

Per 8048389170 §3: apply on the integration tree (Tree B `96016dd3…`) after
merging #36, via `git checkout HEAD -- pricing/staff_views.py` then
`git apply --index 5-with-pr36.patch`. Patch 5 was evidence-tested at #36
`cbbd3604054818b8e9dfe3f818548d85a4f7ee14` (ancestor of current #36 head
`7ccb0d7bc87eef31b5f146d388b170c52c8326f1`) and reported also applicable at
`7ccb0d7…`. This session confirmed Patch 5 applies cleanly on both bases.

## Full original tree `9d0c38e3…`: NOT reproduced (documented attempts)

The only record is the 8-char abbreviation in comment 8066927496. Attempts
this session (integration tree `96016dd3…` + #36 + Patch 5 on reset
`pricing/staff_views.py`, CSRF file from #36, remaining conflicts):

| # | #36 base | Other-conflict resolution | Resulting tree |
|---|---|---|---|
| 1 | `7ccb0d7…` | integration side (ours) | `c9df0652d206eb5d5ab3502ba756fcf73829773a` |
| 2 | `7ccb0d7…` | #36 side (theirs) | `b63bd99483e318b87e5620d84069cd832942784b` |
| 3 | `cbbd360…` | ours | `364a0161c4a0e687818fb8eccbf5981d3e4f4754` |
| 4 | `cbbd360…` | theirs | `a4d2f9adc210bbc6873f9e33ef160f7eb464164a` |
| 5 | `cbbd360…` merged before #39 | — | patches do not apply (contexts assume original order) — abandoned |

None begins `9d0c38e3`. The per-file resolution used for the original tree is
not recorded in the comments (test counts match: original and attempt 3 both
yield 2,298 tests when run — see final audit). **The missing SHA suffix was
not invented.** Whoever integrates #36+Pricing must recompute and record the
full tree from their actual merge.

## Labelled independent reconstruction (Tree C used for testing)

Reconstruction R-C1 = attempt 3 with one correction found by testing:
`daroobank/test_staff_csrf_gate.py` is **not** taken wholesale from #36
(its 48-route inventory breaks the integrated tree — 8 failures reproduced).
Instead: integration-side inventory + #36's rejection-behaviour expectation
merged into `test_the_rejection_depends_on_the_account_the_route_or_the_cookie`
→ renamed per #36 (`..._never_depends_on_..._or_the_cookie`), asserting equal
403 bodies with/without cookie plus the DEBUG-page difference control.
(8048389170's "keep #36's comment" refers to this behaviour change.)

- Commit: `a1903a188fbf6e8b965a6ac9788a099c684d62b4` (local only, not pushed)
- Tree: `9e19743a364a5ef08a72e05981e0b140428f4f1e`
- Verification: pricing + authorization matrix + write-route inventory +
  CSRF gate + publication + in-flight subsets = **334 tests OK**;
  full suite = 2,298 tests, 133 census failures (none pricing/csrf-behaviour).
- Exactly one `staff_price_observation_action`; no `HttpResponseBadRequest`
  left in `pricing/staff_views.py`; five `bad_request(request)` sites.

Patch 5 itself is therefore **verified as a payload and as an applied change**;
the original full integration tree remains **unreproduced** and is labelled
as such everywhere it is referenced.
