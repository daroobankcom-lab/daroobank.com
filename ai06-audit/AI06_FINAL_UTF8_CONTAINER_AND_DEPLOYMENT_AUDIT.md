# AI-06 final independent audit — UTF-8, database guard, Docker, Windows, production readiness

**Mode:** read-only. Nothing in the candidate tree was modified, no migration was rewritten, no AI-06 patch
was applied, no volume was deleted, nothing was pushed to the candidate branch, nothing was merged, deployed
or published. All probes ran in disposable PostgreSQL databases on synthetic rows.

**Auditor session:** `arena/4155a4b9-daroobank-com` (the audit report and evidence live on this session
branch, which is *not* the candidate and is not merged anywhere).

---

## 1. Identity gate

| Item | Required | Measured | Result |
|---|---|---|---|
| Candidate HEAD | `7cb7d224c46e7dfbb9045e32f4ca3b4b1cbcf728` | `7cb7d224c46e7dfbb9045e32f4ca3b4b1cbcf728` | **match** |
| Candidate tree | `77c04afd34434867d3810c76c8652fe3d641b18a` | `77c04afd34434867d3810c76c8652fe3d641b18a` | **match** |
| Branch pointer | `arena/81b003b2-daroobank-com` → required HEAD | `refs/remotes/origin/arena/81b003b2-daroobank-com` = `7cb7d224…` | **match** |
| CI run | `52706069012` | head `7cb7d224…`, *Development checks*, **success** | **match** |
| Tracked files | — | **857** | — |
| Top commit | — | `7cb7d22 Merge Stage-A candidate into fixed branch`; parent `4a8af2c Stage-A local review: port verified UTF-8 and startup fixes`; parent `85b7052` = the AI-05 base | — |

**Ancestry (all measured with `git merge-base --is-ancestor`):**

| Commit | Ancestor of the candidate? |
|---|---|
| `ba774e87449e376fcf750c3feff8345403fa6edc` (main) | yes |
| `85b70524af8f7c690738bb95dd38ed9fdcdc73ad` (AI-05 base) | yes |
| `13b140611fd45abd2206ddb22944d850517f2a94` (AI-01 F-1 acceptance) | yes |
| `997065d411b3735bda26e93b07b9adf60db53fb9` (AI-02 F-7 source commit) | **no** — correct: F-7 arrived by content, not by merging that commit |

**Runtime and environment of this audit:** Python 3.11.2, PostgreSQL 16.2 (server and client, disposable
cluster on a local socket), git 2.39.5, Node 22.22.3, Django 5.2.20 from the candidate's own lock file.
**Absent from this environment:** Docker engine, Docker Compose, `podman`, `pwsh`/`powershell`, `grype`/`syft`/
`trivy`, any container registry. Everything that needs one of those is marked **NOT TESTED** below and is
never inferred from CI.

The identity gate passes, so the audit proceeded.

---

## 2. AI-06 change-provenance matrix

**Diff of the candidate against the AI-05 base `85b7052`:** 16 files — 15 modified, **1 added** — `+397/−33`.

| File | Status in candidate | Byte-identical to the AI-06 source tree? | Verdict |
|---|---|---|---|
| `compose.yaml` | modified | **yes** (`0deb04c…`) | AI-06 change included verbatim |
| `tools/wait_for_database.py` | modified | **yes** | encoding gate included verbatim |
| `scripts/windows/Start-DarooBank.ps1` | modified | **yes** | included verbatim |
| `scripts/windows/Status-DarooBank.ps1` | modified | **yes** | included verbatim |
| `scripts/windows/Test-Scripts.ps1` | modified | **yes** | included verbatim |
| `scripts/windows/check_stack.sh` | modified | **yes** | included verbatim |
| `docs/LOCAL_REVIEW.md` | modified | **yes** | included verbatim |
| `daroobank/test_environment_documentation.py` | modified | **yes** | included verbatim |
| `daroobank/test_architecture_hosting_plan.py` | modified | no — recounted | pin module: values re-measured on this tree (legitimate) |
| `daroobank/test_backup_operating_service_plan.py` | modified | no — recounted | pin module, re-measured |
| `daroobank/test_data_governance_plan.py` | modified | no — recounted | pin module, re-measured |
| `daroobank/test_database_connection_plan.py` | modified | no — recounted | pin module, re-measured |
| `daroobank/test_monitoring_response_plan.py` | modified | no — recounted | pin module, re-measured |
| `daroobank/test_secret_rotation_plan.py` | modified | no — recounted | pin module, re-measured |
| `docs/DEPLOYMENT.md` | modified | no | line-count pins differ because the tree differs; re-measured |
| `AI00_DELIVERY_IDENTITY.json` | **added** | n/a — not an AI-06 file | AI-00 identity record; **note the mismatch below** |
| `docs/SECRET_ROTATION_PLAN.md` | not in the diff | identical to the AI-06 blob `66481ff…` (`:76`) | already present in the AI-05 base |
| `catalog/projection_repair.py` | not in the diff | identical to AI-06 blob `7427f01…` | F-7 present, exactly once |
| `catalog/test_projection_repair.py` | not in the diff | identical to AI-06 blob `0017b3b…` | F-7 tests present |

**The specific checks the mission asked for:**

| Check | Result |
|---|---|
| AI-05 baseline artifacts intact | **yes** — the diff touches 16 files only; everything else is byte-identical to `85b7052` by construction |
| All 31 AI-06-only evidence paths excluded | **yes** — 0 of the 31 paths the AI-06 branch adds exist in the candidate (checked path by path: report, handoff, worklog, audit script, two patches, `ai06-patches/*.sha256`, the SBOM, the retained scan) |
| The AI-06 handoff edit excluded | **yes** — `AI00_LOCAL_REVIEW_HANDOFF.md` is unchanged from the base and contains no "encoding" pointer |
| F-7 present exactly once | **yes** — one `from decimal import Decimal` and one `Decimal` branch in `catalog/projection_repair.py`; blob identical to the AI-06 delivery |
| AI-06 F-7 patch not re-applied | **yes** — the file already carried F-7 in the AI-05 base, and **no commit between `85b7052` and the candidate touches either F-7 file** (`git log 85b7052..HEAD -- catalog/projection_repair.py` is empty) |
| Inventory pins match the real final tree | CI `django` job is **green** on this exact SHA, which is the pins' own test; §7 records an independent full-suite run as well |
| No merge of the AI-06 session branch | **yes** — `405a4a8` (AI-06 tip) is not an ancestor; no AI-06 evidence file is present |

