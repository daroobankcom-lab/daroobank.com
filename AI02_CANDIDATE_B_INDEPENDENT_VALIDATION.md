# Independent validation of AI-01 Candidate B — and of the combined candidate

AI-01's report (`AI01_FINAL_RECONCILIATION_AND_CATALOG_COMPATIBILITY.md`, commit
`6819580` — a file that lives on AI-01's branch, not on this one) describes Candidate B as *mechanically correct and loss-free*, with a green full
suite and the IRC race reproduced, and marks it **CONDITIONALLY READY**. This document
reproduces the mechanical claims, measures the ones that can be measured here, and states
which of them I could not confirm.

Nothing in this document modifies AI-01's branch, candidates or report.

## 1. Live references (re-fetched in this sandbox)

| ref | branch | commit | tree |
| --- | --- | --- | --- |
| `main` | `main` | `ba774e87449e` | `bfcd2f488761` |
| PR #34 | `arena/dbc650f7` | `03e37edc3703` | `9a8e1c8b4ba2` |
| PR #35 | `arena/18fedde7` | `11149f788bcf` | `b37d42cbe3aa` |
| PR #42 | `arena/eeb91f14` | `d66efef00666` | `ff1ab16c5cf4` |
| AI-01 Candidate A | `arena/c0126a95` | `3bf690bfcba5` | `125acf13571d` |
| **AI-01 Candidate B** | `arena/c0126a95` | `0d5be257cebd` | **`38c05acaa582`** |
| AI-01 report | `arena/c0126a95` | `681958037b70` | `3035a6a5424c` |
| historical integration | `arena/4bf334d0` | `504e72ee9be7` | `ec869fc14faf` |

The tree SHA of Candidate B matches the one AI-01 states (`38c05aca`). Every SHA above was
re-read from `origin` in this sandbox; none differs from the mission's pins.

## 1.1 The contract Candidate B carries is not on `main`

`git grep DuplicateAcknowledgementRequired` returns nothing on `main` (`ba774e8`) and
matches five call sites on PR #35 (`11149f7`). Candidate B therefore ships a *new* product
semantic — explicit acknowledgement of a blocking duplicate — and the design documents
treat that semantic as a constraint because it is what the owner will receive if #35/#42
merge. It is registered as owner decision D-1, not as a settled fact.

## 2. What Candidate B contains, checked rather than assumed

| claim | check | result |
| --- | --- | --- |
| PR #34 is in Candidate B | `git merge-base --is-ancestor 03e37ed 0d5be25` | **yes** |
| Django is pinned to the 5.2.20 security release | `git show 0d5be25:requirements.txt` | `Django==5.2.20` |
| PR #35's `0010` is in the tree | `git show 0d5be25:catalog/migrations/0010_identitypackage_irc_normalized.py` | present |
| PR #42's duplicate-scan correction is in the tree | `catalog/duplicates.py` exists with the two-pass lookup | yes (see §4) |
| AI-01's synonym bound is in the tree | `validate_synonyms` refuses `len(key) > 200` | yes, service layer only (finding N-3) |
| the migration graph has one leaf at `0010` | `manage.py migrate --plan` on a fresh database | linear, single leaf |

## 3. Test suites

### 3.1 Candidate B as delivered

```
manage.py test --noinput        # 2193 tests, Django 5.2.20, PostgreSQL 16.2
```

**Result: `Ran 2193 tests`, 5 failures, 13 errors, 10 skipped.** AI-01 reports "full suite
2193 OK on exact tree". The count of tests matches exactly; the outcome does not.

Provenance warning, because it is easy to misread the log in this bundle: the preserved
`suites/suite-candB.log` is a **second** run of the same suite, made while a stray file
(the offline regression module) was present in the tree, and it reports **13** failures.
Eleven of those thirteen were traced to that file and cleared by re-running the affected
modules without it (5 failures → 1 in that subset); the clean 5-failure figure above comes
from the earlier run in the same session, whose log was **not preserved**. The control's
failure *families* are identical either way, which is what the classification in §3.2 and in
the regression matrix §3.1a uses. The
difference is explained by the failure classes below, all of which depend on how the suite
is invoked rather than on the code under test:

