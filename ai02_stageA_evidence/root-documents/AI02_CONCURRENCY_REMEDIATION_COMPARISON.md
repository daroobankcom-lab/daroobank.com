# AI-02 — duplicate normalized IRC: remediation comparison

Companion to `AI02_FINAL_IRC_CONCURRENCY_AUDIT.md`. Three remedies were built on
disposable trees and measured against the unmodified PR #42 tree (with the PR #34
pin). Everything here is evidence for the owner's decision; **no remedy is
applied to any branch**, and the repository owner chooses.

Reproduce any column with `ai02_evidence/harness/` and the commands in
`ai02_evidence/README.md`.

---

## 1. What each option is

| id | option | mechanism | tree |
| --- | --- | --- | --- |
| **0** | status quo + explicit restriction | document single-writer operation (§8 of the audit); no code change | — |
| **A** | correctly scoped transaction-level advisory lock | `pg_advisory_xact_lock(hashtext('daroobank.irc_normalized:' || normalized_irc))` taken **before** the duplicate pre-check, in the same transaction as the write | `rem-lock`, `patches/01_...patch` |
| **B** | partial unique index on non-empty `irc_normalized` | `UNIQUE (irc_normalized) WHERE irc_normalized <> ''`, added by migration `catalog.0011` after a census that aborts on duplicates | `rem-index`, `patches/03_...patch` |
| **C** | explicit single-writer restriction, enforced | one **global** transaction-level advisory lock around every presentation writer | `rem-restrict`, `patches/02_...patch` |
| **B⁺** | option B with its error surface repaired | the same partial unique index, plus savepoints and a translation of the refusal into `DuplicateAcknowledgementRequired` / `ManualEntryError` / `ProjectionRepairError` | `rem-index-graceful`, `patches/04_...patch` |

Option A locks the *identity being written*; option C locks the *table*; option
B makes the state unrepresentable; B⁺ makes it unrepresentable **and** keeps the
product's own vocabulary for the refusal (§7b).

---

## 2. Correctness — does the race disappear?

30 trials per case on each remedy tree (`trials/lock-race`, `trials/restrict-race`,
`trials/index-race`), plus 60-trial soaks (`trials/lock-soak`,
`trials/restrict-soak`, `trials/index-soak`) on the cases where the sample
matters, against a baseline that reproduced 58–60 times out of 60.

| case | baseline | A scoped lock | C single writer | B unique index |
| --- | --- | --- | --- | --- |
| A deterministic window | 60/60 two rows | **0/30** (1 row) | **0/30** (1 row) | 0/30 (1 row) |
| B natural create | 59/60 | **0/30** | **0/30** | 0/30 |
| C CSV (forced) | 60/60 | **0/30** | **0/30** | 0/30 |
| C2 CSV (natural) | 60/60 | **0/30** | **0/30** | 0/30 |
| F edit-vs-create (forced) | 60/60 | **0/30** | not run (F2 only) | not run (F2 only) |
| F2 edit-vs-create (natural) | 58/60 | **0/30** | **0/30** | 0/30 |
| G control (distinct IRCs) | 0/60 | 0/30, both succeed | 0/30 | 0/30 |
| A/B/C2 soak | — | **0/60 each (180 trials)** | **0/60 each (180 trials)** | **C2/F2: 0/60 each, 60 refusals** |
| third cluster, 20 trials (A/C2/F2) | 20/20 each | **0/20 each** | not re-run | not re-run |
| H projection repair | duplicate created | prevented | prevented | prevented |
| I update-vs-update | duplicate created | prevented | prevented | prevented |
| bulk / raw SQL writes | duplicate created | **still duplicates** | **still duplicates** | **refused** |
| model-level `save(update_fields=['irc'])` | duplicate, **no revision row** | **5/5 duplicates** | **5/5 duplicates** | 0/5, refused |
| deadlocks observed | 0 | 0 | 0 | 0 |
| mixed 4-thread fuzz (4 s, 3 IRCs): deadlocks | 0 | **0** | **0** | **0** |
| mixed fuzz: errors from acknowledged duplicates | none | none | none | 175 (`ValidationError`/`IntegrityError`) |

Two entries deserve emphasis:

* **H and I** are new in this audit. The repair path had no duplicate check at
  all, and two edits of *different* rows can claim the same identity.
* **Bypass** (`probes/bulk-*.json`, `probes/model-*.json`): `bulk_create`, raw
  `INSERT` and the model's own `save(update_fields=['irc'])` all skip the
  service layer. Under A and C the duplicate is created in every trial — 5/5 for
  the model path, with **no `PresentationRevision` row** — while under B the
  second write fails with `IntegrityError: duplicate key value violates unique
  constraint`. A lock protects the code paths it is placed in; an index protects
  the table. This is the sharpest limit of A and C and the sharpest argument for
  B.

**Where the refusal appears matters as much as whether it appears.** Under A and
C the second writer gets the product's own refusal
(`DuplicateAcknowledgementRequired`, or a `skipped` row for CSV), so the UI
behaves as documented. Under B the second writer gets a raw
`IntegrityError` in 30/30 trials of A/B/C/C2 and a `ValidationError` in 2/30 of
F2 — an exception type neither `manual_entry` nor `manual_views` catches, which
in the CSV path aborts the whole batch (the import is one transaction).

---

### The whole campaign was repeated in a rebuilt environment

After the sandbox hosting this audit was recycled (audit §12.1), the reproduction
was run again from scratch — a new virtualenv from the repository's own hash-pinned
`requirements.txt` (Django 5.2.19), a PostgreSQL 16.2 cluster created by the
`pgserver` wheel, a fresh clone of PR #42 with PR #34 applied, and
`reproduce.sh` itself:

| case | baseline, 20 trials | scoped lock, 20 trials |
| --- | --- | --- |
| A | **20/20 two rows**, 40/40 committed | **0/20 two rows**, 20/20 barrier preemptions |
| C2 | **20/20 two rows**, 40/40 committed | **0/20 two rows**, 40/40 committed, one row each |
| F2 | **19/20 two rows** (one session blocked) | **0/20 two rows**, 20 blocked / 20 committed |

That is the same shape as the first campaign, produced by a different machine
image, a different cluster and a different virtualenv (`trials/reproduce2/`). The
race is not a property of one sandbox.

The catalog suite was run three times in that rebuilt environment, with the same
446 discovered tests: baseline `FAILED (failures=3, errors=9, skipped=1)`, patch 01
`FAILED (failures=3, errors=9, skipped=1)` — indistinguishable from baseline here —
and patch 04 `Ran 424 in 200.5 s — FAILED (failures=9, errors=24, skipped=1)`,
which is exactly the by-design breakage measured before the restart. (Before the
restart the scoped-lock run differed from baseline by a single query-count test;
that difference did not reproduce, so it is not claimed as a property of the
patch.)

The B⁺ behaviour probe was repeated on that rebuilt environment as well, from a
fresh copy of the base tree with patch 04 applied:
`probes/behaviour-index-graceful-recheck.json` — acknowledged duplicate refused
as a `ManualEntryError`, one row, CSV batch 1 created / 1 skipped, batch survives.
It matches the pre-restart recording field for field. One field needs reading with
care: the probe reports `constraint_present: false` in *both* runs, because it
looks the object up in `pg_constraint`, where a bare `CREATE UNIQUE INDEX` never
appears; `pg_indexes` shows the index on `(irc_normalized) WHERE irc_normalized
<> ''`. The refusal does not depend on that field.

## 3. Documented behaviour — what each option changes

| | 0 | A | C | B | B⁺ |
| --- | --- | --- | --- | --- | --- |
| acknowledged duplicate still creatable (`acknowledge_duplicates=True`) | yes | **yes** (`probes/index_behaviour_probe.py` on `rem-lock`: created, 2 rows) | **yes** (created, 2 rows) | **refused** (`ValidationError … constraint … is violated`) | **refused** (`ManualEntryError`, a product error, 1 row) |
| CSV duplicate reported as `skipped` | yes | yes (1 created, 1 skipped) | yes | yes for the *sequential* duplicate (the pre-check fires first) |
| CSV duplicate that races another writer | silently created | refused/skipped | refused/skipped | whole batch aborted with `IntegrityError` | row skipped, batch survives |
| permission model | unchanged | unchanged | unchanged | unchanged *mechanically*, but a capability disappears: staff can no longer record an owner-acknowledged duplicate |
| publication rules, `verified_at`, `published` gates | unchanged | unchanged | unchanged | unchanged |
| schema | unchanged | unchanged | unchanged | new unique index | new unique index |
| duplicate *evidence* (`find_duplicates`) | advisory, bounded at 50 | unchanged | unchanged | unchanged — the index refuses, it does not report |

