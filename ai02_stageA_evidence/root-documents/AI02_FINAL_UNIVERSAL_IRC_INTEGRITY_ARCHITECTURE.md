# AI-02 — Universal IRC integrity architecture: can the contract be protected on every write path?

**Mission:** continuation of the AI-02 duplicate-normalized-IRC audit, extended from
"the race is real" to "is an implementation-ready architecture possible, and what does
the owner have to decide?".

**Repository:** `daroobankcom-lab/daroobank.com` · `main` `ba774e8` · PR #34 `03e37ed` ·
PR #35 `11149f7` · PR #40 `6dc171d` · PR #41 `93de190` · PR #42 `d66efef`.

**AI-01 work examined, never modified:** Candidate A `3bf690b`, Candidate B `0d5be25`
(tree `38c05aca`), AI-01 report commit `6819580` on branch `arena/c0126a95-daroobank-com`.

**Previous AI-02 deliverables:** `AI02_FINAL_IRC_CONCURRENCY_AUDIT.md`,
`AI02_CONCURRENCY_REMEDIATION_COMPARISON.md`, `AI02_HANDOFF.md` (branch
`arena/dff1448a-daroobank-com`, commits up to `79c91d0`).

---

## 0. Verdict in one page

1. **The contract can be protected on every write path — but not by any of the three
   remedies previously on the table.** A scoped advisory lock (A) and a global
   single-writer lock (C) protect the service functions and nothing else: in this
   mission, C still allowed 31/31 direct-model duplicates and 31/31 bulk duplicates,
   and A cannot be checked on those paths because it is never entered. A partial unique
   index (B, and its savepoint translation B+) protects every path, but it *removes the
   acknowledged-duplicate capability*, and it **cannot even be applied** to a database
   that already contains a duplicate.
2. **A fourth architecture works and preserves the contract.** "D" = a per-identity
   *claim registry* table with a partial unique index on the unacknowledged claim, kept
   honest by database triggers, plus an explicit acknowledgement token
   (`daroobank.irc_ack`) that every duplicate-admitting write must set and that the
   trigger copies into an append-only evidence table. Measured: **0 duplicate trials out
   of 31 in every scenario**, including direct model saves, `bulk_create`, queryset
   updates, raw SQL and the projection-repair path; acknowledged duplicates still work
   and are recorded. On an *idle* server the guard costs nothing measurable (10 trials
   each: baseline 6.1 ms median / 6.7 max, B⁺ 6.1 / 7.1, C 6.2 / 7.0, D 7.1 / 8.5). Behind
   a writer holding a 250 ms lock, option C makes an unrelated writer wait **260.6 ms**
   median (7 trials, max 263.2). The same measurement was **not** run on D — see §6.5 —
   so the report does not claim a number for it.
3. **The four remedies separate cleanly under one equal-load fuzz** (8 threads, 45 s, six
   writer paths, three IRCs): the baseline writes **10 856 rows** for three identities, C
   writes **10 695** (its lock never sees the model, bulk, update or raw paths), B⁺ writes
   **3 but takes 18 deadlocks**, and D writes **3 with no deadlock and exactly one
   unacknowledged holder per identity**. That is the comparison in one line: C buys no
   integrity, B⁺ buys integrity with availability, D buys both.
4. **Five new defects were found while building the inventory** (all independently
   reproducible, none fixed by any AI-01 candidate): the projection-repair path can
   *create* a duplicate (N-2); `bulk_create`/raw writers can persist a raw IRC with a
   **blank normalized projection**, which blinds duplicate detection, search and the
   pricing importer (N-1); AI-01's synonym-length fix stops at the service layer, so a
   direct model write still reaches `varchar(200)` and fails with `DataError` (N-3); a
   legitimate IRC **swap cannot be expressed at all under B⁺**, even with acknowledgement
   (N-4); and the repository's own schema-inspection policy **flags the partial unique
   index** on every candidate that has one (N-5).
5. **AI-01's two corrections are correct where they were aimed, and I verified them
   against the original failing cases**: on PR #35 the exact-IRC match is invisible
   behind the 50-candidate bound (0 candidates, `blocking_duplicates = 0`) and a
   normalisation-expanded synonym reaches the database (`DataError: value too long`);
   on Candidate B the exact match is returned (`blocking_duplicates = 1`) and the
   oversized terms are refused at validation, with the 200-character boundary exact.
6. **Nothing was applied to any branch, PR, or `main`.** The experimental implementation
   is a patch (`ai02_universal_evidence/patches/05_irc_acknowledgement_registry.patch`)
   against Candidate B, verified to apply cleanly and to reproduce the tested tree
   byte-for-byte.