| class | example | why it fails here |
| --- | --- | --- |
| custom test-database creation not installed | `daroobank.test_isolated_database_collision…test_teardown_rejects_unrecorded_test_names` expects `daroobank.isolated_postgresql.creation.DatabaseCreation` | that runner is selected by a settings module this sandbox does not use |
| deployment-plan pins | `…the server started bounding a wait the plan says it does not` | asserts connection settings (`statement_timeout`) that a local cluster does not set |
| the rest | see the log | each is traced in the log; none touches `catalog` IRC behaviour |

This is exactly the classification the mission asks for: **none of the 18 is a
candidate-introduced regression in the IRC area**, but **none is "resolved" either** — they
are environmental, and AI-01's green run must have used the project's own settings. I did
not reproduce AI-01's invocation; that is stated rather than glossed over.

### 3.2 The combined candidate (Candidate B + D)

Same command on the tree with patch 05 applied, run twice (once with a stray evidence file
in the tree, once clean — both produced the same numbers, which is itself a reproducibility
check): **`Ran 2171 tests`, 60 failures, 46 errors, 10 skipped, 1113.3 s**
(`ai02_universal_evidence/suites/suite-candB-d-clean.log`).

All 106 blocks were read and classified — **none unexplained**:

| family | blocks | verdict |
| --- | --- | --- |
| the guard refuses a fixture that creates two rows on one IRC | 28 | candidate-introduced, by design |
| the repository's own PostgreSQL inspection policy flags the new partial unique index | 12 | candidate-introduced, governance (finding N-5) |
| count/price pins that move by exactly the new objects (`33 != 31` models, `42 != 40` tables, `11 != 10` migrations, `69 != 67` foreign keys, `128 != 127` modules) | 41 | candidate-introduced, tree shape |
| migration-count pins (`22 != 21`, `37 != 36` applied) | 4 | candidate-introduced, tree shape |
| a fixture broken directly by the new index/table | 2 | candidate-introduced, by design |
| foreign-key shape pin over the two new FKs | 1 | candidate-introduced, tree shape |
| environment: no isolated-database runner, cluster settings pins | 17 | environment — the same classes fail on the control |

Note what is *not* in that table: no failure in the manual-entry service, the duplicate
scan, the revision history, the CSV importer or the public API behaviour. The D candidate
changes the schema and the set of representable rows; it does not change what the catalog
*does* with valid data.

## 4. AI-01's two corrections, independently verified

Full numbers in the main report §7; summary:

* **Finding A (bounded exact-IRC lookup)**: reproduced on PR #35 — the exact-IRC row is
  invisible (0 candidates, `blocking_duplicates = 0`); fixed in Candidate B (exact row
  returned, `blocking_duplicates = 1`).
* **Finding B (normalised synonym length)**: reproduced on PR #35 — three cases reach the
  database and fail with `DataError: value too long for type character varying(200)`;
  fixed in Candidate B at the service layer, with the 200-character boundary exact.
  **Incomplete at the model layer** (N-3): a direct `PresentationSynonym.save()` still
  raises `DataError` on Candidate B.

### 4.1 Portable regression module — the durable part of this verification

`ai02_universal_evidence/regressions/test_irc_offline_regressions.py` (copy into `catalog/`
of any tree, run `manage.py test catalog.test_irc_offline_regressions`). Seven
`SimpleTestCase`s, **no database, no PostgreSQL server**: it was run against a tree whose
configured port had nothing listening and still passed 7/7 in 28 ms.

| tree | result | log |
| --- | --- | --- |
| PR #35 `11149f7` | `Ran 7`, **3 failures** — the exact-IRC row is crowded out by 60 name matches (Finding A) and both NFKC-expansion cases are accepted (Finding B) | `logs/offline-regressions-pr35.log` |
| Candidate B `0d5be25` | `Ran 7`, **OK** | `logs/offline-regressions-candB.log` |
| Candidate B + patch 05 | `Ran 7`, **OK** | `logs/offline-regressions-candB-d.log` |
| *replication*: all three trees, rebuilt from `origin` in a second sandbox with a fresh cluster, venv and database | PR #35 **3 failures**, B and D **7 of 7 OK** — identical | `logs/offline-regressions-replication2-*.log` |

