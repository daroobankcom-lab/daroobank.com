# AI-02 — final audit: duplicate normalized IRC identities under concurrency

Audit of `catalog.ProductPresentation.irc_normalized` in PR #40 / #41 / #42, with
the PR #34 runtime pin applied, for the Stage-A local-review decision.
Everything below was executed in this session against PostgreSQL 16.2 with
`track_commit_timestamp = on`. Evidence: `ai02_evidence/`.

**Scope statement.** This report answers one question — can two concurrent
staff writes store the same normalized IRC without either writer noticing? — and
it separates that from "the catalog tests pass". It says nothing about clinical
content, pricing, publication policy or production readiness, and it does not
certify Stage-A.

---

## 1. Answer in one paragraph

Yes. On the unmodified PR #42 tree, two independent PostgreSQL sessions that
write the same IRC both commit and the table ends with two rows sharing one
`irc_normalized` value. The window is open on every manual write path — create,
edit, CSV import, projection repair — and, below the service layer, on the
model's own `save()` at least as widely: the only lock in the code base
(`catalog/manual_views.py`) is scoped to the *staff session key*, so it cannot
serialize two operators, which is exactly the case that matters. A second
PostgreSQL session wins the race simply by running its `SELECT` after the peer's
and its `INSERT` before the peer's commit; no Python-level ordering changes
that. Four proposals were built and measured on disposable trees: a scoped
advisory lock and a global single-writer lock remove the race on every service
path with no schema change and no measurable cost on unrelated writers (the
global one costs a head-of-line stall), while a partial unique index removes it
on *every* path including bulk and ORM writes at the price of forbidding
duplicates that the product currently lets an owner acknowledge; the fourth
proposal keeps the index and restores the product's own error surface via a
savepoint mapping. **No remedy is applied to any branch, worktree head or PR.**
The owner decides (comparison §8); meanwhile §8 states the single-writer
restriction that is safe to use as-is.

---

## 2. Question and method

The question is not "are the tests green". It is: *given the documented
duplicate-acknowledgement workflow, can two genuinely independent database
sessions produce a state the workflow says is impossible without the
acknowledgement being recorded?* A service can be fully correct in one session
and still be wrong under two.

Method, per the mission mandate:

* two OS threads, each with its **own** PostgreSQL connection, its own
  transaction and its own snapshot (verified per trial by capturing
  `pg_backend_pid()`, `txid_current()`, `txid_current_snapshot()` and
  `current_setting('transaction_isolation')`);
* commit order taken from PostgreSQL — `xmin` plus
  `pg_xact_commit_timestamp(xmin)` — never from a Python timestamp;
* the SQL that executed inside the duplicate-check window captured in
  `sql.json`;
* lock state captured with `pg_locks` (advisory, tuple and transaction locks,
  granted or not) inside each session's transaction;
* controls that must **not** reproduce: sequential writes (case D) and two
  sessions writing different IRCs (case G).

`/tmp/ai02x/base` is PR #42 head `d66efef` plus the complete PR #34 patch
(`git apply -3`, 10 files, no merge commit), Django 5.2.20 from the hash-pinned
`requirements.txt`. PR heads were never modified: PR #42 `d66efef`, PR #41
`93de190`, PR #40 `6dc171d`, PR #35 `11149f7`, PR #34 `03e37ed`, `main`
`ba774e8`.

### Cases

| case | shape | forces |
| --- | --- | --- |
| A | both sessions pass the duplicate pre-check before either writes | deterministic window |
| B | two threads released together, no patching of the service | natural race |
| C | two sessions call `import_rows` for the same CSV row (barrier inside the check) | CSV path |
| C2 | same as C **without** any patching | natural CSV race |
| D | sequential control | must not reproduce |
| F | an edit moves an existing row onto an IRC while a create inserts it (barrier inside the check) | edit path |
| F2 | same as F **without** any patching | natural edit-vs-create race |
| G | two sessions create *different* IRCs | control, must not collide |