7. **The owner has one decision**: keep the acknowledged-duplicate contract (then D is
   the only measured architecture that protects every path without removing it), or
   abandon it (then B+ is simpler, but the migration must be preceded by a census and a
   data cleanup, and the operator loses the recorded-acknowledgement workflow). A and C
   are documented as *insufficient* for universality and as *acceptable* only as
   operational restrictions with a stated residual risk. **No decision was taken here.**
   A fact that changes the price of deciding: the acknowledged-duplicate contract is not on
   `main` yet (`DuplicateAcknowledgementRequired` appears only on #35/#42), so choosing
   option (b) is cheaper today than it will be after those pull requests merge (§2.10).

What remains unresolved is listed in §9 and registered in `AI02_OWNER_DECISION_REGISTER.md`.

---

## 1. Method, and what is new versus repeated

The previous mission established the race, priced the three remedies on PR #42, and
warned that the index remedy conflicts with the product's acknowledged-duplicate
contract. This mission does not re-derive those claims; it takes them as inputs and
spends its time on four new things:

| new work | where |
| --- | --- |
| the product semantics of acknowledgement, read out of the code and stated precisely | §2 |
| a 17-row writer inventory covering ORM, bulk, raw SQL, migrations, commands and the repair path | §3, `AI02_UNIVERSAL_WRITER_INVENTORY.csv` |
| a fourth architecture (D) implemented as a migration + service protocol, and measured head-to-head with A/B+/C on one 31-trial matrix | §4–§6, patch 05 |
| independent verification of AI-01's two corrections, on the original failing cases, plus the three new defects | §3.2, §7 |

Environments (all measured here, not recalled):

* PostgreSQL **16.2** (`pgserver` wheel), private cluster on port 55470,
  `track_commit_timestamp=on`, `log_lock_waits=on`, `deadlock_timeout=200ms`.
* Candidate B tree `0d5be25` (`38c05aca`) with the **Django 5.2.20** its
  `requirements.txt` pins; PR #35 `11149f7` also on 5.2.20.
* Every query in this report comes from a live database in this sandbox; the probe files
  and suite logs are in `ai02_universal_evidence/`.

Honest limitation up front: **one sandbox, one machine, two CPUs.** The concurrency
results are reproducible here (`reproduce` instructions in §11) and were reproduced
twice for the headline race, but a zero-failure result is never a proof of
impossibility — see §9.

---

## 2. What the product actually promises (semantics, from the code)

Read from `catalog/manual_entry.py`, `catalog/manual_views.py`, `catalog/manual_forms.py`,
`catalog/models.py`, `catalog/duplicates.py` on Candidate B.

**Path convention.** Those paths exist on Candidate B `0d5be25` and on PRs #35/#42. They do
**not** all exist on this deliverable branch, which sits on `main` (`ba774e8`) where
`catalog/manual_entry.py` and `catalog/duplicates.py` have never existed — a second, local
confirmation of §2.10. The same applies to `catalog/irc_guard.py`, which exists only in the
experimental patch (`ai02_universal_evidence/migrations/irc_guard.py` is the readable copy).

**2.1 What counts as an IRC duplicate.** Two kinds are *blocking*: `irc` — equal
`irc_normalized` values (normalised by `normalize_search`: NFKC, case-folded, Arabic
letter unification, tatweel and diacritics removed); and `identity` — equal normalised
`name_fa`, `manufacturer`, `strength`, `dosage_form`, `package_description`. A third kind,
`possible`, is name+manufacturer with a differing package identity; it is shown as
evidence and never blocks. A **blank** `irc_normalized` is not an identity at all: blank
IRCs may repeat freely, and the D guard keeps that behaviour
(`probe: s_blank_irc_duplicates_allowed`, and `s_unprojectable_irc_not_refused` for an IRC
that normalises away, such as a tatweel-only string).

**2.2 What an acknowledged duplicate is.** The write service takes
`acknowledge_duplicates=True`. When blocking duplicates exist and the flag is set, the
write proceeds instead of raising `DuplicateAcknowledgementRequired`. The flag is
supplied by a checkbox on the manual-entry form (`PresentationEntryForm`), so the
authoring act is: submit → 409 with the duplicate list → tick the box → resubmit.

**2.3 Who may acknowledge.** Whoever may perform the write: staff with
`catalog.view_productpresentation` + `catalog.add_productpresentation` (create) or
`catalog.change_productpresentation` (edit), re-verified against the database at write
time by `recheck_actor` (ADR 0198). There is no separate "acknowledger" permission.

**2.4 Where the acknowledgement is persisted.** Only inside the revision JSON:
`PresentationRevision.changes['duplicates_acknowledged'] = {'old': None, 'new': [pk, ...]}`
(`manual_entry.py:179` and `:209`). There is **no column, no table and no index** for it,
so it cannot be queried without scanning revisions, and it is not a first-class object.

**2.5 What the acknowledgement applies to.** A **list of presentation pks that existed at
that moment** — not an IRC identity and not a pair. A later fourth record with the same
IRC needs its own acknowledgement; acknowledging does not mark the identity as
"multi-holder".

**2.6 Can it become unacknowledged.** Not through any code path: revisions cannot be
edited or deleted through the model (`PresentationRevision.save/delete` raise), and
there is no revocation function. Administratively, a direct SQL `DELETE` on the revision
table would remove the evidence — the model guards against the application, not against a
DBA.

**2.7 Can one workflow acknowledge and another create.** Only create, edit and CSV import
run the check. **CSV import never acknowledges**: a duplicate row is *skipped and
reported*. Model saves, `bulk_create`, queryset updates and raw SQL neither check nor
record anything — that is the gap this mission is about.

**2.8 What happens to the acknowledgement when the IRC changes later.** Nothing. The
revision keeps pointing at the pks that once collided; the new IRC may collide with a
different record without a new acknowledgement, and the old collision may no longer
exist. The acknowledgement is therefore *historic evidence of a decision*, not a live
statement about the data.

**2.9 Are revisions always written.** On the service paths, yes: the revision is created
in the same transaction, so a failed revision write rolls the record back (measured:
`s_revision_failure_rolls_back`). On every other path (model, bulk, raw SQL, repair) no
revision and no audit row is produced at all.

### 2.10 Where the contract lives — and this matters for the decision

Checked with
`git grep` on every live head:

| ref | `DuplicateAcknowledgementRequired` in `catalog/` | `test_duplicate_irc_requires_acknowledgement` |
| --- | --- | --- |
| `main` `ba774e8` | **absent** | **absent** |
| PR #35 `11149f7` | 5 + 3 + 2 occurrences (`manual_entry.py`, `manual_views.py`, `test_manual_entry.py`) | present |
| PR #42 `d66efef` | present | present |
| Candidate B `0d5be25` | present | present |

So the acknowledged-duplicate contract is **not yet a shipped product semantic**: it exists
only on the unmerged #35/#42 line. Everything in 2.1–2.9 describes what *will* ship if
those pull requests merge, and everything in §5 constrains itself to it. If the owner
decides against it, the cheapest moment to decide is now — nothing on `main` depends on it.
That option is registered as **D-1** and is not taken.

**Constraint taken as given.** This contract was not changed by this mission. The D
architecture below is designed *around* it: it keeps "duplicates may exist after explicit
acknowledgement" and makes that acknowledgement a database-visible act with durable
evidence, instead of a JSON field written by one of several writers.

---

## 3. The universal writer inventory

Full table: **`AI02_UNIVERSAL_WRITER_INVENTORY.csv`** (17 rows, one per path, with file,
symbol, transaction boundary, validation, lock, revision behaviour, whether it can bypass
the duplicate check, whether it can duplicate under concurrency, and what each remedy
does to it). Summary of what it establishes:

| # | path | checks duplicates? | can create a duplicate under concurrency? |
| --- | --- | --- | --- |
| W01 | `create_presentation` | yes | **yes** (23/31 and 12/31 trials in two runs) |
| W02 | `update_presentation` | yes, excluding own pk | **yes** (10/31; 13/31 in a second run) |
| W03 | `import_rows` | yes per row | **yes**, and a refusal in the middle used to abort the batch |
| W04 | CSV confirm view | delegates | no for one session (the only lock in the code base is keyed on the staff session) |
| W05 | `projection_repair.apply_projection` | **no** | **yes — it can create the duplicate itself** (N-2) |
| W06 | `repair_catalog_projection` command | delegates to W05 | same as W05 |
| W07 | `ProductPresentation.save()` | **no** | **yes** (31/31) |
| W08 | `save(update_fields=[...])` | **no** | **yes** (previous audit probe J: 5/5) |
| W09 | `bulk_create` | **no** | **yes** (31/31) **and** it can write an IRC with a blank projection (N-1) |
| W10 | `bulk_update` | **no** | yes when `irc_normalized` is in the payload |
| W11 | `QuerySet.update()` | **no** | **yes** (probe: update into an existing identity succeeded) |
| W12 | raw SQL / `COPY` | **no** | **yes** (probe: raw INSERT of a duplicate succeeded) |
| W13 | migrations and data repairs | no | not during a migration, but nothing prevents it |
| W14 | `identity.create_package` | **no** | **yes**; no remedy on the table covers it |
| W15 | package revise/review | n/a | revisions repeat the parent IRC by design |
| W16 | Django admin | n/a | not registered at all (checked) |
| W17 | `pricing/importer.py` | reads only | why blank projections matter: it looks products up by `irc_normalized` |

### 3.1 The three findings that came out of the inventory

**N-1 — a raw IRC with a blank projection is a legal row, and it blinds everything.**
`Model.save()` always computes `irc_normalized`; `bulk_create`, `bulk_update`, queryset
updates and raw SQL do not. A row written that way has an IRC that no duplicate check can
see, no search can match, and the pricing importer cannot find. Measured:
`bulk_create` of a row carrying `irc='IRC-GUARD-4'` and no projection succeeded on the
baseline and on B+ (`irc_guard_probe` scenario `s_bulk_create_without_projection`).

**N-2 — the projection-repair path can create a duplicate.** Repair exists to rewrite
derived columns for one row under a signed token. A row whose raw IRC already matches
another row but whose projection is blank or stale is exactly "stale projection, correct
source"; repairing it creates the second holder of one identity. Measured on the
baseline: identity rows 1 → 2, repair applied, no error. On B+ and D the repair is
refused, but as a **raw `IntegrityError`** in both cases, because
`write_conflict_boundary` does not translate 23505 — an operator sees a database error,
not a product error (`probes/repair-stale-*.json`).

**N-4 — a legitimate IRC correction (swap) is impossible under B+.**
Two records whose IRC codes were entered swapped have to be corrected by exchanging them.
On the baseline the server performs both edits and records nothing. On **B+ both edits are
refused**, even with `acknowledge_duplicates=True`, because the index forbids the transient
duplicate that any swap requires (`a→B` while `b` still holds `B`). On **D both edits
commit** and each admission is recorded with the pk it collided with — the operator gets
the correction *and* the evidence. A three-step workaround exists for B+ (park one record
on a temporary IRC), but it is an operator procedure, not a product behaviour.

**N-5 — the repository's own schema-inspection policy rejects a partial unique index.**
`daroobank/test_postgresql_inspection.py` runs the project's PostgreSQL inspection over the
migrated schema and asserts `status == 'no_selected_issues'`. With D applied the status is
`attention`: `unsupported_unique_constraints` is 1 (it is 0 on the control), because the
partial index on `IrcHolder` is not a plain `unique_together`-shaped constraint the policy
recognises. Twelve assertions in the suite fail for this single reason. Either the policy
learns the new constraint (a small, explicit allow-list entry with a comment), or the index
is created by `RunSQL` instead of a model `UniqueConstraint` — which trades a policy failure
for an invisible-unmanaged-index failure. This is a **governance decision, not a defect**,
and it is registered as **D-7**.

**N-3 — AI-01's synonym bound stops at the service.** `PresentationSynonym.save()`
normalises and writes; it does not check the length. A direct ORM write of an
expansion-producing term still reaches `varchar(200)` and raises `DataError` on **both**
PR #35 and Candidate B. The D tree adds a model-level bound, which turns it into a
`ValidationError` (measured in the same probe).

---

## 4. The four remedies, evaluated on one matrix

All numbers below are from **31 trials per scenario**, two real PostgreSQL sessions per
trial (threads with their own connections), on the same cluster, against Candidate B and
three derivative trees.

| scenario (31 trials) | baseline (Candidate B) | B+ (index + savepoints) | C (global lock) | **D (registry + trigger)** |
| --- | --- | --- | --- | --- |
| create vs create, barrier | **23/31 two rows** (second run 12/31) | 0/31 | 0/31 | **0/31** |
| create vs create, no barrier | **26/31** | 0/31 | 0/31 | **0/31** |
| update vs update, two different rows → one IRC | **10/31** (second run 13/31) | 0/31 | 0/31 | **0/31** |
| direct model save vs model save | **31/31** | 0/31 | **31/31** | **0/31** |
| `bulk_create` vs `bulk_create` | **31/31** | 0/31 | **31/31** | **0/31** |
| unrelated create, no contention | 6.1 ms median | 6.1 ms | 6.2 ms | 7.1 ms |
| 10 unrelated creates, server idle (median / max) | 6.1 / 6.7 ms | 6.1 / 7.1 ms | 6.2 / 7.0 ms | 7.1 / 8.5 ms |
| unrelated create behind a **250 ms** lock (**only C measured**) | not run | not run | **260.6 ms** median (max 263.2) | **not run** |

Outcome composition, which matters as much as the row count:

* baseline: both sessions usually commit (54 committed / 8 refusals in one run).
* B+, D and C: **31 committed + 31 refusals** — one writer wins, the other gets the
  product's own `DuplicateAcknowledgementRequired` on the service paths, and a raw
  `IntegrityError` on the model/bulk paths (B+ and D only; on C the model/bulk paths
  simply commit).
* D additionally writes an **evidence row** for every admitted duplicate, and the
  acknowledged race (both sessions passing `acknowledge_duplicates=True`) ended with
  **31/31 trials holding two rows, both committed** — the acknowledged-duplicate contract
  survives the guard.

### 4.1 What each remedy is, in one line

* **A — per-identity advisory lock inside the service.** Protects W01–W04 only. A writer
  that never enters the service is not serialised at all. Measured previously; not
  re-measured here because the mission's matrix already shows the structural point (C,
  which is strictly stronger than A, still loses the model and bulk paths).
