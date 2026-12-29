# AI-02 final IRC protocol and catalog integration audit

Audited commit: **`20aeea391d92dc73d1dc7e1f62bddd52a36ae334`** (branch
`arena/ai01-final-manual-ui-review`), tree **`ca0ea1fd7b9d75a42aba4568250a9e224b08764a`**,
842 tracked files, 26 project migrations (41 applied).

Method: the canonical tree was checked out into a detached worktree and audited **as it is**. No
patch was replayed, no evidence branch was merged, no file in the canonical branch was changed. The
seven Stage A–D patches were used only as a *comparison key* (their checksums and the tree they
produce are already recorded in `ai02_stageA_evidence/`), never as an input.

Environment for every measurement below: disposable PostgreSQL 16.2 cluster (`initdb`, trust auth,
`lsuper` role, compiled defaults — `max_connections=100`, no wait bounds), Django **5.2.20** (the
locked pin), psycopg 3.3.9, CPython 3.11 / Unicode **14.0.0**, 2 vCPU sandbox.

---

## 1. Are the seven changes really in the canonical base?

Yes — and the comparison is file-precise rather than narrative. The series touches 59 paths; the
canonical tree contains all 59:

| Outcome | Files | What they are |
|---|---|---|
| **byte-identical** to the series result | **46** | every `catalog/` file: `irc_guard.py`, `irc_sql_normalization.py`, `testing_irc.py`, `test_irc_stage_a_guards.py`, `manual_entry.py`, `duplicates.py`, `projection_repair.py`, `models.py`, migrations `0009`–`0015`, `management/commands/repair_catalog_projection.py`, plus `daroobank/postgresql_inspection.py` and the pricing/manual-view tests |
| differ | 13 | only repository-wide **count pins**, see §2 |
| missing | **0** | — |

`ai02_final_audit/evidence/series-compare.tsv` lists all 59 paths with the verdict.

Migration and protocol code is entirely in the first bucket: **no migration, trigger, function,
service or test module of the series was altered after integration.** The SQL normalizer's
`TABLES_DIGEST` measured on the canonical tree is `df98e0f723f0c9109f4951835d589f9d2c268bc28860e146e4e6cb1c1d213b90`,
identical to the digest measured independently on the patch-replay tree — the generated
`catalog_irc_normalize` body is the same text in both.

### Provenance of the series used as the comparison key

```
c4f084605bcbad843348c748531075da6dad836dec2a62251870852626864374  05_irc_acknowledgement_registry.patch
6e3a4ecdcdebcf1bc1691cee859ba84bb976b397fcda408e15291bf2dd79db9c  06_irc_projection_derived.patch
17812a526e70693507b286885713a70c93450fc0713f7a6c155f9e63181a5e3f  07_synonym_bound_and_package_census.patch
f664869db1e7c7b0cf1af91d1451f49db7449d0bb185eebdc5640e5af1357ba0  08_legacy_backfill_evidence_guards.patch
f4da75d9e277e1ecf6e048ba30b075a56838eed25914410723f5128f784b79fb  09_repair_swap_and_inspection_policy.patch
881736ca2660aefce667b95d7bf2fbbdea6676f7e61d2cdb5a2890ca3698139c  10_stage_a_d_tests_and_fixtures.patch
40498b4d8b014b8049006338422aa36cda9c43566a81e3d1137d5eadf2fba71f  11_evidence_protect_and_pin_reconciliation.patch
```

Patch `05` is the value the mission requires (`c4f08460…64374`); the seven apply in order to
`3752aaeb` and produce tree `72e9d329dbd00c4f99b65d92619ca35b26ea3aca` (59 files, +2328/−287).
Those checksums and the replay are **not** committed into the canonical tree; they live in the
evidence bundle on `arena/dff1448a-daroobank-com` (`ai02_stageA_evidence/patches/`).

## 2. The thirteen differing files are count pins, and each one is correct for the canonical tree

Every difference is a number, and every number was re-measured on the canonical tree:

| File | Pin | Series value | Canonical value | Measured on canonical |
|---|---|---|---|---|
| `daroobank/test_database_connection_plan.py` | `TREE_FILE_COUNT` | 837 | **839** | 842 tracked files − 3 own files = 839 ✓ |
| `daroobank/test_database_migration_plan.py` | `TEST_MODULE_COUNT` | 257 | **258** | 258 test modules found ✓ |
| `daroobank/test_no_django_admin.py` | staff route count | 54 | **55** | one staff route added by AI-01 ✓ |
| `daroobank/test_backup_operating_service_plan.py` | `TRACKED_FILES` etc. | 840 | **842** | `git ls-files` = 842 ✓ |
| `daroobank/test_api_permissions_plan.py`, `test_architecture_hosting_plan.py`, `test_backup_recovery_plan.py`, `test_data_governance_plan.py`, `test_mfa_implementation_plan.py`, `test_monitoring_response_plan.py`, `test_no_read_audit.py`, `test_secret_rotation_plan.py`, `docs/API_PERMISSIONS_PLAN.md` | derived counts | — | shifted by the same two files / one route / one test module | consistent, and the suite that owns each pin is green (§4) |

The direction of the reconciliation matters and is correct: the pins were moved **to the tree**, not
the tree to the pins. Nothing in `catalog/` moved to accommodate a test.

## 3. Normalization: Python vs SQL, measured

`ai02_final_audit/evidence/normalization-parity.json` (24 targeted cases) and
`evidence/probes/irc_normalize_probe.json` (whole-code-point sweep):

| Measurement | Result |
|---|---|
| Code points swept (Python `normalize_search` vs SQL `catalog_irc_normalize`) | **1 112 063**, **0 mismatches**, 62 undecidable |
| Real-world corpus | 91 / 91 identical |
| Persian digits `۱۲۳۴۵۶۷۸۹` → `123456789` | identical in both |
| Arabic-Indic digits `١٢٣٤٥٦٧٨٩` → `123456789` | identical in both |
| Arabic yeh/kaf `ي ى ك` → `ی ی ک` | identical |
| teh marbuta `ة ۀ` → `ه` | identical |
| tatweel `ـ`, ZWNJ/ZWJ, Mn/Me/Cf deletion, NFD vs NFC `é` | identical |
| `ß`→`ss`, `ﬃ`→`ffi`, Greek ypogegrammeni expansions | identical (SQL uses `replace()`, Python `casefold()`) |
| `U+FDFA`×12 → 216 characters | identical, and refused by the named 200-character synonym bound |
| **Unicode-version skew** (PostgreSQL 16 normalises with Unicode 15.0, CPython 3.11 with 14.0) | identical, including `U+1E030`–`U+1E06D`, which PostgreSQL 15.0 folds and Python 14.0 does not — held aside as private-use sentinels around the NFKC step and restored afterwards |
| Private-use sentinel input `U+E100` | **the one measured difference**: SQL returns `NULL` (fails closed), Python returns the character. By design: the database refuses to invent a projection it cannot derive, and the `catalog_irc_projection_required` refusal is named |

The sweep is the stronger statement: it re-derives the divergence range rather than trusting the
hard-coded one, so a Python or PostgreSQL upgrade that moves the skew fails the probe.

## 4. Verification runs, on the canonical tree

| Check | Result | Log |
|---|---|---|
| full synthetic suite | **`Ran 2276 tests in 1023.834s`, `OK (skipped=10)`**, exit 0 | `evidence/suite-canonical-full.log` |
| `catalog` app alone | **`Ran 502 tests in 208.533s`, `OK (skipped=1)`**, exit 0 | `evidence/suite-canonical-catalog.log` |
| migration drill | forward to head `0`; backward `0015`,`0014`,`0013`,`0012`,`0011`,`0010`,`0009` each `0` with the recorder reporting the expected leaf; forward from `0009` `0` | `evidence/migrations/` |
| schema inspection after the drill | `no_selected_issues`, `expected_partial_unique_indexes 1`, `missing 0`, `unsupported_unique_constraints 0`, `disabled_triggers 0`, `invalid_indexes 0`, `unvalidated_constraints 0` | `evidence/migrations/inspection-after-drill.json` |
| restore drill | 3 rows / 3 claims / 1 evidence row; plain and AES-256 encrypted round trips byte-identical; the guard still refuses a duplicate in both restored databases; `evidence` and `holders` md5 equal source vs restored | `evidence/restore/` |
| N-1 projection probe | 13/13 | `evidence/probes/n1-projection-probe.json` |
| N-3 synonym probe | 26/26 | `evidence/probes/n3-synonym-probe.json` |
| race probe, 16 threads × 5 trials, one code | every trial **1 created / 15 refused / 0 other errors**, registry left with exactly 1 claim | `evidence/probes/race-and-latency-probe.json` |
| acknowledgement race, 16 threads | 16 acknowledged, 0 refused, **16 evidence rows** | same file |
| latency (2-core sandbox) | create median **2.102 ms** / p95 2.333; raw update median **0.647 ms** / p95 0.736 | same file |