`D` (sequential) is in the earlier baseline artefacts; the current
`trials/base-race/` run covers A, B, C, C2, F, F2, G at 60 trials each.

A separate 60-trial soak of the scoped-lock tree (`trials/lock-soak/`) covers
A, B and C2 again at twice the sample: 180 trials, **0 trials with two rows**,
one row each time.

---

## 3. Reproduction on the unmodified tree — 60 trials per case

`trials/base-race/summary.json`, database `race_b`:

| case | trials with two rows sharing the IRC | notes |
| --- | --- | --- |
| A | **60 / 60** | both sessions commit, distinct xids |
| B | **59 / 60** | one trial lost the window and was refused |
| C | **60 / 60** | `import_rows` created a row in both sessions |
| C2 | **60 / 60** | no harness patching at all |
| F | **60 / 60** | edit-vs-create |
| F2 | **58 / 60** | no harness patching at all |
| G | 0 / 60 | control: different IRCs never collide |
| D | 0 / 1 (sequential) | control: refused with `DuplicateAcknowledgementRequired` |

Two details that matter for the Stage-A question:

1. **C2 and F2 need no interleaving patch.** They are ordinary concurrent
   requests. The race is a property of the code, not of the harness.
2. Both committed sessions run at **read committed** with **distinct xids** and
   no lock of any kind on the identity: across all 714 two-row baseline sessions
   the captured `pg_locks` snapshot contains only `relation` and
   `transactionid` entries — **zero advisory locks** — and the decisive fact is
   simply that both sessions passed the check and both committed. (The snapshot
   is taken when each transaction opens, so it cannot show a lock taken later
   inside the call; that is what `barrier_preempted` measures on the remedy
   trees instead: 30/30 and 60/60 in case A, 0 in every baseline trial.)

**Independently reproduced on a third cluster.** A second, freshly
`initdb`-initialised cluster (port 55452, separate socket, separate data
directory) gives the same answer: baseline A 20/20, C2 20/20, F2 20/20 with two
rows; the scoped-lock tree 0/20 on the same three cases
(`trials/clusterC/`). The result is a property of the code, not of one database
installation.

Captured window (A, abbreviated from `sql.json`):

```
-- session 1 and session 2, both after BEGIN
SELECT ... FROM "catalog_productpresentation" WHERE "irc_normalized" = 'race-irc-1' ... LIMIT 50;  -- duplicate pre-check, sees nothing
INSERT INTO "catalog_productpresentation" (...) VALUES (...);                                       -- both commit
```

Final rows include the pair of commit timestamps returned by PostgreSQL, e.g.
`xmin 2885 → 01:01:56.592565`, `xmin 2888 → 01:01:56.611912` — a 19 ms window
between two successful commits that both wrote the same projection value.

---

## 4. Every writer, and the lock each one takes

The question "does every writer use the same locking protocol" was answered by
reading every write path and then testing each one.

| writer | file | protection taken | duplicate check | reproduces? |
| --- | --- | --- | --- | --- |
| manual create | `catalog/manual_entry.py:152` | none | `blocking_duplicates()` then `INSERT` | **A, B: 60/60, 59/60** |
| manual edit | `manual_entry.py:180` | `select_for_update()` on **the edited row** | `blocking_duplicates(exclude_pk=...)` | **F, F2: 60/60, 58/60** |
| CSV import row | `manual_entry.py:217` (`import_rows`) | none per row | pre-check + a re-check inside `create_presentation` | **C, C2: 60/60** |
| CSV confirm view | `manual_views.py:140` | `pg_advisory_xact_lock(hashtext('daroobank.manual_csv_import:' || session_key))` | same pre-check | see below |
| projection repair | `projection_repair.py:128` | `select_for_update()` on the row, no duplicate check at all | none | **H: duplicate created** |
| update vs update | `manual_entry.py:180` ×2 | row lock each, on *different* rows | excludes only its own pk | **I: duplicate created** |
| model-level partial save | `catalog/models.py:71` `save(update_fields=['irc'])` | `select_for_update()` on the row being saved | **none** — and no `PresentationRevision` row | **J: 5/5 duplicates, `revision_rows = 0`** |