* **B — partial unique index** (`irc_normalized <> ''`). Universal, but removes the
  acknowledged-duplicate capability, and cannot be applied to data that already holds a
  duplicate (§6.3).
* **B+ — B plus savepoints and error translation.** Same reach, product-shaped errors on
  the service paths. Still removes the acknowledgement capability; still cannot be applied
  to dirty data.
* **C — one global transaction-level advisory lock in the service.** Protects W01–W03,
  is blind to model/bulk/raw/repair, and makes every writer queue behind the slowest one
  (260 ms measured for a 250 ms writer).
* **D — see §5.** Universal, contract-preserving, ~1.4 ms overhead, no head-of-line
  queueing.

---

## 5. Architecture D — an acknowledgement registry the database enforces

### 5.1 Objects

```
catalog_ircholder(id, irc_normalized, presentation_id UNIQUE, ack_token NULL, created_at)
    UNIQUE INDEX ON (irc_normalized) WHERE ack_token IS NULL
catalog_ircacknowledgement(id, presentation_id, irc_normalized, token, actor, txid, duplicate_of, recorded_at)
    append-only (BEFORE UPDATE trigger raises)
triggers on catalog_productpresentation:
    AFTER INSERT                        -> catalog_ircholder_sync()
    AFTER UPDATE OF irc_normalized      -> catalog_ircholder_sync()
    BEFORE INSERT / BEFORE UPDATE OF irc, irc_normalized
                                        -> catalog_irc_projection_required()
```