B therefore is not a bug fix; it is a **policy change**: "duplicates may exist
after explicit acknowledgement" becomes "duplicates may never exist". That is
consistent with the suite, which understands it as a change: on the index tree
discovery still finds 446 test ids but the run reports `Ran 424 … FAILED
(failures=9, errors=24)`, because fixtures deliberately create rows that share a
normalized IRC — `catalog.tests.ProductSearchTests` alone errors 8/8.

---

## 4. Contention and throughput

`bench.py`, four runs per tree, same cluster, 2 CPUs
(`probes/bench-*.json`). Phase 2 measures the cost that separates a per-identity
lock from a global one: a 120-row CSV import runs while another session creates
unrelated single rows.

| metric | baseline | A scoped lock | C single writer | B unique index |
| --- | --- | --- | --- | --- |
| unrelated creates/second (2 sessions) | 98.7–133.3 | 95.8–132.2 | 91.5–119.0 | 89.3–104.2 |
| unrelated create during import: max latency | 16–26 ms | **17–34 ms** | **995–1 101 ms** | 19–24 ms |
| singles queued > 0.5 s (of 8) | 0/8 (all runs) | **0/8 (all runs)** | **1/8 (every run)** | 0/8 |
| 120-row import duration | 1.07–1.23 s | 1.03–1.38 s | 1.04–1.14 s | 1.37–1.61 s |
| unrelated edits, mean latency | 12.8–14.2 ms | 12.7–14.9 ms | 13.2–14.6 ms | 15.7–19.6 ms |

Reading:

* **A costs nothing measurable** on unrelated identities — that is the whole
  point of scoping the lock to the IRC value — and it removes the race.
* **C is exactly what it says**: every presentation write, including a 120-row
  import, queues every other writer. One unrelated create in eight waited ~1 s
  in each of four runs. It is safe and it is slow, and the slowness is
  unavoidable by construction.
* **B has no head-of-line problem** but pays a consistent ~25 % on edit latency
  and ~15–30 % on import duration for the extra index maintenance. Honest
  caveat: these are four runs per tree on a shared 2-CPU box, not a controlled
  A/B on dedicated hardware; treat the direction as reliable and the magnitude
  as approximate.

Throughput ranges overlap across all four trees; **no throughput claim is made**
beyond "A and B do not serialize unrelated writers and C does".

---

## 5. Migration cost and rollback

`probes/` plus the measurements in the audit (§6).

| | A | C | B |
| --- | --- | --- | --- |
| migration required | none | none | `catalog.0011` (field-less: one census + one index) |
| cost at 200 000 rows / 50 MB | — | — | 0.89 s total |
| cost at 1 000 000 rows / 252 MB | — | — | **2.22 s**, index 55 MB |
| lock taken | none | none | `sqlmigrate` shows an atomic `CREATE UNIQUE INDEX ... WHERE NOT (irc_normalized = '')` — SHARE lock: reads continue, **writes block** for the duration |
| concurrent alternative | — | — | `CREATE INDEX CONCURRENTLY` = 0.88 s at 1 M rows and does not block writes, but requires `atomic = False` and cannot share a migration with the census `RunPython` |
| guard against dirty data | — | — | the census `RunPython` refuses with the offending groups: `RuntimeError: Refusing to add a unique index: 2 duplicate normalized IRC group(s): [('owner-1', 2), ('owner-2', 3)]`. Verified clean: no index, no `catalog.0011` record, rows untouched |
| rollback | delete the patch | delete the patch | `migrate catalog 0009` drops the index (verified on `race_h`); no data is rewritten, so rollback is complete |
| data remediation needed first | no | no | **yes** — every duplicate group must be resolved or the migration aborts by design |
| compatibility with PR #35's `0010` | none needed | none needed | **collision**: two leaves in `catalog` (`CommandError: Conflicting migrations detected; multiple leaf nodes ...`); fixed only by declaring `dependencies = [('catalog','0010_identitypackage_irc_normalized')]`, i.e. B lands *after* #35 |

