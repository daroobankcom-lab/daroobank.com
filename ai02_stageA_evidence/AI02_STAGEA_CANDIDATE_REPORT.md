# AI-02 Stage A-D — the candidate that now exists in the branch

Date: 2026-12-29. Author: the agent. Status: **candidate for review, not production-ready.**
This document describes what was built, how the build was verified, and what it does not claim.
The design reasoning lives in `AI02_STAGEA_TECHNICAL_REPORT.md`; this file is the delivery record.

## 1. What is on the branch

`arena/dff1448a-daroobank-com`, in this order:

| Commit | What it is |
|---|---|
| `925dc2e` | the evidence bundle from the previous round (patches, suites, probes, reports) |
| `6075e08` | merge of `3752aaeb` — the canonical Stage-A base, tree `091e09b2` |
| `6f8e72c` | patch `05` — acknowledgement registry, `irc_guard`, `_save_guarded` |
| `7a15aba` | patch `06` — database-derived IRC projection |
| `6e0fd75` | patch `07` — normalized synonym bound, identity-package census |
| `800158d` | patch `08` — legacy backfill, protected evidence |
| `fcb635f` | patch `09` — repair, swap, partial-unique inspection |
| `f8c8376` | patch `10` — the Stage A-D suite and its fixtures |
| `c1c8da0` | patch `11` — pin reconciliation, actor-attribution inventory |
| (this commit) | the delivery documents and the manifest |

**Why the code is appended to the evidence branch rather than put on a branch of its own.** The
work in this session is bound to one branch, and a branch cannot be created for it. The alternative
— handing over a patch series and calling it delivered — is the thing this round was explicitly
asked *not* to do. So the code is committed here, as real commits with real messages, and the
separation the mission asks for is preserved by *content*, and proved by equality rather than by
assertion:

* the seven code commits touch `catalog/`, `daroobank/`, `docs/`, `pricing/` and `tools/` only, and
  **not one byte** of `ai02_stageA_evidence/` or any other evidence directory;
* **the application paths of the delivered tree are identical, path for path, mode for mode and
  blob for blob, to the verified patch replay** (`72e9d329dbd00c4f99b65d92619ca35b26ea3aca`):
  840 paths, `diff` of `git ls-tree -r` empty. That includes the five subtree objects:

  | subtree | git tree object | equal? |
  |---|---|---|
  | `catalog/` | `dcda9f59c2addd5974507a43e09c4d4a34672520` | = replay tree |
  | `daroobank/` | `b31ed09eada57533b57c1088c1619d5145ebea78` | = replay tree |
  | `docs/` | `46d1bbd2e29ec19ec7f6ebb006cf998630a53bd6` | = replay tree |
  | `pricing/` | `3aad2ab5fc924c222ec0fa0561a75ab685458753` | = replay tree |
  | `tools/` | `fa2de816402df0471006673fa350a7cb0cea9171` | = replay tree |

* the evidence lives only under `ai02_*`, so the application tree has one extraction rule with no
  exceptions:

  ```
  git archive <candidate commit> | tar -x -C /tmp/review --exclude='ai02_*'
  ```

  and what comes out is the tree the seven patches produce from `3752aaeb` — 840 files, nothing
  added, nothing missing, and the suite run quoted below was run on exactly that extraction.

**One relocation, made for that equality.** Thirteen AI-02 cover documents were committed at the
repository *root* by earlier rounds of this mission. The repository's own pins count the tree, and
thirteen root files made the application tree differ from the replay tree by thirteen paths
(`TREE_FILE_COUNT` 837 vs 850 in the extracted tree). Rather than re-pin the repository around
evidence, the thirteen documents were moved — unedited — to
`ai02_stageA_evidence/root-documents/`, with a README that lists them. Their history still reaches
the commits that created them; one plain-text mention in `AI00_OWNER_DECISIONS_AND_EXCLUSIONS.md` (a
main-branch file, deliberately untouched) now resolves there. No application path changed because of
the move, and the equality claim above is *after* it.

## 2. The patch series was replayed, not trusted

Before anything was committed:

1. All seven patch files were hashed independently. Patch `05` is
   `c4f084605bcbad843348c748531075da6dad836dec2a62251870852626864374` — the value the mission
   requires, byte for byte.
2. `3752aaeb` was fetched from its own branch and its tree checked: `091e09b2…`, as stated.
3. A detached worktree at `3752aaeb` received `git apply` of `05` → `11`, in order, each one after
   a `--check`. All seven applied cleanly with no fuzz and no reject.
4. The result was written as a tree: **59 files changed, +2328/−287** (9 added, 50 modified), tree
   `72e9d329…`.
