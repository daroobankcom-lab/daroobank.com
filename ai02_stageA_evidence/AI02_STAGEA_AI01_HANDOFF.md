# AI-02 Stage-A-D → AI-01 integration contract

Status: measured on Stage-A `3752aaeb` + patches 05–10, 2026-12-28, disposable
PostgreSQL 16.2, Django 5.2.20, psycopg 3.3.11. This document is the *interface* AI-01
codes against. It does not modify AI-01's branch, its PR head, or its files.

## 1. What changed for a caller

| Concern | Stage-A behaviour | Stage-A-D behaviour |
|---|---|---|
| a second row with a held code | allowed; the row simply exists | refused by the database unless the transaction acknowledged it |
| a stale or blank `irc_normalized` | whatever the last ORM write stored | derived by the database on every insert/update/`COPY`, `bulk_create` included |
| a projection that cannot fit 80 characters | stored as sent, or truncated | refused by name (`catalog_irc_projection_length`) |
| a synonym whose normalized form exceeds 200 characters | `DataError` at the column, or `ValidationError` on the model path | `ValidationError` from `clean()`/`save()`, `ManualEntryError` from the service, named constraint `catalog_synonym_normalized_length` for bulk/raw |
| the projection-repair tool | rewrote `irc_normalized` and `search_text` | rewrites `search_text` only; reports the identity projection as deferred |
| an exchange of two codes | no supported operation | `catalog.manual_entry.swap_irc`, acknowledged and audited |

## 2. Duplicate result — the exact shapes

```python
from catalog.duplicates import blocking_duplicates, find_duplicates
from catalog.manual_entry import DuplicateAcknowledgementRequired
```

* `blocking_duplicates(values, exclude_pk=...)` → list of
  `{'presentation': ProductPresentation, 'kind': 'irc'|'identity', 'fields': tuple}`,
  capped at 50 (`catalog.duplicates.MAX_DUPLICATE_CANDIDATES`).
* `find_duplicates(...)` also returns `kind='possible'` items (same name and
  manufacturer, differing package identity) — advisory only.
* A service call with `acknowledge_duplicates=False` and a non-empty
  `blocking_duplicates` raises `DuplicateAcknowledgementRequired(items)`. It is raised
  **before** any write, and again **after** a raced write, so AI-01 may show it at
  either point.
* The database's own refusal is `django.db.utils.IntegrityError` with constraint
  `catalog_ircholder_single_unacknowledged`. Recognise it with
  `catalog.irc_guard.is_duplicate_violation(exc)` — never by matching the message text.

## 3. Acknowledgement request

```python
from catalog.irc_guard import acknowledging_duplicates, clearing_acknowledgement

with acknowledging_duplicates(actor=request.user, reason=reason,
                              irc_normalized=normalize_search(irc),
                              duplicate_pks=[item['presentation'].pk for item in duplicates]):
    ...  # the write, inside transaction.atomic()
```

Rules AI-01 must respect:

1. **One acknowledgement authorises one write.** It is transaction-local and is cleared
   on exit. Do not wrap a batch in it; the service clears it per row for exactly this
   reason.
2. **A second acknowledgement is needed for a second write**, even to the same code
   (owner decision S-10).
3. `reason` is required, 1–1000 characters, stripped, and is recorded in the
   `PresentationRevision` row — it is the only place the human reason survives (the
   evidence token is a digest).
4. An acknowledgement never publishes anything: `published` and `verified_at` are
   independent decisions with their own permission gate.

## 4. Evidence AI-01 may cite

| Artifact | Columns | Meaning |
|---|---|---|
| `catalog_ircacknowledgement` | `presentation_id`, `irc_normalized`, `token`, `actor`, `txid`, `duplicate_of`, `recorded_at` | one row per admitted duplicate; append-only (UPDATE and DELETE both refused) |
| `catalog_presentationrevision` | `presentation_id`, `editor_id`, `action`, `changes`, `reason` | the application half: who, why, and `changes['duplicates_acknowledged']` |
| `catalog_ircholder` | `irc_normalized`, `presentation_id`, `ack_token` | current claims; at most one `NULL` token per code |