The canonical suite has **21 more tests and 21 more catalog tests** than the patch-replay tree
(2276/502 vs 2255/481); they are AI-01's integration work, including the browser-found swap refusal
regression. No test was skipped beyond the baseline's 10 (1 in the catalog app).

### 4b. The same suite on this branch's final commit (after the F-7 fix)

| Check | Result | Log |
|---|---|---|
| full synthetic suite on the exact final commit | **`Ran 2257 tests in 997.644s`, `OK (skipped=10)`**, exit 0 at `2026-12-29T09:44:17Z` | `evidence/suite-final-commit.log` |
| `catalog` app alone on the final commit | **`Ran 483 tests in 210.939s`, `OK (skipped=1)`**, exit 0 | `evidence/suite-final-catalog.log` |
| the three pin suites alone (tree, tracked files, test modules) | `Ran 124 tests`, `OK` | `evidence/suite-pins-worktree.log` |
| `daroobank.test_secret_rotation_plan` after the keyed-site reconciliation | `Ran 35 tests`, `OK` (the 36th "test" in that log is a typo in the probe label, not a test) | `evidence/suite-pins-after-keyed-site-fix.log` |
| integration probe (import + repair), canonical | import: 1 created, 1 skipped-`duplicate`, evidence delta **0**; repair: `TypeError: Unexpected snapshot value` on a row with `package_quantity = 10.0000` | `evidence/integration-probe-canonical.json` |
| integration probe (import + repair), fixed | identical import result; repair `needs_repair ['search_text']` → `repaired`, `irc_normalized` still database-derived (`rep-…`), tampered token refused with `ProjectionRepairError` | `evidence/integration-probe-fixed.json` |

2257 = the canonical 2276 minus AI-01's 21 tests that are not on this branch, plus the 2 new repair
tests; 483 catalog tests = the patch-replay baseline 481 plus the same 2. The import half of the probe is byte-for-byte the same on both trees, which is what shows the
fix touched nothing else.

Two measurements worth recording, because both cost a suite run to learn:

* **A suite must run in a git checkout, not an archive.** The plan suites shell out to `git ls-files`;
  running the suite from a `git archive` extraction produced 54 spurious errors and 2 failures that
  have nothing to do with the code. The final run above is in a worktree whose index lists exactly the
  840 application paths (the audit and evidence directories are removed from the index, not just from
  disk), so the population pins measure the application tree the way the canonical branch does.
* **`catalog.test_identity_write_conflicts.test_actual_postgresql_deadlock_is_reported_as_conflict`
  flaked once** (one failure in one of three full runs, on an unmodified module), and passed in the
  other two, including the final one. It orchestrates two backends and a selected deadlock cycle; on a
  two-core sandbox with a 100-connection cluster, timing occasionally loses the cycle. Recorded as an
  observation, not a finding — but it is a test that can fail without the code being wrong, and a CI
  gate should know that before it treats a red run as a regression.


## 5. Protocol behaviour, measured against the database

`evidence/protocol-probe.json`, on a freshly migrated disposable database. Every line is a database
answer, not an assertion:

| Question | Answer |
|---|---|
| A. Unacknowledged second claim, through the ORM | refused by **`catalog_ircholder_single_unacknowledged`** |
| A2. Same attempt through `create_presentation` | refused with **`DuplicateAcknowledgementRequired`** (the service translated it) |
| B. Delete the original claim (no evidence, no revision) | **refused** by the holder foreign key (`catalog_ircholder_presentation_id_…`) — a claim cannot outlive its subject |
| B2. A third, unacknowledged claim on the same code | refused by `catalog_ircholder_single_unacknowledged` |
| C. Delete the row that carries the evidence | **refused** by the evidence foreign key (`catalog_presentation_presentation_id_…`) — evidence protects its subject |
| D. `UPDATE` the evidence row | refused by **`catalog_ircacknowledgement_immutable`** |
| D2. `DELETE` the evidence row | refused by **`catalog_ircacknowledgement_immutable`** |
| E. Clear the acknowledgement token with plain SQL while another row holds the code | **refused by the partial unique index** — a session cannot hand itself an exemption that would leave two unacknowledged claims |
| F. Set `daroobank.irc_ack` by hand, then insert a duplicate | **admitted**, one evidence row written, naming the session user — the documented bypass, measured |

Deletion refusal is therefore layered: revision `PROTECT` (any service-created record), holder FK
(any claimed record), evidence FK (any acknowledged record), plus the evidence triggers. A record
created through the manual service cannot be deleted at all, because its revision row is `PROTECT` —
a fact worth stating, since it makes "delete a duplicate" a non-option before any evidence question
arises (S-2).

## 6. Contract verification — documented surface vs actual code

`evidence/contract-dump.json` is generated with `inspect.signature` against the canonical tree.
Everything the handoff promises is present; three statements needed correction, and the corrections
are applied to `ai02_stageA_evidence/AI02_STAGEA_AI01_HANDOFF.md` in this same change:

| Contract item | Documented | Actual (canonical) | Verdict |
|---|---|---|---|
| `find_duplicates(values, *, exclude_pk=None)` | bound 50, kinds `irc`/`identity`/`possible`, exact-IRC first | identical | ✓ |
| `blocking_duplicates(...)` | `irc`+`identity` only | identical | ✓ |
| `DuplicateAcknowledgementRequired.duplicates` | same shape as `blocking_duplicates` | class attribute `duplicates`, subclass of `ManualEntryError(ValueError)` | ✓ |
| `acknowledging_duplicates(*, actor, reason, irc_normalized, duplicate_pks)` | sets `daroobank.irc_ack`, returns token, clears on exit, no nesting | identical; `__exit__` always writes `''` | ✓ |
| `clearing_acknowledgement()` | clears, no-op on exit | identical | ✓ |
| `create_presentation(*, actor, data, synonyms=(), reason, acknowledge_duplicates=False, session_auth_hash=None)` | not previously documented as a signature | as shown; `@transaction.atomic`; revision in the same transaction | corrected |
| `update_presentation(*, actor, presentation, data, synonyms=None, reason, acknowledge_duplicates=False, …)` | row lock, change tracking, ack recorded in `changes['duplicates_acknowledged']` | identical | ✓ |
| `swap_irc(*, actor, first, second, reason, session_auth_hash=None)` | pkey-ordered locks, self-acknowledging, clears `ack_token`, returns `{'first','second','irc'}` | identical | ✓ |
| `swap_irc` refusal mapping | "refusals are `ManualEntryError`" | **a third holder of a code raises a raw `IntegrityError`**; the views catch it (`catalog/manual_views.py`, AI-01 commit `d3505e3`) | **corrected — see F-3** |
| `_save_guarded` | savepoint, one re-read, one retry, maps length/duplicate refusals | identical, and it also maps `catalog_irc_projection_length` | ✓ |
| `preview_projection(*, presentation_id)` / `apply_projection(*, presentation_id, token, synthetic_confirmed=False)` | token TTL 600 s, salt `catalog.synthetic-projection-repair.v1`, never writes `irc_normalized` | identical; `synthetic_confirmed` has a default | corrected (default) |
| Constraint names | `catalog_ircholder_single_unacknowledged`, `catalog_synonym_normalized_length`, `catalog_irc_projection_length` | identical, plus `catalog_irc_projection_required`, `catalog_synonym_projection_required`, `catalog_ircacknowledgement_immutable` | ✓ |
| Recognition order | `diag.constraint_name` first, then text | identical for all three predicates | ✓ |