### 5.2 The invariant, and why it survives concurrency

*Exactly one presentation may hold an IRC **without** an acknowledgement token; any number
may hold it **with** one.* That is a **partial unique index**, so it is enforced by
PostgreSQL at index level: two sessions racing to insert the same IRC both write a holder
row and one of them fails, no matter how the reads were interleaved. This is the crucial
difference from every service-level check, including option A: a check followed by an
insert at `READ COMMITTED` can be raced; a unique index cannot.

The trigger adds three things the index cannot express:

1. it **derives** the holder row from the presentation write itself, so no writer has to
   know the registry exists;
2. it **admits** a duplicate only when the transaction has set `daroobank.irc_ack`, and
   otherwise raises a refusal with the constraint name, the IRC and the holding pk;
3. it **records** the admission in the append-only evidence table, in the same
   transaction, with the token, the database user, the transaction id and the pk it
   duplicates.

### 5.3 The application protocol

`catalog/irc_guard.py`:

* `acknowledging_duplicates(actor, reason, irc_normalized, duplicate_pks)` sets the
  transaction-local `daroobank.irc_ack` to `ack:<sha256(actor|reason|irc|pks|nonce)[:40]>`;
* `clearing_acknowledgement()` sets it to `''`. **Every non-acknowledged write goes
  through this**, because the setting is transaction-local: without the reset, one
  acknowledged row inside a CSV batch would authorise every later row of the same batch
  (measured: `s_token_does_not_leak_within_transaction`).