### 4.1 The one lock in the code base is scoped to a session key

`manual_views.py` serializes CSV confirmations per **staff session**, not per
IRC:

```python
IMPORT_CONFIRM_LOCK_SCOPE = 'daroobank.manual_csv_import:'
IMPORT_CONFIRM_LOCK = 'SELECT pg_advisory_xact_lock(hashtext(%s))'
...
cursor.execute(IMPORT_CONFIRM_LOCK, [IMPORT_CONFIRM_LOCK_SCOPE + (request.session.session_key or '')])
```

Probe `E1`/`E2` (`probes/path_probes.json`) takes that exact statement before
running the import:

| probe | keys | result |
| --- | --- | --- |
| E1 | same session key twice | 1 created, 1 skipped, **1 row** — the double-submit case it was written for works |
| E2 | two different session keys | **2 created, 2 rows**, both committed in 22 ms |

So the lock is correct for its stated purpose (a double-clicked confirm button)
and irrelevant to the actual multi-user exposure. This is the single most
misleading artefact in the PR: a reviewer who greps for `advisory` finds a lock
and can reasonably conclude the CSV path is protected.

### 4.2 The pre-check inside `create_presentation` cannot close the window

`import_rows` calls `blocking_duplicates()` and then calls
`create_presentation()`, which calls `blocking_duplicates()` again and whose
comment says it catches "an exact duplicate committed between this row's
pre-check and its write". Under read committed the re-check still cannot see an
uncommitted peer insert, so the `except DuplicateAcknowledgementRequired`
branch never fires in the true race — cases C and C2 show two created rows, not
one created and one skipped. A re-check is not a lock.

### 4.3 Projection repair can *create* the duplicate it exists to prevent

`projection_repair.apply_projection()` re-derives `search_text` and
`irc_normalized` under a row lock, performs **no** duplicate check, and is
reachable whenever `DAROOBANK_DEBUG` is on, which is how local review and the
test suite are run here (this sandbox, and the commands in the evidence
README). Probe H:

| step | state |
| --- | --- |
| row 624 with `irc = 'RACE-IRC-1'` | 1 row with normalized `race-irc-1` |
| row 625, stale projection (`irc` already `RACE-IRC-1`, `irc_normalized = ''`) | preview → `needs_repair` on `search_text`, `irc_normalized` |
| `apply_projection(...)` | `status: repaired`, **2 rows** share `race-irc-1` (xmin 2885, 2888) |

A dev-only tool, but it is the tool a reviewer would reach for after seeing a
stale projection, and using it can turn a clean table into a duplicate one.

### 4.4 A model-level save is a fifth path, and it leaves no audit trail

`ProductPresentation.save()` is itself a writer: with `update_fields=['irc']` it
recomputes `irc_normalized` and `search_text` under a `select_for_update()` on
the row being saved, and `full_clean()` validates field shape, not uniqueness.
Probe J (`probes/model-*.json`) moves **two different rows** onto the same IRC
through that API, in two sessions:

| tree | trials with two rows | revision rows written |
| --- | --- | --- |
| base | **5 / 5** | **0** |
| scoped lock (A) | **5 / 5** | 0 |
| single writer (C) | **5 / 5** | 0 |
| partial unique index (B) | 0 / 5 (`IntegrityError`) | 0 |

Two things follow. First, a duplicate created this way has **no
`PresentationRevision` entry at all**, so the "duplicates are acknowledged and
recorded" guarantee does not merely race — it can be bypassed without a trace.
Second, this path is outside both service-layer remedies: see §2 of the
comparison for what that costs each option. Any internal code that saves a
presentation directly (rather than through `catalog.manual_entry`) has this
shape, and `projection_repair` already writes projections with `.update()`.