## 7. Findings

Severity is about consequence for the owner, not about effort to fix. None of these blocks the
protocol; each is something the acceptance story currently overstates.

**F-1 (medium — attribution). The evidence row does not name the application user.** The trigger
writes `actor = session_user`, `txid = pg_current_xact_id()`, `duplicate_of = <lowest other
presentation>`; the token is stored verbatim and is a one-way digest of
`actor-pk | reason | irc | pks | uuid`. Measured (`evidence/attribution-probe.json`): the Django user
`attribution-auditor` acknowledged, and the evidence row says `actor = ai02admin` — the database
login, identical for every writer in this deployment. There is no key between an evidence row and a
revision row (evidence has no revision FK; revisions have no `txid`). **What actually attributes the
decision** is the revision row written in the same transaction: `editor` plus
`changes['duplicates_acknowledged']` plus `reason`, which the service records on both create and
update. The evidence table proves *that* an acknowledgement happened, in which transaction, for
which code and against which other presentation — not *who* made it. Any document that says the
token "carries the actor" is wrong; the handoff was corrected.

**F-2 (medium — integration/docs). The canonical branch's schema and security documents do not
describe migrations 0011–0015.** `docs/DATABASE_SCHEMA.md` ends its implemented-schema narrative at
`0010`; it never mentions `catalog_ircholder`, `catalog_ircacknowledgement`, the three triggers,
`catalog_irc_normalize`, the census view, the legacy backfill or `daroobank.irc_ack`.
`docs/SECURITY.md` states no residual boundary for the guard. The code and the tests carry the
protocol; the repository's stated authorities do not. This is the one integration gap the audit
would fix next, and it is a documentation change, not a behaviour change.

**F-3 (low–medium — contract asymmetry). `swap_irc` lets the guard's `IntegrityError` escape.**
`create_presentation`/`update_presentation` translate a duplicate refusal into
`DuplicateAcknowledgementRequired`; `swap_irc` does not, because it acknowledges its own write and a
refusal can only come from a *third* holder of one of the two codes. AI-01 found this in a browser
and patched the views (`d3505e3`) to catch `IntegrityError` and use `is_duplicate_violation`. The
behaviour is correct now, but the burden is on every caller and the contract table said otherwise.
Recommendation: map it inside `swap_irc` (a `ManualEntryError` naming the third holder), so the
service keeps its promise and the views lose a special case.

**F-4 (low — enforcement scope). Only the IRC claim is enforced by the database.** Identity
duplicates ("same name, manufacturer, strength, form and package") are enforced by
`blocking_duplicates()`, which is Python over `search_text` — a column the database deliberately
does not derive (S-4). A raw `COPY`/`bulk_create`/`UPDATE` that bypasses `save()` can therefore
create an identity duplicate with a different IRC that neither the trigger nor the index sees. That
is consistent with the design, but it narrows the honest claim to: *the database enforces IRC
uniqueness; the service enforces package-identity acknowledgement, and only for writes that pass
through it.*

**F-7 (high — the repair tool cannot repair a record that states a package quantity).**
`preview_projection` reads every concrete column of the row and hashes the result into the signed
state digest. `_json_default` knew how to serialise `datetime` only, and `package_quantity` is a
`Decimal`, so the digest raised `TypeError: Unexpected snapshot value` — for exactly the records the
manual-entry flow creates. The suite never noticed because every existing repair fixture leaves
`package_quantity` empty.

Measured on the canonical tree, a row with `package_quantity = 10`:

```
manage.py repair_catalog_projection --id 1
  File "catalog/projection_repair.py", line 91, in _json_default
TypeError: Unexpected snapshot value
```

and the same call through `preview_projection()` — a raw traceback from a management command, not a
`ProjectionRepairError`, so nothing the command can report either. `evidence/f7-repair-decimal.txt`
holds the before/after transcript, and `evidence/integration-probe-canonical.json` / `-fixed.json` show
it end to end on a migrated database.

