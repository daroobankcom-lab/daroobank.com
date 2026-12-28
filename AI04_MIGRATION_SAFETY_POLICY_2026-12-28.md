# Migration safety policy — Source Intelligence (round 2, 2026-12-28)

Applies to the `sources` migrations `0002_source_intelligence` and `0003_refuse_source_intelligence_data_loss` on PR #38 head `c956d569` with patch v3 and the guard.

## 1. Facts measured

| Check | Result |
|---|---|
| `makemigrations --check` on the guarded tree | clean ("No changes detected") |
| Forward `migrate` on an empty database | OK, 0001, 0002, 0003 applied |
| Reverse `sources 0001` on an **empty** database | OK. 8 intelligence tables dropped, schema restored on re-forward |
| Reverse `sources 0001` with **one** `MonitoredSource` row, guarded tree | **refused** (`RuntimeError`, rc=1). Row intact (count 1). `0002` and `0003` still applied. |
| Same populated reverse, **unguarded control** (`c956d56`, no 0003) | rc=0, **silent loss**. Row count 0 after the round trip. |
| Migration tests, guarded tree | `test_intelligence_migration_guard`: 2/2 green |
| Same tests, unguarded control | 2/2 red (FAIL) |

## 2. Policy

1. **No reverse of a populated intelligence schema.** A reverse of `0002` is refused while any of the eight intelligence tables holds rows. Enforced by `0003`'s reverse function. The whole reversal rolls back (PostgreSQL DDL is transactional).
2. **An empty reverse stays allowed.** It drops tables that hold no data, so nothing is lost.
3. **No data-preserving rollback is claimed.** The policy prevents the destructive reverse. It does not provide a way to roll back a populated schema while keeping its history. That needs a separate, owner-approved export and import design.
4. **Forward is data-safe.** Re-forward after an empty reverse restores the schema. It restores no data, because none existed.
5. **New migrations follow the same rule.** Any future migration that drops populated tables needs an explicit reverse guard and a populated-reverse test in the same change.

## 3. What cannot be restored

- Once the guard has been bypassed (for example by an operator who deletes the guard migration row or edits the migration), a reverse of a populated `0002` loses every row in the eight tables. Those rows cannot be restored from the schema alone; only a backup taken before the reverse can restore them.
- The guard protects only the `migrate` path. It does not protect a direct `DROP TABLE` in SQL, or a database restore from an older backup.

## 4. Data safety of the guard itself

- The guard counts rows with the ORM. It counts rows visible to the migration's database role, which the synthetic probe shows is the owner role.
- **Known race (not closed):** Django runs each migration in its own transaction. The count happens in `0003`'s reverse transaction, and the `DROP TABLE` happens in `0002`'s reverse transaction. A row committed in between is dropped without being counted. The window is small but real. Closing it needs a lock on the eight tables taken in the same transaction as the drop, or a maintenance window. Owner decision `D-12` covers the acceptance; this round did not change the migration to take those locks.

## 5. Migration count (measured, not assumed)

Project migration files per tree (`git ls-tree`, excluding `__init__.py`):

| Tree | Count | Difference |
|---|---|---|
| main `ba774e8` | 19 | base |
| PR #38 `c956d569` | 20 | `sources/0002_source_intelligence` |
| integration `504e72ee` | 21 | `catalog/0009_manual_entry`, `catalog/0010_identitypackage_irc_normalized` |
| PR #38 + guard (this round) | 21 | adds `sources/0003_refuse_source_intelligence_data_loss` |
| correct merged tree (expected) | 22 | catalog 10 + sources 3 + the rest of main |

The "21 vs 20" conflict is therefore two different sets of additions on disjoint apps, not one disagreement. The merged count of 22 is the expected value and is still to be confirmed on a built merged tree. The merged tree is not built yet (see the failure register).

## 6. Tests

- `sources/test_intelligence_migration_guard.py` (2 tests), in the full suite.
- Evidence logs are under `AI04_evidence_2026-12-28/`.
