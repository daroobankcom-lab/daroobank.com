# AI-01 integration handoff — the acknowledgement protocol, exactly as implemented

Candidate tree: **`72e9d329dbd00c4f99b65d92619ca35b26ea3aca`** (base `3752aaeb` + patches `05`–`11`).
Everything below is quoted from that tree; the module paths are the import paths.
This document is the contract. If your code needs something it does not name, ask before assuming.

## 1. What you import, and from where

| Name | Module | Kind |
|---|---|---|
| `find_duplicates` | `catalog.duplicates` | function |
| `blocking_duplicates` | `catalog.duplicates` | function |
| `DuplicateAcknowledgementRequired` | `catalog.manual_entry` | exception (subclass of `ManualEntryError`, itself a `ValueError`) |
| `acknowledging_duplicates` | `catalog.irc_guard` | class used as a context manager |
| `clearing_acknowledgement` | `catalog.irc_guard` | class used as a context manager |
| `is_duplicate_violation`, `is_synonym_length_violation`, `is_projection_length_violation` | `catalog.irc_guard` | predicates over `IntegrityError` |
| `swap_irc` | `catalog.manual_entry` | function |
| `ProjectionRepairConflict` | `catalog.projection_repair` | exception (subclass of `ProjectionRepairError`, a `ValueError`) |
| `preview_projection`, `apply_projection` | `catalog.projection_repair` | functions (command behind them: `manage.py repair_catalog_projection`) |

`catalog.irc_guard` also exports the three constraint names as constants, because you will
match on them: `DUPLICATE_CONSTRAINT = 'catalog_ircholder_single_unacknowledged'`,
`SYNONYM_LENGTH_CONSTRAINT = 'catalog_synonym_normalized_length'`,
`PROJECTION_LENGTH_CONSTRAINT = 'catalog_irc_projection_length'`.

## 2. `find_duplicates` and `blocking_duplicates`

```python
find_duplicates(values, *, exclude_pk=None) -> list[dict]
blocking_duplicates(values, *, exclude_pk=None) -> list[dict]
```

* `values` is a mapping of prospective field values. Only `irc`, `name_fa`, `manufacturer`,
  `strength`, `dosage_form` and `package_description` are read; missing keys are treated as `''`.
  Values are normalized with `catalog.normalization.normalize_search` before comparison.
* Each item is `{'presentation': <ProductPresentation>, 'kind': str, 'fields': tuple[str, ...]}`.
  `kind` is one of:
  * `'irc'` — the candidate holds the same normalized IRC (`fields == ('irc',)`);
  * `'identity'` — same normalized name and manufacturer and identical package identity
    (`strength`, `dosage_form`, `package_description`), `fields == IDENTITY_FIELDS`;
  * `'possible'` — same normalized name (and manufacturer, when you supplied one) but a
    differing package identity; `fields` is the tuple of differing identity fields.
* **Bound: 50 candidates maximum** (`MAX_DUPLICATE_CANDIDATES`). Exact-IRC matches are collected
  first and take slots before name-substring matches, so 50 earlier same-name rows cannot crowd
  out the exact IRC match. Do not assume "all duplicates" — assume "at most 50, exact IRC first".
* Ordering is by primary key. `exclude_pk` drops one row (use it when the record itself already
  exists, e.g. an update).
* `blocking_duplicates` is exactly `[item for item in find_duplicates(...) if kind in ('irc', 'identity')]`.
  **Only these block.** A `'possible'` match is advisory evidence for the owner; it must be shown,
  never enforced.
* Both functions are read-only, do not lock and are not a substitute for the database guard: a
  row can be committed between your check and your write. That is why §4 exists.

## 3. `DuplicateAcknowledgementRequired`

```python
class DuplicateAcknowledgementRequired(ManualEntryError):
    duplicates: list[dict]   # same shape as blocking_duplicates()
```

Raised by the service layer when an exact duplicate exists and the caller did **not** acknowledge
it, including the race case where the duplicate appeared after the pre-check. The row was **not**
written and nothing of the attempt survives: no row, no revision, no evidence.

Catch it, show `exc.duplicates`, and ask the owner. Do not swallow it into a generic error, and do
not auto-acknowledge on the owner's behalf.

## 4. `acknowledging_duplicates` and `clearing_acknowledgement`

