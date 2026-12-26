# AI-05 — Patch-5 Reconstruction Manifest

Session: 2026-12-25 continuation (start 21:04:43Z). All payloads re-extracted
from PR #39 comments 8035856555/8048389170 and SHA-256 verified this session.

## Payloads (5/5 verified)

| # | SHA-256 | Base | Result |
|---|---|---|---|
| P1 | `caefa9aa667a6554b61a5c18781c85750a7a400ac68fac8db135a6a985a5d210` | PR #39 `1ec73b9eeaa9f3419a63893dde347e6cac411b5d` | tree `03c137271f5dcfc3e2f5da5fb87e0ab4d00709b6` **[reproduced]** |
| P3 | `4fdbfd8c6606f805f7c4af190bbfedce651f559b7055bb5bcbcd4400d56229ca` | after P1 | tree `70d37a01a5953146eae5fd0cc98aa9cba78fd1df` **[reproduced]** |
| P2 | `c83f51cd4d71d899eff1bc6c640d7eb5ea54e7581a3c371beebe672b10db2a8e` | integration `504e72ee9be77dff80b08ed49a4135af9f533210` during merge | settles 18 files of 39 conflicts |
| P4 | `1462216a03f78800e5df0719efc97df7de95fefbf578c6133aa95e726091782a` | integration after P2+P3(restricted) | tree `96016dd304fc30d97648b49d92376b8ea203ef69` with ours-side of remaining 24 **[reproduced]** |
| P5 | `05e51b21a2d74f31e73e409602739bc4ef4cbd38b28470151e2f41416a5f78ed` | `pricing/staff_views.py` after #36 merges | five `bad_request(request)` replacements (diff-verified this session) |

Obsolete, never applied: `60b7b7db…`, `6fde49a7…`, `0b4cf291…`.

## Patch 5 anatomy (diff-inspected)

One file. Removes `HttpResponseBadRequest` import; adds
`from daroobank.error_views import bad_request`; moves `CATEGORY_LABELS`/
`UNIT_LABELS` imports to `.models`; replaces **five** call sites
(`price_candidates`, `price_review`, `price_observations`,
`price_observation_action`, `price_promote`) with `bad_request(request)`
(HTTP 400 controlled Persian page; status preserved, no internal echo).
Prose "three calls" in 8035856555/8048389170 is stale — Patch 3 added two
more sites after that prose was written. Generated against integration tree
after #36 at `cbbd360…` (also reported applicable at `7ccb0d7…`); per
8048389170 §3 applied via `git checkout HEAD -- pricing/staff_views.py` +
`git apply`.

## Reconstruction attempts for the original full tree (`9d0c38e3…` abbrev., comment 8066927496)

Base = Tree B (`96016dd3…`) + #36 merge (19 conflicts) + staff_views reset +
P5 + CSRF file from #36; other 17 conflicts resolved per strategy:

| #36 base | ours | theirs | docs-theirs/tests-ours | docs-ours/tests-theirs |
|---|---|---|---|---|
| `cbbd360…` | `364a0161c4a0…` | `a4d2f9adc210…` | `2ce27bf6ed1d…` | `438d66b88cbe…` |
| `7ccb0d7…` | `c9df0652d206…` | `b63bd99483e3…` | `c9c662b0de87…` | `cfb185317599…` |
| `ecac453…` | `0b21f12cc36b…` | `8715406f33c6…` | `3e61a22833eb…` | `6b52bcb81e7f…` |

12 structured attempts this session (+4 prior session) — **none begins
`9d0c38e3`**. Prior session also showed: merging #36 *before* #39 makes
P2/P3/P4 contexts inapplicable. Conclusion: the original author resolved
the 19 conflicts with per-file manual edits (union merges) that are not
recorded in any comment; **exact reproduction is impossible from surviving
evidence**. The missing suffix must not be invented — AI-00 must recompute
the full tree from their actual merge and record it.

## Labelled reconstruction used for testing (R-C2)

Tree B + #36 `cbbd360…`, staff_views reset + P5, other conflicts ours-side,
`test_staff_csrf_gate.py` = integration inventory with #36's
unified-rejection expectation merged (see final audit §CSRF).
Tree `9e19743a364a5ef08a72e05981e0b140428f4f1e` — reproduced byte-identically
in two independent sessions (commits `a1903a18…` prior, `dfcaca04…` this
session; local only, never pushed). Full suite on this reconstruction:
2,298 tests / 133 failures / 10 skipped **[inherited log, re-verified
counts by manifest parse]**; focused subset 334 OK in prior session
**[inherited]**, CSRF+pricing determinism subset re-run OK this session
**[executed]**.