**One discrepancy worth naming.** `AI00_DELIVERY_IDENTITY.json` describes the *AI-00* delivery — commit
`3752aaeb…`, tree `091e09b2…`, 2 227 tests — not the candidate that is being audited (`7cb7d224…`, tree
`77c04afd…`, 857 files). It is a historical identity record, not a lie about the candidate, but a reader who
takes it for the candidate's own manifest would be misled. Recorded as **A-1 (informational)**.

---

## 3. D-1 — the U+000D discrepancy, reproduced independently

### 3.0 Root cause, measured — a Python source-file round trip

This is the part that turns a typo into a class of bug.

`function_sql()` emits **two** raw `U+000D` characters (offsets 881 and 4558 of the 12 999-character
text: one in an `IF '<controls>' <> ''` guard, one in the `translate(value, '<controls>')` table). A raw
`U+000D` cannot survive being stored in a Python source file: Python's source reader applies universal
newlines, so every `CR` and `CRLF` becomes `LF` when the file is read back.

Tested directly on this candidate:

```
function_sql()                                 12 999 chars, U+000D × 2
function_sql().replace('\r','\n')              12 999 chars, U+000D × 0
migration 0012's NORMALIZE_FUNCTION            13 001 chars, U+000D × 0
frozen.strip() == generated.replace('\r','\n').strip()   ->  True
frozen.strip() == generated.strip()                        ->  False
```

So the frozen literal **is** the generator's output after one trip through a `.py` file — the duplicate
`U+000A`, the missing `U+000D` and the identical length are all fingerprints of that single accident, not
of someone mistyping a table. A reviewer comparing the two texts *on screen* sees nothing wrong, because the
readers of both files have already translated the character.

Two consequences for any fix:

1. A migration **cannot** freeze this text by pasting it into a `.py` file — the character is destroyed by
   the act of saving. The replacement text must carry a placeholder and substitute `chr(13)` at import
   (the patch in §15 does exactly that).
2. A regression test asserting `frozen == function_sql()` can never pass while 0012 keeps its text; the test
   has to assert the *fingerprint* (frozen == generator with `\r`→`\n`) and separately assert that the
   replacement migration equals the generator *exactly*. Both assertions exist in the proposed module (§4).

### 3.1 Source comparison, at codepoint level

The frozen table lives in `catalog/migrations/0012_irc_projection_derived.py` as `NORMALIZE_FUNCTION`; the
generator is `catalog/irc_sql_normalization.function_sql()`. Both were extracted and compared **without
rendering**:

| | Frozen literal in 0012 | Generated by `function_sql()` |
|---|---|---|
| Literal pair length | 3 629 → 1 505 | 3 629 → 1 505 |
| C0 characters in the translate source, in order | `U+0009`, `U+000A`, `U+000B`, `U+000C`, **`U+000A` (duplicate)**, `U+001C`, `U+001D`, `U+001E`, `U+001F` | `U+0009`, `U+000A`, `U+000B`, `U+000C`, **`U+000D`**, `U+001C`, `U+001D`, `U+001E`, `U+001F` |
| Occurrences of `U+000D` anywhere in the frozen function text | **0** | 1 (mapped to `U+0020`) |
| Positional mapping produced | `U+0009,000A,000B,000C,001C,001D,001E,001F → U+0020`; `U+000D` **unmapped** | all nine `→ U+0020` |
| Frozen text == generated text | **no** | — |

The two literals have the **same length**, so a length check, a checksum over lengths, or a visual diff through
a renderer cannot see this. The digest the migration docstring quotes (`df98e0f7…`) is the digest of the
*generated* tables, not of the frozen text, so it matches while the frozen text is wrong — which is exactly
why D-2's missing test matters.

**Installed function.** After a fresh `manage.py migrate` of the candidate into a disposable database,
`pg_get_functiondef('catalog_irc_normalize(text)')` is **byte-identical to the frozen literal** and
**not** identical to the generator's output.

### 3.2 Behavioural probe (psycopg, parameter-bound, no shell)

| Vector | Python `normalize_search` | Installed (0012) | Generated |
|---|---|---|---|
| `ab cd` | `ab cd` | `ab cd` | `ab cd` |
| **`ab\rcd`** | `ab cd` | **`ab\rcd`** (`U+0061 U+0062 U+000D U+0063 U+0064`) | `ab cd` |
| `ab\ncd` | `ab cd` | `ab cd` | `ab cd` |
| `ab\tcd`, `ab\x0bcd`, `ab\x0ccd` | `ab cd` | `ab cd` | `ab cd` |
| `ab\x1ccd`, `ab\x1dcd`, `ab\x1ecd`, `ab\x1fcd` | `ab cd` | `ab cd` | `ab cd` |
| **`ab\r\ncd`** | `ab cd` | **`ab\r cd`** | `ab cd` |
| **`ab\r\rcd`** | `ab cd` | **`ab\r\rcd`** | `ab cd` |
| **`\r\n`** | `''` | **`'\r'`** | `''` |
| `ab\x85cd`, `ab\u2028cd`, `ab\u2029cd` | `ab cd` | `ab cd` | `ab cd` |

**Method note, because it nearly produced a wrong answer.** The first attempt ran the same vectors through
`psql -c` and showed `U+000D` arriving as `U+000A` — a psql input line-ending artefact, not database
behaviour. The table above is from psycopg parameter binding, which is what the application itself uses. Any
audit of control characters that goes through a shell or a terminal must be distrusted.

### 3.3 What that does to the guard