```python
with acknowledging_duplicates(actor=..., reason=..., irc_normalized=..., duplicate_pks=[...]) as token:
    ...   # this transaction may now admit a duplicate of that IRC
with clearing_acknowledgement():
    ...   # this transaction may not
```

* They set the **transaction-local** PostgreSQL setting `daroobank.irc_ack`
  (`SELECT set_config('daroobank.irc_ack', %s, true)`), so they require an open transaction:
  **use them inside `transaction.atomic()`.** Under autocommit, PostgreSQL ends the implicit
  transaction — and drops the setting — before your `INSERT` reaches the trigger.
* `acknowledging_duplicates.__enter__` returns the token (`'ack:<40 hex chars>'`, from
  `make_token`); `__exit__` always resets the setting to `''`, including on exception.
  `clearing_acknowledgement.__exit__` does nothing (the setting is already `''`).
* There is **no nesting and no reference counting**. An inner `acknowledging_duplicates` that
  exits clears the outer one's token too. If you need two writes acknowledged, either put both in
  one `acknowledging_duplicates` block or open one block per write.
* The acknowledgement is a **convention between your code and the trigger, not a cryptographic
  boundary**. Any session that can execute `set_config` can admit a duplicate; §7 lists the
  privileges that make that true and what the production role design does about it.
* The token is a **one-way digest** (sha256 of actor pk, reason, normalized IRC, duplicate pks and a
  uuid, truncated to 40 hex characters). It is stored verbatim as evidence, but it cannot be inverted
  to name the actor, and the evidence row's `actor` column is PostgreSQL's `session_user` — the
  database login, not the Django user. Do not present the token as proof of *who* acknowledged; see
  §12 for what does attribute it.

## 4b. The service entry points, as signatures

These are the four writers AI-01 calls; each is `@transaction.atomic`, so the revision row and the
acknowledgement evidence land in one transaction.

```python
create_presentation(*, actor, data, synonyms=(), reason,
                    acknowledge_duplicates=False, session_auth_hash=None)
update_presentation(*, actor, presentation, data, synonyms=None, reason,
                    acknowledge_duplicates=False, session_auth_hash=None)
swap_irc(*, actor, first, second, reason, session_auth_hash=None)
import_rows(*, actor, rows, source_name, source_url, reason, session_auth_hash=None)
```

`data` must contain exactly `PRESENTATION_EDITABLE_FIELDS`; `validate_entry_data(data)` is the
validator both writers run. When the owner acknowledged duplicates, the revision's
`changes['duplicates_acknowledged']` records the pks that were shown — that entry, together with
`editor`, is what actually attributes the decision (see §12).

## 5. `swap_irc`

```python
swap_irc(*, actor, first, second, reason, session_auth_hash=None) -> dict
```

Exchanges the IRC of two presentations as one acknowledged, audited edit. Returns
`{'first': pk, 'second': pk, 'irc': {pk: new_irc, pk: new_irc}}`.

* Requires staff permission (`VIEW`, `CHANGE`) and re-checks the actor (`recheck_actor`).
* Locks both rows `FOR UPDATE` in **primary-key order** before writing, so two concurrent swaps
  cannot interleave. Raises `ManualEntryError` if the two rows are the same record, if either is
  missing, or if the two IRCs are equal.
* Writes both rows inside one `acknowledging_duplicates` block whose reason names both records
  (`'<reason> (swap <pk><-><pk>)'`), records one `PresentationRevision` per row, and then — in
  the same transaction — clears `catalog_ircholder.ack_token` for both rows under
  `clearing_acknowledgement()`. **The claims must end unacknowledged**: leaving a permanent token
  would exempt those rows from the partial unique index for ever.
* Atomic: all of it is one `@transaction.atomic`, so a failure leaves neither a half-swap nor a
  stray evidence row.
* **It does not translate the database's refusal.** If a *third* presentation already holds one of the
  two codes, the guard refuses the swap and `swap_irc` raises the raw `IntegrityError` (constraint
  `catalog_ircholder_single_unacknowledged`) — unlike `create_presentation`/`update_presentation`,
  which raise `DuplicateAcknowledgementRequired`. Catch it and use `is_duplicate_violation(exc)`
  before showing anything to a user; the staff views do exactly that. This is audit finding F-3 in
  `ai02_final_audit/AI02_FINAL_AUDIT_REPORT.md`.

