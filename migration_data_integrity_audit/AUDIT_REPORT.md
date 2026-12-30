# Final database, migration, data-integrity and security acceptance

Independent read-only review of an immutable candidate.

| Item | Required | Measured | Verdict |
|---|---|---|---|
| Branch | `arena/81b003b2-daroobank-com` | `origin/arena/81b003b2-daroobank-com` | present |
| HEAD | `7cb7d224c46e7dfbb9045e32f4ca3b4b1cbcf728` | `7cb7d224c46e7dfbb9045e32f4ca3b4b1cbcf728` | **match** |
| Tree | `77c04afd34434867d3810c76c8652fe3d641b18a` | `77c04afd34434867d3810c76c8652fe3d641b18a` | **match** |
| Previous CI run | `52706069012` | four jobs green (`compose`, `django` 19m32s, `windows-scripts`, `local-review`) | confirmed |

857 tracked files, 44 migrations across 9 apps. The candidate was audited **as it is**: checked out
detached, never edited, never migrated against anything but disposable databases. `git status` in the
audit worktree is clean at the end of the review.

Environment: disposable PostgreSQL **16.2** (`initdb`, UTF8, `C` collate, trust auth, one superuser
role for the sandbox), Django **5.2.20** (the locked pin), psycopg 3.3.9, CPython 3.11 (Unicode
14.0.0), 2 vCPU. Databases used: `mig6`, `mig7`, `crtest`, `utf8test`, `f7test`, `backupsrc`,
`restored_plain`, `restored_enc`, `bypass6` — all created and dropped for this review.

---

## 1. Migration matrix