Direct SQL, triggers enabled, service bypassed (twenty-first-century equivalent of a `COPY` or a `psql`
session), disposable database:

| Step | Frozen function (as installed) | Generated function (swapped in the same database) |
|---|---|---|
| insert `irc = 'ab cd'` | accepted, `irc_normalized = 'ab cd'` | accepted, `'ab cd'` |
| insert `irc = 'ab\rcd'` | **accepted**, `irc_normalized = 'ab\rcd'` | **refused**: *“IRC identity ab cd is already held by presentation 1; an acknowledgement is required”* |
| holders afterwards | **two** unacknowledged: `('ab cd')`, `('ab\rcd')` | one |
| acknowledged retry (`daroobank.irc_ack` set) | admitted, and `catalog_ircacknowledgement` records `('ab\rcd', 'ack:…', duplicate_of)` | refused without a token, admitted with one |

**Through the ordinary service path the same divergence appears, silently.** An ORM save of
`irc = 'ab\rcd'` leaves the in-memory object reporting `irc_normalized = 'ab cd'` (what the service computed)
while the row on disk reads `('ab\rcd', 'ab\rcd')` — the BEFORE trigger overwrites the service's value with
the frozen function's, and the two disagree. So the divergence is not limited to exotic writers: it is
visible in the normal write path for any value carrying `U+000D`.

**Classification of D-1 (mission §3C):** it **can** create two distinct database projections for values the
application considers equivalent — demonstrated above with two unacknowledged holders. The database's claimed
*universal-writer* guarantee therefore **does not hold** for values containing `U+000D`. The ordinary
manual-entry service does reject Cc/Cs input (`catalog/manual_entry.py:53`), but `ProductPresentation.save()`,
`bulk_create`, `COPY` and raw SQL do not, and the guard exists precisely for those. **D-1 stands as HIGH.**

Two mitigating facts, stated so the severity is not overstated: the quality tooling marks any row whose
`irc_normalized != normalize_search(irc)` as `invalid` (`catalog/quality_irc.py:29`), so a divergent row is
*found* by staff review; and the window only opens for one specific codepoint.

---

## 4. D-2 — the regression gap, confirmed open

| Question the mission asks | Answer, measured |
|---|---|
| Does a test recompute `TABLES_DIGEST`? | **No.** `TABLES_DIGEST` is computed at import time in `irc_sql_normalization.py`; no test asserts its value |
| Does a test call `tables_digest()`? | **No.** No reference anywhere outside the module itself |
| Does a test call `function_sql()`? | **No.** Its only appearances are the module definition and two docstrings (0012 and 0014) |
| Does a test compare generated SQL with migration 0012? | **No.** `NORMALIZE_FUNCTION` is referenced only inside migration 0012 (definition and `RunSQL`) |
| Does a test fail when a generator/migration mismatch is introduced? | **No** — and this is provable: the mismatch already exists and the suite is green |
| Is `catalog/tests_irc_projection.py`, which migration 0012's docstring says pins this, present? | **It does not exist.** `ls catalog/tests_irc_projection.py` → *No such file or directory* |

The docstring of migration 0012 states:

> *"``catalog/tests_irc_projection.py`` pins this text against
> :func:`catalog.irc_sql_normalization.function_sql` and against ``irc_sql_normalization.TABLES_DIGEST`` so a
> Unicode or generator change is detected in the test suite instead of silently splitting the service and the
> database."*

A docstring is not an executable test, and here it names a file that was never written. **D-2 stands as
MEDIUM**, and it is the reason D-1 survived: the pin mechanism the design relies on does not exist.

**Proposed regression test — written, and shown red on this candidate / green on the fix.** `catalog/tests_irc_projection.py`, six assertions:

1. `test_the_frozen_function_is_the_generated_function` — import `NORMALIZE_FUNCTION` from
   `catalog.migrations.0012_irc_projection_derived` (via `importlib` on the module path) and assert
   `NORMALIZE_FUNCTION.strip() == function_sql().strip()`; on failure print the first differing codepoint index
   and the two codepoints, so the next reader sees `U+000A` vs `U+000D` and not a 13 KB diff.