5. That tree is what the suites and probes below ran against, and it is what the commits on this
   branch now reproduce.

## 3. The verification, on the pushed tree

Everything in this table was run in this round, on this machine, against the tree the branch
carries. Logs and JSON are under `suites/`, `probes/candidate/`, `migrations/candidate/` and
`restore/candidate/`.

| Check | Result |
|---|---|
| full synthetic suite, first run (`/tmp/sa/cand`, tree `72e9d329`) | **2255 tests, 1 failure, 10 skipped, 1149 s** — the failure is environmental, see §4 |
| full synthetic suite, delivery run (application tree extracted from the branch, evidence excluded) | **2255 tests, OK, 10 skipped, 1135 s** — `suites/stageA-D-candidate-final-2026-12-29T051745Z.log`, `suite exit 0` |
| `catalog` app alone, same tree | **481 tests, OK, 1 skipped, 231 s** — `suites/catalog-candidate-2026-12-29T053833Z.log` |
| migration drill, forward → 0009 → forward again | forward to head `0`; backward `0015`,`0014`,`0013`,`0012`,`0011`,`0010`,`0009` each `0` with the migration recorder reporting the expected step; forward from `0009` `0` |
| schema inspection after the drill | `no_selected_issues`; `expected_partial_unique_indexes 1`, `missing_partial_unique_indexes 0`, `unsupported_unique_constraints 0`, `disabled_triggers 0`, `invalid_indexes 0`, `unvalidated_constraints 0`, `missing_unique_keys 0` |
| restore drill | seed 3 rows / 3 claims / 1 evidence row; plain `pg_dump`→`pg_restore` and an AES-256 encrypted round trip both **byte-identical**; the guard refuses a duplicate after the restore in both databases; `evidence` and `holders` md5 equal source vs restored |
| N-1 projection probe | 13/13 scenarios — the database derives the projection on every path, including raw SQL and `COPY` |
| N-3 synonym probe | 26/26 scenarios — the bound holds at model, `clean()`, raw SQL and `bulk_create` |
| normalizer equivalence probe | 1,112,063 code points swept, **0 mismatches**, 62 undecidable (unassigned code points); 91/91 corpus cases |
| race probe, 3 trials × 16 concurrent threads inserting one code | each trial: **1 created, 15 refused by the guard, 0 other errors**, registry left with exactly 1 claim |
| acknowledgement race, 16 concurrent acknowledgements | 16 acknowledged, 0 refused, **16 evidence rows** |
| latency (two-core sandbox, local cluster — not a production number) | create median 2.501 ms / p95 3.089 ms; raw update median 0.718 ms / p95 0.884 ms, 150 iterations |
| `tools/verify_runtime_lock.py` | direct runtime pins match the artifact locks |
| `pip-audit -r requirements.txt --strict` | no known vulnerabilities |
| runtime really is the locked runtime | the venv had drifted to Django 5.2.19 against a `5.2.20` pin; corrected before the authoritative run, so the final suite ran on `5.2.20`, `psycopg-binary 3.3.9`, `asgiref 3.13.0`, `sqlparse 0.6.1` |

## 4. Failure classification — the one red result

The first full run ended `Ran 2255 tests … FAILED (failures=1, skipped=10)`:

```
FAIL: test_the_server_bounds_no_wait_and_configures_nothing
      (daroobank.test_database_connection_plan.CatalogShapeTests) (setting='max_connections')
AssertionError: '200' != '100' : a connection or capacity setting was configured away from its compiled default
```

* **Cause:** this round's cluster was rebuilt for the 16-thread probes and started with
  `max_connections=200`. The test asserts that every connection/capacity setting matches the
  server's *compiled* default, so that no environment quietly bounds waits or capacity behind the
  plan's back. The code under test was not involved: `200` came from my `pg_ctl -o` line.
* **Classification:** environment, not product. Nothing in the patch series changed the setting,
  and nothing in it can.
* **Action:** the cluster was restarted with the compiled default (`100`), and the whole suite was
  run again on the branch tree. The setting is now the default one, and the test reads `100 = 100`.
* **What was *not* done:** the test was not relaxed, skipped or edited. The environment was made to
  match the premise the test states.

**The second failure mode has no fix in the code: evidence inside the tree.** A suite run started
*inside* the branch — where `ai02_stageA_evidence/` and the other evidence directories are checked
out — fails the repository's tree-count pins, because those pins count the tree they are in:
`MeasuredNumberTests.test_the_tree_still_contains_no_pooler` reports **1115 files against the pinned
837** in that checkout. That is not a defect in the delivery; it is the reason the mission says the
evidence bundle must not live in the application tree. The delivery run therefore happens on the
application tree extracted by the one rule in §1, where the count is 837 and the pin passes. The
first run of this round was aborted for the same reason — it was measuring the evidence checkout,
not the application tree — and is not quoted as a result.