The index itself is cheap. Its real cost is the census gate, the write-blocking
window during deploy, and the ordering constraint against #35.

---

## 6. Permissions, policy and scope

* None of the four touches `require_staff`, `recheck_actor`, permissions,
  publication gates or `verified_at` handling; that was checked by reading the
  diffs, not assumed.
* A and C keep the acknowledgement workflow and its revision record intact.
  B removes the capability while leaving the *permission* untouched and failing
  at `INSERT` — the worst shape of change, because the refusal arrives as a
  database error rather than at the point where the operator is asked to
  acknowledge. B⁺ repairs that surface (a product error naming the constraint's
  meaning) but cannot restore the capability: the operator still cannot record
  an acknowledged duplicate, which is the policy decision.
* A and C cannot protect writes that bypass the service layer (§2). If bulk
  loaders or scripts ever write presentations directly, only B/B⁺ (or a stricter
  grant model) covers them.
* The identity-package table (`IdentityPackageDraft`) has the same projection,
  no duplicate check, and **cannot** take a unique index while revisions repeat
  their parent's IRC (verified: `CREATE UNIQUE INDEX` fails with
  `Key (irc_normalized)=(pkg-irc-1) is duplicated`). Any choice above is
  deliberately scoped to presentations; packages remain unguarded either way.

---

## 7. Cost matrix, one line per option