* `is_duplicate_violation(exc)` recognises the refusal via psycopg's
  `diag.constraint_name`, with a message-text fallback. The first version used only the
  text and **5 of 31 refusals escaped as raw `IntegrityError`**; with the diagnostic route
  the same campaign reported 0 escapes. The worklog records the change.

`create_presentation` / `update_presentation` wrap the save in a **savepoint** and
translate the refusal: with `acknowledge_duplicates=False` it becomes
`DuplicateAcknowledgementRequired` (the 409 page with the duplicate list); with
`acknowledge_duplicates=True` and a lost race it re-reads the duplicates once and retries
under a token. A failure inside a transaction without a savepoint would leave the
transaction unusable — the earlier AI-02 mission hit exactly that, and the savepoint is
what makes the translation possible.

### 5.4 What D does *not* do

* It does not cover **identity packages** (`catalog_identitypackagedraft`), which have the
  same projection, no duplicate check, and cannot take a unique index while revisions
  repeat the parent IRC. Same gap as every other remedy; stated, not papered over.
* It does not stop a writer that **deliberately sets** `daroobank.irc_ack`. The guard
  enforces "no unacknowledged duplicate", not "no duplicate"; a raw write with the setting
  is *admitted and recorded* (measured: `s_raw_sql_with_token`). That is the honest
  boundary of a database-level protocol that any SQL author can speak.
* It does not survive `session_replication_role = replica` (superuser) or `TRUNCATE`
  (triggers do not fire), and `COPY` is covered only because row triggers fire for it.
* The token is a **statement of intent**, not an authorisation: it is not signed by the
  application and the database cannot verify who produced it. The actor recorded in the
  evidence row is the **database user**, i.e. the application's connection, not the staff
  user. The staff identity lives in the revision the service writes; the two are
  correlated only by the token string.