## 6. `ProjectionRepairConflict` and the repair path

```python
preview_projection(*, presentation_id) -> dict     # read-only, returns a short-lived token
apply_projection(*, presentation_id, token, synthetic_confirmed=False) -> dict
```

`preview_projection` returns `{'id', 'status', 'fields', 'token'}` plus `'deferred'` when the
database owns a stale column; `status` is `'needs_repair'`, `'consistent'`,
`'projection_backfill_required'` or `'unsafe'`. The token is a signed, 600-second, single-row,
database-bound payload (`catalog.synthetic-projection-repair.v1`).

`apply_projection` re-reads the row under `select_for_update()`, re-verifies the signed state, and
applies a restricted bulk `update()` of the columns the application owns (`search_text`). It
**never** writes `irc_normalized`: since migration `0012` that column is derived by the trigger,
so the repair reports it under `deferred` and a stale projection there is a *data* repair
(`0014`), not a synthetic one.

Raises `ProjectionRepairError` for an invalid, stale, oversized or inconsistent request, and
`ProjectionRepairConflict` when the database refuses the write because the row is an
**unacknowledged duplicate claim**. A repair never acknowledges on the caller's behalf: the owner
must acknowledge the duplicate through the manual-entry path first.

## 7. Error mapping — what each refusal means

The guard is a trigger plus a real unique index, so it raises SQLSTATE `23505` with
`CONSTRAINT = 'catalog_ircholder_single_unacknowledged'`:

| Constraint name | SQLSTATE | Meaning | Your action |
|---|---|---|---|
| `catalog_ircholder_single_unacknowledged` | `23505` | an unacknowledged duplicate claim on that normalized IRC | `is_duplicate_violation(exc)`; surface `blocking_duplicates`; let the owner acknowledge |
| `catalog_irc_projection_required` | `23514` | an IRC with a letter or digit carries no projection | reject the input; the trigger should have derived one — treat as a bug if it fires on an ordinary write |
| `catalog_irc_projection_length` | `23514` | the IRC normalizes to more than 80 characters | `is_projection_length_violation(exc)`; ask for a shorter code |
| `catalog_synonym_normalized_length` | `23514` | a synonym normalizes to more than 80 characters | `is_synonym_length_violation(exc)`; reject that synonym |
| `catalog_synonym_projection_required` | `23514` | a synonym row carries no normalized form | reject the input |
| `catalog_ircacknowledgement_immutable` | `23514` | `UPDATE` or `DELETE` on acknowledgement evidence | never attempt either; evidence is append-only |

Recognition order inside the predicates is `diag.constraint_name` first, then a text match — do not
parse the message yourself, and do not match on the word "duplicate".

## 8. Transactions and savepoints — the rules your code must follow

1. **Every guarded write happens inside `transaction.atomic()`.** The service does
   `with transaction.atomic(): _save_presentation(...)` inside the acknowledgement block, and
   catches `IntegrityError` at that boundary. That savepoint is not optional: after a failed
   statement PostgreSQL refuses every later statement in the transaction until it is rolled back
   to a savepoint.
2. **Write, then re-check, then maybe retry — never retry blindly.** If the guard fires and the
   caller had acknowledged duplicates, the service re-reads `blocking_duplicates` *once* and
   retries inside a fresh savepoint with a token naming the fresh duplicates. If the caller had
   not acknowledged, it raises `DuplicateAcknowledgementRequired` with the fresh list.
3. **Clear the acknowledgement before any write that is not one.** `update_presentation` saves the
   row and then replaces synonyms inside `clearing_acknowledgement()`, because a token left over
   from the main save would authorise a synonym write that never asked for it. The same rule
   applies to you: one token, one write.
4. **Evidence is written by the trigger, in the same transaction as the claim.** You never insert
   into `catalog_ircacknowledgement` and you never delete from it.
5. **A propagated exception carries its own rollback.** Do not catch `IntegrityError` and then
   keep using the same transaction without a savepoint.

## 9. What AI-01 must supply

* The owner-facing copy for "exact duplicate, acknowledge to continue", and a refusal that names
  the conflicting record(s) — `exc.duplicates` gives you `presentation` objects with `pk` and
  `name_fa`.
* The acknowledgement input itself: an actor, a reason (bounded at 1000 characters), and the
  duplicate pks the owner was shown. Pass them through; do not invent them.
