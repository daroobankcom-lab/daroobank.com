# AI-02 Stage-A-D — universal IRC integrity on the real Stage-A baseline

Date: 2026-12-28. Base: `3752aaeb` (tree `091e09b2`, the mission's Stage-A tree).
Series: patch `05` (verified `c4f08460…`) + patches `06`–`11` produced here. Patch `11`
carries the acknowledgement-evidence `PROTECT` change (`0015`) and the reconciliation of every
neighbouring pin, document and fixture with the tree the suite runs on; applying `05`–`11` to
`3752aaeb` reproduces that tree with 0 differing paths (`regressions/patch-series-replay.log`).
Environment: disposable PostgreSQL 16.2 cluster (`initdb`, `trust`, one superuser login),
Django 5.2.20, psycopg 3.3.11, 2 vCPU sandbox. Branch
`arena/dff1448a-daroobank-com`; `main` untouched; AI-01's branch and PR head untouched.

**This is not a production-readiness claim.** It is a statement of what was built,
what was measured, and what remains outside the mechanism.

> **Delivery note (2026-12-29).** This report describes the design. The *candidate* — the seven
> commits, the tree equality with the replay, and the verification runs made on it — is recorded in
> `AI02_STAGEA_CANDIDATE_REPORT.md`. Where the two differ, the candidate report is the later
> measurement.

## 1. What the stage set out to do, and what it found first

The mission was to complete universal IRC integrity on the *real* Stage-A tree rather
than on a rebuilt candidate. Two things had to be established before any code was
written:

* `3752aaeb` reproduces tree `091e09b2` exactly (`git cat-file -p 3752aaeb^{tree}`), and
  the baseline suite is green on the CI settings module: **2227 tests, OK, 10 skipped,
  1082 s** (`suites/baseline-stageA-full.log`).
* `ai02_universal_evidence/patches/05_irc_acknowledgement_registry.patch` hashes to
  `c4f08460…` and applies to that tree (`git apply --check`, exit 0). It was **not**
  rebuilt: patch `05` in this bundle is a byte copy of it.

Everything below continues from that state. The first suite run of this stage used the
default settings module and failed the repository's own synthetic-database preconditions
(DB name and `ENGINE` checks in `catalog/test_constraint_helpers.py` and the isolated-CLI
tests); that log is kept as `suites/baseline-stageA-default-settings-ABANDONED.log` and
is not used as evidence. The project's CI uses
`--settings=daroobank.synthetic_test_settings`, and both measured runs do too.

## 2. The five gaps, closed

### N-1 — a blank or stale projection could survive bulk and raw writes

The Stage-A guard (`0011`) refused an *empty* projection when the IRC carried a letter or
digit, but a **stale** non-empty projection was written as sent, and nothing derived one
for `bulk_create`, `QuerySet.update`, `COPY` or a migration.

Fix (patch `06`, migration `0012`): a SQL twin of `normalize_search`,
`catalog_irc_normalize(text)`, generated from the same tables the Python function uses,
plus a `BEFORE INSERT` / `BEFORE UPDATE OF irc, irc_normalized` trigger that *derives*
`irc_normalized` on both IRC-bearing tables. The registry trigger was rebuilt without a
column list (`AFTER INSERT OR UPDATE`) because `UPDATE ... SET irc` alone never fired the
old `AFTER UPDATE OF irc_normalized` trigger — a second, quieter staleness hole.

Evidence:

* **Normalizer equivalence.** Sweep over **1 112 063 codepoints**: **0 mismatches**,
  **62 undecidable**. The undecidable range is deliberate: PostgreSQL 16 normalises NFKC
  with Unicode **15.0** while CPython 3.11 uses **14.0**, and exactly U+1E030–U+1E06D
  gained compatibility decompositions in 15.0. The SQL function places private-use
  sentinels (U+E100–U+E13D) with `translate` before `normalize()` and restores them
  after, so the two implementations agree exactly; input that *contains* a sentinel
  returns `NULL` and the writer must supply the projection (fail closed). 91 corpus
  strings (Persian/Arabic forms, diacritics, tatweel, ZWNJ/ZWJ, Arabic-Indic and Persian
  digits, `ﬁ`, `ß`, NBSP, stored values) also match exactly (`probes/normalize-equivalence.json`).
* **Write-path probe** (`harness/n1_projection_probe.py`, **13/13**): raw insert with a
  blank projection, raw insert with a stale projection, `bulk_create` with a stale
  projection, `UPDATE ... SET irc` only (projection *and* registry move), package-draft
  insert, tatweel-only input (normalises to empty), Persian digits, NFKC expansion, and
  the undecidable range refusing a blank projection (`probes/n1-projection.json`).

### N-2 — the repair path and the legacy data

Two distinct problems were found by reading rather than by running:

1. **Legacy rows were never brought onto the projection.** `0011` registered the rows
   whose *stored* projection was non-empty; `0012` derives on write. Neither touched an
   existing row. A database imported by a bulk loader therefore kept blank projections —
   rows that claim nothing, are invisible to duplicate detection, and would be "repaired"
   one at a time from a management command.
2. **The repair tool wrote a column the database now owns.** `apply_projection` rewrote
   `irc_normalized`; with the derived projection the trigger overrules that value, so the
   tool would have reported `repaired` for a write that did not take effect, and a
   registry refusal surfaced as a translated "stale request".

Fix (patch `08`, migration `0014`; patch `09` for the tool):

* a set-based backfill that derives every decidable projection that fits the column and
  runs under the acknowledgement protocol, so a group of legacy rows sharing a code
  cannot abort the migration. Each admitted duplicate gets one evidence row with the
  token `migration:legacy-projection-backfill`. Re-running matches nothing
  (`IS DISTINCT FROM`), measured in `LegacyBackfillTests`.
* the tool now writes `search_text` only. A row whose *identity* projection is stale is
  reported as `projection_backfill_required` (a data repair, not a synthetic one), and a
  registry refusal becomes `ProjectionRepairConflict` — a defined application result with
  no partial revision, no partial evidence, and no driver error escaping.
* `0014` also restates `0011`'s bare `RAISE` on evidence UPDATE as a **named** `23514`
  and adds the missing DELETE guard, so "append-only" is true for both operations.

### N-3 — the synonym bound, at three layers

`term_normalized` is `varchar(200)` and NFKC expands: 12 × U+FDFA is 12 characters in
and **216** out. Stage-A's model `save()` raised a `ValidationError`, which `bulk_create`
skips entirely and which a raw writer never sees (it got a bare `DataError`).

Fix (patch `07`, migration `0013`; part of patch `09` for the service):

* `PresentationSynonym.clean()` states the rule, `save()` re-checks it, so `full_clean()`
  and the ORM path agree;
* a `BEFORE INSERT`/`UPDATE` trigger derives the projection with the same normalizer and
  raises `catalog_synonym_normalized_length` (a named `23514`) *before* the assignment —
  the column is `varchar(200)`, so checking after would be a truncation error;
* the manual-entry service checks the same bound before `bulk_create` and translates both
  refusals into `ManualEntryError`.

Probe `harness/n3_synonym_probe.py`: **26/26** over the exact boundary (200 accepted,
201 refused), the ligature expansion (11 × U+FDFA = 198 accepted, 12 = 216 refused),
`ﬁ` × 100 = 200 accepted and × 101 = 202 refused, each at four layers
(`save`, `full_clean`, raw `INSERT`, `bulk_create`).

### N-4 — a legitimate acknowledged swap

Exchanging two codes is the one legitimate write whose target identity is already held.
Implemented as `catalog.manual_entry.swap_irc` (patch `09`): permission and actor
re-check, both rows locked in **primary-key order**, reason required, the exchange runs
under an acknowledgement whose reason names both records, both revisions are recorded,
and the claims are then **reset to unacknowledged** so the partial unique index protects
both codes again. Leaving the token in place would have exempted two rows from the guard
for ever; `SwapTests.test_the_invariant_is_restored_for_the_next_writer` measures that
the next unacknowledged duplicate of either code is refused.

### N-5 — the constraint is inspected, not hidden

See `AI02_STAGEA_SCHEMA_INSPECTION_POLICY.md`. In short: `expected_partial_unique_indexes`
and `missing_partial_unique_indexes` verify the registry's partial unique index by name,
table, columns, uniqueness, validity and partiality; `unsupported_unique_constraints`
returns to **0**; and both the baseline and Stage-A-D databases report
`no_selected_issues` (Stage-A: 63 unique keys; D: 66 plus **1** verified partial index).

## 3. Identity packages (W14/W15)

A package revision deliberately repeats its parent's IRC, so a uniqueness rule there
would invalidate revision history — forbidden by the mission and by the domain. What was
missing was visibility: migration `0013` adds `catalog_identitypackage_irc_census`
(drafts per normalised code, distinct asserting editors, revision links, first/last
assertion) and `0012` derives the drafts' projection. `PackageRevisionIrcTests` measures
a parent and a revision child sharing one code, the census reporting `(2, 1, 1)`, and a
raw draft update being re-derived.

A package-level acknowledgement registry is **not** implemented; it is a documented
deferral (`AI02_STAGEA_OWNER_DECISIONS.md` S-3).

## 4. Acknowledgement security and the residual trust boundary

Full treatment in `AI02_STAGEA_ACK_PROTOCOL.md`. The measured statements:

* `daroobank.irc_ack` is a transaction-local **convention**, settable by any session that
  can run SQL; the trigger copies the literal into the evidence row, so a hand-written
  acknowledgement is *visible*, not prevented (`test_a_hand_written_setting_is_a_documented_bypass`).
* evidence `actor` is `session_user`, not the Django account; the application half of the
  trail is the `PresentationRevision` row written in the same transaction, correlated by
  `(presentation, txid)`.
* `COPY` fires the row triggers: a duplicated `COPY` is refused, and a `COPY` that sends
  a wrong projection is corrected (`CopyAndBulkBypassTests`).
* `SET session_replication_role = replica` disables **both** the guard and the
  derivation — one setting, measured, documented, not claimed away. The same for
  `TRUNCATE ... CASCADE` by the table owner (it removes the history with the rows) and
  for disabling triggers durably.
* a rolled-back acknowledgement leaves **no** evidence; the setting never leaks into the
  next statement of the same connection.
* an acknowledged duplicate cannot be deleted while its evidence exists (documented
  consequence S-2).

## 5. Migration and restore drills

* **Migration drill** (`harness/migration_drill.sh`, `migrations/`): head → `0013` →
  `0012` → `0011` → `0010` → `0009` one step at a time, then back to head, all exit 0,
  and the inspector reports `no_selected_issues` with 1/0 partial indexes afterwards.
  This drill caught a real defect: `0014`'s reverse dropped a function that `0011`'s
  trigger still depended on.
* **Restore drill** (`harness/restore_drill.sh`, `restore/`): a database holding an
  acknowledged duplicate is dumped, restored plainly and through an AES-256-CBC encrypted
  round trip (byte-identical), and both restores keep the md5 of `catalog_ircholder` and
  `catalog_ircacknowledgement` identical to the source; after restore the guard still
  refuses a duplicate.
* Two operational findings from the drills: the acknowledgement only survives inside an
  explicit transaction (autocommit ends the implicit transaction before the `INSERT`), and
  fixtures or scripts that clear evidence must start from a fresh database because the
  evidence table refuses `DELETE`.

## 6. Test reconciliation

| Suite | Stage-A baseline | Stage-A-D |
|---|---|---|
| full suite (`daroobank.synthetic_test_settings`), first run | **2227 tests, OK**, 10 skipped, 1082 s | **2255 tests, 66 failures, 12 errors**, 10 skipped, 1226 s — `suites/stageA-D-full.log` |
| full suite, final run | (as above) | **2255 tests, OK**, 10 skipped, 1265 s — `suites/stageA-E-green.log` |
| `catalog` app | (part of the above) | **481 tests, OK**, 1 skipped, 256 s |
| `catalog.test_irc_stage_a_guards` (new) | — | **28 tests, OK** |
| `catalog.test_manual_entry` | (baseline green) | **46 tests, OK** |
| probes | — | normalizer 0/1 112 063 mismatches, N-1 13/13, N-3 26/26 |
| `race_and_latency_probe.py` | Stage-A + patch `05`: create 2.29 ms median / 3.52 ms p95, IRC update 0.50 / 0.68 ms, 16-thread race **1 created, 15 refused** ×3 trials | Stage-A-D: create 2.98 / 3.87 ms, IRC update 0.93 / 1.28 ms, race **1 created, 15 refused** ×3, 16 concurrent acknowledgements → 16 evidence rows, 0 refused — `probes/race-latency-*.json` |

`AI02_STAGEA_TEST_MATRIX.md` classifies every failure that appeared while reconciling
(12 fixture-caused duplicates, 5 damaged-row fixtures, 52 count pins, 14 premise changes):
fixture-caused by the new invariant (repaired with explicit acknowledgement semantics,
never by weakening the guard), test-premise-caused (a state that can no longer exist),
defects in the new migrations (fixed), and environmental (the settings module). No
failure is listed as resolved without the suite that contains it being re-run.

## 7. What this stage does **not** claim

* Not production readiness, not a clinical, legal, source-rights or accessibility review.
* Not protection against a database superuser or owner (`ACK_PROTOCOL` §5).
* Not a complete inventory of every possible writer: it is the inventory of the paths in
  this repository (W01–W17), each with the measured verdict.
* Not performance work: the concurrency and latency figures in
  `AI02_STAGEA_PERFORMANCE.md` are a two-core sandbox measurement, useful for comparison
  between Stage-A and Stage-A-D and for nothing else.
* Not a change to `main`, to AI-01's branch, or to any owner policy.