Correlate with *(presentation_id, txid ↔ the revision written in the same transaction)*.
`actor` in the evidence row is the **database session user**, not the Django account —
AI-01 must read the account from the revision row.

`catalog_ircholder` and `catalog_ircacknowledgement` are *not* public data and must not
appear in any reader or template that AI-01 owns.

## 5. Error mapping

| Raised | Cause | What AI-01 should show |
|---|---|---|
| `DuplicateAcknowledgementRequired(items)` | an unacknowledged duplicate exists | the existing rows, with the acknowledgement control |
| `ManualEntryError` (message about ۸۰ characters) | IRC normalizes past 80 characters | a field error on the IRC input |
| `ManualEntryError` (message about ۲۰۰ characters) | a synonym normalizes past 200 characters | a field error on the synonyms input |
| `IntegrityError` + `is_duplicate_violation` | raced write lost to another writer | re-read duplicates and offer acknowledgement again |
| `IntegrityError` + `is_projection_length_violation` | raw/bulk write of an over-long projection | the same field error as above |
| `IntegrityError` + `is_synonym_length_violation` | bulk synonym write over the bound | a field error on the synonyms input |
| `ProjectionRepairError` / `ProjectionRepairConflict` | repair request stale, unsafe, or a duplicate claim | "repair unavailable", never a retry loop |

`IntegrityError` never escapes `create_presentation`, `update_presentation`,
`import_rows` or `swap_irc` for these five known causes. Any *other*
`IntegrityError` is a bug and should surface.

## 6. Savepoints

* The service wraps each guarded save in `transaction.atomic()` so a refused statement
  does not poison the surrounding transaction. AI-01 may therefore call the services
  inside its own `transaction.atomic()` block and catch the product errors.
* After catching `IntegrityError` from a **raw** write of AI-01's own (not through the
  services), AI-01 must roll back to a savepoint before issuing another statement —
  PostgreSQL refuses further statements in an aborted transaction.
* `swap_irc` is atomic on its own: either both codes moved and both revisions exist, or
  nothing did.

## 7. Update / swap

* `update_presentation(actor=..., presentation=..., data=..., reason=..., acknowledge_duplicates=...)`
  merges `blocking_duplicates(cleaned, exclude_pk=own pk)` — a row does not conflict with
  itself.
* To exchange two codes, call `swap_irc(actor=..., first=..., second=..., reason=...)`.
  It returns `{'first': pk, 'second': pk, 'irc': {pk: new_code, ...}}`. Do **not**
  implement the exchange as two `update_presentation` calls: the first would need an
  acknowledgement for the code the second still holds, and no reason would name both.
* Both rows are locked in primary-key order; two concurrent swaps involving the same
  pair cannot interleave.

## 8. CSV reporting

`import_rows(actor=..., rows=..., source_name=..., source_url=..., reason=...)` returns
(and reports) per row: created, or skipped with one of `duplicate`, `invalid`,
`overlong_synonym`, `overlong_irc`. A skip is a decision, not a failure: the batch
commits the rows it accepted, and the acknowledgement is cleared per row so an
acknowledged duplicate earlier in the file never authorises a later row.

## 9. What AI-01 must NOT assume

* That it can delete a record it created as a duplicate: refused while evidence exists
  (owner decision S-2).
* That `preview_projection()['fields']` ever contains `irc_normalized` again: the
  database owns that column (S-6).
* That an empty `catalog_ircholder` means "no duplicates": rows with a blank code claim
  nothing, and rows whose code is undecidable keep the writer's projection.
* That the guard protects against a superuser: `AI02_STAGEA_ACK_PROTOCOL.md` §5.

## 10. Test entry points for AI-01

* `catalog.test_irc_stage_a_guards` — 28 tests, the contract in executable form.
* `catalog.test_manual_entry` — 46 tests, the owner workflow including acknowledgements.
* `catalog.testing_irc.duplicate_allowed` / `triggers_disabled` — fixtures that need a
  deliberate duplicate or deliberately damaged data.
