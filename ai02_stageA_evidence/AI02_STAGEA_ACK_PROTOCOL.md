# AI-02 Stage-A-D — acknowledgement protocol and trust boundary

Status: measured on the Stage-A baseline `3752aaeb` with the D series applied, on a
disposable PostgreSQL 16.2 cluster, 2026-12-28. Not a production-readiness claim.

This note answers one question precisely: **what does `daroobank.irc_ack` authorise,
who can set it, what evidence survives, and what remains outside the mechanism.**

## 1. The mechanism, in the order it executes

| Step | Object | Behaviour |
|---|---|---|
| 1 | `catalog.irc_guard.acknowledging_duplicates` (Python) | `set_config('daroobank.irc_ack', token, true)` — transaction-local |
| 2 | `catalog_irc_projection_sync` (BEFORE INSERT / BEFORE UPDATE OF `irc`, `irc_normalized`) | derives `irc_normalized` from `irc` with `catalog_irc_normalize`, refuses a projection that cannot fit 80 characters by name (`catalog_irc_projection_length`), refuses an undecidable input that carries no writer-supplied projection |
| 3 | `catalog_ircholder_sync` (AFTER INSERT OR UPDATE, migration `0012`) | moves/creates the claim in `catalog_ircholder`; raises `catalog_ircholder_single_unacknowledged` when another row already holds the code and no acknowledgement is present |
| 4 | same trigger | on an acknowledged duplicate, writes one append-only row into `catalog_ircacknowledgement` |
| 5 | partial unique index `catalog_ircholder_single_unacknowledged` | at most one holder per `irc_normalized` **without** an `ack_token`; this is the actual invariant and it holds under concurrency without any application lock |
| 6 | `catalog.irc_guard.clearing_acknowledgement` (Python) | `set_config(..., '', true)` on every write that is *not* an acknowledged duplicate |

The setting is transaction-local, so it cannot leak between requests, between rows of
one CSV batch, or across a rollback. Clearing it is not an optimisation: without the
clear, one acknowledged row in a batch would authorise every later row of that batch.
`catalog.test_irc_stage_a_guards.AcknowledgementSemanticsTests.test_clearing_the_setting_stops_authorising_later_rows`
pins that.

## 2. Who can set it

* **Any session that can execute SQL against the database.** `set_config` needs no
  privilege. A hand-written `SELECT set_config('daroobank.irc_ack', 'anything', true)`
  admits a duplicate; the trigger copies the literal into the evidence row, and the
  test `test_a_hand_written_setting_is_a_documented_bypass` measures exactly that.
* **Any service code path.** `acknowledging_duplicates` is a context manager, not a
  capability: nothing stops a future caller from using it without an owner decision.
  What the protocol guarantees is that such a caller leaves the same evidence a
  legitimate one does.
* **Not the anonymous reader, not the HTTP surface.** The setting is only reachable
  from application code or SQL; there is no request parameter, header or cookie that
  reaches it, and the acknowledgement token is generated inside the service from the
  actor, the reason and the target list.

Therefore the setting is an **authorisation convention inside the application**, and
the database records it. It is not an authentication boundary.

## 3. What the evidence row proves and does not prove

`catalog_ircacknowledgement` holds `presentation_id`, `irc_normalized`, `token`,
`actor`, `txid`, `duplicate_of`, `recorded_at`.

* `token` is a **40-hex digest** of `actor | reason | irc_normalized | sorted(duplicate_pks) | uuid4()`
  with an `ack:` prefix. It is opaque on purpose: it must not carry the editable reason
  into a table that any SQL reader can scan. The consequence is that the evidence row
  **cannot be read back to a reason** on its own.
* `actor` is `session_user` — the *database* role, not the Django user. The trigger
  cannot see `User`. `AcknowledgementSemanticsTests.test_unacknowledged_duplicate_is_refused_and_acknowledged_one_is_recorded`
  asserts that the row does not contain the application account.
* The application-side correlation is the `PresentationRevision` row written in the
  same transaction: it carries `editor`, `reason` and `changes['duplicates_acknowledged']`
  (the acknowledged primary keys). The link between the two is
  *(presentation, transaction)*: `txid` in the evidence row equals
  `pg_current_xact_id()` of that commit, and the revision row commits with it.

So: **the evidence proves that an acknowledgement happened, in which transaction, for
which code, naming which existing claim — and the application trail proves who asked
and why.** Neither half is sufficient alone; this is stated rather than glossed.