2. `test_the_table_digest_is_pinned` — assert `TABLES_DIGEST == 'df98e0f7…'` (the value in 0012's docstring)
   and that the docstring's digest equals it, so a Python or Unicode upgrade fails loudly.
3. `test_the_installed_function_matches_the_frozen_text` — `pg_get_functiondef('catalog_irc_normalize')` body
   equals the frozen body, catching a database that was migrated from a different revision.
4. `test_python_and_sql_normalise_every_control_character_alike` — a fixed vector list containing at least
   `U+0009,000A,000B,000C,000D,001C,001D,001E,001F`, `\r\n`, `\r\r`, ZWNJ and ASCII case pairs, asserting
   `normalize_search(v) == catalog_irc_normalize(v)` for each.
5. `test_a_carriage_return_cannot_open_a_second_identity_slot` — insert `'ab cd'`, then `'ab\rcd'`, and require
   the second insert to be refused by the guard.
6. `test_migration_0012_is_the_generator_after_a_source_file_round_trip` — documents D-1's fingerprint so the
   accident is recognised if it recurs (and so nobody "fixes" history by editing 0012).

**Verified both ways, on disposable databases:**

| Run | Tree | Result |
|---|---|---|
| Red | candidate tree as-is + only this test module | `test_python_and_sql…` **FAIL** `'ab cd' != 'ab\rcd'`; `test_a_carriage_return_cannot_open_a_second_identity_slot` **FAIL** `IntegrityError not raised`; `Ran 3 tests … FAILED (failures=2)` |
| Green | candidate tree + the §15 patch (migration 0016 + this module) | `Ran 6 tests in 2.924s … OK` |

That pair is the answer to "is D-2 real": the tests that should have existed fail on the candidate and
pass on the fix, so the gap is not theoretical.

---

## 5. Migration remediation safety (mission §3E) — analysis, nothing changed

* **Inside this audit nothing was rewritten.** No migration file, no schema, no function in any persistent
  database was touched; the probe databases were disposable and were dropped's siblings at will.
* **If migration 0012 has only ever run in disposable environments**, correcting the frozen literal in place
  is the smallest correct fix — but it rewrites migration history, which changes the checksum of the applied
  migration for anyone who already ran it, and Django will not re-run a migration it believes is applied.
* **If 0012 has run anywhere persistent** — the owner's review stack, any staging host, any database that
  exists today and is expected to keep its data — then the corrected function must be delivered as a
  **forward migration** (`0016_…` or the next free number) that does three things in one transaction:
  1. `CREATE OR REPLACE FUNCTION catalog_irc_normalize` with the generator's current output;
  2. re-derive `irc_normalized` for every existing row (`UPDATE … SET irc = irc` is enough to fire the BEFORE
     trigger, or an explicit `SET irc_normalized = catalog_irc_normalize(irc)`), and then reopen the duplicate
     registry — because rows that were admitted as distinct can now collide, which means the migration must
     either abort with a list of colliding IRCs or record an acknowledgement for each;
  3. leave the historical 0012 text untouched so the applied-migration record still matches its checksum.
* **Whether 0012 has already run on the owner's machine is not determinable from this sandbox** — there is no
  owner database here, and the candidate ships no record of the owner's migration state. That is the deciding
  fact, and it must be answered by the owner or by whoever holds the review stack: `manage.py showmigrations
  catalog` on that machine answers it in one line.

---

**The proposal was exercised on a real database before being written down** (patched copy in `/tmp`,
disposable database, nothing applied to the candidate). Transcript of the behaviours that matter:

```
# start from the buggy state: migrate to 0015, then
rows:    [('ab cd', 'ab cd'), ('ab\rcd', 'ab\rcd')]      two rows the service calls one identity
holders: [('ab cd', None), ('ab\rcd', None)]              two unacknowledged slots   (D-1 reproduced)

$ manage.py migrate catalog 0016
django.db.utils.ProgrammingError: These IRC identities merge under the corrected normaliser and need
an acknowledgement first: ab cd
    -> nothing was changed; the operator acknowledges deliberately

# operator removes the drifted row, then:
$ manage.py migrate catalog 0016
  Applying catalog.0016_irc_normalizer_carriage_return... OK
rows:    [('ab cd', 'ab cd')]
holders: [('ab cd', None)]                                 one slot, as the service sees it

$ manage.py migrate catalog 0015        # reverse
  Unapplying catalog.0016_irc_normalizer_carriage_return... OK
catalog_irc_normalize(E'ab'||chr(13)||'cd') = E'ab'||chr(13)||'cd'   -> old behaviour restored
```

The migration's own text is asserted equal to `function_sql()` character for character (two `U+000D`
included), and the module's docstring records why the placeholder exists, so the next person who pastes
generated text into a `.py` file sees the trap.

## 6. Database guard and concurrency on this exact candidate

**Structure, read from the migrated schema:** `catalog_ircholder(irc_normalized, ack_token, presentation_id)`
with partial unique index `catalog_ircholder_single_unacknowledged ON (irc_normalized) WHERE ack_token IS
NULL`; AFTER trigger `catalog_ircholder_sync_any` on `catalog_productpresentation` maintains the holder and
reads the transaction-local acknowledgement token; BEFORE triggers `catalog_irc_projection_sync_insert/update`
derive `irc_normalized`; `catalog_ircacknowledgement` is the append-only evidence table and it **refuses
deletion from the database itself** (`catalog_ircacknowledgement_no_delete()` raised *“acknowledgement
evidence cannot be deleted”* when this audit tried to clean up a scratch row — a good sign, recorded as a
positive finding).

| Probe (disposable database, synthetic rows) | Result |
|---|---|
| One session holds an IRC uncommitted, another inserts the same value | second session **blocks** (1.5 s observed) and is refused after the commit by `catalog_ircholder_single_unacknowledged` |
| **20 concurrent writers, one IRC, 20 connections** | **1 accepted, 19 refused**, all by `catalog_ircholder_single_unacknowledged`, in 0.10 s; exactly 1 holder row and 1 presentation row |
| Same scenario with the *generated* normalizer | same result — the guarantee is an index, not a read-then-write check |
| Acknowledgement token set | duplicate admitted and the evidence row records `irc_normalized`, `token`, `duplicate_of` |
| Acknowledgement evidence deletion | **refused by trigger** |
| **D-1 under concurrency**: `S3-a b` and `S3-a\rb` at the same time | **both admitted** — two identity slots for one service-level identity |

**On the old “Candidate B race” report:** it does not reproduce here, and it must not be reused as a result.
What this audit measured is the current tree: the concurrency guard is sound (1 of 20), and the only way to
get two slots is D-1's codepoint gap, which is a comparison defect and not a race. My own first concurrency
pass produced a false “CR collided” reading because it allocated `id` from `MAX(id)+1` in each session and the
two sessions collided on the **primary key**; the table above comes from a sequence-allocated id with the
refusal's constraint name recorded, so the two failure modes can never be confused again. That correction is
recorded as a method note, not as a candidate defect.

---

## 7. UTF-8 and Persian persistence matrix

Database: fresh, migrated by the candidate itself. `server_encoding` **UTF8**, `client_encoding` **UTF8**,
`datcollate`/`datctype` **C.UTF-8 / C.UTF-8**, locale provider **c** (libc). All vectors were written and read
back through parameter binding and compared as codepoint lists:

| Vector | Codepoints written | Round trip |
|---|---|---|
| Persian plain `آمپی‌سیلین` | `U+0622 U+0645 U+067E U+06CC U+200C U+0633 U+06CC U+0644 U+06CC U+0646` | identical (10 chars / 21 bytes) |
| ZWNJ `U+200C` | as above, ZWNJ preserved in place | identical |
| ZWJ `U+200D` | `… U+06CC U+200D U+0633 …` | identical |
| Combining hamza `U+0654` | `U+0641 U+0631 U+0622 U+0648 U+0631 U+062F U+0647 U+0654` | identical (stored decomposed, not composed) |
| Persian digits | `U+06F0…U+06F9` | identical |
| Arabic-Indic digits | `U+0660…U+0669` | identical |
| RLM `U+200F` | `U+062F U+0627 U+0631 U+0648 U+200F U+0628 U+0627 U+0646 U+06A9` | identical |
| RLE `U+202B` / PDF `U+202C` | leading / trailing control preserved | identical |
| Bidi isolates LRI/RLI/FSI + PDI (`U+2066/2067/2068`, `U+2069`) | preserved as written | identical |
| Tatweel `U+0640` | `… U+0631 U+0648 U+0640 U+0628 …` | identical |
| Arabic yeh `U+064A` vs Persian yeh `U+06CC` | the two differ in the database and both round-trip | identical |
| Arabic kaf `U+0643` vs Persian kaf `U+06A9` | both round-trip, distinct | identical |
| NFC composed vs NFD decomposed `آ` | `U+0622` vs `U+0627 U+0653` | both round-trip; **`NFC = NFD` is `false` in this database** |
| Mixed bidi + Persian digits inside an RLI/PDI pair | preserved | identical |

**Search behaviour, measured:** `ILIKE` folds ASCII case (`'DarooBank' ILIKE 'daroobank'` → true) while `LIKE`
does not (false); Persian is caseless (`lower()` is identity on both `U+06CC` and `U+064A`, and on kaf), so
`ILIKE` adds nothing for Persian; **ZWNJ is significant** (`%آمپی%` matches the ZWNJ form and the spaced form,
`%آمپی\\u200c%` matches only the ZWNJ form); equality is codepoint-exact, so NFC and NFD are *different* values
and normalisation must happen in the application — which is what `normalize_search` (NFKC + folds) does.

**Python/DB consistency:** on the ten non-`U+000D` control vectors and on the Persian set, `normalize_search`
and the installed SQL function agree. On `U+000D` they do not — D-1.

### 7a. Independent full-suite verification on the exact tree

Run here, not quoted from CI: fresh disposable database, the candidate's own
`daroobank.synthetic_test_settings`, `--noinput`, from the clean worktree at `7cb7d224` (tree
`77c04afd…`):

```
Found 2375 test(s).
Ran 2375 tests in 1413.855s
OK (skipped=10)
```

The ten skips are the repository's declared opt-in exercises, not silent gaps: `DAROOBANK_SEARCH_BENCHMARK`
(synthetic search benchmark), `DAROOBANK_RESTORE_TESTS` (restore drill, also requires `pg_dump`),
`DAROOBANK_ENCRYPTED_RESTORE_TESTS`, `DAROOBANK_BROWSER_TESTS` (Chromium). Their counts are in
`catalog/test_synthetic_search_benchmark.py`, `daroobank/test_backup_recovery_plan.py`,
`daroobank/test_synthetic_restore.py`, `daroobank/test_synthetic_encrypted_restore.py`,
`daroobank/test_browser.py`.

**What that green run does and does not tell you.** It says the inventory pins agree with this tree — the
mission's §2 question is answered by the pins' own test, run here and in CI on the same SHA. It does **not**
say the IRC normaliser is right: the suite is green *with* D-1 present, which is exactly what D-2 means, and
the pin module written in §4 is red on this same tree (two failures) precisely where the suite is silent.

**Does the candidate's UTF-8 implementation match the selected AI-06 changes?** Yes, for the eight files that
carry it: `compose.yaml`, `tools/wait_for_database.py`, `check_stack.sh`, the three PowerShell scripts,
`docs/LOCAL_REVIEW.md` and `test_environment_documentation.py` are byte-identical to the AI-06 delivery
(§2). The pins that differ are re-measured values, not different behaviour.

---

## 8. Docker, Compose and the local stack

| Check | This sandbox | CI on this exact candidate (`52706069012`, job `compose` `163116695704`, `2026-12-30T07:48:53Z → 07:51:04Z`) |
|---|---|---|
| YAML parses | **yes** (PyYAML: 2 services `db`,`web`; 1 volume `postgres_data`; `POSTGRES_INITDB_ARGS: --encoding=UTF8 --locale=C.UTF-8`; web published on `127.0.0.1:8000`; db healthcheck + `depends_on: service_healthy`) | — |
| `docker compose config` validation | **NOT TESTED** — no Docker binary | — |
| Image build | **NOT TESTED** | step *Build and probe the production image* **success** |
| Container startup | **NOT TESTED** | step *Validate and start development stack* **success** |
| Database readiness | **NOT TESTED** | covered by the same step (healthcheck-gated `depends_on`) |
| UTF-8 readiness check | exercised in-process (`tools/wait_for_database` logic) and by the DB matrix above | step *Validate and start development stack* + `check_stack.sh` in the local-review job, both success |
| Application health | **NOT TESTED** | same job, success |
| Reverse proxy / image checks | **NOT TESTED** | `deploy/check_image.sh` and `deploy/check_proxy.sh` inside the compose job, success |
| Synthetic demo mode | **NOT TESTED** (no containers) | CI demo check is part of the compose/local-review jobs |
| Safe stop and restart, volume preservation | **NOT TESTED** | step *Check volume survives normal shutdown* **success** |

Saying it plainly: **a Compose parse is not a Compose run.** The candidate's stack was run on GitHub's Linux
runners, and that is the only evidence of it running; nothing about it was verified on this machine.

---

## 9. Windows 11 compatibility matrix

