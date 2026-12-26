# AI-01 Extended Audit — IRC duplicate race: writer inventory, remedy comparison, disposable candidate

**Status: CONDITIONALLY READY for owner review. Not production-ready; no owner policy
decision is taken or implied by this document.**

| Item | Value |
|---|---|
| Date (UTC) | 2026-12-26 |
| Base commit (Candidate B + prior report) | `681958037b70198e90c969f973a8f476fd752a6b` |
| Candidate B code commit | `0d5be257…` (parents: Candidate A `3bf690bf…` = PR#35+PR#42 merge, hist `504e72e`) |
| Disposable candidate head (code+tests) | `fed290f0fca599a13f37411deda3d5c736504956` |
| Candidate tree | `b415c5e7d90c9c03bdc93a3bd36d0332fb604cdb` |
| Candidate commits | `5f7adf1` scoped IRC lock → `272bb97` + tuple-identity lock → `fed290f` drop invented test literal |
| Code patch (base..candidate) SHA-256 | `9bba6c8a6fe7adb8c21dd1603cdb29abb47daef6f641ffe2743b2e042ef9a31b` |
| AI-02 evidence commit | `79c91d059a8880331e64d683a531ae43a11e214f` (tree `afd1479195202aa342cc08d921b871468dfaa279`) |
| Live PR heads (fetched this mission) | #34 `03e37ed`, #35 `11149f7`, #40 `6dc171d`, #41 `93de190`, #42 `d66efef` (all OPEN) |
| Database | PostgreSQL 16.2 (pgserver), `track_commit_timestamp=on` |
| Django | 5.2.20 (`--require-hashes`) |

## 1. Executive summary

1. The IRC duplicate race reproduced on the exact Candidate B tree: with two
   independent DB sessions, concurrent creates/imports/edit-vs-create on the same
   normalized IRC produced **two rows and two revisions in 31/31 trials** for cases
   A (deterministic), B (natural), C/C2 (CSV), F (edit-vs-create); F2 30/31.
   Sequential control correctly refused. Distinct-identity control clean.
2. Every IRC writer was inventoried (§3). The race is the service layer's
   check-then-write pattern: the `blocking_duplicates` pre-check and the
   INSERT/UPDATE are not serialized. The only pre-existing lock was the
   per-staff-session CSV lock (double-click guard).
3. Two AI-02 findings about PR#35 were verified on the standalone PR#35 tree and
   **do not apply to Candidate B** (which includes PR#42): (1) an exact-IRC row can
   be hidden behind 50 name-substring matches → `blocking=0` (false negative);
   (2) normalized synonym length was unguarded (U+FB03×100 → 300 chars) → DB
   `DataError` at write. Candidate B and the disposable candidate pass both;
   regression tests lock this in (§8).
4. Four remedies were compared (§6); B+ was independently re-evaluated on the
   Candidate B tree: table-wide protection, but it **breaks the
   acknowledged-duplicate contract by design** (acknowledged second create →
   generic error, acknowledgement never recorded) and the catalog suite fails
   **431 run, failures=6, errors=15** (by-design fixture collisions), plus AI-02's
   patch collides with migration 0010 (two leaves) until repointed.
5. A disposable candidate (per-identity advisory locks on **both** blocking
   identities — normalized IRC and the sellable-package tuple — plus a
   `projection_repair` duplicate-claim guard) was built on Candidate B with **no
   schema or policy change**: harness 0 two-row trials on A/B/C/C2/F/F2 ×31,
   natural soak B×60 0/60 and deterministic A×200 0/200, blank-IRC quantification 0/31 (base 26–29/31),
   repair-vs-create ×31 0 two-row (base 29/31), ABBA batches 0 deadlocks/10,
   4-way import storm 0 bad/10, 180 s mixed fuzz 0 unexpected errors in
   16,721 ops, catalog suite **468 OK**. Acknowledged duplicates still work and
   are recorded before the write (§4–§5).
6. **Honest scope limit:** the candidate protects only service-layer paths that
   take the locks. Model `save()`, `bulk_create`, queryset `update()` and raw SQL
   bypass it (probe-verified ×31, identical on base and candidate). No service
   lock is database-wide protection. Complete protection that also preserves
   acknowledged duplicates requires a schema/policy decision (§7); the exact
   owner alternatives are stated in §9. Nothing here is merged.

## 2. Method

Disposable clones/worktrees only; `main`, PR branches and the shared integration
branch untouched. Two fresh PG16.2 clusters with `track_commit_timestamp=on`
(required by the barrier harness). Independent OS-thread DB sessions per trial.
Deterministic trials use a barrier released after trial setup (preemption by lock
wait is itself recorded); natural trials add no instrumentation. Baselines were
measured on the exact Candidate B tree before judging the candidate. Evidence:
append-only UTC worklog, logs, trials and probes (`SHA256SUMS.txt` manifest in the
evidence bundle; §11). Candidate commits are on a detached disposable HEAD,
published on a dedicated review branch (§11); no existing PR head was touched.

## 3. IRC writer inventory (Candidate B tree; repo-wide search)

| # | Writer | Path | Identity fields written | Duplicate pre-check | Lock on base |
|---|---|---|---|---|---|
| W1 | `create_presentation` | `catalog/manual_entry.py` | `irc`, `irc_normalized` via `_save_presentation`→`save()` | `blocking_duplicates` | none |
| W2 | `update_presentation` | `catalog/manual_entry.py` | same (+ synonym re-save `update_fields`) | `blocking_duplicates(exclude_pk)` under row lock | row lock only |
| W3 | CSV `import_rows` | `catalog/manual_entry.py` | via W1 per row | per-row check; skip reporting | none in service |
| W4 | CSV confirmation view | `catalog/views.py` → W3 | — | — | per-session advisory lock `daroobank.manual_csv_import:<session_key>` (double-click only) |
| W5 | `projection_repair.apply_projection` | `catalog/projection_repair.py` | derived fields incl. `irc_normalized` (queryset `.update()`) | **none** — signed digest + row lock only | row lock only |
| W6 | `ProductPresentation.save()` | `catalog/models.py` | full + partial paths; partial adds `search_text`,`irc_normalized` to `update_fields`, so `save(update_fields=['irc'])` writes identity | none | row lock inside partial save |
| W7 | `PresentationSynonym.objects.bulk_create` | `_replace_synonyms`, `manual_entry.py` | synonyms (identity-adjacent) | normalized-length guard in `validate_synonyms` (Candidate B) | none |
| W8 | Migration backfill 0010 | `catalog/migrations/0010_…` | `irc_normalized` | n/a (one-shot) | n/a |
| W9 | Identity packages (`catalog/identity.py`) | separate draft tables (`IdentityPackageDraft.irc`) | **different table**; shares projection code, creates no presentations | n/a | n/a — cannot take a presentation unique index |
| — | `pricing/importer.py` | reads only | — | — | — |
| — | `intake.py` | writes `ProductCandidate` only | — | — | — |

No raw-SQL catalog writes exist in non-test application code. The exploitable
surface today is W1/W2/W3/W5, plus any future direct-ORM writer following the
W6/W7 pattern. The candidate closes W1–W5; the W6/W7-style bypass is
probe-documented (§5). Blocking-duplicate identities (from `catalog/duplicates.py`):
exact normalized IRC, or exact normalized package tuple
`(name_fa, manufacturer, strength, dosage_form, package_description)` — the
tuple rule is the identity for blank-IRC rows.

## 4. Race evidence (before → after)

Harness: AI-02 `race_harness.py`, PostgreSQL 16.2, independent sessions.
"Two-row" = trials ending with two rows for the raced identity (the defect).
×31 each unless noted.

| Case | Base (Candidate B) | Candidate | Notes |
|---|---|---|---|
| A create, deterministic | 31/31 | **0/31** (31 one-row, 31 blocked, 31 barrier preemptions) | preemption = loser waited on lock before checking |
| B create, natural | 31/31 | **0/31** (+ soak ×60: 0/60) | |
| C import-vs-create | 31/31 | **0/31** | loser import skips the row |
| C2 import-vs-import | 31/31 | **0/31** | |
| D sequential control | blocked correctly | blocked correctly | |
| F update-vs-create | 31/31 | **0/31** | harness labels the loser's correct `DuplicateAcknowledgementRequired` as a generic error (29/31); verified in `trials.csv` — every trial ended with exactly 1 row |
| F2 update-vs-update | 30/31 | **0/31** (31 blocked) | |
| G distinct identities | clean | clean | no cross-identity blocking |
| Blank-IRC identical creates ×31 (custom probe) | 26/31 two-row | v1 (IRC key only): 29/31 → **v2 (+tuple key): 0/31** | the reason the tuple lock exists |
| Repair-vs-create ×31 (custom probe) | 29/31 two-row | **0/31** (a refusal in 31/31) | candidate repair guard + IRC lock |
| Model `save(update_fields=['irc'])` concurrent ×31 | 31/31 two-row | 31/31 two-row | **documented bypass, unchanged** |
| Update tuple-change vs blank create (same target tuple) ×31 | not probed on base | **both_ok=0/31, unacked dup=0/31** | candidate: new-tuple key taken before row lock; held-key variant times out as `ManualEntryError` |

Candidate robustness probes: ABBA opposite-order batches ×10 → 0 deadlocks/hangs,
exactly 1 row per identity; 4-thread × 4-row import storm ×10 → winner creates 4,
others skip 4, exactly 1 row per identity, 0 errors; batch lock-timeout →
`ManualEntryError` with zero rows written (atomic); 180 s mixed fuzz (create /
acknowledged create / import / update over IRC + blank-tuple identities, 6 threads):
7,960 ok, 8,761 correctly refused duplicates, **0 unexpected errors, 0 hangs**.
Post-hoc audit of the fuzz DB found 0 duplicate rows lacking a recorded
acknowledgement referencing a group peer — supportive only: on the base tree the
same audit also passes, because later acknowledged updates can retroactively
explain raced rows. A second, tuple-churn-heavy 300 s fuzz (updates constantly
changing name/strength tuple fields; 9,566 ok, 12,363 correctly refused, 1 mapped
`ManualEntryError` deadlock victim, 0 unmapped errors, no hangs) produces 3,865
audit-"unexplained" blank-tuple rows — demonstrated to be an **audit artifact**,
not a hole: a properly acknowledged row is flagged once the peer it acknowledged
has itself moved out of the group (constructive demo in `audit_demo.py`; the
auditor cannot distinguish this from a race). The distinguishing proof for the
churn case is deterministic: an update changing tuple A→B blocks on an externally
held B tuple key (`ManualEntryError`), and update-vs-blank-create racing to the
same target tuple ended `both_ok=0/31` with no unacknowledged duplicate
(`tuple_race_probe.py`). The audit is therefore only supportive in low-churn
(create-heavy) runs; the deterministic trials above are the proof.
Distinct-identity latency: 8×5 concurrent distinct creates 0.39 s vs 40 sequential
0.37 s, 0 errors (no serialization penalty observed); G control clean.

## 5. Bypass probes (base vs candidate)

Scratch DBs on both trees (`bypass_probes.py`, `extra_probes.py`, `edge_probes.py`,
`quantify.py`):

| Probe | Base | Candidate |
|---|---|---|
| Model `save(update_fields=['irc'])` sequential | **2 rows**, 0 extra revisions | **2 rows**, 0 extra revisions |
| `bulk_create` (no projection / explicit normalized) | 2 rows | 2 rows |
| Raw SQL INSERT ×2 | 2 rows | 2 rows |
| Queryset `.update(irc=…)` | 2 rows | 2 rows |
| Acknowledged duplicate (sequential) | 2 rows, ack recorded in revision `changes` | identical |
| Unacknowledged duplicate | refused | refused |
| Blank IRC concurrent (different tuples) | both succeed (correct) | both succeed (correct) |
| `projection_repair` sequential into a claimed IRC | **creates the duplicate** | **refused** (`ProjectionRepairError`) |

Conclusion: the candidate closes every *service* path including repair; direct
ORM/SQL writers remain able to bypass, exactly as they bypass the existing
duplicate pre-check. This residual surface is owner decision D2 (§9).

## 6. Remedy comparison (A / B / B+ / C / candidate)

| Criterion | A scoped advisory lock | B partial unique index | B+ index + graceful mapping | C global single-writer lock | **Disposable candidate (A-style, both identities + repair guard)** |
|---|---|---|---|---|---|
| Service paths W1–W3 | yes | yes | yes | yes | yes |
| Repair W5 | not in AI-02 patch | yes | yes | yes | **yes (guard added)** |
| Blank-IRC tuple identity | no (IRC key only) | yes (when normalized set) | yes | yes (global) | **yes (tuple key)** |
| Model save / bulk / raw SQL | no | yes (table-wide) | yes | no | no (documented) |
| Acknowledged duplicates preserved + recorded | yes | **no** | **no** (graceful error instead of ack) | yes | yes |
| Schema change / migration | none | new migration after 0010 + census (refuses dirty data) | same | none | none |
| Catalog suite impact | AI-02: green | AI-02: 424 run, 9F+24E | this mission on B tree: **431 run, 6F+15E** | AI-02: green | **468 OK (skipped=1)** incl. 15 new concurrency tests |
| Cross-identity blocking | none (hash collisions only) | none | none | all writes serialize (~1 s stall behind 120-row import, AI-02) | none observed |
| Deadlock risk | needs sorted batch order | index aborts map to error | same | single key: none | sorted keys, advisory-before-row everywhere; 0 observed in ABBA/storm/fuzz |
| Contention failure mode | wait → ack-required error | IntegrityError | mapped `ManualEntryError` | wait for whole writer | wait → ack-required; timeout → `ManualEntryError` (no 500) |

B+ independently re-verified this mission on the Candidate B tree (scratch
worktree, its 0009 dependency repointed to 0010 in scratch only after proving the
two-leaf collision): patch applies cleanly; harness A/B/C2/F2 ×31 → 0 two-row;
bulk explicit → `IntegrityError`; **acknowledged create → `ManualEntryError`,
rows stays 1, no acknowledgement recorded**; CSV batch → duplicate skipped, valid
row created. Any production use of B/B+ also needs a census first: pre-existing
duplicate `irc_normalized` groups block the index (AI-02 migration refuses them).

## 7. Can complete protection coexist with acknowledged duplicates?

**Not with a plain unique index.** Any unique constraint on `irc_normalized`
forbids the second row unconditionally; the acknowledgement flow's purpose is to
allow that second row after explicit owner action, recording the decision in the
revision. Table-wide enforcement that still allows *acknowledged* duplicates
needs the database to distinguish acknowledged writes (e.g. an acknowledgement
table written transactionally by the service and checked by a trigger, or a
session flag set only after the ack record). Both are schema/policy changes, and
neither stops a writer holding sufficient SQL privileges. Complete protection
therefore requires an explicit owner decision among:

* **D-A (service boundary — the candidate):** scoped locks + the discipline that
  all identity writes go through the service layer. No schema change; ack
  contract untouched; direct ORM/SQL remains trusted-code-only (§5 residuals).
* **D-B (table uniqueness — policy change):** partial unique index; retire
  acknowledged-duplicate creation or redefine it as an edit/merge workflow;
  census + remediation migration after 0010.
* **D-C (trigger/carve-out — schema change):** DB-level enforcement verifying a
  transactional acknowledgement record; preserves ack for cooperative writers at
  table level; largest design surface, needs its own audit.
* **D-D (single-writer):** one global lock instead of scoped keys; simpler
  ordering proof, serializes unrelated writes.

The candidate implements D-A and makes **no** claim of database-wide protection.

## 8. AI-02 findings verification (PR#35 standalone vs Candidate B vs candidate)

Reproduction (`findings_repro.py`, scratch DBs):

* **Finding 1 — exact IRC hidden by the 50-result bound.** PR#35: 55 earlier
  name-substring rows hide the exact row (pk 56): `blocking=0`, exact not found
  (**PR#35 fails**). 55 exact rows → 50 returned, all kind `irc` (the bound caps
  evidence count; acceptable). Candidate B and candidate: `blocking=1`, kind
  `irc`, exact found (**pass**). Regression tests added (exact-beyond-bound;
  >50 exact bound).
* **Finding 2 — normalized synonym length.** PR#35: U+FB03×100 (raw 100 →
  normalized 300) **accepted** by validation; end-to-end create →
  `DataError: value too long for type character varying(200)`, 0 rows.
  Candidate B and candidate: rejected as `ManualEntryError` before any write;
  U+FB00×80 (→160) accepted; U+FB03×67 (→201) rejected; ×66 (→198) accepted;
  raw ×201 and fullwidth ×250 rejected. Matrix encoded as tests. No model
  validation weakened; the guard checks the *normalized* length.

Root cause is in PR#35 (bounded combined query + removed length guard).
Candidate B already contains PR#42's fixes; this mission proves it on the exact
trees and locks it with regression tests instead of changing lookup code.

## 9. Unresolved owner decisions

1. **D1 — Duplicate policy:** keep owner-acknowledged duplicates (candidate/A/C)
   or move to table uniqueness (B/B+) and retire/redefine acknowledgement?
   B+ measurement: acknowledged create becomes a generic error and no ack is
   recorded — a silent feature retirement if adopted unknowingly.
2. **D2 — Enforcement boundary:** accept service-layer enforcement with
   trusted-code discipline (D-A), or require DB-level enforcement (D-B/D-C)
   knowing the schema + census cost? Under D-A, future direct-ORM identity
   writers must be code-reviewed into the locking protocol.
3. **D3 — Residue:** pre-existing duplicate `irc_normalized` / tuple groups in
   real data (if any) must be audited before any unique-index migration; this
   mission used scratch data only.
4. **D4 — Repair semantics:** the candidate refuses a repair that would claim an
   IRC already claimed by another row. Acceptable, or should repair gain an
   acknowledgement path?
5. **D5 — Tree-count pins:** adding `catalog/write_locks.py` +
   `catalog/test_irc_concurrency.py` moves repository counting pins, and the new
   import shifts one pinned line reference (`catalog/projection_repair.py:63`
   → `:64`). The delivery process must recount/update the plan pins (§10);
   deliberately not done in this disposable patch.
6. **D6 — Lock-timeout UX:** candidate maps lock-acquisition timeout/deadlock to
   `ManualEntryError`. Confirm vs retry/queue semantics.

## 10. Tests run / not run

| Suite | Tree | Result |
|---|---|---|
| Full suite (synthetic settings) | Candidate B `6819580` | Ran **2193**, **FAILED (failures=13, skipped=10)**, 0 errors. All 13 are document-count pins moved by the prior report file committed at `6819580` (+1 tracked file, +1 markdown, +5 retention lines, +1 owner-word document). **No code failures.** (The prior mission's 2193-OK run was on `0d5be25`, before that report file was added.) |
| Full suite | Candidate `5f7adf1` (v1) | Ran **2203**, FAILED (failures=31, skipped=10), 0 errors |
| Full suite | Candidate `fed290f` (v3, final) | Ran **2208**, **FAILED (failures=27, skipped=10)**, 0 errors = base 13 pins + 14 recount pins (diff-verified test-by-test; the 4 entropy failures from v1 are fixed) |
| `catalog` suite | Candidate v1 | 463 OK (skipped=1) |
| `catalog` suite | Candidate **v3 (final)** | **468 OK (skipped=1)**, exit 0 — incl. 15 new tests in `catalog/test_irc_concurrency.py` |
| `catalog` suite | B+ scratch on B tree | 431 run, failures=6, errors=15 (by-design fixture collisions incl. the ack test erroring) |
| Focused manual/import/identity/repair sets | Candidate | green (68 + 48 tests across the sets; one bounded-fetch helper relaxed to allow ≤1 bounded `irc`-only preload — it still asserts no `search_text` transfer) |
| New concurrency tests ×3 consecutive runs | Candidate | 15/15 OK each run (flake check) |
| Race harness ×31 (A,B,C,C2,D,F,F2,G) | Base B / Candidate v1 / Candidate v2 | §4 (v2 re-run after tuple-lock extension: still 0 two-row everywhere) |
| Natural soak B×60, A/B×100, deterministic A×200; ABBA ×10; import storm ×10; fuzz 4 s + 180 s + 300 s tuple-churn; quantify ×31 probes; tuple-race/audit-mechanism probes | Candidate (+ base contrasts) | §4–§5 |
| Findings repro | PR#35 / B / Candidate v1+v2 | §8 |
| Migrations | Candidate | fresh migrate OK; `makemigrations --check` exit 0; rollback/re-forward 0010↔0009 OK; `inspect_postgresql_schema` 0 mismatches (40 tables, 376 cols) |
| `pip-audit --strict`; `tools.verify_runtime_lock` | Candidate v2 | both exit 0 |
| Browser / docker-compose suites | — | **not run** (no Chromium/docker in sandbox; unchanged from prior mission) |

**Failure-diff analysis (full suites).** Base `6819580`: 13 failures, all
document-count pins from the prior report file (quantified above). Candidate v1:
31 failures = the same 13 (identical test names, same deltas) + 18 new, of which:
4 were caused by a SECRET_KEY literal my new test file introduced into the
secrets-plan entropy corpus (fixed in `fed290f`; EntropyTests re-verified green,
5 OK); the remaining 14 are repository counting pins moved by the two new files
(module/test-module populations +1/+2 as applicable: write_locks.py is a new
non-test module, test_irc_concurrency.py a new test module) plus the one pinned
line reference shifted by the new import in `projection_repair.py`
(`:63` → `:64`). No catalog/application-code test failed on the candidate in any
run. **Final v3 diff (verified):** 27 failures = the identical 13 base pins (same test
names, same deltas — none disappeared, none changed) + 14 recount pins, and zero
new failures vs v1 other than those fixed by `fed290f`. The 14 recount failures are
all population/line pins: module population 128≠127, non-document population
505≠503, test-module count 254≠253, code population 252≠251 and 209≠208, timeout
inventory 128≠127, document/module pin suites (×2), and the single line reference
`catalog/projection_repair.py:63`→`:64` shifted by the added import. All other
2,181 tests passed.

## 11. Reproduction & artifacts

Environment: Python 3.11 venv (`--require-hashes`, Django 5.2.20), pgserver
PostgreSQL 16.2, two clusters (`track_commit_timestamp=on`), synthetic test
settings. Replay: clone base `6819580`, apply `candidate.patch`
(SHA-256 in the header table), migrate, run `catalog.test_irc_concurrency`, the
AI-02 harness, and the probe scripts. Published on dedicated review branch
`arena/ai01-ext-irc-review` (candidate commits + this report); the patch file and
full evidence bundle (worklog, logs, trials, probes, `SHA256SUMS.txt`) accompany
this report. Append-only UTC worklog records measured active time; no idle time
is counted.

## 12. Verdict

The candidate is **ready for owner review as a disposable patch**: service-layer
scoped locking over both blocking identities (IRC + package tuple), repair
duplicate-claim guard, acknowledgement contract preserved and recorded, no
schema or policy change, race evidence 0/31 across all service paths including
blank-IRC and repair. It is **not** production-ready and must not be merged
without decisions D1–D6. Database-wide protection with acknowledged duplicates
preserved is impossible under a plain unique index (§7); the owner must choose
the enforcement boundary explicitly. Direct model/bulk/SQL writes bypass the
candidate by design and are documented, not hidden.