The delivery run — `Ran 2255 tests in 1135.013s`, **`OK (skipped=10)`**, `suite exit 0` — is the
authoritative one: the application tree extracted from the branch, the locked runtime (Django
5.2.20), the server's compiled defaults, a fresh database. No failure, no error, and no test skipped
beyond the 10 the baseline also skips.

## 5. The security posture, stated the way it actually is

The guard is a partial unique index plus a trigger, driven by the transaction-local setting
`daroobank.irc_ack`. That is a **convention between the application and the database**, not a
cryptographic boundary:

* anything that can execute `set_config('daroobank.irc_ack', …)` can claim any actor name and any
  reason, so the token is an audit statement, not an authorisation proof;
* a database owner or superuser can disable the trigger, `TRUNCATE` the tables, or edit
  `catalog_ircholder` directly, and the guard is gone. `daroobank.test_database_connection_plan`
  records, as a fact, that the test role *is* a superuser;
* `SET session_replication_role = 'replica'` disables the trigger for a session;
* the evidence table is append-only by trigger, not by privilege, in this candidate.

What the guard *does* defend against, and what the probes and tests measure: the application's own
write paths, and concurrent writers. Two writers racing to claim one code produce one claim and one
refusal, sixteen times out of sixteen, under independent sessions and real transactions.

**Attribution.** The database session user is not the Django user, and the token does not pretend
otherwise. Attribution comes from (a) the `PresentationRevision` row the service writes inside the
same transaction, and (b) the acknowledgement token, which carries actor, reason, normalized IRC
and duplicate pks, and which the trigger copies into `catalog_ircacknowledgement` in the claiming
transaction. `AI02_STAGEA_WRITER_INVENTORY.csv` enumerates every write path with what it can and
cannot attribute.

**Production role design** (specified, not implemented here): the runtime role owns neither the
schema nor the triggers, has no `CREATEDB`/`CREATEROLE`/`BYPASSRLS`, cannot `TRUNCATE` or `ALTER`
the guarded tables, does not inherit the migration owner, and holds `INSERT`-only rights on
`catalog_ircacknowledgement` — no `UPDATE`, no `DELETE`. The migration owner is a separate role
used only by `migrate`. None of this is claimed to be in place; it is a design the owner has to
accept and an operator has to build. See `AI02_STAGEA_ACK_PROTOCOL.md` §5.

## 6. Owner decisions — still the owner's

`AI02_STAGEA_OWNER_DECISIONS.md` lists S-1 … S-11. **All eleven remain open.** The candidate
implements the conservative choice in each case and documents what the choice costs; none of them
has been decided on the owner's behalf, and no test asserts a preference. The four questions the
register ends with (which legacy row is canonical, whether an acknowledged record may ever be
deleted, whether packages get their own registry, whether the inspector should check the predicate
text) need a human answer before this stage is called integrated.

## 7. What this is not

* Not production-ready. No load test, no failover, no multi-tenant review, no rollout plan.
* Not a claim that duplicates are impossible. It is a claim that two writers cannot both hold an
  unacknowledged claim on one normalized IRC, and that a duplicate is admitted only when a named
  actor gives a reason inside the transaction that writes it.
* Not a claim that the database cannot be bypassed — see §5.
* Not data migration for real data. `0014` is exercised on synthetic and legacy-shaped rows, and
  the drill uses a disposable database.
* Not a merge, and not a change to `main` or to AI-01's branch. Nothing was rewritten; the seven
  code commits are ordinary commits on top of a merge of the published base.

## 8. Where to look

| Question | File |
|---|---|
| what exactly do I import, and how do I behave around the guard? | `AI02_STAGEA_AI01_HANDOFF.md` |
| what does each refusal mean? | `AI02_STAGEA_AI01_HANDOFF.md` §7, `AI02_STAGEA_ACK_PROTOCOL.md` |
| why is the design like this? | `AI02_STAGEA_TECHNICAL_REPORT.md` |
| what moved when the guards landed, and why was each pin changed? | `AI02_STAGEA_TEST_MATRIX.md` |
| who writes what, and what can each path attribute? | `AI02_STAGEA_WRITER_INVENTORY.csv` |
| what does the inspector check, and what does it not? | `AI02_STAGEA_SCHEMA_INSPECTION_POLICY.md` |
| what did the measurements show? | `AI02_STAGEA_PERFORMANCE.md`, `probes/candidate/` |
| what is still undecided? | `AI02_STAGEA_OWNER_DECISIONS.md` |
| what happened, in order, with durations? | `logs/WORKLOG.tsv` |
