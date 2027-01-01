# AI-03 — `clinical/0004` populated rollback drill (evidence)

- PR #37, exact head `82b5805e1008b8dfff142ae05d604926fcf2fa8b`; migration file read-only in the PR tree, **not modified**.
- Drill date: 2026-12-25 UTC, window 18:15–18:21 UTC (see `AI03_CLINICAL_TEST_AND_WORKLOG.md`).
- Database: `ai03_mig_drill`, a **new disposable** PostgreSQL 16.2 database on a local cluster created for this audit (127.0.0.1:55432, `/home/user/ai03/pgdata`). No shared, integration, stable or production database was used.
- Migration code: PR tree (`wt-pr37`, Django 5.2.19 pinned tree). Pre-0004 seeding used `wt-main` (`ba774e8`), because `main` has no 0004.
- All logs are in `/home/user/ai03/drill/`; this report quotes them by name.

## 1. Steps and exit codes

| Step | Command (summary) | Exit | Log / artifact |
|---|---|---|---|
| 1 | Migrate `ai03_mig_drill` with **main** code to head | 0 | `drill_01_main_migrate.txt` (clinical 0001–0003 applied) |
| 2 | Seed pre-0004 data with main code (`drill/seed_pre0004.py`) | 0 | `drill/seed_pre0004.out` |
| 3 | Canary baseline (`drill/canary.py`) | 0 | `drill/canary_baseline.json` (sha256 `41084a4d…`) |
| 4 | Column baseline | 0 | `drill/baseline_columns.json` |
| 5 | Dumps before 0004 (custom format) and schema/data SQL | 0 | `dump_0_pre0004.dump` (sha256 `2eb9a75f…`, 166,580 B), `schema_0_pre0004.sql`, `data_0_pre0004_clinical_inserts.sql` |
| 6 | `sqlmigrate clinical 0004`, forward and backward | 0 | `sqlmigrate_0004_forward.sql`, `sqlmigrate_0004_backward.sql` |
| 7 | **Forward** `migrate clinical 0004` (PR code) | 0 | `mig_02_forward_0004.txt`; `canary_after_forward.json` |
| 8 | Populate new tables and fields (`drill/populate_post0004.py`) | 0 | `drill/populate_post0004.out`, `populated_counts_pre_reverse.txt` |
| 9 | Constraint and visibility probes in rolled-back transactions (`drill/verify_populated.py`) | 0 | `drill/verify_populated.out` |
| 10 | Dump after population; canary `populated_pre_reverse` | 0 | `dump_1_populated_0004.dump` (sha256 `f4dc88c4…`, 200,112 B), `canary_populated_pre_reverse.json` |
| 11 | **Reverse** `migrate clinical 0003` | 0 | `mig_03_REVERSE_to_0003.txt`; `dump_2_after_reverse.dump` (sha256 `f199c38c…`); `canary_after_reverse.json` |
| 12 | **Reapply** `migrate clinical 0004` | 0 | `mig_04_REAPPLY_0004.txt`; `canary_after_reapply.json`, `counts_after_reapply.txt` |
| 13 | Restore checks: `dump_1` into a new DB; `dump_2` into a new DB, read with main code | 0 | `ai03_check_populated`, `ai03_check_after_reverse` |
| 14 | Pre-existing row subset hash (before populate vs after reverse) | 0 | `drill/subset_hash.py`, `subset_pre0004_baseline.json`, `subset_after_reverse.json` |

Note on DDL counts. An earlier note in the working memory said 43 forward statements and 16 `DROP COLUMN` / 5 `DROP TABLE`. The recount for this report, by counting `ALTER`/`CREATE`/`DROP` lines in the saved files, gives **56 forward DDL statements** (including constraints and indexes) and **40 backward DDL statements**, which include 16 `DROP COLUMN` and 5 `DROP TABLE`. The 43 figure is retired; the recount is authoritative.

## 2. Populated data before reverse (`populated_counts_pre_reverse.txt`)

| Object | Count |
|---|---|
| Drafts | 6 |
| Draft reviews with a qualification | 1 |
| Periodic reviews with a qualification | 0 |
| Publications with non-empty `statements_snapshot` | 1 |
| Publications with non-empty `change_kind` | 0 |
| Publications with `reviewer_profession` set | 1 |
| Statements | 8 |
| Citations | 6 |
| Citation checks | 6 |
| Qualifications | 5 (1 withdrawn) |
| Review notices | 2 |