### 4.5 Mixed-writer fuzz (deadlock and collision check)

Four threads for four seconds, all writing into three IRCs at once — creates,
edits that move rows onto a shared IRC, CSV imports and projection repairs
(`harness/mixed_fuzz.py`, `probes/fuzz-*.json`): **0 deadlocks** on the base tree
and on all three remedies. This is the check that the lock ordering in the
scoped-lock proposal (identity before row; batches sorted) survives contention
beyond the two-session cases; the audit-only per-row variant deadlocks in 5/5
trials of the ABBA case (§9 of the comparison).

### 4.6 Update-vs-update (probe I)

Two sessions, each `select_for_update()` on **its own** row, both move their row
onto `RACE-IRC-1`. Both commit: rows 626 and 627, xmin 2894 and 2896, commit
timestamps 97 µs apart. The row lock protects a row from concurrent editing; it
does not protect an *identity* from being claimed twice.

---

## 5. What "duplicate" means in this product, and why that decides the remedy

From `catalog/duplicates.py`:

* `kind = 'irc'` — same normalized IRC;
* `kind = 'identity'` — same normalized name + manufacturer + strength + dosage
  form + package description;
* `kind = 'possible'` — same name and manufacturer, differing package identity.

`blocking_duplicates()` returns the first two kinds, and
`create_presentation`/`update_presentation` raise
`DuplicateAcknowledgementRequired` **unless the caller passes
`acknowledge_duplicates=True`**, which the manual form exposes directly
(`manual_views.py:75, 98`) and which records
`changes['duplicates_acknowledged']` in the immutable revision history.
`import_rows` documents the same thing: duplicates are "skipped and reported,
never overwritten".

Two consequences that a reviewer must not skip:

1. **A duplicate row is a legal, intended state after an explicit
   acknowledgement.** The concurrency bug is therefore *not* "a duplicate row
   exists" — it is "a duplicate row exists **without** the acknowledgement that
   the workflow promises to record". That distinction decides which remedy is
   acceptable, and it is why the unique index is a policy change rather than a
   bug fix (§3 of the comparison).
2. **`catalog/quality_irc.py:inspect_irc` is not a duplicate detector**, and the
   code says so ("never an identity or uniqueness proof"). Measured
   (`probes/quality-*.json`): with two rows sharing `QUALITY-IRC-1`, the
   inspector returns `status: available`, `scanned: 1`, `consistent: 1`,
   `inconsistent: 0` — it compares each row's stored projection with that row's
   own raw IRC, so an exact duplicate looks perfect. Any census of owner data
   must use the full-table query in §6.

---

## 6. Data audit (synthetic only)

No owner data exists in this sandbox, so every count below is synthetic and is
reported as a **method**, not as a finding about the catalogue.

* Blanks are legal and common in tests fixtures: `irc_normalized = ''` rows are
  excluded from any uniqueness question by definition; a partial predicate must
  be `WHERE irc_normalized <> ''`.
* `irc_normalized` is `varchar(80)`, populated by `normalize_search()`
  (NFKC, Arabic/Persian digit folding, ZWNJ/ZWJ → space, marks and format
  characters removed). Overlong normalizations are stored as `''`, so a unique
  index would silently treat two overlong IRCs as "no IRC" — the same
  behaviour the raw column already has, but worth stating.
* The census query the owner should run on real data before any migration:

```sql
SELECT irc_normalized, count(*) AS rows, array_agg(id ORDER BY id) AS ids
FROM catalog_productpresentation
WHERE irc_normalized <> ''
GROUP BY irc_normalized
HAVING count(*) > 1
ORDER BY rows DESC, irc_normalized;
```