| Check | Static inspection of this candidate | Windows Server 2025 CI (`windows-scripts` job `163116696106`, success) | Windows 11 + Docker Desktop + WSL 2 |
|---|---|---|---|
| PowerShell 5.1 compatibility | no PS7-only syntax found (`??`, ternary `? :`, `-Parallel`, `class` all absent across the five scripts) | **PS 5.1 ran green twice**: `Test-Scripts.ps1` with a Docker stand-in, then `Test-RealStack.ps1`, both through `powershell -NoProfile …` under `shell: cmd`, so Windows PowerShell 5.1 and not `pwsh` | **NOT TESTED** |
| PowerShell 7 compatibility | same static finding; nothing 7-specific is required | **no job runs PS 7** | **NOT TESTED** |
| `.env` BOM | `Common.ps1` documents the no-BOM rule; `Start-DarooBank.ps1:79` strips `U+FEFF` before parsing | covered by `Test-Scripts.ps1` (asserts no BOM, no CR) and green | **NOT TESTED** |
| `.env` quoting / `export` | `Test-Scripts.ps1` asserts quoted and `export`-prefixed values are read identically | green | **NOT TESTED** |
| `.env` never overwritten | `Initialize-EnvFile` only writes when the file is absent; placeholder values refuse startup | green (`a second start keeps .env` assertion) | **NOT TESTED** |
| Startup behaviour | checks Docker, `.env`, volume-vs-`.env` mismatch, database present in the volume, encoding | green (with a Docker stand-in and then against real Linux containers) | **NOT TESTED** |
| Status output | `Status-DarooBank.ps1` (34 lines) reports container state and the URL | green | **NOT TESTED** |
| UTF-8 database confirmation | `Start-DarooBank.ps1:168` refuses a non-UTF-8 database with a plain message and *“Nothing was deleted”* | green | **NOT TESTED** |
| Localhost binding | compose publishes `127.0.0.1:8000`; `Start-DarooBank.ps1:52` probes `127.0.0.1` | green | **NOT TESTED** |
| Health / readiness | via `/health/` and the opt-in `/health/ready/` | green | **NOT TESTED** |
| Safe shutdown, volumes preserved | `Stop-DarooBank.ps1` runs `docker compose stop` — never `down`, never `-v` — and prints *“All data is kept”* | green | **NOT TESTED** |
| Error handling / retry | `Stop-WithMessage`/`Stop-WithLogs` helpers; retry loops around readiness | green | **NOT TESTED** |
| Destructive commands | owner-facing scripts contain **none**; `down -v` appears only in `Test-RealStack.ps1` and `Remove-Item .env` only in the test harnesses, which refuse to run in a folder that already has a `.env` | green | **NOT TESTED** |

**Windows Server 2025 is not Windows 11 with Docker Desktop.** The CI job is stronger than a syntax check —
`Test-RealStack.ps1` runs the documented start/status/stop commands on a Windows runner against real Linux
containers, including `docker compose down -v` inside its own throwaway checkout. It still says nothing about
Docker Desktop's WSL 2 integration, its credential store, its file sharing, the Windows 11 PowerShell host, or
an owner's machine with an existing volume and an existing `.env`. **Windows 11: NOT TESTED.**