Public visibility before reverse (`verify_populated.out`): pk1 PUBLIC, pk2 PUBLIC, pk3 NOT_PUBLIC (withdrawn), pk4 PUBLIC (typed publication with snapshot).

## 3. Constraint probes (`verify_populated.out`)

Each probe ran inside a transaction that was rolled back.

| Probe | Result |
|---|---|
| Gap with text (`unknown` + body) | REJECTED `clinical_statement_status_body` |
| Dosage with `incomplete_evidence` | REJECTED `clinical_statement_dosage_status` |
| Interaction without counterpart | REJECTED `clinical_statement_counterpart` |
| Qualification self-recorded | REJECTED `clinical_qual_not_self_recorded` |
| Recognized without expiry | REJECTED `clinical_qual_decision_expiry` |
| Citation-check outcome bogus | REJECTED `clinical_check_valid_outcome` |
| Duplicate notice (same kind, same due) | REJECTED `unique_clinical_review_notice` |
| **Direct SQL `UPDATE` of a published publication** | **ACCEPTED (rowcount 1), no trigger** — finding F-3 (rolled back) |

## 4. Reverse to 0003: what was lost

Reverse log: `Unapplying clinical.0004_statement_evidence_and_governance... OK`, exit 0.

- Dropped tables: `clinical_clinicalstatement`, `clinical_clinicalstatementcitation`, `clinical_clinicalcitationcheck`, `clinical_clinicalreviewerqualification`, `clinical_clinicalreviewnotice` (5).
- Dropped publication columns: `change_kind`, `change_note`, `reviewer_profession`, `statements_snapshot` (4 of the added publication fields; the other added fields are the foreign keys on review tables, dropped with their constraints).
- Lost rows, by count: statements 8, citations 6, checks 6, qualifications 5, notices 2, and the publication snapshot and profession values on pk4. Pre-existing rows were not touched.

### Pre-existing rows (subset hash, `subset_pre0004_baseline.json` vs `subset_after_reverse.json`)

| Table | Pre-0004 rows (pk ≤ baseline) | Identical after reverse? |
|---|---|---|
| clinicaldraft | 4 | yes |
| clinicaldraftreview | 3 | yes |
| clinicalreferenceassertion | 1 | yes |
| clinicalpublication | 3 | yes |
| clinicalperiodicreview | 1 | yes |
| clinicalpublicationwithdrawal | 1 | yes |
| auth_user | 4 | yes |

`auth_user_user_permissions` has no `id` column, so the subset hash does not cover it. It is covered by the full canary below.

### Canary comparison (computed from the JSON snapshots this session)

- `populated_pre_reverse` → `after_reverse`: every pre-existing clinical table has identical count and baseline-column MD5 (e.g. `clinical_clinicaldraft` 6 rows, MD5 `6e64e974…`; `clinical_clinicalpublication` 4 rows, MD5 `0e2ede9e…`). The only changes are the five dropped tables and `django_migrations` (35 → 34 rows).
- Canary JSON hashes (canonical SHA-256 prefixes): baseline `41084a4d…`; after forward `fbe83d51…` (differs from baseline only in `django_migrations`); populated `915cb4fb…`; after reverse `feaea4eb…`; after reapply `4a2df556…`.

## 5. Reapply to 0004

Log: `Applying clinical.0004_statement_evidence_and_governance... OK`, exit 0.

- The schema comes back. The new tables and columns are **empty** (`counts_after_reapply.txt`: statements 0, citations 0, checks 0, qualifications 0, notices 0, publications with snapshot 0).
- Deleted rows are **not** recreated. The reverse is not reversible in data terms.
- Pre-existing rows: `after_reverse` → `after_reapply` shows identical counts and baseline-column MD5 for every pre-existing clinical table. Only `django_migrations` changes (34 → 35).

### Visibility after reapply and after reverse (restore checks)

- `dump_1` restored into `ai03_check_populated`: counts intact. Under the PR code, pk4 is visible.
- `dump_2` restored into `ai03_check_after_reverse`: read with **main** code, pk1 and pk2 are visible, pk3 is withdrawn, pk4 is hidden (main has no typed-statement support).
- Under the PR code **after reapply** (no data restored), the typed publication pk4 has no snapshot, so `valid_publication(check_editorial_chain=True)` is False and the public path returns None. It fails closed. Its evidence is recoverable only from `dump_1`.

## 6. Findings from the drill