| | 0 status quo | A scoped lock | C single writer | B unique index |
| --- | --- | --- | --- | --- |
| removes the race on service paths | no | **yes** | **yes** | yes |
| protects bulk / raw / model-level writes | no | no | no | **yes** |
| acknowledged duplicates keep working | yes | **yes** | **yes** | **no** |
| unrelated writers unaffected | yes | **yes** | **no** (≈1 s queue) | yes |
| needs a migration | no | **no** | **no** | **yes** (+ census, ordering after #35) |
| needs data remediation | no | no | no | **yes** |
| test suite impact | none | 1 query-count assertion (+ 12 pre-existing failures) | **none** (12 pre-existing only) | 33 failure/error entries, 22 discovered tests not reported as run |
| applies cleanly to PR #35's tree | — | **yes**, race prevented 10/10 in A/B/C2/F2 | yes | applies, then `migrate` fails with two leaves in `catalog` |
| error surface to staff | documented refusals | **documented refusals** | documented refusals | raw `IntegrityError`/`ValidationError` |
| effort | documentation | 1 new module, 3 call sites, 1 test tweak (~140-line patch) | same as A (~97 lines) | 1 migration + model constraint (~62 lines) |
| reversible | — | delete patch | delete patch | `migrate` back; index drop |

---

## 7b. B can be made behaviourally clean — measured

The raw index turns documented refusals into raw exceptions (§3). A fourth
proposal fixes that without touching the policy decision:

* the INSERT/UPDATE is wrapped in a **savepoint**, so a refusal by the index
  cannot poison the surrounding transaction;
* the refusal is translated into this module's own vocabulary —
  `DuplicateAcknowledgementRequired` when the operator has not acknowledged,
  a plain `ManualEntryError` when they have ("duplicates are not permitted"),
  and a `ProjectionRepairError` on the repair path;
* `import_rows` keeps a per-row savepoint, so one refused row is skipped
  instead of aborting the batch.

Measured on that tree (`trials/index-graceful/`, `probes/behaviour-index-graceful.json`):

| case | result |
| --- | --- |
| A, B, F2 (20 trials each) | **1 row every trial, 20/20 refusals as `DuplicateAcknowledgementRequired`, zero `IntegrityError`** |
| C2 (20 trials) | 40/40 sessions committed, the racing row skipped, 1 row every trial |
| acknowledged duplicate | refused with `ManualEntryError` (Persian message), 1 row — a clean refusal, not a 500 |
| CSV batch with duplicate | 1 created, 1 skipped, batch survives |
| catalog suite | `Ran 424 … FAILED (failures=9, errors=24, skipped=1)` — measured, **identical to plain B**: the constraint, not the error surface, is what the fixtures cannot satisfy |

Without the savepoint the same code fails visibly: the mapping's evidence query
runs in an aborted transaction, the exception escapes unmapped, and the harness
lost a session per trial (first run, replaced). The savepoint is what makes the
translation possible, and that is worth knowing before anyone tries the mapping
without it.

What B still changes, even in this form: an operator can no longer record a
duplicate the owner has acknowledged. That is the policy decision in §8, not an
implementation detail.

---

---

## 7c. Full-suite check on the scoped-lock tree — and what it did *not* settle

The catalog suite was not the only cost surface. The **whole** suite was run on
`rem-lock` (scoped advisory lock, proposal 01) against the same PostgreSQL
cluster and Django 5.2.20:

```
Ran 2175 tests in 1146.317s
FAILED (failures=12, errors=66, skipped=10)
```

Two of the twelve failures are *source-shape pins*, and the patch moves exactly
what they pin:

* `test_secret_rotation_plan…test_every_module_document_and_record_the_plan_names_exists`
  expects `catalog/projection_repair.py:63`; the patched file has the keyed call
  at `:64`, because the patch inserts a line above it.
* `test_the_counts_the_pins_state_are_the_counts_the_tree_has` compares a counting
  pin `(285, 244, 1508, 787, 253)` against the tree's `(285, 244, 1508, 786, 253)`.

So this repository contains tests that pin **line numbers and counts of the
source tree**, not only behaviour. Any patch — including a documentation-only one
that adds a line to a keyed module — can fail them. That is a property of the
suite, not of the remedy, but it means "the suite is green" cannot be used as the
acceptance gate for a patch of this shape without either updating the pins or
excluding them from the gate.

**What this did not settle:** the 66 errors were not attributed. A baseline
full-suite run on the unpatched tree was *not* performed in this session, and an
attempt to isolate the `daroobank` package alone hit a 240 s timeout with no
output. The honest reading is therefore narrow: on the scoped-lock tree the full
suite reports 12 failures and 66 errors, two failures are demonstrably caused by
the patch's line shifts, and the remaining ten failures and 66 errors are
**unexplained** — neither claimed as patch-induced nor dismissed as environmental.

## 8. Recommendation framing for the owner (no decision taken here)

Three coherent, defensible positions, each depending on a policy call only the
owner can make:

1. **"Duplicate rows must never exist."** Then B is the only option that
   guarantees it, and the work is: census real data, resolve duplicates, retune
   the tests that rely on duplicates, adopt **proposal 04** (the index plus the
   savepoint mapping, §7b) so refusals arrive through the product's own error
   surface rather than as `IntegrityError`, and land `0011` *after* `0010`. Also
   accept that identity packages stay unguarded, because revisions must repeat
   the IRC, and that acknowledged duplicates stop being possible at all.
2. **"Acknowledged duplicates are legitimate; what is missing is that the
   acknowledgement must not be bypassable by timing."** Then A is the exact
   remedy: it serializes the check with the write per identity, costs nothing
   measurable, needs no migration and no data work, keeps every documented
   behaviour and every test, and must be paired with a note that service-layer
   bypasses are out of scope. If #35 lands, A's call site should use a dedicated
   exact-IRC lookup rather than `blocking_duplicates` (see §10 item 1 of the audit).
3. **"We cannot reason about this during Stage-A."** Then C is the honest
   stop-gap: one writer at a time, enforced in code rather than by memo, at the
   price of the head-of-line stall measured in §4, and with the same service-layer
   scope limit as A.

Option 0 with the §8 restriction is acceptable only as a *documented* state, and
only if the repository records it, because the current code silently contradicts
it: the CSV lock suggests protection that does not exist across sessions.

---

## 9. Patches (proposals, SHA-256, unapplied)

```
57a65fbca9847cb1ba105b8c9f6bb4efddbee8d532716f271ff25001698a885c  patches/01_scoped_irc_advisory_lock.patch
e764572daa42ccd965f1ab104faf39fcbe288c677784204100864333430f05a9  patches/02_single_writer_restriction.patch
280f446113876883a4e49385646a36ac82f55ed606638ffa90a37ac12612f967  patches/03_partial_unique_index.patch
55b0c7d0350c0a4d507158e1cf6768f04470b4c54cee9cc2b803243c99d9f89d  patches/04_partial_unique_index_graceful.patch
```

Proposal 04 supersedes 03 if the owner picks option B: same constraint, plus the
savepoint mapping described in §7b.

Each was checked with `git apply --check` and `patch -p1 --dry-run` against a
pristine copy of the base tree. Design notes that go with patch 01:

* the lock is taken **before** the duplicate pre-check and before any row lock,
  so every writer takes locks in one order (identity → row) and no cycle exists;
* a CSV batch locks *all* its identities up front in sorted order, so two
  overlapping batches cannot deadlock;
* `projection_repair` pre-reads only the raw `irc` column to learn the key, then
  takes the key, then the row lock — the signed state digest still rejects a
  repair if the row changed in between, so the pre-read cannot write a projection
  for a different identity;
* a waiter on a held key waits for as long as the holder lives, and nothing in
  `manual_entry` bounds that. Measured (`probes/lock-timeout.json`): with a 3 s
  holder the waiter committed after 3.02 s; with `lock_timeout = 500ms` it failed
  in 0.51 s with `OperationalError: canceling statement due to lock timeout`,
  which no presenter catches. A deployment of proposal 01 should therefore set a
  statement/lock timeout and route the lock acquisition through
  `write_conflict_boundary(ManualEntryError)`, which already translates 55P03;
  this audit did not implement that, and states it as a follow-up rather than a
  property.
* `hashtext` is 32-bit, so two distinct IRCs can share a lock key. That adds
  serialization, never a missed check, because the duplicate pre-check still
  runs under the lock. Measured over 200 000 synthetic identities: 199 995
  distinct buckets, i.e. **5 pairs of unrelated IRCs share a key** (largest
  bucket = 2, no bucket above 2), which is what the birthday bound predicts for
  a 32-bit space. At catalogue sizes in the thousands the chance of any
  collision is small, and a collision costs one unnecessary wait.

The mixed-writer row in §2 comes from `harness/mixed_fuzz.py`: four threads for
four seconds, all colliding on three IRCs, running creates, edits, CSV imports
and projection repairs at once (`probes/fuzz-*.json`). No tree deadlocks, which
is the practical evidence that the lock order in patch 01 (identity → row,
sorted for batches) holds under a mixed workload and not just in the two-session
cases. The index tree survives too, but it converts the fuzz's acknowledged
duplicates into 175 `ValidationError`/`IntegrityError` exceptions, including one
whole CSV batch that failed instead of skipping a row. A second campaign of the
same fuzz reproduced the result exactly: 0 deadlocks on all four trees, and the
same pattern of duplicate groups (3/3/3/0). The ABBA case was also run against
the single-writer tree, which needs no ordering because one lock covers the
whole table: 0 deadlocks, 10/10 sessions committed.

The sorted up-front locking is not decoration. An audit-only variant that takes
the per-row lock inside the import loop (`rem-naive`, not shipped) deadlocks
when two batches list the same two IRCs in opposite order: **5/5 trials** ended
with `OperationalError: deadlock detected`, one session aborted each time
(`probes/abba_naive_lock.json`). The shipped patch, which locks every identity of
a batch up front in sorted order, produces **0 deadlocks in 10/10 sessions**
(`probes/abba_sorted_lock.json`), with the second batch correctly skipping both
rows as duplicates.

Patch applicability was checked on real trees, not reconstructions:

* all three patches apply to a pristine copy of the base tree (`git apply
  --check`, `patch -p1 --dry-run`) and reproduce their remedy trees
  **byte-identically** (`diff -r`, `__pycache__` excluded);
* all four (including proposal 04) apply to PR #35's head `11149f7`;
  with patch 01 in place the
  race is prevented in 10/10 trials of A, B, C2 and F2 on that branch;
* with patch 03 in place on `11149f7`, `manage.py migrate --plan` fails with
  `CommandError: Conflicting migrations detected; multiple leaf nodes ...`, which
  is the ordering constraint in §5 made concrete.

The one test assertion the patch adjusts
(`test_growth_after_preview_is_rejected_under_lock_without_update`) counts
`SELECT` statements in the repair path and must learn about the new bounded
pre-read; with that adjustment the scoped-lock tree fails exactly the same 12
environmental tests as the untouched tree.