The import path never exposed it either: `import_rows` deliberately writes `package_quantity = None`
(measured: `package_quantity_of_imported_row = 1` on both trees), so the only records that carry a
quantity are the ones a human enters one at a time through `create_presentation` — the path the repair
tool exists to serve.

**Fixed in this change** on `arena/dff1448a-daroobank-com`: `_json_default` serialises `Decimal` as
`{'decimal': '<exact digits>'}` (never a float, so two previews of one row hash the same state), and
`ProjectionRepairStatedQuantityTests` covers both the service pair and the command end to end, on a
row created through `create_presentation` with `package_quantity=Decimal('12.5')`. The canonical
branch is untouched; AI-01 needs to cherry-pick this commit, which is a four-line change plus two
tests.

**F-5 (info — dead code).** `catalog/irc_sql_normalization.py::_describe()` contains
`... if False else None`, so its `mappings` value is always `None`. Harmless; worth deleting.

**F-6 (info — deliberate asymmetry).** A private-use character in the input is passed through by
Python and refused (NULL, fail-closed) by SQL. Documented in the module; the consequence is that such
a row keeps whatever projection its writer supplied, and a writer that supplies none is refused by
name.

## 8. Trust boundary — what is protected, and what is not

Protected, and measured: two writers cannot both hold an unacknowledged claim on one normalized IRC
(16-way race, 5 trials, one winner each time); the obligation cannot be dodged by bulk, `COPY` or raw
SQL, because the trigger derives and claims on every path; evidence cannot be edited or deleted
(named refusals); an acknowledged record cannot be deleted; a session cannot clear an exemption that
would leave two unacknowledged claims.

Not protected, and **not claimed**: the transaction-local `daroobank.irc_ack` is a convention between
the application and the trigger, not a cryptographic boundary. Any session that can run
`set_config('daroobank.irc_ack', …)` can admit a duplicate and mint evidence naming whatever actor
the trigger copies from the session — measured as finding F above. A database owner or superuser can
disable the trigger, set `session_replication_role = 'replica'`, `TRUNCATE` the tables, or edit
`catalog_ircholder` directly; the suite pins the fact that the role in use *is* a superuser, and the
inspector reports `session_replication_role_replica` rather than pretending it cannot happen. The
production role split that would bound this (runtime role owning no schema, no `TRUNCATE`, no
`ALTER`, `INSERT`-only on the evidence table, migration owner separate) is **specified and not
implemented** in this base — nothing in this audit should be read as saying it is in place.

## 9. Owner decisions S-1 … S-11

All eleven remain open. This audit resolved none of them and asserts no preference; it adds measured
input to four:

* **S-1** (which legacy row is canonical): `0014` still keeps "the first row the trigger sees" and
  acknowledges the rest; the drill proves the backfill is idempotent, not that its choice is right.
* **S-2** (deleting acknowledged records): every service-created record is undeletable because its
  revision row is `PROTECT` — so the decision is really "may any manual record ever be deleted",
  which is broader than the evidence question.
* **S-4** (`search_text` ownership): finding F-4 quantifies the cost — identity-duplicate detection
  is only as fresh as that column.
* **S-5** (superuser boundary): measured in §8 rather than asserted.

## 10. Acceptance criteria

| Criterion | Verdict |
|---|---|
| Full synthetic suite green on the exact final commit | **pass** — on the audited base `20aeea3`: 2276 tests, `OK (skipped=10)`; on this branch's final commit: 2257 tests, `OK (skipped=10)`, exit 0 (§4b) |
| All migrations and restore drills pass | **pass** — forward/backward/forward and both restore paths |
| Normalization and concurrency probes pass | **pass** — 0 mismatches over 1 112 063 code points; 5×16-thread races with one winner |
| No trigger is weakened | **pass** — the 5 `triggers_disabled()` uses construct pre-guard damage or deliberately invalid rows, and skip when the role is not a superuser; no guard was relaxed for a fixture |
| No owner decision S-1…S-11 silently resolved | **pass** — all open, §9 |
| No claim exceeds the verified trust boundary | **pass** — §8, with F-1 and F-3 as corrections to the documentation |

## 11. Limits of this audit