## 4. Actions the mechanism now refuses, measured

| Action | Result | Where |
|---|---|---|
| second unacknowledged insert of a held code | `IntegrityError` naming `catalog_ircholder_single_unacknowledged` | `AcknowledgementSemanticsTests` |
| the same through `COPY` | same refusal, driver error re-wrapped by the test | `CopyAndBulkBypassTests.test_copy_of_a_duplicate_is_refused` |
| UPDATE of an evidence row | `23514` naming `catalog_ircacknowledgement_immutable` (migration `0014` restates 0011's bare `RAISE`) | `test_evidence_is_append_only` |
| DELETE of an evidence row | `23514` naming `catalog_ircacknowledgement_immutable` | same test |
| DELETE of a presentation that has evidence | refused, because the evidence row's `ON DELETE CASCADE` reaches a protected row | `catalog.test_quality_irc.test_deleted_continuation_row_and_missing_anchor` fixture note |
| swap of two codes | allowed **only** through `catalog.manual_entry.swap_irc`, which acknowledges, locks both rows in primary-key order, writes two revisions, and then clears both claims so the index protects the exchanged codes again | `SwapTests` (5 tests) |

The delete-on-cascade consequence is deliberate and owner-visible: **a record that was
accepted as a duplicate cannot be deleted while its evidence exists.** The alternative —
letting the cascade delete the evidence — would make "append-only" a word instead of a
property.

## 5. The residual trust boundary — what a superuser can still do

Measured, not argued away. The probes live in
`catalog/test_irc_stage_a_guards.SuperuserBoundaryTests` and `TruncateBoundaryTests`
and are skipped automatically when the test role is not a superuser.

1. **`SET session_replication_role = replica`** switches *every* user trigger off in the
   session. One setting defeats both the guard and the derivation: the row is stored
   with the projection the writer sent (blank), claims nothing, and records no
   evidence. Measured in `test_replica_role_admits_an_unacknowledged_duplicate`.
2. **`ALTER TABLE ... DISABLE TRIGGER USER`** does the same durably for every session
   until it is re-enabled. The schema inspector reports disabled triggers as
   `disabled_triggers`; on a clean Stage-A-D database that count is 0.
3. **`TRUNCATE catalog_productpresentation CASCADE`** by the table owner removes the
   rows *and* their claims and evidence. Nothing false survives (a claim cannot outlive
   its row), but the history that would have made the loss visible is gone with it.
   Inside a transaction with queued row-trigger events PostgreSQL refuses the TRUNCATE
   outright — measured too, because a refusal that depends on transaction state is
   worth knowing.
4. **Dropping the partial unique index or the trigger functions** is available to the
   owner. The inspector then reports `missing_partial_unique_indexes` (new in this
   stage) or `disabled_triggers`, so the *next* inspection notices even though no write
   was refused at the time.
5. **Writing the GUC directly** (§2).

The honest statement is therefore: *the invariant is enforced against every writer that
goes through PostgreSQL's normal trigger path, including bulk, raw SQL and `COPY`; it
is not enforced against a role that may disable the mechanism, and that role is the
database owner/superuser.* No configuration in this repository removes that role —
PostgreSQL has no way to make a superuser bound by a trigger it can disable.

## 6. Correlated review duties (owner)

1. Review `catalog_ircacknowledgement` joined to `catalog_presentationrevision` on
   `presentation_id` and `txid` for acknowledgements whose revision reason does not
   describe a duplicate decision.
2. Review `catalog_ircholder` rows whose `ack_token` is `NULL` but whose code is also
   present in `catalog_identitypackage_irc_census` — a package claim and a catalog
   claim of one identity is a business question, not a database error.
3. Re-run `manage.py inspect_postgresql_schema` and compare
   `disabled_triggers`, `missing_partial_unique_indexes` and
   `session_replication_role_replica` against the previous run; a change is the signal
   this document cannot give you.
4. Treat a `migration:legacy-projection-backfill` token as a migration decision, not an
   owner decision: it names the rows the backfill found sharing a code before the
   guards existed, and the owner decides which of them is the canonical record.

## 7. What is *not* claimed

* No claim that an acknowledgement is "approved" — the protocol records who wrote it at
  the application layer and when, not that a second person agreed.
* No claim that the token is unguessable-to-an-adversary-with-write-access: it contains
  a `uuid4()` but it is not a secret, it is an identifier.
* No claim that deleting rows is impossible: §5.3.
* No claim of protection against a superuser: §5.