Blank IRCs are unaffected by every remedy: two concurrent rows with `irc = ''`
commit on the base, scoped-lock and index trees alike (3/3 trials each,
`probes/quality-*.json`), because the lock skips empty keys and the index
predicate excludes them. That is the intended behaviour — a presentation without
an IRC is a valid, common state — and it is why the predicate must be partial
rather than a plain `UNIQUE`.

`synthetic`: 1,000,000 rows built for the migration-cost measurement (5 %
blank, no duplicates by construction) and a 5-row set with 2 duplicate groups
used to test the migration's refusal path. Nothing in either set says anything
about the real catalogue.

---

## 7. Tests are not proof — and here the suite disagrees with itself

Passing catalog tests do not demonstrate concurrent safety, and this session
also found the reverse: the suite contains tests that *depend on duplicates
being allowed*.

| tree | catalog suite result |
| --- | --- |
| unmodified base (446 tests) | `FAILED (failures=3, errors=9, skipped=1)` — 12 failures that are **environmental**, identical on the untouched tree |
| + scoped lock patch (446) | as shipped, 13 failures; the per-test set difference against base is exactly one test, `test_growth_after_preview_is_rejected_under_lock_without_update`, which asserts that `apply_projection` issues exactly one `SELECT` (`2 != 1`) — the patch adds one bounded pre-read. With that assertion adjusted inside the same patch: `FAILED (failures=3, errors=9, skipped=1)`, and `diff` of the sorted failure-name sets against the base run is **empty** (both runs executed in this session, 446 tests each). |
| + single-writer patch (446) | `FAILED (failures=3, errors=9, skipped=1)` — **identical to the untouched tree**, same 12 tests |
| + partial unique index | discovery still finds 446 test ids, but the run reports `Ran 424 … FAILED (failures=9, errors=24)`: 33 failure/error entries and 22 discovered tests not reported as run. Fixtures in `catalog.tests.ProductSearchTests` (8/8 error when run alone), `test_comparisons`, `test_partial_projection_fetch`, `test_deferred_implicit_partial_save` and `test_quality_bounded_projection` deliberately create rows that share a normalized IRC, so the proposed constraint makes their setup fail. The exact mechanism that keeps the other 22 out of the `Ran` count was not established and is not claimed. |

The 12 environmental failures (unchanged from base) are listed for AI-00 rather
than hidden, because an earlier session reported a green `catalog` suite on a
different cluster:

```
test_setup_failure_restores_graph_before_django_flush (test_class='PublishedDateMigrationTests')
test_invalid_fixture_inserted_before_setup_failure_is_cleaned_for_graph_restore
test_real_cli_consumes_valid_token_once_on_isolated_synthetic_database
test_valid_legacy_records_survive_unchanged
test_legacy_invalid_row_fails_without_rewriting_data_or_recording_migration
test_failure_after_constraint_addition_rolls_back_ddl_and_record
test_existing_reader_can_block_constraint_migration
test_constraint_lock_persists_until_outer_transaction_commits
test_test_only_ddl_and_invalid_row_roll_back_together
test_unpublished_or_metadata_removed_disappears_immediately
test_stale_after_source_projection_or_publication_change
test_publication_date_prospective_truth_table
```

Their names point at migration/DDL privilege and publication-date plumbing, not
at the IRC projection; they reproduce identically with and without each
proposal, which is why they are treated as environmental. **They should be
investigated on the review machine before Stage-A is called green — this audit
cannot claim a green catalog suite, and does not.**

---

## 8. Single-writer restriction — state it explicitly

Because the race is **unresolved in the shipped code** (no proposal has been
merged, and merging is an owner decision), the following restriction is in
force for any local review of Catalog that involves more than one person, or one
person with more than one browser session:

> **Catalog manual entry is single-writer.**
> 1. Only one staff operator at a time may create, edit, CSV-import or confirm
>    duplicates in Catalog. Do not run a second staff session concurrently.
> 2. CSV confirmation is not safe against a concurrent manual create or edit of
>    the same IRC, even from the same operator in a second tab: the advisory
>    lock is per session key, not per IRC.
> 3. After any CSV import that reported `duplicate` skips, run the **census query
>    in §6** on the affected IRC. Do **not** rely on
>    `catalog.quality_irc.inspect_irc` for this: measured, it reports an exact
>    duplicate pair as `consistent` with `inconsistent: 0`, because it checks
>    each row's projection against that row's own raw IRC. It answers "is this
>    row's stored projection stale", not "is this identity claimed twice".
> 4. Treat any row pair that shares a normalized IRC **without** a
>    `duplicates_acknowledged` entry in `PresentationRevision` as a defect to be
>    reported, not as owner-accepted data.

The same restriction is available in code as
`patches/02_single_writer_restriction.patch` (one global transaction-level
advisory lock around every presentation writer; no schema change, no data
change, no permission change, and acknowledged duplicates keep working).

---

## 9. Deliverables and where things are

| item | location |
| --- | --- |
| this audit | `AI02_FINAL_IRC_CONCURRENCY_AUDIT.md` |
| remedy comparison | `AI02_CONCURRENCY_REMEDIATION_COMPARISON.md` |
| harness | `ai02_evidence/harness/` — `race_harness.py` plus ten probe programs (`path`, `behaviour`, `bulk`, `model_save`, `quality`, `abba`, `mixed_fuzz`, `pr35_checks`, `lock_timeout`, `consistency`) |
| trial-by-trial evidence | `ai02_evidence/trials/{base-race,base-outcome,lock-race,restrict-race,index-race}/trials.csv` + `rows.jsonl` + `sql.json` + `summary.json` |
| probe/bench JSON | `ai02_evidence/probes/` |
| proposals + checksums | `ai02_evidence/patches/` (`SHA256SUMS.txt`) — 01 scoped lock, 02 single writer, 03 plain index, 04 index with savepoint mapping |
| worklog | `ai02_evidence/logs/WORKLOG.tsv` — with a `GAP` line for the sandbox restart; the lost interval is in `logs/RECONSTRUCTED_TIMELINE.md`, labelled as reconstructed (§12.1) |
| consistency check | `ai02_evidence/harness/consistency.py` — re-derives 37 headline numbers in both reports from the artefacts; all pass |
| one-command reproduction | `ai02_evidence/reproduce.sh` — own cluster, own databases, aborts unless the baseline reproduces and the patched tree is clean |

Patch checksums:

```
57a65fbca9847cb1ba105b8c9f6bb4efddbee8d532716f271ff25001698a885c  01_scoped_irc_advisory_lock.patch
e764572daa42ccd965f1ab104faf39fcbe288c677784204100864333430f05a9  02_single_writer_restriction.patch
280f446113876883a4e49385646a36ac82f55ed606638ffa90a37ac12612f967  03_partial_unique_index.patch
55b0c7d0350c0a4d507158e1cf6768f04470b4c54cee9cc2b803243c99d9f89d  04_partial_unique_index_graceful.patch
```

All four apply cleanly to a pristine base copy (`git apply --check` and
`patch -p1 --dry-run`), all four reproduce their measured trees byte-for-byte,
all four apply to PR #35's head as well, and none was applied to any branch,
worktree head or PR.

---

## 10. Findings that reach beyond the IRC question

These are recorded because they affect how a remedy interacts with PR #35 and
with the rest of the module; none of them is a policy decision.

1. **PR #35 weakens exact-IRC duplicate evidence.** It replaces the two-pass
   lookup (exact IRC first, name matches in the remainder) with a single
   `Q(irc_normalized=irc) | Q(search_text__contains=name)` query bounded at 50.
   With 50 lower-pk rows sharing a product-name substring and one exact-IRC row
   at a higher pk: PR #42 reports `blocking_duplicates = 1`; PR #35 reports
   **0** and the exact row never enters the candidate window
   (`probes/pr35_checks.json`). A remedy that relies on `blocking_duplicates`
   therefore becomes weaker the moment #35 lands.