- **F-2 (reverse data loss):** reverse to 0003 permanently deletes statements, citations, checks, qualifications, notices and the publication snapshot. Reapply restores the schema, not the data. A typed publication becomes hidden after reapply and fails closed. Recovery requires a pre-reverse dump. Owner decision OD-04.
- **F-3 (direct SQL):** a direct `UPDATE` to a published publication is accepted by the database. The PR states this limit. Owner decision OD-03.
- The migration was not altered to suppress either behavior.

## 7. Operating rule (from the PR and this drill)

- Reverse past `0004` only on a disposable database, after a verified dump, never on Stage-A, stable, shared, integration or production.

## 7a. Session-3 rerun (2026-12-26, [T3])

- Fresh database `ai03_mig_drill`, PR code `82b5805e`, Django 5.2.20 environment (`venv-pr34`), synthetic data only. Scripts copied to `/home/user/ai03s3/drill/` with paths repointed and the password taken from the environment. Steps A–I: rc 0 each.
- Column diff, computed from `information_schema` of the populated and after-reverse databases: `clinical_clinicalpublication` 33 columns before reverse, 29 after. Dropped: exactly `change_kind`, `change_note`, `reviewer_profession`, `statements_snapshot`. None added. This matches the four `AddField` operations for `clinicalpublication` in `clinical/migrations/0004_statement_evidence_and_governance.py`.
- Row counts before reverse: statements 8, citations 6, checks 6, qualifications 5, notices 2, publications 4. After reverse, the five new tables are absent; the publication row count is 4.
- Subset hash: `drill/out/H_subset_pre0004.json` and `H_subset_after_reverse.json` are byte-identical (SHA-256 prefix `7ba6148580c3bd1a`).
- Dumps (SHA-256 in `drill/out/dump_sha256.txt`): `dump_0_pre0004.dump` `0226b126…` (166,584 bytes); `dump_1_populated_0004.dump` `d24324a0…` (200,115 bytes); `dump_2_after_reverse.dump` `86c287af…` (168,207 bytes). Only `dump_1` holds the populated 0004 data.
- Restore check: all three dumps restored into fresh databases (`ai03_check_pre0004`, `ai03_check_populated`, `ai03_check_after_reverse`), rc 0.
- Reapply: publication pk 4 is `NOT_PUBLIC(None)` and pk 3 is hidden. The reapply constraint probes ran on empty tables (`ACCEPTED rowcount=0`), so they do not test the constraints.
- Reverse drops data permanently. Reapply restores schema only. Findings and owner decision are unchanged: F-2, OD-04. The migration was not altered.

## 8. Not tested

- Rollback on a database that has real or production data (out of scope and forbidden).
- Reverse of 0004 followed by the PR code's own writes to the recreated empty tables under concurrent load (covered separately by the concurrency tests in the worklog, not by this drill).

## 9. Session 5 (AI-03) — populated rollback rehearsal, re-run on the merged candidate

Recorded as session-5 evidence, not carried forward. Full write-up: `ai03_evidence/session5/F2_MIGRATION_STRATEGY.md`. Script and populator: `ai03_evidence/session5/f2/`.

- Tree: `trees/merged` = PR #37 `82b5805e` + PR #34 `03e37edc` (merge commit `0268a0c`), plus the session-5 candidate patch. Django 5.2.20. PostgreSQL 16.2 on `127.0.0.1:55434`, database `daroobank_f2s5`.
- Populated before reverse, through the real services: 3 drafts, 4 statements, 4 citations, 4 checks, 2 qualifications, 3 publications, 1 withdrawal. Notices and periodic reviews empty.
- Pre-reverse dump: `pg_dump -Fc`, 196,713 bytes, sha256 `95600f3785febf18cd4f893f0c5713d9a25df8cdc5e66610ca279e805745dfa2`.
- Reverse `clinical 0004`: rc 0. Lost: statements 4, citations 4, checks 4, qualifications 2 (tables dropped). Publication rows kept but `change_kind`, `change_note`, `reviewer_profession`, `statements_snapshot` dropped from every row.
- Re-forward without recovery: rc 0; the 0004 tables are empty. Not a loss-free rollback.
- Recovery from the dump into `daroobank_f2s5_rec`: per-table count and md5 **IDENTICAL on all 10 clinical tables** against the source.
- Logs: `ai03_evidence/session5/logs/f2_rehearsal.log`, `f2_migrate_forward.log`.
- Empty-database cycle (`daroobank_mig_empty`): forward rc 0, reverse 0004 rc 0, re-forward rc 0.

Operating rule (unchanged in substance, now tested): roll back by restoring the pre-migration dump into a new database; never by reversing 0004 in place. The owner decides OD-04. No migration file was changed.