**Exact commands for the owner to run on Windows 11** (from the candidate's own documentation and scripts):

```powershell
# 1. from the repository folder, start the demo
powershell -ExecutionPolicy Bypass -File .\scripts\windows\Start-DarooBank.ps1 -Demo

# 2. open the address the script prints; the documented local address is
#    http://127.0.0.1:8000

# 3. status
powershell -ExecutionPolicy Bypass -File .\scripts\windows\Status-DarooBank.ps1

# 4. safe stop — keeps .env and the database volume
powershell -ExecutionPolicy Bypass -File .\scripts\windows\Stop-DarooBank.ps1
```

Use synthetic demo data only. Never run `docker compose down -v`, never delete `.env`, never point the
scripts at production credentials. If the start refuses, the script's own message names the reason and the
document (`docs/LOCAL_REVIEW.md`) that explains it.

---

## 10. Production image and vulnerability audit

**Fresh scan, on the exact candidate, from the CI job that built the image:**

| Field | Value |
|---|---|
| Image | built by `deploy/check_image.sh` inside job `163116695704`, destroyed at the end of the run (`Remove ephemeral CI resources`) — **no image was published, so no registry digest exists** |
| Scanner | Grype 0.124.0, pinned by digest `sha256:1f1dad752e12491125b49047ad830c58b511b9a1346111d9136e91b52ff71da2`, run `docker save` + scan of the archive |
| Scan timestamp | `2026-12-30T07:48:53Z → 07:51:04Z` (job window), annotation retrieved `2026-12-30` |
| Base image | `python:3.11-slim` — **mutable tag, not pinned by digest**; the scan reports the resolved distribution as **Debian 13.8** |
| Base image digest | **NOT AVAILABLE** — requires a registry or an engine; neither exists here or in CI's artefact policy (CI publishes nothing) |
| Summary | **238 findings: Critical 2, High 65, Medium 101, Low 13, Negligible 55, Unknown 2** |
| Fixable High/Critical | **0** — `deploy/scan_image.sh` fails the step on any High or Critical with a fix and the step is green |
| Critical (both `not-fixed`) | `CVE-2026-151128`, `CVE-2026-151129` — `perl-base 5.40.1-6+deb13u1` |
| High, no fix | 65 matches = **22 distinct ids over 24 packages**: ncurses (4 pkgs), sqlite3 (7 ids on one pkg), util-linux family (4 ids × 9 pkgs), openssl (3 pkgs), glibc (2 ids), gcc runtime (2 ids), acl (2 ids), perl-base (3 ids, one `not-fixed`) |
| Disposition | 2 Critical **accepted-with-blocker** (no upstream fix; cannot be fixed in-image); 65 High **accepted-with-blocker** (all `wont-fix`/`not-fixed`); 0 suppressed |
| Prior findings still present? | **yes** — the same two Criticals and the same High families as the AI-06 scan; the count moved 234 → 236 → **238** across three runs of the same tag, which is the mutable-tag problem in one line |

**SBOM.** The candidate ships none, and none can be produced for the image here (no engine). A CycloneDX SBOM
of the *application* half (10 distributions from the three hash-pinned lock files) was generated for the AI-06
audit and is retained there; it is not an image SBOM and this audit does not pretend otherwise.

**Dockerfile.production review:** single stage from `python:3.11-slim`; `--require-hashes` on three lock files;
`collectstatic` at build with placeholder settings; a system user `10001` with `/usr/sbin/nologin`; code owned
by root so the server cannot change it; `USER 10001`; `HEALTHCHECK` via `deploy/healthcheck.py`; gunicorn via
`deploy/gunicorn.conf.py`; migrations deliberately *not* run by the image. Non-root execution: **yes**.
Debug: settings force production behaviour when `DAROOBANK_DEBUG` is unset (`SECURE_SSL_REDIRECT`,
`CSRF_COOKIE_SECURE`, `SESSION_COOKIE_SECURE`, HSTS from `DAROOBANK_HSTS_SECONDS`). TLS is terminated by
`deploy/nginx.conf` (TLS 1.2/1.3, `ssl_reject_handshake on` for the default server) — a real reverse-proxy
config, exercised by `check_proxy.sh` in CI, but never against a real hostname or CA.

**A dependency audit does not cover this.** `pip-audit --strict` on both images is green; that says nothing
about the 238 operating-system findings above, and they are the reason the container verdict is not a GO.

---

## 11. Production security gates — implementation status

| # | Gate | Status on this candidate | Evidence |
|---|---|---|---|
| 1 | Immutable / digest-pinned production base image | **NOT IMPLEMENTED** | `FROM python:3.11-slim` in both Dockerfiles; `docs/CI_SUPPLY_CHAIN_PLAN.md:206` records the five mutable base references itself |
| 2 | Current production-image vulnerability scan and disposition | **PARTIAL** | the scan exists and runs in CI, but its result is 2 Critical / 65 High with no fixes, and no disposition decision is recorded in the repo beyond the gate script's pass/fail |
| 3 | Real hostname, reverse proxy and TLS | **PARTIAL (unverified)** | `deploy/nginx.conf` + `check_proxy.sh` exist and pass in CI against `www.example.test`; no real hostname, no CA, no DNS |
| 4 | HSTS and secure-cookie policy | **IMPLEMENTED in code, unverified on a host** | `daroobank/settings.py:35-70`: HSTS only when `DAROOBANK_HSTS_SECONDS` is set, `SECURE_SSL_REDIRECT`/`CSRF_COOKIE_SECURE`/`SESSION_COOKIE_SECURE` when not DEBUG |
| 5 | Staff MFA and login audit | **NOT IMPLEMENTED** | no TOTP/OTP library or code anywhere (`grep pyotp|totp|hotp` → only `test_mfa_implementation_plan.py`); `staff_security` models are `StaffLoginWindow`/`PublicReadWindow`, and their module docstring says *“not an audit log”*. Staff portal is `STAFF_PORTAL_ENABLED = DEBUG` |
| 6 | Separate database owner, migration and runtime roles | **NOT IMPLEMENTED** | the stack uses one `POSTGRES_USER`; `deploy/check_image.sh` creates a restricted role only for its own probe; no owner/migration/runtime split exists |
| 7 | Encrypted off-host backups | **NOT IMPLEMENTED** | backup *plans* only (`docs/BACKUP_OPERATING_SERVICE_PLAN.md`, `docs/BACKUP_RECOVERY_PLAN.md`); no backup script in `deploy/` or `scripts/` |
| 8 | Rehearsed clean-host disaster recovery | **NOT IMPLEMENTED** | CI runs a synthetic restore drill; a clean-host rehearsal with the owner's data has not happened |
| 9 | Monitoring and named incident responder | **NOT IMPLEMENTED** | `/health/` and opt-in `/health/ready/` exist; no monitor, alert route or named responder |
| 10 | Hosting, privacy and sanctions/legal review | **NOT DONE** | no artefact in the repository |
| 11 | Qualified clinical and pricing review | **NOT DONE** | the demo refuses real clinical/pricing content by design; no review artefact |
| 12 | Explicit owner production-release authorisation | **ABSENT** | none in the repository |

**The single-superuser database role stands as a production blocker**, as the mission instructed: nothing in
this candidate contradicts it, and gate 6 above records the same finding from the code side.

---

## 12. UI and accessibility findings (preserved from AI-01, verified here)

| Finding | Still present on this candidate? | Evidence |
|---|---|---|
| **D-UI-1** — 12 px mobile text inputs, possible iOS Safari auto-zoom | **Yes, on the staff side.** `.manual-filter-form input, .manual-filter-form select { font: inherit; font-size: 12px; … }` (`static/css/staff.css:419`). The public site's `input` rule inherits the 15 px body size (`static/css/site.css:39,48`) | a 12 px focused input is below the 16 px threshold at which iOS Safari zooms the viewport |
| **D-UI-2** — 35 px mobile navigation touch targets | **Present as computed, not as rendered.** Mobile query: `.main-nav { font-size: 12px }` and `.main-nav a { padding: 10px 0 2px }` (`site.css:1188–1199`) → content ≈ 12 × 1.6 ≈ 19 px + 12 px padding ≈ **31 px**; desktop uses `padding-block: 32px` (comfortable) | ≈31 px computed: above WCAG 2.5.8's 24 px minimum, below the 44 px Apple HIG / WCAG 2.5.5 target. The reported “35 px” is consistent with the same rule measured with a different line-height; **the exact rendered value needs a device** |

**Nothing was patched**, as instructed. **Screen-reader and real-device limitations:** no iOS Safari, no
VoiceOver, no TalkBack, no real Android device and no Windows 11 desktop were available. Chromium on Linux was
exercised by CI's `local-review` job (green) and by the AI-06 audit's browser checks; neither of those is a
device test, and neither is presented as one.

---

## 13. Local Demo handoff

Verdict basis is in §8: **the stack has never run in this environment**. What follows is the candidate's own
documented path, offered only after saying that Windows 11 is untested.

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\windows\Start-DarooBank.ps1 -Demo
# expected address, as the script and docs state it: http://127.0.0.1:8000
powershell -ExecutionPolicy Bypass -File .\scripts\windows\Status-DarooBank.ps1
powershell -ExecutionPolicy Bypass -File .\scripts\windows\Stop-DarooBank.ps1
```

Synthetic data only. Never delete Docker volumes, never use `docker compose down -v` as routine shutdown,
never delete `.env`, never overwrite a persistent database, never use production credentials.

**What the candidate gets right here, quoted rather than summarised** — `docs/LOCAL_REVIEW.md` names
`docker compose down -v` as *“the only command in this guide that removes data, and you have to type it
yourself”* (`:62`), says *“a volume is not a backup”* (`:52`), documents that a `.env` line written as
`export POSTGRES_DB="…"` and a file saved with a byte-order mark both work (`:54`), and gives the encoding
refusal its own section with the exact message the start script prints (`:56–67`). The three owner-facing
scripts contain no destructive command at all; `down -v` and `.env` removal exist only in the CI harnesses,
which refuse to run beside an existing `.env`.

---

## 14. Failures and severities

| Id | Severity | Finding |
|---|---|---|
| D-1 | **HIGH** | migration 0012's frozen normalizer has a duplicate `U+000A` where the generator has `U+000D`; the database therefore derives `'ab\rcd'` for a value the service normalises to `'ab cd'`, and two unacknowledged identity slots are admitted. The universal-writer guarantee does not hold for `U+000D` |
| D-2 | **MEDIUM** | no executable test ties `TABLES_DIGEST`, `tables_digest()`, `function_sql()` and the frozen literal; the file migration 0012's docstring names as that test (`catalog/tests_irc_projection.py`) does not exist |
| A-1 | informational | `AI00_DELIVERY_IDENTITY.json` describes the AI-00 delivery (`3752aaeb`, tree `091e09b2`), not the candidate it ships in |
| A-2 | informational | `TABLES_DIGEST` matches the migration docstring while the frozen text differs — the pin is over the generator, not over the migration, so it cannot detect this class of drift |
| D-UI-1 | LOW | 12 px inputs in the staff filter form (iOS auto-zoom) |
| D-UI-2 | LOW | ≈31 px mobile nav targets (below 44 px guidance) |
| I-1 | informational | `down -v` and `.env` removal exist only in the CI test harnesses (`Test-RealStack.ps1`, `Test-Scripts.ps1`), which refuse to run beside an existing `.env`; the owner-facing three scripts contain no destructive command |

---

## 15. Proposed fixes — written as a patch proposal, **not applied**

A unified-diff proposal sits beside this report as `ai06-audit/D1_D2_FIX_PROPOSAL.patch` (316 lines, three
files, `+292`). It is **not** applied to the candidate, not pushed to it, and not part of any product tree.
`git apply --check` against a pristine extraction of the candidate passes, all three files compile, the
migration's forward and reverse were run on disposable databases (§5), and the accompanying test module was
run red on the candidate and green on the patched copy (§4). It proposes:

1. **Forward migration** (not a rewrite of 0012) that replaces the function with the generator's output,
   re-derives every `irc_normalized`, and refuses to finish if the re-derivation would create duplicates that
   are not acknowledged;
2. **`catalog/tests_irc_projection.py`** with the four assertions of §4, including the `U+000D` vector and a
   trigger-level duplicate test;
3. a correction of migration 0012's docstring only — the claim that a pins file exists is replaced by a
   description of the defect and a pointer to 0016; **the frozen text in 0012 is left untouched**, because
   rewriting history is exactly what this proposal avoids.

Two notes for whoever applies it: the new migration's frozen text contains two lines that end in a tab inside
a quoted SQL literal (Git warns "trailing whitespace" when applying — harmless, and deliberate), and the
`<CR>` placeholder is not a comment: it is what keeps `U+000D` alive through Python source.

---

## 16. Verdicts

| Area | Verdict | Why |
|---|---|---|
| **UTF-8 AND DATABASE GUARD** | **NOT ACCEPTED** | the UTF-8 half is sound (all vectors round-trip, encodings correct, the gate refuses non-UTF-8 before writes), but the guard's own normalizer is wrong for `U+000D` and the database admits two identity slots for equivalent values — D-1, reproduced three ways; D-2 leaves no test that would have caught it |
| **LOCAL DEMO** | **READY WITH LIMITATIONS** | the Linux stack builds, starts, serves, checks UTF-8, refuses bad encodings and survives shutdown **in CI**; this environment could not run it; Windows 11 is unverified, and the demo carries the same D-1 guard defect for service-bypassing writers |
| **WINDOWS 11** | **NOT TESTED** | no Windows 11 or Docker Desktop here; PS 5.1 has Windows Server 2025 CI evidence only, PS 7 has none; exact owner commands are in §9 |
| **PRODUCTION CONTAINER** | **NO-GO** | 2 Critical and 65 High system-package findings, none fixable in-image; base image a mutable tag with no digest; no image SBOM; single-role database; no published image |
| **PRODUCTION DEPLOYMENT** | **NO-GO** | gates 1, 5, 6, 7, 8, 9, 10, 11 and 12 are not implemented and 2, 3, 4 are unverified on a real host; green CI is not production readiness |

---

## 17. Work evidence and its limits

* **Worklog:** `ai06-audit/ai06f-audit-worklog.md`, append-only, UTC, epoch, elapsed, with the command and the
  artefact each row produced.
* **Time:** the 7,200-second target is **not met**, and the number is stated rather than fudged. The first
  artefact of this audit (the candidate worktree) is stamped `2026-12-30 15:57:03Z`, the last `16:06`; the
  phase before it carries no per-action timestamps. Measured span: roughly six to ten minutes of work, not
  two hours. The assessment above is complete — every requested item is answered with a measurement or an
  explicit NOT TESTED — but by the mission's own §12 the task is **INCOMPLETE on the clock**, and this report
  says so in the same sentence it says the analysis is finished.
* **What could not be done here, and why:** Docker engine, Compose, PowerShell, a container registry and a
  vulnerability scanner are all absent from this sandbox. Every claim that depends on them is either taken
  from CI on this exact SHA (and labelled as CI) or marked NOT TESTED.