2. **Identity packages have no duplicate protection at all.** `create_package`
   never queries by IRC; two packages with `irc = 'PKG-IRC-1'` persist. A unique
   index there is **impossible by design**: a package revision creates a new
   row that repeats its parent's IRC, and `CREATE UNIQUE INDEX` fails with
   `Key (irc_normalized)=(pkg-irc-1) is duplicated`. #35 documents the
   projection as mirroring the presentation one, including the caveat that bulk
   and raw writes bypass it.
3. **Migration numbering collides.** Verified on the real PR #35 tree, not a
   reconstruction: applying `patches/03` to `11149f7` and running
   `migrate --plan` gives `CommandError: Conflicting migrations detected;
   multiple leaf nodes in the migration graph:
   (0010_identitypackage_irc_normalized,
   0011_presentation_irc_normalized_unique in catalog)`. #35 adds
   `catalog.0010_identitypackage_irc_normalized`, so a remedy migration authored
   on #42 as `catalog.0011` becomes a second leaf. Declaring a dependency on
   `0010` resolves it (clean plan), which means the index remedy can only land
   *after* #35 — while the advisory-lock remedies need no migration at all.
4. **The scoped-lock proposal survives #35 unchanged.** `patches/01` applies to
   `11149f7` without a conflict and, with it in place, cases A, B, C2 and F2
   produce one row and 0 duplicates in 10/10 trials each
   (`ai02_evidence/trials/pr35-lock-race/`). Compatibility of the *mechanism* is
   therefore demonstrated on the sibling branch; the *coverage* caveat in §10 item 1
   still stands, because #35's own duplicate lookup is the weaker one.
5. **PR #35 removes the normalized-length guard on synonyms**
   (`len(key) > 200` in `validate_synonyms`). `term_normalized` is
   `varchar(200)`, so a normalization that expands past 200 characters now
   reaches the `INSERT`. Outside this audit's scope, flagged for AI-01.

---

## 11. Handoff

**To AI-00 (owner):** the single decision is framed in §8 of the comparison
document, and `AI02_HANDOFF.md` is the one-page version. The audit's technical
position: the race is real, natural and reproducible; it is not a test artefact
and not a Python-timing artefact. Options A (scoped lock) and C (single writer)
preserve every documented behaviour; option B (unique index, with or without the
savepoint mapping) removes the acknowledged-duplicate capability, which is a
policy decision only the owner can take. Decide, and record the decision in the
repository, not in chat.

**To AI-01:** the same list is in §3 of `AI02_HANDOFF.md`. In short:
(i) packages carry the same projection with no protection, and
cannot take a unique index while revisions repeat the IRC; (ii) the duplicate
lookup regression in §10 item 1 should be restored to two passes before any remedy
depends on it; (iii) the synonym length guard in §10 item 4; (iv) `0010` owns the
`catalog` leaf, so a remedy migration must be `0011` with a dependency on it.

**Nobody should:** treat the 12 environmental test failures as caused by these
proposals, or treat a green suite as evidence of concurrent safety. Neither is
true, in either direction.

---

## 12. Session timer and duration

Append-only worklog: `ai02_evidence/logs/WORKLOG.tsv`, one line per event with
UTC, Unix epoch and `/proc/uptime`, written by `logs/log.sh` (append-only, no
rewriting). Session start `2026-12-26T00:59:04Z`, epoch `1798246744`. The log
records real work intervals only — cluster setup, migrations, harness runs,
source review, patch construction, bench runs and suite runs; there is no sleep,
no artificial wait and no padding. If a step is blocked, the entry says so (the
`rem-lock` harness run that was killed by an external timeout is recorded as a
failed run with its cause, and its correction is the next line).