* The mixed fuzz produced **4 deadlocks in 45 s on B+** at four threads (1, 1, 2 across
  three runs; only the first run's file is preserved — `probes/README.md`) and **18 deadlocks in 45 s at eight threads**, against **zero on D in every
  run including 8 × 45 s** (§6.4). That is an observation, not a guarantee, and the swap
  case (N-4) shows the mechanism B+ cannot survive.
* It adds a second copy of the identity state (the registry) that must be kept consistent;
  the invariant is protected by the triggers, and `inspect_catalog_irc`-style checks can
  verify it, but a direct `DELETE FROM catalog_ircholder` would silently loosen it for the
  rows it removed (the next write for that IRC would find no holder).

---

## 6. Measured evidence

### 6.1 The guard's own scenarios

`harness/irc_guard_probe.py` runs **21 scenarios** against a live database and **all 21
pass** (`probes/guard-scenarios-and-races-31.json`): service create (refused / admitted),
model save (refused / admitted with token / refused in autocommit), `bulk_create` (blank
projection refused; correct projection refused as duplicate; two duplicates in one
statement refused atomically), queryset update, raw SQL (refused; admitted with token and
recorded), update moving an identity, update into an occupied identity (refused /
admitted), blank IRC, rollback leaving no holder or evidence, revision failure rolling the
row back, evidence immutability, and token non-leakage.

### 6.2 Concurrency, 31 trials per scenario

Reported in §4. Two additional facts:

* **No deadlock was observed** in any trial on any tree, with `log_lock_waits` on and
  `deadlock_timeout=200ms`. The index waits are short and ordered by key.
* **Run-to-run variance is real**: the same baseline scenario produced 23/31 and 12/31 in
  two runs of 31 trials. A single 31-trial run is a sample, not a constant; the report
  quotes both values wherever both exist.

### 6.3 Migration behaviour on populated data

| step | D | B+ |
| --- | --- | --- |
| forward onto data containing a duplicate | **OK**: 3 holders, 2 unacknowledged, 1 acknowledged with `migration:pre-existing-duplicate`, 1 evidence row | **fails**: `could not create unique index … Key (irc_normalized)=(dup-1) is duplicated` |
| rollback to `0010` | OK: tables and triggers removed, 3 rows preserved | n/a (never applied) |
| re-forward | OK, identical registry | n/a |

The D backfill is deliberately conservative: the **lowest pk** keeps the identity, every
other row becomes an acknowledged duplicate with a migration token, so nothing is deleted
and nothing is silently merged. B+ has no such option — it needs the duplicates gone
before it can even be applied.

---

The whole sequence above was executed a second time, from `ai02_universal_evidence/reproduce.sh`,
on a database built by the script itself (two rows created through the model on schema
`0010`, one shared IRC `dup-1`): forward `0011` → 2 holders, **1 acknowledged**
(`migration:pre-existing-duplicate`); rollback → **0 tables, 0 triggers, 2 rows kept**;
re-forward → 2 holders, 1 acknowledged. Same result, different row count, different
operator procedure.

### 6.4 The same load on all three trees

Eight threads, forty-five seconds, the same six writer paths aimed at three IRCs — the
heaviest sample in this mission (`probes/fuzz-*-8t45s.json`):

| tree | deadlocks | rows holding the three IRCs | invariant |
| --- | --- | --- | --- |
| baseline (Candidate B) | 0 | **10 856** (3 579 / 3 629 / 3 648) | destroyed — every non-service path committed 3 550–3 668 times |
| B⁺ (unique index) | **18** | 3 | held, but at the price of repeated deadlocks on `queryset.update()` |
| D (registry) | **0** | 3 | held: one holder per identity, exactly one unacknowledged |

The three numbers side by side are the whole argument. The baseline does not deadlock
because it never contends for anything — it simply writes duplicates. B⁺ stops the
duplicates and creates contention that PostgreSQL resolves by killing transactions, which
the application does not catch (the fuzz counts them as `queryset_update:deadlock`). D stops
the duplicates *without* the contention, because the guard's lock order is the index's own
(one row in `IrcHolder` per identity, taken in a single statement).

### 6.5 A correction to my own latency table

An earlier summary in this mission compared four latency figures as if they came from one
measurement. They do not, and the difference matters:

| number | what it actually is | evidence |
| --- | --- | --- |
| baseline 6.1 / 6.7 ms, B⁺ 6.1 / 7.1, C 6.2 / 7.0, D 7.1 / 8.5 | `unrelated_latency`: ten creates on an **idle** server, median / max | `probes/race-*.json`, key `unrelated_latency` |
| C 260.6 ms median, 263.2 max | `hold_lock_latency`: seven creates while another session holds the single-writer lock for **250 ms** | `probes/race-C-candB.json`, key `hold_lock_latency` |
| "D 8.1 ms" | **withdrawn.** No preserved probe produced it; it was quoted from a run whose output is not in this bundle | — |

So the honest statement is: on an idle server every candidate costs the same (within
noise), and behind a held lock C blocks for the lock's full duration because that is what C
is.

**The missing measurement was taken afterwards**, in a rebuilt environment (a second
sandbox: a fresh PostgreSQL 16.2 cluster, Django 5.2.20, Candidate B re-fetched from
`origin` and the D tree rebuilt by applying the patch — so this is an independent
reproduction of the tree, not the original one). Harness:
`harness/latency_probe.py`; output: `probes/latency-idle-and-heldlock-*.json`. One session
holds `SELECT … FOR UPDATE` on **one identity's** `IrcHolder` row for 250 ms while another
session creates a record with a **different** IRC:

| measurement (two runs of 40 and 7 trials) | baseline | D |
| --- | --- | --- |
| service create, idle (median) | 7.17 / 6.77 ms | 9.14 / 7.51 ms |
| model save, idle (median) | 2.14 / 2.12 ms | 2.96 / 2.33 ms |
| unrelated create while another identity's row is held 250 ms (median; max) | 8.65 / 9.11 ms (max 10.18 / 11.40) | **10.57 / 11.72 ms (max 14.11 / 12.14)** |

D does **not** wait for the hold: its contention is per identity, which is the property C
lacks. The price of the guard on a legitimate write is small and noisy on a two-core box —
about 1–2 ms median on a service create (which also writes a revision and a registry row),
0.2–0.8 ms on a direct model save. The holder's backend pid (1758 / 1775) is recorded in
each file, so the wait is attributed to a real session rather than to a stopwatch.

C's 260.6 ms came from a different probe (`race_probe.py`, holding the **global** advisory
lock). The two are not the same instrument; they answer the same question — "does an
unrelated writer wait for the holder" — and the answers differ by two orders of magnitude.