`evidence/migration-matrix.txt` (generated from Django's own `MigrationLoader`).

| Measure | Result |
|---|---|
| Migrations on disk | **44** across 9 apps (`auth`, `catalog`, `clinical`, `contenttypes`, `ingestion`, `pricing`, `sessions`, `sources`, `staff_security`) |
| Dependency references that do not exist | **0** (only Django's standard `auth.__first__` / `contenttypes.__first__` sentinels) |
| Squashed/replacement migrations | none |
| Leaves | exactly one per app; `catalog.0015`, `pricing.0006`, `clinical.0003`, `ingestion.0002`, `staff_security.0002`, `sources.0001`, `sessions.0001`, `auth.0012`, `contenttypes.0002` |
| Operations that cannot be reversed | **0** — 44/44 fully reversible (`RunSQL.noop` reverses still count as reversible, and the drill proves the schema returns) |
| `manage.py makemigrations --check --dry-run` | **“No changes detected”**, exit 0 — no model/migration drift |
| Duplicate migration names within an app | none (`0001_initial.py` repeats across apps, as it must) |

Catalog chain is linear: `0001 → 0002 → … → 0008 → 0009 → 0010 → 0011 → 0012 → 0013 → 0014 → 0015`.
Pricing depends on catalog deliberately: `pricing.0001 → catalog.0002`, `pricing.0003 → catalog.0008`.

Migration `0012` is the one that rewrites the IRC machinery: it replaces `0011`'s “projection required”
trigger with the deriving trigger, drops the two `catalog_ircholder_sync_*` triggers in favour of one
`AFTER INSERT OR UPDATE` trigger, and re-creates `catalog_irc_projection_required` with a narrowed
contract. `0014` then replaces the evidence UPDATE guard with UPDATE **and** DELETE guards. Each
forward operation ships an explicit reverse, so the replacements unwind cleanly — verified, not
assumed:

| Drill (`mig6`, then `mig7`) | Result |
|---|---|
| Fresh database, `manage.py migrate` | **44 applied, all `OK`, exit 0** (`evidence/migrate-fresh.log`) |
| Stepwise rewind `catalog` 0014 → 0009 | **6 steps, all exit 0** (`evidence/drill.log`) |
| Objects after the rewind | 0 IRC triggers, 0 `catalog_irc*` functions, `catalog_ircholder` and `catalog_ircacknowledgement` gone |
| Re-forward `catalog 0015` | exit 0; **9 triggers, 5 functions** restored |
| Schema fingerprint across the whole cycle (`pg_dump --schema-only`, sha256) | `42e3b48b37d78519c41d652a538c21684a9b50e4763949db23fb2c27650a0c37` **before and after — no drift** (`evidence/schema-before.txt`, `schema-after.txt`) |
| Cross-app rollback: `migrate catalog 0007` while `pricing.0006` is applied | Django unwinds `pricing.0006…0003` **first**, then `catalog.0015…0008`, exit 0; history stays consistent and `migrate` restores everything (`evidence/cross-app-rollback.log`) |
| Non-default alias | the project declares **one alias, no routers**; `manage.py migrate --database=other` is rejected by the command itself (`invalid choice: 'other'`). Nothing in application code routes writes to another alias (`evidence/non-default-alias.txt`) |

No destructive rollback touched anything but these disposable databases.

### IRC normalisation migrations

`0010` adds `irc_normalized` to the identity package, `0012` introduces `catalog_irc_normalize` plus
the derivation triggers, `0014` backfills legacy rows through the same function. The function's
deleted-tables are generated from the running Python by `catalog/irc_sql_normalization.py`, frozen
into `0012` as a literal, and the migration records the expected

```
tables digest: df98e0f723f0c9109f4951835d589f9d2c268bc28860e146e4e6cb1c1d213b90
```

That digest recomputes identically in this environment (`tables_digest() == TABLES_DIGEST`), and the
body actually deployed matches the frozen literal byte for byte (`prosrc` sha256
`31670a756a8007d4e95e8f170be8f27a36bb0490c32816f1bc54ddb9de86894c`).

**But the deployed body does not match what the generator would emit today**, and nothing in the
repository checks that. See findings **D-1** and **D-2** — this is the most serious result of the
review.

---

## 2. F-7 — the `package_quantity` Decimal repair

`catalog/projection_repair.py`, `catalog/test_projection_repair.py`.

| Check | Result |
|---|---|
| Implementation present | `_json_default` at `catalog/projection_repair.py:87`, `Decimal` branch at `:93–97` |
| Present exactly once | `_json_default` is defined **once**; `{'decimal': …}` appears **once**; `TypeError('Unexpected snapshot value')` is raised **once** |
| Divergent duplicate implementation | **none** — the other digesting modules (`catalog/identity.py`, `catalog/intake.py`) use `json.dumps(sort_keys=True)` over string/dict payloads and never see a `Decimal` |
| Deterministic serialisation | `format(value, 'f')`, never `float()`, so no binary rounding enters the signed state |
| Signed-state stability | two previews of the same unchanged row produce **byte-identical tokens** (5/5 row shapes); digest 64 hex, stable across two computations, and changes when the row changes (`evidence/f7-probe.json`) |
| Decimal shapes exercised | `Decimal('12.5')`, `Decimal('12.5000')`, `Decimal('0.0001')`, `Decimal('1000')` all round-trip through `numeric(12,4)` as `12.5000 / 12.5000 / 0.0001 / 1000.0000` and repair to `status: repaired` |
| Token misuse | replaying a used token is refused with `ProjectionRepairError`; a tampered token likewise |
| Tests | `ProjectionRepairStatedQuantityTests` (service pair + `repair_catalog_projection --commit`), module total **16 tests, OK** |

The fix is real, singular, and behaves deterministically.

---

## 3. IRC and database integrity

`evidence/protocol`-style measurements were re-taken on this candidate.

**Triggers on a freshly migrated database (9, all internal):**

| Table | Trigger | Timing |
|---|---|---|
| `catalog_productpresentation` | `catalog_irc_projection_sync_insert` | BEFORE INSERT |
| `catalog_productpresentation` | `catalog_irc_projection_sync_update` | BEFORE UPDATE OF `irc`, `irc_normalized` |
| `catalog_productpresentation` | `catalog_ircholder_sync_any` | AFTER INSERT OR UPDATE |
| `catalog_identitypackagedraft` | `catalog_irc_projection_sync_package_insert` / `_update` | BEFORE INSERT / BEFORE UPDATE OF `irc`, `irc_normalized` |
| `catalog_presentationsynonym` | `catalog_synonym_projection_sync_insert` / `_update` | BEFORE INSERT / BEFORE UPDATE OF `term`, `term_normalized` |
| `catalog_ircacknowledgement` | `catalog_ircacknowledgement_immutable` / `_immutable_delete` | BEFORE UPDATE / BEFORE DELETE |

**Constraints:** `catalog_ircholder_presentation_id_key` (unique) and the partial unique index
`catalog_ircholder_single_unacknowledged ON catalog_ircholder (irc_normalized) WHERE ack_token IS NULL`.

**Behaviour measured (raw SQL, no service):**

| Probe | Result |
|---|---|
| `UPDATE … SET irc = 'ZZ 01'` | projection derived by the trigger → `zz 01` |
| `UPDATE … SET irc_normalized = 'hand-written'` | trigger derives it back from `irc` |
| COPY-style `INSERT` with an explicitly wrong projection | corrected to `qq 9` |
| Second unacknowledged claim on a held code | **refused**: `IRC identity zz 01 is already held by presentation 1; an acknowledgement is required` |
| Acknowledged duplicate inside a transaction that then rolls back | evidence rows 0 → **0**, holders 3 → **3**: no partial state |
| Evidence `UPDATE` / `DELETE` | refused: `acknowledgement evidence cannot be modified` / `cannot be deleted` |
| Schema inspection (`inspect_postgresql_schema`) | `no_selected_issues`; 43 tables, 393 columns, 70 FKs, 1 partial unique index, **0 disabled triggers, 0 invalid indexes, 0 unvalidated constraints** |

**Test helpers cannot weaken production protections.** `catalog/testing_irc.py` is imported **only**
by test modules. `triggers_disabled()` sets `session_replication_role = 'replica'` with `is_local =
true`, restores `origin` in a `finally`, and **skips the test** when the current role is not a
superuser — so it cannot be used to make a fixture pass against a production role.
`duplicate_allowed()` does not bypass anything: it opens the real `acknowledging_duplicates` block, so
the fixture writes the same evidence row an owner decision writes.

**What is *not* claimed.** `daroobank.irc_ack` is a transaction-local convention between the service
and the trigger, not a security boundary. Any session that can run
`set_config('daroobank.irc_ack', …)` can admit a duplicate; a superuser can set
`session_replication_role=replica`, disable the triggers or `TRUNCATE` the tables. The inspector
reports the role's superuser status rather than pretending otherwise (§7).

### D-1 (High) — the deployed SQL normaliser keeps U+000D where Python deletes it, and the guard can be evaded with it

`catalog_irc_normalize()` deletes the whitespace/control set `\t \n \x0b \x0c \r \x1c…` — or rather it
*should*. The literal frozen into `catalog/migrations/0012_irc_projection_derived.py` contains
`\x0b\x0c\n\x1c…`: the carriage return was lost and a second `\n` took its place. The generator in
`catalog/irc_sql_normalization.py` still emits `\r`, so `function_sql()` and the shipped migration text
differ by exactly one character (`evidence/body-compare.txt`).

Measured consequences on a freshly migrated database (`evidence/cr-divergence.json`):

```
python normalize_search('AB\rCD') = 'ab cd'
sql    catalog_irc_normalize('AB\rCD') = 'ab\rcd'      <-- the CR survives
```

A sweep of 272 characters (C0, C1, ZWNJ/ZWJ, bidi marks, yeh/kaf variants, teh marbuta, Persian and
Arabic-Indic digits) × 3 probe shapes = **816 probes found exactly one divergent character: U+000D**.

The consequence is a break of the protocol's central database claim. Two rows written by a
**service-bypassing** writer (`evidence/duplicate-bypass-cr.txt`):

```
row 1: irc='AB CD'   -> irc_normalized='ab cd'    ack_token IS NULL
row 2: irc='AB\rCD'  -> irc_normalized='ab\rcd'   ack_token IS NULL      evidence rows: 0
```

Two unacknowledged holders of the same code as Python defines it, admitted silently. The partial
unique index compares the stored projections, sees two different strings, and does not fire.

Reachability is bounded and must be stated honestly:

* the **service is safe** — `validate_entry_data()` rejects any `Cc`/`Cs` character, so
  `create_presentation(irc='AB\rCD')` is refused with `ManualEntryError`; the same rule protects search
  input (`search_product_page` rejects `Cc`/`Cs`).
* the **database is not** — the whole point of the deriving trigger is to cover writers that skip the
  service (`bulk_create`, queryset `update()`, `COPY`, raw SQL), and for this one character it does not.

### D-2 (Medium) — the digest that is supposed to catch exactly this is a comment, not an assertion

`catalog/irc_sql_normalization.py` says:

> The tables depend on the Unicode data of the running Python, so `TABLES_DIGEST` pins them: **a test
> recomputes the digest and fails** when a Python or Unicode upgrade changes the mapping.

Measured: **no test references `TABLES_DIGEST`, `tables_digest()` or `function_sql()`**, and the module
`catalog/irc_sql_normalization.py` is **imported by nothing** — not by `0012`, not by the app, not by a
test. `0012` carries a frozen literal and a prose reference; `0014`'s docstring repeats that the SQL
twin “is pinned by `TABLES_DIGEST`”. The digest appears as a literal in one docstring and as a comment
on the migration.

So the drift protection is documentation. D-1 is precisely the failure this pin was designed to catch:
the generator and the shipped function were never compared, because nothing compares them.

---

## 4. UTF-8 and Persian data

`evidence/utf8-probe.json`.

| Check | Result |
|---|---|
| `server_encoding` / `client_encoding` | **UTF8 / UTF8**; database encoding UTF8 |
| Database collate/ctype | `C` / `C` (code-point collation; **no ICU collations available in this build**) |
| Round-trip byte equality, 20 cases | **20/20 identical**, including ZWNJ `می‌خوانم`, combining marks `مُحَمَّد`, Persian digits `۱۲۳۴۵۶۷۸۹`, Arabic-Indic `١٢٣٤٥٦٧٨٩`, RLM `\u200f`, RLE/PDF `\u202b…\u202c`, bidi isolates `\u2067…\u2069`, tatweel `مـاده`, `يك`/`یک`, `كتاب`/`کتاب`, `ة`, `ۀ`, NFD `e\u0301` vs NFC `é`, `ß`, `ﬃ`, `\ufdfa`, mixed RTL/LTR |
| SQL vs Python on a mixed Persian probe | **identical**: `می خوانم محمد 1234 1234 دارو` |
| NFD vs NFC through SQL | both → `é` |
| Arabic vs Persian yeh/kaf | both → `یک` |
| Digits in a projection | `irc='الف ۱۲۳'` → `irc_normalized='الف 123'` |
| `ILIKE '%می‌خوانم%'` (with ZWNJ) | 1 match; the same phrase with a space does not match the raw column — as expected, the space form is what the normalised projection stores |
| `LIKE '%123%'` on the projection | 1; `LIKE '%۱۲۳%'` → 0, because the projection is ASCII-folded — the query path normalises user input first (`search_product_page`), and a Persian-digit query does find the record |
| Ordering | under `C` collation `ORDER BY name_fa` is code-point order, not Persian dictionary order; the API documentation states that ordering depends on database collation |

No encoding defect and no normalisation defect beyond D-1.

---

## 5. Data security

`evidence/security-evidence.txt`.

| Area | Finding |
|---|---|
| `manage.py check --deploy` with `DEBUG=0` | **one warning only**: `security.W004` HSTS not set (`SECURE_HSTS_SECONDS = 0` unless configured; documented as opt-in after TLS review). Everything else passes: SSL redirect, secure CSRF/session cookies, `X_FRAME_OPTIONS=DENY`, `SECURE_CONTENT_TYPE_NOSNIFF`, referrer policy, secret-key strength |
| `DEBUG` | defaults **off** (`== '1'`); a non-debug run **refuses to start** with a weak/short `DAROOBANK_SECRET_KEY` (measured: `ImproperlyConfigured`) |
| Staff portal | `STAFF_PORTAL_ENABLED = DEBUG`; with `DEBUG=0` `/staff/` and `/staff/login/` return **404**, while public search returns 200. The portal is genuinely debug-only in this candidate |
| Authorisation | `login_required` + `require_staff(user, VIEW/ADD/CHANGE)` per view, per-permission checks, actor re-check with session auth hash, and a staff-session guard middleware that ends a session whose account state changed |
| CSRF / sessions | `CsrfViewMiddleware` with a custom failure view; session cookie HttpOnly, `SameSite=Lax`, 1-hour age, secure when not in debug |
| Audit trail | `PresentationRevision` rows record editor, reason and a field-level `changes` diff (measured on seeded data); `catalog_ircacknowledgement` is append-only at trigger level; staff session inventory and login-window tables exist |
| Error handling / leakage | custom `handler400/403/404/500`; structured JSON request logs contain method, status and route — no query strings, no bodies, no exception text in the response path |
| Connection | `connect_timeout = 5`; `POSTGRES_SSLMODE` opt-in (local link is `tcp_without_tls`); `CONN_MAX_AGE` configurable (default 0) |
| **Privilege separation** | **not adequate — see below** |

### Role separation: measured, and it is absent

`inspect_postgresql_access` on a database created from this candidate reports:

```
role_superuser true, role_create_roles true, role_create_database true, role_replication true,
role_bypass_rls true, session_superuser true, tables_select/insert/update/delete/truncate 43/43,
tables_rls_enabled 0, connection_transport "tcp_without_tls"
```

That is the sandbox role — but nothing in the candidate creates a second one. `compose.yaml` passes a
single `POSTGRES_USER` to both the `db` and `web` services, so the application authenticates as the
database owner (and, with the stock image, a superuser). The repository says so itself:
`docs/PRODUCTION_DEPLOYMENT_PLAN.md` item 6 — *“The development stack connects as a database superuser,
and no runtime role exists in a real database”*, with the exit criterion *“The runtime role cannot
create, alter or drop a table”*.

**Verdict on separation: owner, migration and runtime roles are NOT separated. There is one role, it
owns the schema, and it can `TRUNCATE`, `ALTER`, `DROP` and disable triggers.** Everything the
append-only evidence table and the derivation triggers guarantee is therefore a guarantee against
writers using the *application's* role by mistake, not against the role itself.

---

## 6. Backup and restore

`evidence/restore-drill.txt`. Source database seeded with two presentations, an acknowledged duplicate
pair and one evidence row, on the disposable cluster.

| Step | Result |
|---|---|
| `pg_dump -Fc` | 227,176 bytes |
| AES-256-CBC (`openssl enc -pbkdf2 -iter 200000 -salt`) | 227,200 bytes |
| Wrong passphrase | **fails**: `bad decrypt` |
| Decrypt with the right passphrase | byte-identical to the plaintext dump: sha256 `cf4cf78c…c5c1` both sides |
| Restore plain / restore from the encrypted copy | both exit 0 |
| Data equality (`backupsrc` / `restored_plain` / `restored_enc`) | identical: 2 rows, 2 claims, 1 evidence, 2 revisions, **9 triggers, 5 functions**, `catalog_ircholder` md5 `c998dc6d807665658fcd31eaa43c0eb5` in all three |
| Guard still live after restore | duplicate insert **refused** in both restored databases with the named error |
| Evidence still immutable after restore | `UPDATE` refused with `acknowledgement evidence cannot be modified` |
| Production credentials | none used; no production system contacted; source database untouched; every target created and dropped for this drill |

**What this does not prove.** There is no backup automation in the repository, and
`docs/PRODUCTION_DEPLOYMENT_PLAN.md` item 7 states there is **no scheduled or off-host backup**. A
successful synthetic dump/restore on one host says nothing about a clean-host disaster recovery, key
custody for the backup passphrase (no key-management mechanism exists here), retention, or restore-time
objectives. Those remain open.

---

## 7. Remaining risks

| # | Risk | Severity | Evidence |
|---|---|---|---|
| R-1 | **U+000D divergence** between the shipped `catalog_irc_normalize` and Python lets a service-bypassing writer hold two unacknowledged claims on one code | **High** | §3 D-1 |
| R-2 | `TABLES_DIGEST` / `function_sql()` are referenced but never asserted; the generator module is imported by nothing | **Medium-High** | §3 D-2 |
| R-3 | **No owner / migration / runtime role separation**; the application connects as schema owner (superuser with the stock image) | **High** (production) | §5 |
| R-4 | No scheduled or off-host encrypted backup; no rehearsed clean-host restore; no backup-key custody plan | **High** (production) | §6 |
| R-5 | No MFA, no login audit trail, login throttle opt-in and address-only (staff portal is debug-only, which currently contains it) | **High** if the portal is ever enabled outside debug | §5 |
| R-6 | No monitoring/alerting; failed requests go to stderr with no retention | **Medium** (production) | docs item 5/8 |
| R-7 | HSTS unset; `POSTGRES_SSLMODE` opt-in (local link is plaintext TCP) | **Medium** | §5 |
| R-8 | Production image scan: 2 critical + 65 high findings in base-image packages, no fix available for several | **Medium-High** (release gate) | CI annotations, run 52706069012 |
| R-9 | `C` collation: Persian ordering is code-point order; no ICU collations available in this build | **Low** (UX) | §4 |
| R-10 | `daroobank.irc_ack` remains a convention: any session that can call `set_config` can admit a duplicate | **Medium** (documented, not a claim) | §3 |

Owner decisions that remain **open** and are not resolved by this review: the runtime-role design
(S-5 family), whether an acknowledged record may ever be deleted (S-2), who owns `search_text` (S-4),
and which legacy row is canonical in the `0014` backfill (S-1).

### Proposed fixes (reported, not applied — this review is read-only)

1. **D-1**: do not edit `0012`'s history. Add `catalog/0016_irc_normalizer_carriage_return.py` that
   re-emits the function from `function_sql()` (so the body is generated, not hand-copied), and add a
   regression test that normalises `'AB\rCD'`, `'\r'`, `'A\r\rB'` and asserts equality with
   `normalize_search`.
2. **D-2**: make the pin real — a test that (a) asserts `tables_digest() == TABLES_DIGEST`, (b) reads
   `pg_proc.prosrc` for `catalog_irc_normalize` and compares it to the `function_sql()` body, and
   (c) sweeps C0/C1 controls plus the Persian/Arabic variants against `normalize_search`.
3. **R-3**: create `daroobank_runtime` (no DDL, no TRUNCATE, `INSERT` only on the evidence table),
   `daroobank_migrator` (owner of the schema) and make CI prove the runtime role cannot `CREATE`,
   `ALTER`, `DROP` or `TRUNCATE` — as `docs/PRODUCTION_DEPLOYMENT_PLAN.md` item 6 already requires.
4. **R-4**: scheduled `pg_dump -Fc | age/gpg` to a second provider, with a rehearsed clean-host restore
   and a documented key-custody path.

---

## 8. Exact commands and test counts

```bash
# identity
git rev-parse 7cb7d224c46e7dfbb9045e32f4ca3b4b1cbcf728^{tree}     # 77c04afd…  (required)
git worktree add --detach /tmp/sa/cand 7cb7d224c46e7dfbb9045e32f4ca3b4b1cbcf728

# A. migrations (disposable PostgreSQL 16.2 on 127.0.0.1:55490, UTF8)
python manage.py makemigrations --check --dry-run                 # No changes detected
python manage.py migrate --noinput                                # 44 applied, exit 0
for t in 0014 0013 0012 0011 0010 0009; do python manage.py migrate catalog $t; done   # exit 0 each
python manage.py migrate catalog 0015                             # exit 0
python manage.py migrate catalog 0007                             # unwinds pricing 0006-0003 first, exit 0
python manage.py migrate --database=other                         # rejected: choose from 'default'
pg_dump --schema-only … | sha256sum                               # 42e3b48b… before and after the cycle

# B. F-7 and the rest of the suite
python -m … /tmp/sa/out6/f7_probe.py                               # evidence/f7-probe.json
bash run_suite.sh /tmp/sa/cand candfull /tmp/sa/out6/suite-full.log # the whole suite

# C. integrity probes (raw SQL, ORM, COPY-style inserts, rollback)
python …                                                          # evidence/cr-divergence.json, duplicate-bypass-cr.txt

# D. UTF-8
python …                                                          # evidence/utf8-probe.json (20 round-trip cases, 816-probe char sweep)

# E. security
python manage.py check --deploy                                   # 1 warning (HSTS)
python manage.py inspect_postgresql_access                        # role profile
python manage.py inspect_postgresql_schema                        # no_selected_issues

# F. restore
pg_dump -Fc -f src.dump backupsrc
openssl enc -aes-256-cbc -pbkdf2 -iter 200000 -salt -pass … -in src.dump -out src.dump.enc
pg_restore -d restored_plain --no-owner --no-privileges src.dump
pg_restore -d restored_enc   --no-owner --no-privileges src.roundtrip.dump
```

**Test counts.**

| Run | Result |
|---|---|
| Full synthetic suite on this exact commit | **`Ran 2375 tests in 1358.660s`, `OK (skipped=10)`**, exit 0 (`12:48:43Z → 13:11:27Z`) |
| `catalog.test_projection_repair` | 16 tests, OK |
| `makemigrations --check` | 1 check, clean |
| Migration drill | 44 fresh + 6 rewinds + 1 re-forward + 1 cross-app rewind = **52 migration steps, 0 failures** |
| Schema fingerprint comparisons | 2 (identical) |
| Character-normalisation sweep | **816 probes**, 1 divergence (U+000D) |
| UTF-8 round-trip cases | **20**, all byte-identical |
| Restore drills | 2 (plain, AES-256), both byte- and row-identical |
| Inspector | `no_selected_issues` (43 tables, 393 columns, 70 FKs, 9 triggers, 1 partial unique index) |

---

## 9. Verdicts

**LOCAL REVIEW: ACCEPTED WITH LIMITATIONS**

The candidate is internally coherent and the acceptance evidence a review would normally want is
present and true: the suite is green on the exact commit (2375 tests), the migration graph is sound and
fully reversible with byte-identical schema after a rollback cycle, F-7 is fixed once and
deterministically with token replay refused, UTF-8 and Persian round-trips are exact, the IRC
derivation triggers do their job for normal input, evidence is append-only, restores preserve both data
and guards, and `check --deploy` is clean apart from an opt-in HSTS setting. The limitation is the
pair of findings in §3: the shipped SQL normaliser differs from its Python twin for **U+000D**, which
lets a service-bypassing writer hold two unacknowledged claims on one code, and the digest meant to
prevent exactly that drift is asserted nowhere because the generator module is imported by nothing.
Both are narrow and fixable; neither corrupts stored data or breaks a service path. Accepted for
continued local work, not shippable as-is.

**PRODUCTION DATABASE AND SECURITY: NO-GO**

Three of the gates this review was asked to assess are unresolved *in the candidate itself*, not merely
unproven here: there is **no separation** of owner, migration and runtime database roles (one role, it
owns the schema, it can `TRUNCATE`, `ALTER` and disable triggers — the repository's own deployment plan
says so at item 6); there is **no scheduled or off-host encrypted backup and no rehearsed clean-host
disaster recovery** (item 7), so the restore evidence in §6 is synthetic-only; and the staff side has
**no second factor and no login audit** (item 4). Add no monitoring, HSTS unset, an image carrying 2
critical and 65 high base-image findings, and the U+000D guard gap, and the honest sentence is: this is
a well-tested local candidate, not a production-ready database deployment. Production stays **NO-GO**
until role separation, off-host encrypted backups with a rehearsed restore, and staff authentication
hardening are implemented and demonstrated.

---

## 10. Provenance and limits of this review

* The candidate was reached through `git fetch` + a **detached worktree** at
  `7cb7d224c46e7dfbb9045e32f4ca3b4b1cbcf728`; no branch was created, nothing was committed to the
  candidate, and its worktree is clean (`git status --porcelain` empty) after the review.
* The two commits that carry this report live on the reviewer's own branch
  (`arena/dff1448a-daroobank-com`), never on the candidate branch.
* `migration_data_integrity_audit/WORKLOG.tsv` is append-only and uses real artefact timestamps. The
  sandbox was recreated part-way through the session and its clock restarted, so the worklog covers the
  measured second half (1,665 s of artefact span) and cannot evidence the full elapsed session; it is
  offered as an audit trail, not as a duration claim.
* Everything ran against disposable local databases on PostgreSQL 16.2 with a superuser role — the
  same shape the repository's deployment plan describes as the current development state. Nothing here
  says anything about performance on production hardware, about a non-superuser runtime role (which
  does not exist yet), or about PostgreSQL versions other than 16.2 / Unicode 15.0.
* The review was asked to be read-only. No migration, schema, permission, production configuration or
  test was modified; the fixes in §7 are proposals.
