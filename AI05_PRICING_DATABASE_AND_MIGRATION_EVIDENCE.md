# AI-05 — Pricing Database and Migration Evidence

All drills executed this session on disposable PostgreSQL 16.2 databases
(`ai05drill`, `ai05b`, `ai05restore`; fresh test DBs per run). No shared or
production database was used.

## Live schema measurements (MigrationLoader-equivalent: applied rows + inspect)

| Tree | Applied migrations | Project files | Public tables | Columns | FKs |
|---|---|---|---|---|---|
| A standalone (P1+P3) | **35** | 20 (catalog 8, clinical 3, ingestion 2, pricing 4, sources 1, staff_security 2) | 38 | **356** | 64 |
| B integration (`96016dd3…`) | **37** | 22 (catalog 10, clinical 3, ingestion 2, pricing 4, sources 1, staff_security 2) | 40 | **377** | 67 |

Contrib applied: auth 12 + contenttypes 2 + sessions 1 = 15 (counted from the
Django 5.2.20 wheel; admin not installed). Counts were measured per tree —
not inferred by adding standalone numbers. `inspect_postgresql_schema`
reports `no_selected_issues` on both.

## `pricing/0004_price_observation_anomaly_reasons`

- Depends on `pricing.0003_...`; single `AddField` (`anomaly_reasons`,
  JSONField blank/default list). No data migration.
- Historical integrity: pricing 0001–0003 blobs identical across base
  `1ec73b9…`, Tree A and Tree B (`95e9b317…`, `0dce500e…`, `e09253ee…`);
  0004 blob identical in A and B (`ae5470e0…`).

### Populated drill (Tree A, `ai05drill`)

Seeded: 1 product presentation, 1 price candidate, 1 observation
(status=approved, `anomaly_reasons=['missing_effective_date']`,
`anomaly_flagged=true`), 1 decision.

1. `migrate pricing 0003` → 0004 unapplied; column dropped
   (`information_schema` count 0); **all rows survive** (observation 1,
   decision 1); `django_migrations` shows pricing 0001–0003.
2. `makemigrations --check --dry-run` at 0003 state: "No changes detected"
   (compares models to migration files, not applied state — correct).
3. `migrate pricing 0004` → column restored (count 1); row intact;
   `anomaly_reasons` = `[]` — **the column's previous data is lost on
   rollback and not restored by re-forward** (expected `AddField` reversal
   semantics; `anomaly_flagged` boolean survives, so publish still demands
   a reason fail-closed).
4. Total applied back to 35; `makemigrations --check` clean.

**Destructive aspect, precisely:** reversing 0004 destroys only the
`anomaly_reasons` values (one column). No rows, decisions, or other columns
are affected. Re-forward restores the column with the field default (`[]`
via migration default handling); recorded flag codes from before the
rollback are unrecoverable except from backup.

### Backup/restore

`pg_dump --format=custom --no-owner --no-acl` of populated `ai05drill`
(160K) → fresh `ai05restore` → `pg_restore` exit 0 → observation count 1.
Opt-in `StaleArchiveReplayTests` (dump/restore into fresh DB, TOC kind
counts, second-restore refusal, `--clean --if-exists` recovery) passes on
both A (after pin fix) and B (after pin fix) under
`daroobank.restore_test_settings`.

## Stale pin corrections applied in candidates

Standalone A (pins said 34 applied / 355 columns; live 35 / 356):
`test_backup_recovery_plan.py` (REPLAY_LIVE_SHAPE, CURRENT_SCHEMA,
APPLIED_MIGRATIONS, prose L27, literal L655-657, '355'→'356'),
`test_mfa_implementation_plan.py`, `test_read_audit_plan.py`,
`test_database_migration_plan.py` CURRENT_SCHEMAs (→356/35),
`docs/BACKUP_RECOVERY_PLAN.md` (L110, option-C row → modules 20→21,
applied 35→36, 356 columns), `docs/MFA_IMPLEMENTATION_PLAN.md`
(inventory sentence, pricing 3→4, 20 migrations),
`docs/READ_AUDIT_PLAN.md` (inventory sentence). Replay failure reproduced
twice before fixing (`35 != 34`); after fixing: backup group 71 OK,
opt-in replay 24 OK.

Integration B (pins said 36 / 376; live 37 / 377): same CURRENT_SCHEMA
family →377/37, `APPLIED_MIGRATIONS`→37, `MIGRATION_MODULES` 21→22,
MFA/AUDIT/BACKUP doc sentences, MFA test "21 migrations"→22, pricing
breakdown 3→4. Backup replay passes on B. Remaining B/C census failures
(routes/staff/templates/docs/ADR counts in other plan suites) were **not**
rewritten — they belong to the integration owner's reconciliation of the
24 shared files and are enumerated in the worklog/full-suite logs.

## Migration graph

Linear per app (suite-enforced; Tree A full suite green incl.
`test_migration_reversibility`). Tree B/C failures in
`test_migration_reversibility`/`test_database_migration_plan` are
count-pin expectations (21 modules, pricing 3, 36 applied) predating the
pricing 0004 + integration merges — graph itself is consistent
(`migrate` fresh to latest succeeds on both trees; inspect clean).