## 7. AI-01's corrections, verified independently

Probe: `harness/ai01_findings_probe.py`, run on PR #35 `11149f7` and on Candidate B
`0d5be25` (`probes/ai01-findings-*.json`).

**Finding A — bounded exact-IRC lookup.** 50 rows whose name contains the prospective
name, plus one exact-IRC row at a higher pk.

| tree | candidates returned | exact IRC found | `blocking_duplicates` | probe file |
| --- | --- | --- | --- | --- |
| PR #35 `11149f7` | 0 | **no** (the exact-IRC row, pk 108 in that run, is invisible) | **0** | `probes/ai01-findings-pr35.json` |
| Candidate B `0d5be25` | 1 | **yes** (pk 105) | **1** | `probes/ai01-findings-candB.json` |
| Candidate B + patch 05 | 1 | **yes** (pk 406) | **1** | `probes/ai01-findings-candB-d.json` |

The primary keys differ between runs because each run inserts its own rows into a shared
sequence; the pk is not the claim, the *visibility* is. (The database-free regression
module reproduces the same shape with a synthetic pk of 51 — see
`AI02_CANDIDATE_B_INDEPENDENT_VALIDATION.md` §4.1 — so "pk 51" in that document belongs to
the fake fixture, not to these probes.)

The defect reproduces exactly as reported, and AI-01's correction fixes it: exact matches
are fetched first and name-substring candidates only fill the remaining slots. Note what
this does *not* do: it makes the **evidence** complete, it does not make the **write**
safe — the race is untouched, which §4 measures.

**Finding B — normalized synonym length.** `term_normalized` is `varchar(200)`; NFKC
expands (U+FDFA: 1 character → 18).

| case | PR #35 | Candidate B |
| --- | --- | --- |
| 200 raw characters | accepted | accepted |
| 201 raw characters | refused (raw length) | refused (raw length) |
| 11 ligatures → 198 normalised | accepted | accepted |
| 12 ligatures → 216 normalised | **`DataError: value too long for type character varying(200)`** | refused at validation |
| 100 `ﬁ` → exactly 200 | accepted | accepted (boundary exact) |
| 101 `ﬁ` → 202 normalised | **`DataError`** | refused at validation |
| 200 ligatures → 3600 normalised | **`DataError`** | refused at validation |
| direct `PresentationSynonym.save()` with 12 ligatures | `DataError` | **`DataError` (still)** |

So the correction is right where it was aimed (the service), and **incomplete at the model
boundary** — that is N-3, above. The D patch adds the model bound and turns the last row
into a `ValidationError`.

---

## 8. Candidate B compatibility: the combined candidate

Candidate B already contains PR #34 (Django 5.2.20) and both AI-01 corrections, so the
combined candidate required by the mission is **Candidate B + D**: tree
`/tmp/ai02z/candB-d`, delivered as `patches/05_irc_acknowledgement_registry.patch`
(4 files), verified to apply cleanly to `0d5be25` and to reproduce the tested tree
byte-for-byte.

* migration graph: `0011_irc_acknowledgement_registry` depends on
  `0010_identitypackage_irc_normalized`; `migrate --plan` on the combined tree is linear
  (no second leaf, because this branch does not carry a competing `0011`).
* fresh migrate: OK (§6.3), populate, rollback, re-forward: OK.
* suites: see `AI02_CANDIDATE_B_INDEPENDENT_VALIDATION.md` and
  `AI02_IRC_REGRESSION_TEST_MATRIX.md` — including the failure classification, which
  distinguishes baseline-environment failures from candidate-introduced ones.
* browser tests: **not run** in this sandbox (no browser binary installed); stated as a
  gap, not as a pass.
* encrypted restore: not performed against a real backup; the repository's own
  restore-related test modules are included in the suite result and classified there.

---

## 9. Unresolved limitations and what the owner must decide

**Limitations of this work** (nothing here is claimed beyond what was measured):

1. One machine, two CPUs, one PostgreSQL version. The concurrency numbers are not a
   capacity plan.
2. Zero duplicates in 31 trials is evidence of a *mechanism* (a unique index), not a proof
   of impossibility; the mechanism argument is the stronger claim, and it is stated as
   such.
3. Option C's latency figure (260 ms behind a 250 ms writer) measures head-of-line
   blocking under a synthetic hold; real batches are longer.
4. The guard does not cover identity packages, and does not stop a writer that sets the
   token deliberately or disables triggers as a superuser.
5. The evidence row records the *database* user, not the staff user; the correlation with
   the staff identity lives in the revision.