* The display of `find_duplicates` results, including `'possible'` matches, which are advisory.
* Nothing else: do not write to `catalog_ircholder`, `catalog_ircacknowledgement`,
  `irc_normalized` or `catalog_identitypackage_irc_census`, and do not add a uniqueness rule to
  Identity Package drafts — a package revision deliberately repeats its parent's IRC.

## 10. Fixtures you may use in your own tests

`catalog.testing_irc` is test support, shipped in the tree on purpose:

* `create_presentation(**values)` — `objects.create` inside its own `atomic()` block with the
  duplicate acknowledgement already set, for fixtures whose point is a repeated code.
* `duplicate_allowed(irc_normalized)` — the raw context manager around a `bulk_create` or a
  `QuerySet.update` that would otherwise be refused.
* `triggers_disabled()` — writes the damaged rows a database migrated before `0012` still holds
  (skips with a reason when the session is not a superuser).

## 11. Not covered here

The acknowledgement protocol does not protect against a database owner or superuser who disables
the trigger, sets `session_replication_role = 'replica'`, truncates the tables or edits
`catalog_ircholder` directly. The session user is not the Django user: attribution comes from the
`PresentationRevision` row and the acknowledgement token your code mints, not from
`session_user`. The production role split that bounds this is specified in
`AI02_STAGEA_ACK_PROTOCOL.md` §5 and is **not** implemented in this candidate.

## 12. Audit corrections (2026-12-29, canonical `20aeea3`)

An independent audit of the integrated protocol found three statements in this document that were
wrong or incomplete. They are corrected here rather than in a footnote, because AI-01 builds against
this text. The full audit is `ai02_final_audit/AI02_FINAL_AUDIT_REPORT.md`.

**C-1 — attribution.** Earlier text said the token "carries actor, reason, normalized IRC and
duplicate pks, and the trigger copies it into `catalog_ircacknowledgement`". The trigger copies the
*token*; the evidence row's `actor` is `session_user`. Measured: a Django user named
`attribution-auditor` acknowledging a duplicate produces an evidence row whose `actor` is the
database login (`ai02admin`), and no column links that row to a revision. What attributes the
decision is the **revision row**: `editor`, `reason`, and `changes['duplicates_acknowledged']`,
written by the service in the same transaction. The evidence row is what proves the *transaction*,
the code and the other presentation.

**C-2 — `swap_irc` refusals.** `swap_irc` does not translate the guard's `IntegrityError`; every
caller must catch it and use `is_duplicate_violation(exc)`. See §5.

**C-3 — enforcement scope.** The database enforces **IRC** uniqueness only. "Exact package identity"
blocking is Python over `search_text` (`catalog/duplicates.py` → `blocking_duplicates`), and
`search_text` is deliberately application-owned. A write path that bypasses `save()` — raw SQL,
`COPY`, `bulk_create` — can therefore create an identity duplicate with a *different* IRC that the
trigger never sees. The honest sentence is: *the database prevents two unacknowledged holders of one
normalized IRC; the service prevents unacknowledged package-identity duplicates, for writes that
pass through it.*

Two smaller corrections: `apply_projection` takes `synthetic_confirmed=False`, and
`catalog/management/commands/repair_catalog_projection.py` is the only supported caller of the
preview/apply pair from a shell.

## 13. The repair path had a defect on the canonical base, and the fix must be cherry-picked

On canonical `20aeea3`, `preview_projection` raised `TypeError: Unexpected snapshot value` for **every
record whose `package_quantity` is set** — that is, for the records this very handoff tells you to
create through `create_presentation`. The signed state digest serialises the whole row and
`_json_default` understood only `datetime`; `package_quantity` is a `Decimal`. `repair_catalog_projection`
therefore printed a traceback instead of a plan, and it could not repair anything the manual flow wrote.
The suite missed it because every repair fixture left the quantity empty.

It is fixed on `arena/dff1448a-daroobank-com` (`catalog/projection_repair.py`, four lines, plus
`ProjectionRepairStatedQuantityTests`). **AI-01 must cherry-pick that commit** before relying on the
repair tool; this handoff branch does not, and must not, edit the canonical branch. Audit finding F-7
in `ai02_final_audit/AI02_FINAL_AUDIT_REPORT.md` §7 has the before/after transcript.