It ran on a two-core sandbox with a local cluster and a superuser role: it says nothing about
performance under production load, about a non-superuser runtime role (which does not exist yet), or
about behaviour on PostgreSQL versions other than 16.2 / Unicode 15.0. It audited one branch at one
commit; AI-01 is still committing. The 13 pin differences were explained by measurement, not by
trusting the commit message that produced them. And it did not, and cannot, prove the absence of
duplicates in data the database was never asked about — the guard protects writes, not history.

## 12. What this audit changed in the code

One code change, and it is a defect fix, not an audit convenience:

| Change | Why |
|---|---|
| `catalog/projection_repair.py` — `_json_default` serialises `Decimal` as an exact string in the signed state digest | finding F-7: without it, preview and apply raise `TypeError` for every record that states a `package_quantity`, and the management command prints a traceback |
| `catalog/test_projection_repair.py` — `ProjectionRepairStatedQuantityTests` (2 tests) | the two paths the existing fixtures never took: the service pair, and the command with `--commit` |

Nothing else in `catalog/` changed — no trigger, constraint, migration, guard, service signature or
documented refusal was touched, and no fixture was accommodated. The fix is on
`arena/dff1448a-daroobank-com` only: **AI-01 must cherry-pick it**, because the audit is not allowed
to commit to the canonical branch and doing the same edit twice by hand is exactly how the two trees
would drift.

A second commit reconciles the one static pin the fix moved, by measuring:

| Pin | Before | After | Why |
|---|---|---|---|
| `daroobank/test_secret_rotation_plan.py` → `KEYED_SITES`, and the same list as prose in `docs/SECRET_ROTATION_PLAN.md` | `catalog/projection_repair.py:75` | `catalog/projection_repair.py:76` | the new `from decimal import Decimal` line sits above the `salted_hmac` call, so the site the scanner reports moved one line down. The number of keyed digests (9), the salts and every other site are unchanged — verified by running `daroobank.test_secret_rotation_plan` after the edit |

Nothing else moved: the tree population (837/840/842 as each suite measures it), the test module
count, the route count and the document corpus are unchanged, because the fix edits files rather than
adding them.

Deliberately **not** done: no `docs/CHANGELOG.md` entry. That file's token counts are pinned by
`daroobank/test_database_connection_plan` and friends, so an entry added here would move repository
pins that belong to AI-01's reconciliation; the change is documented in this report and in the
commit message instead.

## 13. The commits, and how to re-run any of this

Audited base: `20aeea391d92dc73d1dc7e1f62bddd52a36ae334`, tree
`ca0ea1fd7b9d75a42aba4568250a9e224b08764a`.

| Commit | Contents |
|---|---|
| `997065d` | the F-7 fix (`catalog/projection_repair.py`, `catalog/test_projection_repair.py`) plus this audit bundle and the handoff corrections (§4b, §12, §13) |
| `d150075` | **final application commit** — the keyed-site pin reconciliation; the suite in `evidence/suite-final-commit.log` ran on exactly this tree |

The evidence commit that carries this report and the logs is the branch tip; it changes no
application file, and the table above is what a reviewer should pin.

Reproducing any measurement, in a disposable git worktree of the final commit with the four `ai02_*`
directories removed from the working tree **and from the index** (`git rm -r --cached`), a disposable
cluster, and the venv from `requirements.txt`:

```bash
ai02_final_audit/harness/run_suite.sh        <tree> <db> <log>            # the whole suite
ai02_final_audit/harness/run_probes.sh       <tree> <db> <outdir>         # N-1, N-3, normalizer, race
ai02_final_audit/harness/migration_drill.sh  <db>  <outdir>               # forward / backward / forward
ai02_final_audit/harness/restore_drill.sh    <db>  <outdir>               # plain + encrypted restore
ai02_final_audit/harness/protocol_probe.py   <db>                         # the seven protocol answers
ai02_final_audit/harness/attribution_probe.py <db>                        # who the evidence row names
ai02_final_audit/harness/integration_probe.py <db>                        # import_rows and the repair path
```

The probes create their own rows and print JSON; none of them asserts — they are meant to be read, and
every number in this report comes from one of them or from a suite log in `evidence/`.