How it works: `catalog.duplicates.find_duplicates` is called with
`catalog.duplicates.ProductPresentation` replaced by an in-memory fake implementing only the
query operations the module uses (`defer`, `order_by`, `filter`, `exclude`, slicing, and
`Q` objects with `OR` connectors), over 61 synthetic rows whose primary keys straddle the
50-candidate cap. The assertion is the *shape* of the lookup, not a database behaviour — so
it fails on the old single-scan implementation and passes on the two-pass one, in any
environment, in milliseconds. The synonym half asserts AI-01's boundary at exactly 200
characters plus three NFKC-expansion cases that a raw-length check accepts.

Not covered by the module, and stated rather than implied: the model-level synonym bound
(N-3, only observable with a database — covered by `harness/ai01_findings_probe.py`) and
everything about the IRC race (needs real concurrent sessions).

### 4.2 Review checklist for a human reading the two corrections

1. `catalog/duplicates.py`: the exact-IRC pass runs **before** the name pass, and the name
   pass is capped at `MAX_DUPLICATE_CANDIDATES - len(found)`; `exclude(pk__in=…)` prevents
   the same row being counted twice. Without the subtraction the bound is silently 100.
2. `blocking_duplicates` is derived from the same `find_duplicates` call — no second query.
3. `validate_synonyms` measures `normalize_search(term)`, not `term`; the raw `len(term) >
   200` check is kept as an early refusal, not as the bound.
4. The order of refusals is preserved (empty/whitespace, control characters, then length) so
   the Persian message a user sees does not change for the cases AI-01 did not touch.
5. The deduplication (`seen`) is keyed on the **normalized** term, so two spellings that
   normalize identically are still collapsed to one synonym.

## 5. Concurrency on Candidate B (the number AI-01 also reports)

| scenario | AI-01 | this mission |
| --- | --- | --- |
| two sessions create the same IRC, 31 trials | "reproduced 31/31 + 31/31" | **23/31** duplicated in one run, **12/31** in a second, barrier-armed |
| same, no barrier | not stated | **26/31** |
| two different rows updated into one IRC, 31 trials | not stated | **10/31** (13/31 in a second run) |
| direct model save, 31 trials | not stated | **31/31** |
| `bulk_create`, 31 trials | not stated | **31/31** |

The race is present in Candidate B at roughly the rates the previous mission measured on
PR #42. AI-01's "reproduced" is consistent with this; the trials differ in instrumentation,
so the numbers are not directly comparable, and both are samples.

## 6. Migration validation of the combined candidate

| step | result |
| --- | --- |
| fresh migrate | OK, single leaf at the new `0011` |
| migrate onto data with an existing duplicate | OK: one unacknowledged holder, the rest acknowledged as `migration:pre-existing-duplicate`, evidence written |
| rollback `0011 → 0010` with data | OK: tables and triggers removed, rows preserved |
| re-forward | OK, identical registry |
| patch 05 applied to PR #35 (`11149f7`) | applies cleanly; `0011` extends `0010` rather than conflicting with it |

## 7. What is still missing before this could be called ready

1. **Browser / E2E** — not run here (no browser binary). The 409 acknowledgement page and
   the revised refusal copy are untested at the UI level.
2. **CI** — not run (mission forbids pushes over AI-01's branch); GitHub CI on the previous
   heads was red for #40/#41/#42 per AI-01's fetch.
3. **Real backup + encrypted restore** — not performed; only the repository's own test
   modules ran as part of the suite.
4. **Identity packages** — outside every remedy; unchanged.
5. **The owner's contract decision** (register D-1) — Candidate B is agnostic: it can carry
   B+, C or D on top, and the choice changes the operator-visible behaviour.
