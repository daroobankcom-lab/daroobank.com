# AI-02 Stage-A-D — schema-inspection policy for the registry constraint (N-5)

Status: measured 2026-12-28 on a disposable PostgreSQL 16.2 cluster, Stage-A `3752aaeb`
and the D series. Two databases were migrated to their leaves and inspected with the
project's own command `manage.py inspect_postgresql_schema`.

## 1. The question N-5 asked

Stage-A's inspector compares the database against model metadata. A `UniqueConstraint`
that carries a `condition` (a *partial* unique key) was not "supported": it fell into
`unsupported_unique_constraints`, a model-metadata count that was added to the
`attention` set. The D registry needs exactly such a constraint —
`catalog_ircholder_single_unacknowledged`, unique on `irc_normalized` **where
`ack_token IS NULL`** — so the first version of D would have made the inspector report
`attention` for a constraint the design depends on, and the honest options were:

* hide it (exclude it from the report), which is what N-5 forbids;
* leave it as "unsupported", which makes a deliberate design decision look like an
  unhandled declaration and trains the reader to ignore `attention`;
* verify it.

The third option is implemented.

## 2. What the inspector now does

`daroobank/postgresql_inspection.py` gained

* `expected_partial_unique_indexes()` — every `UniqueConstraint` on a managed,
  non-proxy, non-swapped model with `fields`, a `condition`, no expressions, no
  `include`, no `opclasses`, no `nulls_distinct` and no `deferrable`, as
  `(table, index name, columns)`;
* a `expected_partial` CTE in the single inspection query that requires, for each
  declaration: a **btree** index with that **name** on that **table**, `indisunique`,
  `indisvalid`, `indisready`, `indislive`, `indpred IS NOT NULL` (it is genuinely
  partial), `indexprs IS NULL` (no expression index hiding a different key), and the
  key columns in the declared order;
* two report fields — `expected_partial_unique_indexes` and
  `missing_partial_unique_indexes` — the second of which is now part of the `attention`
  set;
* `unsupported_unique_constraints()` now **excludes** declarations covered by the new
  check, so the count means what its name says: declarations the inspector cannot
  check.

The report therefore keeps the constraint visible (a count, a name in the metadata, and
a failure mode) while making a *missing* or *weakened* index an inspection failure.

## 3. Measured outcome

| Report field | Stage-A `3752aaeb` | Stage-A-D |
|---|---|---|
| `status` | `no_selected_issues` | `no_selected_issues` |
| `expected_unique_keys` | 63 | 66 |
| `missing_unique_keys` | 0 | 0 |
| `expected_check_constraints` | 43 | 43 |
| `missing_check_constraints` | 0 | 0 |
| `unsupported_unique_constraints` | 0 | 0 |
| `expected_partial_unique_indexes` | *(field does not exist)* | **1** |
| `missing_partial_unique_indexes` | *(field does not exist)* | **0** |
| `disabled_triggers` | 0 | 0 |
| `session_replication_role_replica` | 0 | 0 |

Commands, on two databases migrated from zero to the leaves:

```
manage.py inspect_postgresql_schema   # tree /tmp/sa/stageA   db basedb
manage.py inspect_postgresql_schema   # tree /tmp/sa/stageA-d db ddb
```

The three extra unique keys are the three new tables' primary/unique keys that the model
metadata implies (`catalog_ircholder` one-to-one on `presentation`, plus the new
`catalog_ircholder`/`catalog_ircacknowledgement` keys) — the count moves with the schema,
which is why it is compared rather than pinned by hand.

## 4. What the inspector still cannot see

* **The predicate's meaning.** It verifies that a predicate exists, not that it is
  `ack_token IS NULL`. A future migration could change the condition and still pass.
  This is stated as a limitation of a *metadata-shape* check; the behavioural tests in
  `catalog.test_irc_stage_a_guards` are what pin the semantics.
* **Disabled triggers are only reported for objects the inspector's table scope covers,**
  and only in the session that runs it (`session_replication_role` is session state).
* **Triggers and functions are not compared to source.** The inspector counts disabled
  triggers and checks the index; it does not diff `pg_proc` bodies. The digest pin in
  `0012`'s docstring (`TABLES_DIGEST`) covers the normalizer table, not the trigger text.

## 5. Policy statement (for the owner decision register)

> A database constraint that the design depends on must be *inspected*, not merely
> tolerated. Partial unique keys are declared in model metadata, verified by
> `inspect_postgresql_schema` (name, table, uniqueness, validity, partiality and key
> order) and counted in the report. A constraint that cannot be verified that way stays
> in `unsupported_unique_constraints`, and `attention` remains a signal worth reading.

This keeps the answer to "did someone weaken the IRC invariant in the database?" inside
the tool the project already runs, instead of an argument in a document.