6. Browser/E2E and real back-and-restore were not exercised.
7. The writer inventory is a source audit plus targeted probes; a path that never appears
   in the repository cannot be inventoried. `W16` (Django admin) was checked and does not
   exist.

**What the owner has to decide** (register: `AI02_OWNER_DECISION_REGISTER.md`):

* **D-1 — the contract.** Keep "acknowledged duplicates are legitimate" (⇒ D, or B+ with
  a policy replacement for the acknowledgement workflow), or abolish it (⇒ B+, preceded by
  a data census and cleanup).
* **D-2 — the residual paths.** Accept that identity packages stay unprotected, or
  commission a second design for them (the revision model repeats the parent IRC, so this
  needs a schema decision, not a lock).
* **D-3 — the token boundary.** Accept that a raw SQL author can acknowledge a duplicate
  (recorded, auditable) or require a stronger protocol (a signed token checked by the
  trigger against a server-held secret — possible, more moving parts, not built here).
* **D-4 — migration timing.** D can be applied to dirty data; B+ cannot. If B+ is chosen,
  the census and cleanup are prerequisites, and the window must be planned.
* **D-5 — the three new defects.** N-1, N-2 and N-3 are independent of the remedy choice
  and can be fixed on their own (the D patch shows how for N-1 and N-3; N-2 needs the
  repair path to map 23505 and to refuse identity collisions explicitly).

---

## 10. Deliverables map

| item | where |
| --- | --- |
| this report | `AI02_FINAL_UNIVERSAL_IRC_INTEGRITY_ARCHITECTURE.md` |
| writer inventory (17 paths) | `AI02_UNIVERSAL_WRITER_INVENTORY.csv` |
| architecture comparison | `AI02_IRC_ARCHITECTURE_COMPARISON.md` |
| regression / test matrix | `AI02_IRC_REGRESSION_TEST_MATRIX.md` |
| Candidate B independent validation | `AI02_CANDIDATE_B_INDEPENDENT_VALIDATION.md` |
| owner decision register | `AI02_OWNER_DECISION_REGISTER.md` |
| experimental patch (D) | `ai02_universal_evidence/patches/05_irc_acknowledgement_registry.patch` |
| migration + protocol source | `ai02_universal_evidence/migrations/` |
| harness (6 probes) | `ai02_universal_evidence/harness/` |
| portable database-free regression module (AI-01 findings A and B) | `ai02_universal_evidence/regressions/` |
| probe JSON | `ai02_universal_evidence/probes/` |
| suite logs | `ai02_universal_evidence/suites/` |
| worklog (append-only) | `ai02_universal_evidence/logs/WORKLOG.tsv` |
| manifest (55 files, `sha256sum -c` verified) | `ai02_universal_evidence/SHA256SUMS.txt` |
| one-command reproduction on a clean machine | `ai02_universal_evidence/reproduce.sh` |
| closeout | `AI02_UNIVERSAL_CLOSEOUT.md` |
| evidence register (claim → file → verdict, incl. six corrections) | `AI02_EVIDENCE_REGISTER.md` |

## 11. Reproducing this on a clean machine

```bash
python3 -m venv venv && ./venv/bin/pip install -r requirements.txt && ./venv/bin/pip install pgserver
export PGBIN=$PWD/venv/lib/python3.11/site-packages/pgserver/pginstall/bin
$PGBIN/initdb -D ./pgdata -U ai02admin --auth=trust --locale=C -E UTF8
$PGBIN/pg_ctl -D ./pgdata -o "-p 55470 -k $PWD/sock -c fsync=off -c track_commit_timestamp=on" -l ./pg.log start
$PGBIN/createdb -p 55470 guard && ./venv/bin/python manage.py migrate
# D tree: apply patches/05_irc_acknowledgement_registry.patch to Candidate B first
python harness/irc_guard_probe.py --concurrency 31      # 21 scenarios + 2 x 31 races
python harness/race_probe.py --trials 31                # the §4 matrix
python harness/ai01_findings_probe.py                   # the §7 verification
python harness/repair_duplicate_probe.py                # N-2
python harness/swap_deadlock_probe.py                    # N-4
python harness/mixed_fuzz.py                             # 4 threads x 15 s, all six writer paths
```

Or simply run `ai02_universal_evidence/reproduce.sh`, which does all of the above from a
clean clone, including the dirty-data migration drill and both full suites.

## 12. Duration and worklog

Append-only worklog: `ai02_universal_evidence/logs/WORKLOG.tsv` (UTC, Unix epoch,
`/proc/uptime`, task description, artefact references).

**The 7 200-second floor was not reached.** Instrumented active time is **5 847 s** in two
segments, because the sandbox was lost mid-mission and the session resumed six hours later
in a new container; the gap is claimed as zero and labelled as such in the log. The mission
is therefore reported **`INCOMPLETE`** on the duration criterion, with every deliverable
listed in §10 complete, verified and pushed. The full measurement, the instrument used for
each segment, and what the under-count does not include are in §4 of
`AI02_UNIVERSAL_CLOSEOUT.md`.