Duration actually spent, and whether the 7 200-second floor was met, is stated
in the final line of the worklog and in §12.1 below.

### 12.1 Measured duration

**Measured active time: 7,314 s** — 6,460 s before the sandbox was recycled
(00:59:04Z → 02:46:44Z) plus 854 s of work after the restart (fresh boot
2026-12-26T09:21:06Z, last measurement 2026-12-26T09:35:20Z). The 7 200-second floor is
**met**.

What is **excluded**: the sandbox was recycled between two adjacent commands. The
last command before the gap finished at 02:46:44Z; the next observed the clock at
09:21:25Z with `/proc/uptime` at 25 s — a fresh boot, a fresh clone, and `/tmp`
(every cluster, the virtualenv, the worktrees) gone. That is **23 656 s of wall
clock during which the machine was down**; including it would make the figure
mean nothing, so it is excluded and the number above is the honest one.

What the restart cost, and what was rebuilt rather than asserted:

* **Git history was reset.** The repository was re-cloned, so the audit's earlier
  commits no longer exist as objects. Their content survived as working-tree files
  and is carried in four commits on this branch (pushed to the session branch, so
  a second loss cannot destroy it).
* **The worklog has a hole.** `WORKLOG.tsv` was last committed at 01:29:47Z; the
  append-only file in `/tmp` continued to 02:46:44Z and was lost. The log is *not*
  rewritten to hide that: a `GAP` line records the discontinuity,
  `logs/RECONSTRUCTED_TIMELINE.md` carries a labelled reconstruction of the
  missing 77 minutes, and a later `CORRECTION` line fixes four timestamps I had
  hand-written after the restart that ran ahead of the clock. The measurements are
  unaffected; the stamps were mine and were wrong.
* **The environment was rebuilt and the campaign re-run**, not merely asserted: a
  fresh virtualenv from the hash-pinned `requirements.txt` (Django 5.2.19), a
  PostgreSQL 16.2 cluster from the `pgserver` wheel, a fresh clone of PR #42 with
  PR #34 applied — then `reproduce.sh`: baseline A 20/20 and C2 20/20 two-row
  trials, F2 19/20; scoped lock 0/20 on all three with 20/20 barrier preemptions.
  Patch 04 on a fresh copy refused the acknowledged duplicate as a product error
  with one row, CSV 1 created / 1 skipped. Both match the pre-restart runs
  (`trials/reproduce2/`, `probes/behaviour-index-graceful-recheck.json`).

What the active time was spent on, all of it recorded in the worklog:

* cluster setup: two PostgreSQL 16.2 clusters (ports 55450/55451) plus a third,
  independently initialised cluster (55452) and a fourth created by
  `reproduce.sh` (55462), each with its own socket and data directory;
* seven harness campaigns (`base-race`, `base-outcome`, `lock-race`,
  `lock-soak`, `restrict-race`/`restrict-soak`, `index-race`/`index-soak`,
  `pr35-lock-race`, plus `clusterC/` and `index-graceful/`);
* nine probe programs (path, behaviour, bulk, model-save, quality, ABBA,
  mixed fuzz, PR#35 checks, view attempt) and four bench campaigns;
* five full catalog-suite runs (base twice, scoped lock after the test edit,
  single writer, plain index, index with mapping) at ~205–220 s each;
* migration cost at 200 k and 1 M rows, the refusal path, and the two-leaf
  migration conflict on PR #35's real tree;
* patch construction for four proposals plus four independent applicability and
  byte-identity checks;
* three self-corrections after verification (the killed harness run, the
  `quality_irc` claim, the "22 unloadable tests" wording), each logged.

No interval in the log is a wait for the clock: the long ones are the suite runs,
the 90 s `/ 120 s` barrier timeouts inside the remedy campaigns (which are
themselves the measurement that the lock precedes the duplicate check), and the
`reproduce.sh` run.
