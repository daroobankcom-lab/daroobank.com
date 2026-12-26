# AI-02 — Catalog Concurrency and Data-Integrity Report

Independent technical review of the manual catalog stack (PR #40 → #41 → #42) against
Django 5.2.20 and PostgreSQL 16, with compatibility checks for PR #34 (dependency upgrade)
and PR #35 (AI-01 normalized identity IRC).

| | |
|---|---|
| Repository | `daroobankcom-lab/daroobank.com` |
| Tested catalog head | `d66efef006666049fd9611c919a155f65b202ee2` (PR #42) |
| Active work window (UTC) | **start 2026-12-25T21:01:47Z — end 2026-12-25T21:24:59Z** (23 min 12 s elapsed, no idle padding) |
| Python / Django | 3.11.2 / **5.2.20** |
| PostgreSQL | 16.2 (server and clients), two disposable clusters |
| Hardware | 2 vCPU sandbox |
| **Catalog logic** | **PASSES** — 2,175 tests, 0 failures (10 opt-in skips); 12/12 behavioural checks measured |
| **Concurrent multi-user writes** | **NOT SAFE** — duplicate IRC creation reproduced in 31/31 parallel trials |
| Readiness verdict | **READY as a single-writer local-review candidate. NOT READY for any multi-session staff workspace.** |

The last two lines are deliberately separate conclusions; §11 explains why they differ.

---

## 1. Refs refreshed and ancestry established

Fetched live (`git fetch origin pull/<n>/head`), not assumed:

| Ref | SHA | Matches brief |
|---|---|---|
| main | `ba774e87449e376fcf750c3feff8345403fa6edc` | yes |
| PR #34 | `03e37edc37037e779313624a4fb27465ca4cd105` | yes |
| PR #35 | `11149f788bcf246b1414927642e75fe63195de6e` | yes |
| PR #40 | `6dc171d6cc0f94f75a1897bf01aa63edc9637eb7` | yes |
| PR #41 | `93de190ff06630ddc5d08d702bf934a33e73ea66` | yes |
| PR #42 | `d66efef006666049fd9611c919a155f65b202ee2` | yes |

Ancestry, verified with `git merge-base --is-ancestor` rather than assumed:

| Relationship | Result |
|---|---|
| main ⊂ PR #42, PR #35, PR #34 | yes / yes / yes |
| PR #40 ⊂ PR #41 | **yes** |
| PR #41 ⊂ PR #42 | **yes** — PR #42 contains all five PR #41 commits unchanged |
| PR #42 ⊂ PR #35 | no |
| PR #35 ⊂ PR #42 | no — they are siblings over PR #41 |
| PR #34 ⊂ PR #42 | no |

Commit sets:

- **PR #42 vs PR #41**: exactly one commit, `d66efef` (overlong-IRC/synonym guards + IRC-priority scan).
- **PR #41 vs PR #40**: five commits — CSV single-transaction + datetime-local fix (`789f6de`),
  controlled invalid-row responses (`3d91e34`), Persian errors + session confirm lock (`3905a93`),
  red-team hardening (`469d4e4`), Persian history labels (`93de190`).
- **PR #35 vs PR #42**: 12 commits, including AI-01's own `0010` migration, its own
  overlong-IRC fix (`3786300`, `30732ea`) **and its own Django 5.2.19→5.2.20 bump (`404834f`)**.

**New finding on the dependency story (item 7):** there are *two* independent 5.2.20 upgrades.
PR #34's `requirements.txt` blob is `c1efa2e`; PR #35's is `9bca98c`. Both carry the same two
Django artifact hashes (`3b06f7a4…`, `37a2895b…`) but **in opposite order**, so the two branches
will textually conflict in that file even though they agree semantically. PR #35 also carries the
six pin-assertion test updates that PR #34 makes.

## 2. Environment and dependency state (canonical, not hand-picked)

```bash
git worktree add --detach /tmp/a2/pr42 refs/ai02/pr42
pip install --no-cache-dir --require-hashes -r requirements.txt   # PR #34's lock
```

| Check | Result |
|---|---|
| `pip install --require-hashes` | success, both Django hashes verified by pip |
| `python -c 'django.get_version()'` | `5.2.20` |
| Django 5.2.19 installed at any point | no (cannot contaminate results) |
| `pip check` | `No broken requirements found.` |
| `python -m tools.verify_runtime_lock` | `Direct runtime pins match the artifact lock.` |
| `pip-audit==2.10.1 --strict --vulnerability-service pypi -r requirements.txt` | `No known vulnerabilities found`, exit 0 |
| `manage.py check` | `System check identified no issues (0 silenced).` |
| `makemigrations --check --dry-run` | `No changes detected`, exit 0 |
| `migrate --check` | clean, exit 0 |
| `inspect_postgresql_schema` | `no_selected_issues`; 40 tables, 375 columns, 67 FKs |

Two disposable clusters were used so the long suite could run undisturbed:
port **55440** (suite, audit DB) and port **55441** with `track_commit_timestamp=on`
(race DB, so commit ordering comes from PostgreSQL, not from a wall-clock application column).

## 3. The complete #34 upgrade vs. the two-file shortcut (item 7)

**Configuration T_A** — PR #42 + only PR #34's `requirements.in`/`requirements.txt`:

```
python manage.py test daroobank.test_backup_recovery_plan daroobank.test_ci_artifact_gate \
  daroobank.test_ci_supply_chain_plan daroobank.test_mfa_implementation_plan \
  daroobank.test_network_tls_plan daroobank.test_secret_rotation_plan
Ran 101 tests in 5.460s
FAILED (failures=8, skipped=1)          exit 1
```

The eight failures are the dependency-pin assertions in exactly the six suites PR #34 edits
(`['Django==5.2.20', …] != ['Django==5.2.19', …]`, and one `assertIn('Django==5.2.19')`).
They are **not** catalog failures: no catalog, duplicate, CSV, revision, permission or
publication test fails in either configuration.

**Configuration T_B** — PR #42 + the *complete* PR #34 change (local `git merge --no-commit`,
applied cleanly, touching exactly PR #34's ten files):

```
python manage.py test --settings=daroobank.synthetic_test_settings
Ran 2175 tests in 1013.061s
OK (skipped=10)                          exit 0
```

Ten skips, all opt-in: 5 synthetic restore drill, 2 encrypted restore, 1 stale-archive restore
replay, 1 Chromium, 1 search benchmark. Additional runs on T_B:

| Run | Result | Exit |
|---|---|---|
| `catalog` app | `Ran 446 tests in 188.678s` — `OK (skipped=1)` | 0 |
| `daroobank.test_synthetic_restore` (opt-in) | `Ran 5 tests` — `OK` | 0 |
| encrypted restore + restore guard (opt-in) | `Ran 11 tests` — `OK` | 0 |

**Conclusion for item 7:** the complete PR #34 change is green on this stack; the two-file
shortcut is not. Either land PR #34 (or PR #35's `404834f`, which contains the same pin plus the
assertion updates) before #42, or rebase #42 onto it.

## 4. Behavioural checklist (item 2) — all twelve measured

Each item was measured independently of the repository suite, on PostgreSQL, against
`d66efef`; the suite corroborates. Full JSON: `/tmp/a2/checklist.json`.

| # | Behaviour | Measured result |
|---|---|---|
| 1 | **Exact IRC priority over name-substring candidates** | 55 earlier name-substring rows + 1 exact-IRC row at pk 558. Pre-#42 single combined pk-ordered query: **50 candidates, exact IRC absent** (defect reproduced). PR #42 two-stage scan: **50 candidates, exact IRC present**, reported as `kind='irc'`. |
| 2 | **50-candidate cap** | 60 rows sharing one IRC → candidates **50** (capped), reported duplicates **50** (capped). Never exceeds `MAX_DUPLICATE_CANDIDATES`. |
| 3 | **Overlong normalized IRC** | Raw 27 chars of `U+FB03` normalize to **81** > column max **80**. Model raises `ValidationError` on `irc_normalized`; service converts to Persian `ManualEntryError`; create leaves **0 rows / 0 revisions**; CSV **skips that row** (reason reported) and still imports the valid row (1 created, 1 skipped). |
| 4 | **Synonym normalized-length validation** | Column max 200. Raw 200 ASCII (normalized 200) **accepted**; 66 ligatures (normalized **198**) **accepted**; 67 ligatures (normalized **201**) **rejected**; 100 ligatures (normalized **300**) **rejected**; raw 201 **rejected** before normalization. `max_normalized_written = 200`. |
| 5 | **CSV row isolation and retry** | *(i) Upload parse is file-atomic*: one malformed row → whole file refused (`ستون‌های فایل باید دقیقاً مطابق قالب مستند باشند` / row message), **0 rows**, no preview stored. *(ii) Service layer isolates rows*: 4-row batch = 1 created, 3 skipped (invalid row, overlong-IRC row, same-batch duplicate IRC), 1 row in DB. *(iii) Retry* of the identical file: `ساخته‌شده (منتشرنشده): 0 رکورد`, `ردشده: 1 ردیف`, row count unchanged — no overwrite. |
| 6 | **CSV publication-column injection** | *(i) Upload path*: a file whose header carries `published,verified_at` is **refused** — header must equal the 8 documented fields exactly; 0 rows, no preview. *(ii) Service path*: a caller passing `published='true', verified_at='2026-01-01'` gets a record with `published=False`, `verified_at=None` (fields are whitelisted, publication forced off). |
| 7 | **`verified_at` datetime-local round-trip** | POST `2026-06-01T00:00` → stored `2026-05-31 20:30:00+00:00` (Tehran +03:30, correct); edit form re-renders `value="2026-06-01T00:00:00"`. Publishing after verification succeeds (302, `published=True`); clearing `verified_at` while publishing is **refused** (200 + Persian error `انتشار بدون تاریخ راستی‌آزمایی ممکن نیست.`), record unchanged. |
| 8 | **Atomic batch import and rollback** | Injected failure on the 2nd row → `RuntimeError` propagates, **0 rows, 0 revisions** (whole batch rolled back). |
| 9 | **Revision history and mandatory reasons** | Blank reason → `ManualEntryError` (`دلیل ویرایش باید بین ۱ تا ۱۰۰۰ نویسه باشد.`). Create+update → 2 revisions `['create','update']`, update diff contains only `strength`; the create row is byte-identical afterwards; direct `save()` on a stored revision → `ValidationError`; no-op update → `هیچ تغییری برای ثبت وجود ندارد.` |
| 10 | **Permission checks (create / edit / verify / publish)** | view-only create → `PermissionDenied`; add-only create → **allowed**; add-only edit → `PermissionDenied`; view-only edit → `PermissionDenied`; **add-only verification/publication → `PermissionDenied`**; non-staff create → `PermissionDenied`. View layer mirrors this: `listing`/`detail` need `view`, `create`/`csv_import` need `view+add`, `edit` needs `view+change`. |
| 11 | **Duplicate acknowledgement and attribution** | Unacknowledged duplicate → `DuplicateAcknowledgementRequired` with `kind='irc'` and the conflicting pk; acknowledged create succeeds and the revision records `duplicates_acknowledged` → `[pk]` attributed to the acting editor. |
| 12 | **Query count and search behaviour** | `find_duplicates` executes **2** queries (IRC scan + name scan); `search_text` projection contains normalized synonyms; Persian/Arabic variants, Arabic-Indic digits and tatweel normalize identically. |

## 5. Race protocol and results (item 3)

### Protocol

- **Harness**: `/tmp/a2/race_harness.py`. Two OS threads, each with its **own Django connection**
  (own PostgreSQL backend), each running `create_presentation` / `import_rows` — the real service
  path, real permissions, real revision records.
- **Transaction boundaries**: each session wraps the whole service call in
  `transaction.atomic()` (PostgreSQL `BEGIN` … `COMMIT`); the service's own `@transaction.atomic`
  nests as a savepoint, so `xmin` on the inserted row is a subtransaction of the session's txid.
- **Isolation level**: PostgreSQL default **read committed**, confirmed per session with
  `current_setting('transaction_isolation')`.
- **Ordering control**: case A and C insert a barrier immediately after the duplicate check and
  before the write (harness-only patch of `blocking_duplicates`), so both sessions have provably
  read the pre-write state. Cases B and E use no patch: two threads are released simultaneously
  from a start barrier.
- **Evidence captured per session**: backend pid, txid (`txid_current()`), transaction snapshot
  (`txid_current_snapshot()`), all `pg_locks` rows (advisory/transaction/relation), the exact SQL
  Django issued, commit outcome, and `pg_current_wal_lsn()` at commit.
- **Commit ordering evidence**: `xmin` per row plus `pg_xact_commit_timestamp(xmin)` from a
  cluster started with `track_commit_timestamp=on`. These are database-authoritative, not
  application wall-clock columns — the table has no `created_at` column at all.

### Results (final clean run, `/tmp/a2/race_final.json`)

| Case | Setup | Trials | Both committed | DB rows |
|---|---|---|---|---|
| **A** deterministic window | barrier between duplicate check and write | 1 | **yes** | **2 rows, 2 revisions** |
| **B** natural race | simultaneous service calls, no patch | 20 | **20 / 20** | 2 rows in every trial |
| **C** two independent staff sessions confirming the same IRC CSV | separate sessions, session-scoped confirm locks | 10 | **10 / 10** | 2 rows in every trial |
| **D** sequential control | second call ~1 ms after the first commits | 1 | no — **blocked** | 1 row |
| **E** scoped-lock prototype | `pg_advisory_xact_lock(hashtext('irc:race-irc-1'))`, harness-local | 10 | **0 / 10** (1 committed, 1 blocked each trial) | 1 row |

Case A session evidence:

```
session 0: pid 15063  xid 893  snapshot 893:893:  isolation read committed  committed
session 1: pid 15064  xid 894  snapshot 893:893:  isolation read committed  committed
locks held at check time (both): relation AccessShareLock; transactionid ExclusiveLock (own)
advisory locks held (both): none
rows: id 18 xmin 895 commit 21:19:42.584964 | id 19 xmin 896 commit 21:19:42.585422
      both irc='RACE-IRC-1' irc_normalized='race-irc-1' published=false verified_at NULL
```

Identical snapshots (`893:893:`) prove both sessions read the same pre-write state; distinct
xids and two commit timestamps 0.5 ms apart prove two independent, both-successful commits.
No advisory, tuple or predicate lock participates — nothing serializes the writers.

Exact SQL in the window (captured from Django's query log):

```sql
-- duplicate check, step 1 (exact IRC priority)
SELECT ... FROM "catalog_productpresentation" WHERE "irc_normalized" = 'race-irc-1'
  AND NOT ("id" = …) ORDER BY "id" ASC LIMIT 50;
-- duplicate check, step 2 (name substring, only if step 1 left budget)
SELECT ... FROM "catalog_productpresentation" WHERE UPPER("search_text"::text) LIKE …
  AND NOT ("id" IN (…)) ORDER BY "id" ASC LIMIT 50;
-- write
INSERT INTO "catalog_productpresentation" (…,"irc","irc_normalized",…)
VALUES (…,'RACE-IRC-1','race-irc-1',…) RETURNING "id";
```

There is no `SELECT … FOR UPDATE`, no `pg_advisory*` call, and no uniqueness enforcement between
those two statements. In case C the session-scoped advisory lock
(`pg_advisory_xact_lock(hashtext('manual_csv_confirm:' || session_key))`) is held, but each
session has a *different* key, so the two confirmations never queue behind each other — both
reported `created: 2, skipped: 0`.

**This is unchanged behaviour, not a regression.** PR #41's lock is documented as serializing one
session's confirmations (double-click / parallel tab); it never claimed cross-session protection.

### Contention cost of each remedy (measured, `/tmp/a2/contention_bench.py`, `/tmp/a2/hol_bench.py`)

Twenty concurrent creates of *distinct* IRCs (no duplicates involved):

| Locking | Total | Mean latency | Rows |
|---|---|---|---|
| none (current) | 0.162 s | 150.6 ms | 20 |
| scoped per-IRC advisory lock | 0.138 s | 125.4 ms | 20 |
| global advisory lock | 0.179 s | 98.0 ms | 20 |

At this scale the three are indistinguishable. The difference appears with a long writer — one
batch transaction holding its lock for 300 ms while 8 independent single creates arrive:

| Locking | Single-writer max latency | Singles queued behind the batch |
|---|---|---|
| none | 90.2 ms | 0 / 8 |
| **scoped** per-IRC | **63.1 ms** | **0 / 8** |
| **global** | **388.1 ms** | **8 / 8** |

A global lock couples every catalog create to the longest open batch; a correctly scoped lock
does not.

## 6. Duplicate / empty-value data audit (item 4)

Dataset: 707 rows on a migrated database — 500 unique non-empty IRCs, **200 blank** IRCs, and 7
rows forming **3 legacy duplicate groups** (written around the service layer, as legacy imports
would be). Every DDL statement ran inside a transaction that was **rolled back**; nothing was
added to any database.

| Measurement | Value |
|---|---|
| total rows | 707 |
| `irc_normalized = ''` | **200** |
| `irc_normalized IS NULL` | 0 |
| non-empty / distinct non-empty | 507 / **503** |
| duplicate groups | **3** covering **7** rows |
| groups | `dup-b` ×3, `00123` ×2 (raw `۰۰۱۲۳` and `00123`), `dup-c 1` ×2 |

| Index attempt (rolled back) | Result |
|---|---|
| `CREATE UNIQUE INDEX … (irc_normalized) WHERE irc_normalized <> ''` | **FAILS** — `IntegrityError: could not create unique index` |
| `CREATE UNIQUE INDEX … (irc_normalized)` (whole column) | **FAILS** — also on the blank duplicates |
| delete 4 duplicates, `SET CONSTRAINTS ALL IMMEDIATE`, then partial index | **succeeds** |
| …then insert a duplicate of an existing IRC | **refused** (`IntegrityError`) |
| …then insert **two more blank-IRC rows** | **accepted** (the partial predicate works) |
| index present after rollback | **no** |

**Answer:** `irc_normalized` **cannot** carry a uniqueness constraint today. Two blockers exist:
duplicate non-empty values, and (for a whole-column index) the many blank values. After
de-duplication the partial index is technically sound, and blank IRCs stay legal — but the
duplicate reconciliation is a data-remediation decision, and the index is an owner decision.

Caveat to state plainly: this audit ran on **synthetic** rows (the repository has no production
dataset). The real census must be re-run on the actual data before any migration, and the
numbers here must not be read as production counts.

## 7. Three remedies compared (item 5)

| | Integrity | Contention | Rollback / operational | Migration & compatibility |
|---|---|---|---|---|
| **A. Global advisory lock** around check+write | Closes the window for all writers (measured: same mechanism as E but wider key) | **Worst**: every create queues behind the longest open transaction (8/8 singles blocked, 388 ms vs 90 ms) | Lock released on commit/rollback automatically; a long CSV batch blocks the staff UI; needs a lock timeout and a user-visible "busy" path | No schema change, no migration, deploy-order free; identical on PR #35's tree |
| **B. Per-IRC scoped advisory lock** (`hashtext('irc:'||irc)`) | Closes the window for identical IRCs (measured **0/10** duplicates; 1 committed, 1 blocked) | **None measurable** for unrelated writers (63 ms vs 90 ms baseline) | Same automatic release; two sessions on the *same* IRC serialize briefly (19–21 ms/trial measured) | No schema change, no migration; hash collisions only over-serialize, never under-serialize; must be applied consistently in *every* write path (create, update, CSV) or the guarantee is partial |
| **C. Partial unique index** `(irc_normalized) WHERE irc_normalized <> ''` | **Strongest** — enforced by the database for every path, including future code | Lowest (index maintenance only) | Violations surface as `IntegrityError`, which today is an uncontrolled 500 unless a boundary translates it; needs a decided user-facing behaviour (reject vs. report-as-duplicate) | **Requires data remediation first** (audit above fails on 3 groups); needs a migration + lock window on a large table; PR #35's `0010` adds the same column family for packages, so the constraint decision should cover both `ProductPresentation.irc_normalized` and `IdentityPackageDraft.irc_normalized` to avoid two policies |
| **D. Documented status quo** | None at the database; duplicates detectable only by the advisory scan | Zero | Nothing to roll back | Nothing to migrate |

No remedy was implemented, applied to a branch, or merged. The scoped-lock case above exists only
inside the disposable harness as `/tmp/a2/race_harness.py` case E, precisely to measure option B
without selecting it.

## 8. `0009` / `0010` migration relationship and the permission gate (item 6)

**Migrations — compatible, and the merge is clean.**

- `catalog` migrations `0001`–`0009` are **byte-identical** between `d66efef` and `11149f78` (9/9
  identical blobs). PR #42 adds no migration at all.
- PR #42 tree migrates from empty and ends at `0009_manual_entry`.
- AI-01's `0010_identitypackage_irc_normalized` applies on top: `Applying catalog.0010_… OK`.
- `makemigrations --check` is clean on the PR #42 tree **and** on the merged PR #35+PR #42 tree.
- Trial merge **PR #35 ← PR #42** (disposable worktree): **clean, no conflicts**, touching exactly
  three files — `catalog/duplicates.py`, `catalog/manual_entry.py`,
  `catalog/test_manual_entry.py`. Merged `manual_entry.py` is **byte-identical to PR #42's** and
  contains both AI-01's `_save_presentation` overlong-IRC translation and PR #42's synonym guard.
- Combined tree tests: `catalog.test_identity_migration` + `catalog.test_manual_entry`
  → `Ran 48 tests … OK`; `manage.py check` clean.

**Asymmetry to coordinate with AI-01** (no shared file was edited by me):

| Guard | In PR #42 | In PR #35 |
|---|---|---|
| `PresentationSynonym.term_normalized` length ≤ 200 | **yes** | no |
| `IdentityPackageDraft.irc_normalized` fail-closed on overlong raw IRC | no | **yes** |
| `ProductPresentation` overlong-IRC → `ManualEntryError` | yes | yes (AI-01 `30732ea`) |
| IRC-priority duplicate scan | **yes** | no (pre-#42 scan) |

So whichever lands second must not drop the other's guard; the merge above preserves both. The
two independent Django 5.2.20 bumps (§1) must also be reconciled to one hash order.

### Coordination note for AI-01 (no shared file was edited by me)

1. `catalog` migrations `0001`–`0009` are byte-identical in both branches; your `0010` applies on
   top of PR #42 without modification — verified on a migrated PR #42 database and by a clean
   trial merge.
2. The merge of PR #42 into PR #35 keeps **both** guards (your `_save_presentation` translation and
   my synonym length check) and leaves `catalog/manual_entry.py` byte-identical to PR #42's.
3. My synonym guard is **not** in your branch; your `IdentityPackageDraft.irc_normalized`
   fail-closed guard is **not** in mine. Neither merge order loses them.
4. Both branches independently pin Django 5.2.20 with the same two artifact hashes but in opposite
   order in `requirements.txt`; reconcile to one order before either merges, or expect a
   cosmetic conflict there.
5. My duplicate scan is IRC-priority; the pre-#42 single-query scan is still in your tree and will
   be replaced by the merge. The measurable effect is only for trees with more than 50
   name-substring matches ahead of an exact-IRC record.

**Permission gate in `catalog/manual_entry.py`** (verified by reading and by probe):

```python
create_presentation : require_staff(VIEW, ADD)    + recheck_actor((VIEW, ADD), session_auth_hash)
update_presentation : require_staff(VIEW, CHANGE) + recheck_actor((VIEW, CHANGE), session_auth_hash)
import_rows         : require_staff(VIEW, ADD)    + recheck_actor((VIEW, ADD), session_auth_hash)
```

`require_staff` denies when the user is not authenticated, inactive, not staff, or lacks any
listed permission. Verification and publication are **edits**, so they require `change`: an
add-only account can create records but cannot set `verified_at` or `published` (measured
`PermissionDenied`). This is coherent, and it is exactly the shape owner decision A must confirm
(§10).

## 9. Safe technical patches, separately identified (item 8)

**No patch is proposed for merge, and none was applied.** No defect was found that is independent
of an owner policy choice: every behavioural check in §4 passes, and the one real defect (§5) is
the concurrency policy question.

Candidates that a future, owner-approved change would need — listed so the work is scoped, not
started:

1. *(Option B)* A scoped advisory lock helper used by `create_presentation`, `update_presentation`
   and `import_rows`, keyed on the normalized IRC, taken **before** `blocking_duplicates`, plus a
   lock-timeout path that returns a Persian "busy, retry" message. Roughly one small module change
   in `catalog/manual_entry.py` plus tests; no migration.
2. *(Option C)* A data-remediation script (report + merge/retire duplicate groups) and a
   `catalog/0011` migration adding `UniqueConstraint(..., condition=Q(irc_normalized__gt=''))`,
   plus translation of `IntegrityError` in the manual-entry boundary to the existing Persian
   duplicate message. Must be scheduled with PR #35's `0010`.
3. *(Status quo)* Documentation of the single-writer restriction (§12) in the operational guide.

## 10. Unresolved owner decisions

| ID | Decision | State | Why it is not mine to make |
|---|---|---|---|
| **A** | Must add-only staff be draft-only, with `change` required for verification and publication? | **Open** — the code already behaves this way; the *policy* is unconfirmed | Changes who may verify clinical-adjacent catalog data; needs named owner sign-off |
| **B** | How should two independent sessions be prevented from creating the same IRC? | **Open** — 31/31 trials reproduce the hole | Options in §7 differ in integrity guarantee, contention, migration risk and data remediation; each has a different operational cost |
| **C** | Gates before any production staff workspace (named owner, authorization review, MFA decision, production readiness) | **Open** — `STAFF_PORTAL_ENABLED` is `DEBUG`-only, no MFA factor exists | Governance, not engineering |

## 11. "Catalog logic passes" vs "concurrent multi-user writes are safe"

These are different claims and they have different answers.

**Catalog logic passes.** On Django 5.2.20 with PostgreSQL 16, the manual catalog behaves as
specified in all twelve checked dimensions: duplicate scans prioritise the exact IRC inside the
50-candidate bound, produce at most 50 results, reject overlong normalized IRC and synonym values
as controlled Persian errors while writing nothing, isolate CSV rows at the service layer, refuse
publication columns in uploads, round-trip `verified_at` through `datetime-local` in Tehran time,
keep imports atomic, keep revision history append-only with mandatory reasons, gate create/edit/
verify/publish on distinct permissions, require explicit duplicate acknowledgement and attribute
it, and run the duplicate scan in two bounded queries. The full suite is green (2,175 tests,
0 failures, 10 opt-in skips) and the catalog app alone is 446 tests green.

**Concurrent multi-user writes are not safe.** Two independent PostgreSQL sessions, each on its
own connection, both read the same snapshot and both commit a row with the same
`irc_normalized`. Measured: 1/1 deterministic window, **20/20** natural races, **10/10**
two-session CSV confirmations = **31/31**, with 2 rows and 2 revision records as the result, and no
lock, constraint or isolation level preventing it. Sequential writes are correctly blocked, which
is why single-session testing never reveals it.

A duplicate row is not merely cosmetic: it is a second identity for one package, each with its own
revision history, and it is the input that a future uniqueness constraint would refuse.

## 12. Operational restriction for the local-review candidate

Until owner decision B is resolved, the local-review candidate must run under an explicit
**single-writer restriction**:

1. **One staff session at a time** for catalog writes. No two staff accounts may hold the manual
   entry, edit or CSV-confirm screens concurrently; the review script must state this.
2. **No parallel CSV confirmation** across sessions — one session, one confirm at a time. (Within
   one session the confirm lock does serialize.)
3. **Post-review duplicate check.** Before the review is signed off, run the duplicate census in
   §6 against the reviewed database and confirm `duplicate_groups = 0` for non-empty IRCs; the
   review's evidence pack should record that number.
4. **No uniqueness constraint may be added** to make the restriction unnecessary without the data
   audit and owner approval (§7 option C).
5. This restriction is a property of the review environment only; it does **not** describe a
   production posture and does not certify one.

Under those restrictions the catalog logic is safe to exercise end-to-end for a local review.

## 13. Readiness verdict

**Catalog logic: PASSES.** 2,175 tests on the complete PR #34 dependency upgrade with 0 failures
and 10 opt-in skips; the catalog app 446 tests with 1 opt-in skip; restores 5+11 green;
`pip-audit` clean; schema and migration state consistent with AI-01's `0010`.

**Concurrent multi-user writes: NOT SAFE.** 31/31 parallel trials produced duplicate catalog
identities with the same normalized IRC; the database has no constraint and the write path takes
no lock.

**Overall: READY as a single-writer local-review candidate only — NOT READY for any environment
where two staff sessions can write at the same time**, and not a Stage-A certification. Promotion
requires owner decision B (with the §7 trade-offs decided), the data remediation those options
imply, and the operational gate in decision C.

---

## Appendix A — Commands and exit codes

```bash
# refs and ancestry
git fetch origin pull/42/head:refs/ai02/pr42          # exit 0
git merge-base --is-ancestor refs/ai02/pr41 refs/ai02/pr42   # exit 0 (ancestor)
git merge-base --is-ancestor refs/ai02/pr42 refs/ai02/pr35   # exit 1 (not an ancestor)

# environment
pip install --no-cache-dir --require-hashes -r requirements.txt          # exit 0
python manage.py check                                                   # exit 0
python manage.py makemigrations --check --dry-run                        # exit 0
python manage.py migrate --noinput                                       # exit 0
python manage.py migrate --check                                         # exit 0
python manage.py inspect_postgresql_schema                               # exit 0, no_selected_issues
python -m tools.verify_runtime_lock                                      # exit 0
pip check                                                                # exit 0
pip-audit --strict --vulnerability-service pypi -r requirements.txt      # exit 0

# suites
python manage.py test <six pin suites> --settings=daroobank.synthetic_test_settings   # exit 1 (T_A, 8 failures)
python manage.py test --settings=daroobank.synthetic_test_settings                  # exit 0 (T_B, 2175 OK)
python manage.py test catalog --settings=daroobank.synthetic_test_settings          # exit 0 (446 OK)
DAROOBANK_RESTORE_TESTS=1 …             test daroobank.test_synthetic_restore       # exit 0 (5 OK)
DAROOBANK_ENCRYPTED_RESTORE_TESTS=1 …   test …encrypted_restore …restore_guard       # exit 0 (11 OK)

# merge / migration compatibility (disposable worktrees)
git merge --no-commit --no-ff refs/ai02/pr34     # clean, 10 files, no conflicts
git merge --no-commit --no-ff refs/ai02/pr42     # in PR35 worktree: clean, 3 files
python manage.py test catalog.test_identity_migration catalog.test_manual_entry      # exit 0 (48 OK)

# measurements
python /tmp/a2/behaviour_checklist.py     # 12/12 items, JSON
python /tmp/a2/race_harness.py            # A/B/C/D/E, JSON
python /tmp/a2/audit_index_feasibility.py # census + rolled-back DDL, JSON
python /tmp/a2/contention_bench.py        # 20 concurrent distinct creates
python /tmp/a2/hol_bench.py               # 300 ms batch vs 8 single writers
```

Artifacts (disposable, outside the repository): `/tmp/a2/full_TB.log`, `catalog.log`,
`checklist.json`, `race_final.json`, `audit.json`, `race_smoke*.json`.

## Appendix B — What was not done

- No merge, push, rebase, reset of a shared worktree, or branch modification.
- No change to permissions, publication rules, schema uniqueness, or catalog policy.
- No index or constraint left in any database; all DDL was rolled back (proved by
  `index_present_after_rollback: false`).
- No clinical or pricing work; PR #37/#38/#39 untouched.
- Restores were run but the Chromium suite was not re-run in this session (it is skipped by
  default and was not part of this mission's checklist).
- The duplicate census is synthetic; a production census has not been taken.
