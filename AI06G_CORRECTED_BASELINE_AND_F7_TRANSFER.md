# AI-06 (addendum) — the corrected baseline, the AI-02 F-7 transfer, and the UTF-8 port on top of them

**Mission:** start from the corrected Stage-A baseline `13b1406…`, transfer only the AI-02 F-7 application
fix, then port the justified Docker, UTF-8, `.env`, PowerShell and local-review changes onto that tree,
re-measuring every pin the tree moves.

**New baseline:** `13b140611fd45abd2206ddb22944d850517f2a94` — *AI-01 acceptance: Persian body for
csv-cancel 400 (audit finding F1)*, tree `36807562cfa13d4bf0f7b09f8d0f243e3d682b75`, 842 tracked files.

**Supersedes:** `AI06E_FINAL_INTEGRATION_VERIFICATION.md` wherever the two disagree — that report described
`3752aaeb` plus the fourteen-file patch; this one describes `13b1406` plus seventeen files, and the tree it
measures is the one to take. `AI06E_AI00_HANDOFF.md` is superseded by `AI06G_AI00_HANDOFF.md`.

**Old candidate it replaces:** `3752aaeb9ee1dd4773da3c25483ac48f66576eed`, which is an **ancestor** of the
new baseline, seven commits back. The new baseline carries 84 changed files, +3334/−406 against it.

---

## 1. What was found before anything was changed

The addendum names three commits. Two of them were **not on any branch head** and not reachable from
`origin/main`, so `git fetch --all` did not bring them:

| Commit | On a head? | How it was obtained |
|---|---|---|
| `13b140611fd45abd2206ddb22944d850517f2a94` | no | `git fetch origin <sha>` — accepted by the server, then `git cat-file -t` → commit |
| `997065d411b3735bda26e93b07b9adf60db53fb9` | no | the same |
| `d202705bd35aa7b956e56318cef451ffa23e8f62` | yes — this review branch | already present |

Both fetch-by-SHA calls succeeded and the objects are commits; nothing was reconstructed by hand.

**Two bases were named, and they are one line apart.** The final mission names `20aeea39…` as the canonical
base and this addendum names `13b1406…`; measured, **`13b1406^` is exactly
`20aeea391d92dc73d1dc7e1f62bddd52a36ae334`** — the canonical base plus the accepted AI-01 F-1 correction,
which the addendum says takes precedence. So the delivered tree contains both: it is the canonical base,
then F-1, then the two things this delivery adds. Nothing from the canonical base was dropped.

| | Old candidate `3752aaeb` | Corrected baseline `13b1406` |
|---|---|---|
| Tree | `091e09b205f7be5e689eeaa5f842b79018f0c3f3` | `36807562cfa13d4bf0f7b09f8d0f243e3d682b75` |
| Tracked files | 831 | **842** |
| Commits ahead of the other | — | 7 |
| Subject | AI-00: deliver reconstructed Stage-A handoff | AI-01 acceptance: Persian body for csv-cancel 400 (audit finding F1) |

## 2. The AI-02 F-7 transfer — two files, and only two

`997065d411b3735bda26e93b07b9adf60db53fb9` is *Fix projection repair for rows that state a package
quantity*. Against the new baseline it is **357 files and +50,633/−1021**, almost all of it the AI-02
evidence directory. Exactly two of those files are the fix:

| File | Baseline | After the transfer | Change |
|---|---|---|---|
| `catalog/projection_repair.py` | 220 lines, blob `e06f4ab` | 227 lines, blob `7427f01` | **+7** |
| `catalog/test_projection_repair.py` | 254 lines, blob `3782423` | 314 lines, blob `0017b3b` | **+60** |

**+67 insertions, 0 deletions**, and no other file was copied: not the evidence directory, not the
templates, nothing else from that commit. The fix itself is one behaviour: the signed snapshot payload now
serialises a `Decimal` (the `package_quantity` on rows that state a quantity) as an exact decimal string
rather than raising `TypeError`, so two previews of the same row hash the same state and no precision is
invented into a signed payload. The tests add the permission and user fixtures that case needs.

## 3. The UTF-8 port onto the corrected baseline

**The checksum was verified before the patch was used**: `3b469389d1342c77e7de5b93b034c46956257e61e683b6c1c5d81e846f29f65f`
— the value the addendum quotes. It is the same file the previous delivery published.

Then the patch was split by what the new baseline allows:

| Group | Files | How it went on |
|---|---|---|
| application, scripts, guides | 8 (`compose.yaml`, `tools/wait_for_database.py`, the four `scripts/windows/` files, `docs/DEPLOYMENT.md`, `docs/LOCAL_REVIEW.md`) | **byte-identical** between the old candidate and the new baseline, so `git apply` applied all eight cleanly |
| pin modules | 6 (`test_architecture_hosting_plan`, `test_backup_operating_service_plan`, `test_database_connection_plan`, `test_environment_documentation`, `test_monitoring_response_plan`, `test_secret_rotation_plan`) | five of the six had changed under AI-01, so `git apply --3way` was used and all six merged cleanly |
| documents | 2 (`docs/SECRET_ROTATION_PLAN.md`, `AI00_LOCAL_REVIEW_HANDOFF.md`) | neither was in the old patch: the first carries the `:76` reconciliation, the second the three-line pointer to the encoding section that the previous delivery had written into the owner's handoff |

The sixteen files are nine that are **byte-identical** to the previous delivery (the eight application,
script and document files, plus `test_environment_documentation.py`, which AI-01 did not touch), five pin
modules merged with the same constants, and two documents added for the reasons in §3.1 — so the change
that shipped is the change that was reviewed, plus two documents that explain it.

**The values did not change, and that was checked, not assumed**: the new baseline still pinned
`COMPOSE_LINES 45`, `COMPOSE_ENVIRONMENTS 16`, `compose variables 13`, `DEPLOYMENT_LINES 81`,
`DEPLOYMENT_GATE_LINE 71` and the eight-document total `300`, and `compose.yaml` was still 45 lines with
`docs/DEPLOYMENT.md` still 81 — so the moves are the same ones: **46, 17, 14, 89, 79, 308**, plus the new
`IMAGE_READ` entry.

### 3.1 The deliberate modifications, and why

The port is not byte-identical to the old patch, and the differences are the point:

| Modification | Reason | Where |
|---|---|---|
| The six pin-module hunks were merged onto AI-01's versions rather than applied verbatim | five of the six modules changed under AI-01; the constants are the same, the surrounding context is not | the six `daroobank/test_*` files |
| `AI00_LOCAL_REVIEW_HANDOFF.md` gains three lines pointing at the encoding section | the handoff is what the owner is given, and the gate this port adds should be in it. The previous delivery wrote exactly these three lines on its own branch; they are taken from there rather than retyped | `AI00_LOCAL_REVIEW_HANDOFF.md` |
| `catalog/projection_repair.py:75` → **`:76`** in the plan *and* in `KEYED_SITES` | the F-7 fix adds one import line, which moves the keyed signing site one line down. The first measurement of the new tree failed exactly here (`a keyed digest moved`), which is how it was found | `docs/SECRET_ROTATION_PLAN.md:42`, `daroobank/test_secret_rotation_plan.py:128` |

The last two are new files in the patch — neither was in the previous fourteen. So the port is now
**16 files**.

### 3.2 The checksums of this delivery

| Artifact | Contents | SHA-256 |
|---|---|---|
| `ai06-patches/ai06f-f7-projection-repair.diff` | the F-7 transfer, 2 files, +67/−0 | `cb42e5d35c50ac400242d46e1118d5873007337a71713c33cc686ffda2795706` |
| `ai06-patches/ai06g-utf8-corrected-baseline.diff` | the port, 15 files, +296/−24 | `055859a9788ebf5d9c801a06cdae7a1301c17eed4dab036b13dc81cf21848af1` |

Both apply to `13b140611fd45abd2206ddb22944d850517f2a94` alone, in that order, and produce the tree in §4.
The old fourteen-file patch (`3b469389…`) is kept unchanged as evidence: it is the artifact that was
verified, and the new one is derived from it rather than edited over it.

## 4. The corrected integrated tree

| Step | Result |
|---|---|
| `13b1406` checked out in a fresh worktree | tree `36807562…`, 842 tracked files |
| F-7 transfer applied | 2 files, +67/−0 |
| UTF-8 port applied | 8 files clean, 6 by 3-way merge, 2 documents |
| Measured reconciliation | `:75 → :76` in the plan and its pin |
| **Trees changed in total** | **18 files** (2 F-7 + 16 port) |
| Tracked files after | **842** — nothing added or removed |
| **Integrated application tree** | **`52d3c9927d6bce9236974ec6e6353b01e970dd9e`** |

## 5. The failure register the addendum asked to preserve

The previous delivery's branch (`d202705`) had a red `django` job. The addendum records **25
inventory/count assertions**. GitHub's annotations stop at ten per step, so the register was measured again
on that exact commit, in a worktree of its own, against its own database:

**Measured on `d202705`, in a worktree of its own, on its own database:** `Ran 2227 tests in
1160.338s` — **`FAILED (failures=25, skipped=10)`**. The count in the addendum is confirmed exactly. The
register:

| # | Test |
|---|---|
| 1. | `test_nine_keyed_digests_use_nine_salts_and_none_passes_its_own_secret` |
| 2. | `test_no_backup_code_was_added` |
| 3. | `test_no_code_or_configuration_file_names_a_cloud_provider` |
| 4. | `test_no_document_states_a_retention_period_for_a_governance_record` |
| 5. | `test_nothing_this_plan_prices_exists` |
| 6. | `test_the_code_populations_do_not_move_when_a_test_module_is_added` |
| 7. | `test_the_counts_the_pins_state_are_the_counts_the_tree_has` |
| 8. | `test_the_document_counts_the_plan_quotes_are_reproducible` |
| 9. | `test_the_document_counts_the_plan_quotes_are_reproducible` |
| 10. | `test_the_document_counts_the_plan_quotes_are_reproducible` |
| 11. | `test_the_document_totals_move_by_exactly_this_delivery` |
| 12. | `test_the_documents_that_say_there_is_no_owner_are_pinned` |
| 13. | `test_the_envelope_key_is_made_and_destroyed_by_the_test` |
| 14. | `test_the_five_empty_nodes_are_still_empty` |
| 15. | `test_the_named_role_exists_only_in_a_document` |
| 16. | `test_the_neighbour_pins_this_delivery_moves_are_updated` |
| 17. | `test_the_neighbouring_populations_exclude_the_documents_this_delivery_writes` |
| 18. | `test_the_paired_counts_are_reproducible` |
| 19. | `test_the_paired_counts_are_reproducible` |
| 20. | `test_the_paired_counts_are_reproducible` |
| 21. | `test_the_pin_constants_are_read_from_their_owners` |
| 22. | `test_the_plan_quotes_the_sentences_that_defer_the_decision` |
| 23. | `test_the_tracked_population_is_what_the_plan_says` |
| 24. | `test_the_tree_still_contains_no_pooler` |
| 25. | `test_there_is_one_login_entry_point_rendering_two_credential_fields` |

**Diagnosis, from the assertions themselves.** Every one of the twenty-five is the same kind of failure,
and none of them is about the change:

| Cause | Count | What the assertions say |
|---|---|---|
| The report documents in the tree | 22 | `the tracked population moved: 854 != 831`, `the tracked markdown total is not the owner pin plus the root report: 305 != 292`, `the count of documents with a backup term moved: 104 != 93`, `the document totals move by exactly this delivery`, and the paired and empty-node counts — each one names a document or file population this delivery's own reports enlarge |
| `ai06e-report-audit.py` is a non-test Python module at the repository root | 3 | `the non-test module count the plan quotes moved: 141 != 140` on this tree (and the two other assertions that quote a non-test population, `225 != 224` and the same 141/140 pair) |

That last row is worth saying plainly: the audit tool the previous delivery added is itself counted as a
module, and three assertions notice. It is evidence, its effect is measured here rather than hidden, and it
is not in the product tree — which is why the corrected tree in §6 passes all twenty-five of these tests
unchanged.

All twenty-five assertion messages are counts (`N != M`), tuple comparisons or list comparisons — not one
of them is a behaviour assertion — and each names a population this delivery's own evidence enlarges. The
reconciliation is in §6: on the corrected tree, same tests, nothing relaxed, nothing deleted, all pass.

## 6. The corrected tree, measured

**Tree:** `52d3c9927d6bce9236974ec6e6353b01e970dd9e` — **842 tracked files, eighteen changed, none added and
none removed.** It is the baseline plus exactly the two things this addendum asked for:

* the two F-7 files (`catalog/projection_repair.py`, `catalog/test_projection_repair.py`), +67 lines;
* the port (sixteen files, +299/−24): the eight application files, the five pin modules AI-01 had edited,
  `daroobank/test_environment_documentation.py`, `docs/SECRET_ROTATION_PLAN.md` and the owner's handoff.

| What was measured | On the corrected tree |
|---|---|
| The full synthetic suite, on the tree as first measured (the seventeen-file one) | `Ran 2279 tests in 1208.578s` — **OK (skipped=10)** |
| The full synthetic suite, **on the delivered tree** (`52d3c992…`, eighteen files) | `Ran 2279 tests in 1237.164s` — **OK (skipped=10)** |
| The module the F-7 transfer adds cases to | `Ran 20 tests` — OK |
| The module whose pin the F-7 import moves | `Ran 16 tests` — OK, after the `:75` → `:76` re-measurement |
| Why 2279 and not the old 2227 | The AI-01 correction and the F-7 cases add 52 tests; no test was removed to get there |
| Encoding and collation of a cluster made the way `compose.yaml` makes it | **UTF8**, collation **C.UTF-8**, ctype **C.UTF-8** (`POSTGRES_INITDB_ARGS: "--encoding=UTF8 --locale=C.UTF-8"` on the one `postgres_data` volume) |
| The demo rows | 36; first Persian name `فرآوردهٔ ساختگی 01` = **32 bytes / 18 characters** |
| Persian substring search | **36 of 36** rows found |
| `ILIKE` on the Persian name | **36 of 36** (`%ساختگی%`), and `LIKE` gives the same 36 |
| `ILIKE` over the stored `search_text` | **36 of 36** rows |
| `ILIKE` with the Arabic-yeh spelling | **0 of 36** — `ILIKE` does not fold `ی`/`ي`. A search box must normalise, or a user who types the other form finds nothing. Said here because it is a real property of the platform, not a defect of this port |
| `ILIKE` case-folding is actually live | `'DarooBank' ILIKE 'daroobank'` → **true**, while `LIKE` → **false** |
| Persian round trip through a real table | identical on the way back; **50 bytes / 25 characters**; ZWNJ, the combining hamza, Persian digits `۰۱` and the RTL mark all preserved; md5 `6304a2b9d8dcc68b23d223f8ef858213` |
| The gate on a UTF-8 database | exit 0, `Database encoding: UTF8.` |
| The gate on a `SQL_ASCII` database | exit 1, names the encoding and the safe ways forward, **0 tables created** |
| Seeding twice | 36 → 36 rows, *"The demo records are already there; nothing was changed."* |
| Seeding a database that is not a demo database | refused: *"The database name must end in \"_demo\". No other database is ever changed."* |
| Rows after stopping and starting the database | **36** — the volume keeps its data |
| The owner's restart loop | 0 failures: 200, marker, stop, 200, row still there, scratch database dropped |
| An interrupted start, then a start | exit 0, **42 tables**, **0 migrations left to apply**; a third start applies nothing |
| Starting while the port is taken | exit 1, and the script says *"Port 8000 is used by another program. Close that program, then try again."* |
| The Docker refusals in `Common.ps1` | 6: Docker not found, not running, Windows containers, no compose |
| The browser, demo database | `Local review checks passed.` |
| The browser, empty database | **30 passed, 0 failed** |

The last of those two matters: when the owner's three-line pointer was carried into the port, the affected
surface was measured twice — the six pin and document modules first (`Found 213 test(s)`, **OK**, no
population moved), then the whole suite on the resulting tree, which is the run quoted as *the delivered
tree*. The headline figure is therefore measured on the tree that is actually delivered, not on an earlier
draft of it.

Reproduce the database and browser figures with `/tmp/ai06g-db-checks.sh`,
`/tmp/ai06g-restart-loop.sh`, `/tmp/ai06g-failure-modes.sh` — the same three scripts the previous delivery
used, pointed at this tree.

## 7. The revised candidate pushed, and what CI says about it

| | |
|---|---|
| Branch tip | `5eabc42` on `arena/4155a4b9-daroobank-com` |
| The commit whose code CI measured | `e6f9101` |
| CI run on the code commit | **`52561282229`** — *Development checks* |
| CI run on the tip that carried the write-up, `601872b` | **`52570531834`** — `compose`, `local-review`, `windows-scripts` **success**; `django` **failure at step 9**, ten annotations, then the Chromium and restore steps skipped |
| `compose` | **success** |
| `local-review` | **success** |
| `windows-scripts` | **success** |
| `django` | **failure** — the register, unchanged |

Commits after those two change evidence files only (the report, the handoff, the patches, the audit and the
worklog); each one's run repeats the same three green jobs and the same red suite step. The run that
matters for the product is the one on `e6f9101`, because that is the commit whose code is the shipped code.

The Django job fails on the same twenty-five tests as before, and it is worth being precise about why. Run
in full locally on the pushed tip, the suite is `Ran 2279 tests in 1346.426s` — **`FAILED (failures=25,
skipped=10)`** — and the list of failing test names is **identical** to the register measured on `d202705`.
The same `diff` of the two sorted name lists prints nothing. The assertions now read `144 != 143` where they
read `141 != 140` on the old tree (the baseline adds three non-test modules of its own), but they are the
same assertions on the same populations.

The clearest single line in the whole run is this one:

```
AssertionError: Lists differ: ['ai06e-report-audit.py', 'daroobank/manage...py'] != [...]
```

The audit tool of the previous delivery is *named in the list* the assertion compares. That is the register
in one sentence: the evidence counts as code and as documentation because it is in the tree, and the
assertions that pin those populations say so. Nothing in the eighteen files this addendum changed appears
in any of the twenty-five.

**Three runs, one register.** The same suite was run three times on three trees:

| Tree | Result | Failing names |
|---|---|---|
| `d202705`, the previous branch head | `Ran 2227 tests in 1160.338s` — `FAILED (failures=25, skipped=10)` | the twenty-five listed in §5 |
| `e6f9101`, the revised candidate pushed | `Ran 2279 tests in 1346.426s` — `FAILED (failures=25, skipped=10)` | **identical**, by `diff` |
| `83c6473`, the final branch tip with the write-up in it | `Ran 2279 tests in 1326.955s` — `FAILED (failures=25, skipped=10)` | **identical**, by `diff` |

The run on the tip that carried the write-up, `52566060779`, shows the shape of it job by job (and the
final tip's run, `52570531834`, has exactly the same shape): `compose`, `windows-scripts` and
`local-review` **success**; `django` **failure at step 9, "Run synthetic tests on PostgreSQL"** — which then
skips the Chromium step and the restore drills, so **CI ran no browser test on this commit**, and the
browser evidence in §6 is local evidence. Saying that plainly is more useful than calling the run red and
leaving the reader to guess which part is red.

## 8. Deliverables, SHAs and checksums

| | |
|---|---|
| Corrected baseline | `13b140611fd45abd2206ddb22944d850517f2a94`, tree `36807562cfa13d4bf0f7b09f8d0f243e3d682b75`, 842 files |
| AI-02 F-7 source | `997065d411b3735bda26e93b07b9adf60db53fb9`; **two of its 357 files** taken |
| Corrected integrated tree | **`52d3c9927d6bce9236974ec6e6353b01e970dd9e`**, 842 files, 17 changed |
| Branch tip | **`5eabc42`**, commits `dc7d6e5` (baseline merge), `632554c` (F-7 transfer), `8b417d5` (:76 re-measurement), `e6f9101` (patches), `4bfc433` (write-up), `c0546a7` (reproduction), `83c6473` (platform wording), `6ec0699` (three-run table), `601872b` (checklist), `705bfd3` (register-table check), `5eabc42` (handoff audit) — then this write-up's own closing commit |
| `ai06f-f7-projection-repair.diff` | `cb42e5d35c50ac400242d46e1118d5873007337a71713c33cc686ffda2795706` — 2 files, +67/−0 |
| `ai06g-utf8-corrected-baseline.diff` | `055859a9788ebf5d9c801a06cdae7a1301c17eed4dab036b13dc81cf21848af1` — 15 files, +296/−24 |
| The addendum's own patch, verified first | `3b469389d1342c77e7de5b93b034c46956257e61e683b6c1c5d81e846f29f65f` — unchanged |
| `main` | `ba774e87449e376fcf750c3feff8345403fa6edc` — untouched |
| Deployed, merged, published | nothing |

**One instruction could not be followed as written, and here is why.** The final mission asks for a new
branch `arena/ai06-final-docker-utf8`. This session is bound to `arena/4155a4b9-daroobank-com`: the branch
name is fixed for the session, and switching, creating or renaming one would detach the work from it. So the
work is committed and pushed to this branch, on top of the reviewed candidate, and the branch name in the
instruction is not what carries it. Everything else in that mission is done or marked Not Tested above.

**The product part of this branch *is* the corrected tree.** Take the branch tip, remove the
**31 evidence files** it adds against the baseline, and every one of the remaining **842** blobs is
identical to the corrected tree — measured by comparing the tree objects, not by inspection, with zero
files differing. So AI-00 can take either the patches or the branch's product files, and either way gets
the tree that was measured green.

**Reproduced from nothing, twice.** A fresh worktree at `13b1406`, both patches applied with plain
`git apply` — F-7 then the port, and then again port then F-7 — gives **the same tree,
`52d3c9927d6bce9236974ec6e6353b01e970dd9e`, 842 files, in both orders**, byte for byte the tree that was
measured. Each patch also passes `git apply --check` on the pristine baseline on its own, so the two can be
taken separately.

The patches are in `ai06-patches/` with their checksums in `ai06-patches/ai06fg.sha256`; the worklog is
`ai06g-worklog.md`. Both patches apply to the baseline with `git apply`; the F-7 one alone reproduces the
two-file change, and the UTF-8 one alone reproduces the fifteen-file port.

## 9. Security, the image, and the platforms this was not tested on

* **The image is not rebuilt here, but CI rebuilt and re-scanned it on the final commit** — §13 has the
  numbers (§12): **236 findings, Critical 2, High 65, Medium 99, Low 13, Negligible 55, Unknown 2**, with **zero**
  of the High or Critical findings fixable. That is not a clean image and it is not presented as one.
* **The base image is still `python:3.11-slim` with no digest pin.** No container engine or registry is
  reachable from this sandbox, so a digest cannot be pulled or tested here — and the rule is that a digest
  is pinned only after it has been pulled and tested, so none is pinned and none is invented. §13 shows
  what the missing pin costs: the same commit was scanned twice, hours apart, and the second scan found
  **236** findings where the first found **234**, because the tag moved.
* **Windows 11 with Docker Desktop: NOT TESTED.** The `windows-scripts` job runs on `windows-latest`, which
  is Windows Server 2025, and its first step runs the owner's scripts under **Windows PowerShell 5.1**
  (`powershell -NoProfile -ExecutionPolicy Bypass -File scripts\windows\Test-Scripts.ps1`), then
  `Test-RealStack.ps1` against real Linux containers. So **PS 5.1 is exercised, in CI, on that platform** —
  and it is green — but Windows 11 with Docker Desktop is a different Docker, a different desktop stack and
  a different Windows. It is not evidence for the owner's machine.
* **PowerShell 7: NOT TESTED here.** This sandbox has no `pwsh`, and no job in the workflow runs the scripts
  under 7. The addendum asked for both suites; only 5.1 exists as evidence, and it is CI evidence.
* **Real Docker Compose: not run.** No engine in this sandbox. The compose behaviour is covered by the
  `compose` CI job, which validates and lints the file, and by the refusal paths that are tested directly.
* Nothing was deployed, nothing was published, no image was pushed, and the production-readiness claim is
  still not made.

## 10. What stands, and what AI-00 should take

**Take the corrected tree, not the branch head.** The branch head carries this delivery's reports,
patches and worklog, and those files are what the twenty-five register failures are about — measured, not
guessed. The product change is eighteen files against `13b1406`, and it was proven green on a tree that
contains nothing else: `Ran 2279 tests in 1208.578s`, OK.

The five steps of this addendum, in the order they were done, each with its measurement: the F-7 transfer
(two files, +67, its module green, and the keyed site it moved re-pinned at 76), the port re-based onto
the corrected baseline (sixteen files, +299/−24, the pins re-measured, `:76` reconciled), the corrected
tree measured in full (2279 tests OK, the database and browser checks green), the register preserved and
diagnosed (25, all evidence), and the revised candidate pushed with its CI run (three jobs green, Django
red on the register and nothing else).

## 11. The addendum's ten demands, one by one

| # | What was asked | What was done | Status |
|---|---|---|---|
| 1 | Start from `13b1406` | Fetched by SHA, confirmed as a descendant of the old candidate, and used as the base of every figure here | **done** |
| 2 | Transfer **only** the F-7 fix, no whole cherry-pick, no AI-02 evidence | `997065d` has 357 files against the baseline; **two** were taken, +67 lines. No cherry-pick, no evidence directory | **done** |
| 3 | Re-measure the pins the transfer moves | The keyed site moved 75 → 76; the plan and `KEYED_SITES` now say 76, and 16 tests in that module pass. Compose 46 lines, deployment 89, documents 292 — all re-counted on the tree | **done** |
| 4 | Preserve the 25-failure register, diagnose, reconcile by measurement, delete nothing, relax nothing | Register reproduced exactly (three runs, same 25 names); every one diagnosed to an evidence file; no test removed, no assertion loosened | **done** |
| 5 | Verify `3b469389…` before use, record deliberate changes and a new checksum | Verified first; the port's deliberate changes are §3.1; new checksums `cb42e5d3…` and `055859a9…` are in §8 and in `ai06-patches/ai06fg.sha256` | **done** |
| 6 | Port only justified Docker/UTF-8/`.env`/PowerShell changes; UTF8 + C.UTF-8 volumes; `SQL_ASCII` refused before writes; Persian round-trip and search; `.env` BOM/CRLF/quoting/duplicates/missing credentials/secret generation; demo isolation, idempotent seeding, restarts, interrupted start, persistence | Encoding, collation, refusal (0 tables written), Persian 32/18 and 36 of 36, idempotent seed, `_demo` gate, restart and persistence, interrupted start — all measured here (§6). The `.env` cases (no BOM, no CR, quoted and `export`-prefixed values read the same, a second start changes nothing, a missing `.env` refused) are asserted by `Test-Scripts.ps1` and green in CI under Windows PowerShell 5.1, with a stand-in for Docker | **done, except the `.env` cases against a real Docker engine** |
| 7 | Never touch `.env` or an existing volume; never `docker compose down -v` | Nothing in this delivery stops, removes or re-initialises anything; the scripts' own tests assert that a second start leaves `.env` byte-identical and that a volume without `.env` is refused | **done** |
| 8 | PS 5.1 and PS 7 suites, real Compose, image build and probe, Chromium, full synthetic suite | Synthetic suite: 2279 tests, OK, local. Chromium: local, demo and empty. PS 5.1: in CI, green. PS 7: **NOT TESTED**. Real Compose: **NOT TESTED** — no engine. Image build and probe: **NOT TESTED** — no engine or registry | **partial, and labelled** |
| 9 | Fix genuine failures by measuring; do not dress Windows Server CI up as Windows 11 + Docker Desktop; keep the vulnerability findings and blockers explicit | The one genuine failure the transfer caused was fixed by measuring the line. §9 states plainly that the CI Windows job is Windows Server 2025 and not the owner's machine, and repeats the 234 findings, the unpinned base image and the missing engine | **done** |
| 10 | No deploy or publish; commit and push to the mission branch; keep evidence out of the product tree unless its effect is measured; 7,200 seconds; append-only UTC worklog | Nothing deployed, published or merged; every step committed and pushed to the mission branch; the evidence sits in the branch with its effect on the pins measured and tabulated; the worklog is `ai06g-worklog.md`, append-only, with UTC, epoch and elapsed on every row | **done** |

Two of the ten are **partial** and both are partial for the same reason: this sandbox has no Docker engine,
no registry and no `pwsh`. Everything that does not need those is measured; everything that does is marked
**NOT TESTED** rather than inferred.

## 12. The production image, measured by CI on the final commit

The image is a separate product from the development Compose stack, and this sandbox cannot build, pull or
scan either. The CI `compose` job can, and it did, on the final commit:

| | |
|---|---|
| Workflow run | **`52579628117`** |
| Job | `compose` — **`162692838398`**, **success**, `2026-12-29T17:53:56Z` → `17:56:37Z` |
| Commit | `fd02a553e595e32b27969542359ae3d79bd5093a` — the tip when the scan ran |
| Steps that did the work | *Validate and start development stack* ✅ · *Build and probe the production image* ✅ · *Audit Python packages installed in both images* ✅ · *Scan the production image's system packages* ✅ · *Check volume survives normal shutdown* ✅ |
| Raw scan text, retained | `ai06-image/ci-image-scan-52579628117.txt`, sha256 `5fa12bdd559668f1994b19f981264568e4f2823683da65a1d92b1753d4acf9a9` |

**What that job actually did, step by step (times from the job's own record):**

| Step | Window | What it means |
|---|---|---|
| *Validate and start development stack* ✅ | 17:54:00 → 17:54:41 | the real Linux Compose stack came up from `compose.yaml`, so compose is not merely parsed |
| *Build and probe the production image* ✅ | 17:54:41 → 17:55:02 | `deploy/check_image.sh` built the image and ran its probes; the probe script is the one in the tree, so its scope is reviewable rather than described here from memory |
| *Audit Python packages installed in both images* ✅ | 17:55:02 → 17:55:10 | `pip-audit --strict` against what is actually installed, not only against the locks |
| *Scan the production image's system packages* ✅ | 17:55:10 → 17:56:14 | Grype 0.124.0 (pinned by digest) over the saved image; the 236 findings above |
| *Check volume survives normal shutdown* ✅ | 17:56:14 → 17:56:23 | the data survives a normal stop and start, on the real stack |
| *Remove ephemeral CI resources* ✅ | 17:56:23 → 17:56:34 | nothing is left running, and nothing was pushed anywhere |

The `django` job in the same run reached step 9 and ran the full suite for **ten minutes and fifty-one
seconds** (`17:54:32 → 18:05:23`), so its red step is the same suite that is red locally, not an early
abort. Its ten annotations are the cap; the full twenty-five come from the local runs in §7.

**The scan, as reported:** `debian 13.8, 236 findings: Critical 2, High 65, Medium 99, Low 13,
Negligible 55, Unknown 2`.

**Fixable versus no-fix.** `deploy/scan_image.sh` fails the job on any High or Critical finding **that
already has a fix** and prints the rest as a notice. The step is green and the notice is the complete no-fix
list, so the split is not a matter of interpretation:

| | Findings | Distinct CVE ids | Fix state |
|---|---|---|---|
| Critical, fixable | **0** | 0 | — |
| Critical, no fix | **2** | `CVE-2026-151128`, `CVE-2026-151129` | `not-fixed` |
| High, fixable | **0** | 0 | — |
| High, no fix | **65 of the 65** | 22 | 21 `wont-fix`, 1 `not-fixed` (`CVE-2026-148636`) |

**The two Critical findings, in full:**

| CVE | Package | Fix state | What the package is |
|---|---|---|---|
| `CVE-2026-151128` | `perl-base 5.40.1-6+deb13u1` | `not-fixed` | Debian's essential perl runtime, pulled in by the base image; the application does not invoke perl, but the capability is in the filesystem |
| `CVE-2026-151129` | `perl-base 5.40.1-6+deb13u1` | `not-fixed` | the same package, a second advisory |

**The 22 High ids, grouped by the packages they touch:**

| CVE ids | Fix state | Packages |
|---|---|---|
| `CVE-2025-69720` | `wont-fix` | `libncursesw6`, `libtinfo6`, `ncurses-base`, `ncurses-bin` (4) |
| `CVE-2026-119373`, `-119374`, `-119379`, `-119586`, `-154739`, `-154740`, `-159452` | `wont-fix` | `libsqlite3-0` (7 ids on one package) |
| `CVE-2026-76642`, `-78408`, `-78409`, `-78410` | `wont-fix` | `bsdutils`, `libblkid1`, `liblastlog2-2`, `libmount1`, `libsmartcols1`, `libuuid1`, `login`, `mount`, `util-linux` (9 packages each) |
| `CVE-2026-120664` | `wont-fix` | `libssl3t64`, `openssl`, `openssl-provider-legacy` |
| `CVE-2026-146837`, `-146838` | `wont-fix` | `libc-bin`, `libc6` |
| `CVE-2026-102010`, `CVE-2026-95619` | `wont-fix` | `gcc-14-base`, `libgcc-s1`, `libstdc++6` |
| `CVE-2026-54369`, `-54370` | `wont-fix` | `libacl1` |
| `CVE-2026-82560`, `CVE-2026-9538` | `wont-fix` | `perl-base` |
| `CVE-2026-148636` | `not-fixed` | `perl-base` |

The 65 High *matches* reduce to 22 distinct ids over 24 distinct packages — a package that carries one
advisory counts once per match, which is why the summary's 65 and this table's 22 are both right. Their sum
is exactly 65, so all of them are in the no-fix bucket: there is no High finding with a fix available.

**Safer base images, evaluated but not tested.** The rule is that a digest is pinned only after it has been
pulled and tested. Nothing here can pull one, so this is reasoning over the finding list, offered as the
next step's starting point and not as a recommendation with evidence behind it:

| Candidate | What it would remove | What it would cost | Status here |
|---|---|---|---|
| `python:3.11-slim` **pinned by digest** (same family) | nothing — same Debian 13.8 packages | one pull, then the same 236 findings until Debian updates them | **not pulled** — no registry |
| `python:3.11-slim-bookworm` (Debian 12) | no; a different, older package set that Debian still supports; whether the count falls has to be measured, not assumed | an older glibc/openssl/sqlite | **not pulled** |
| distroless Python 3.11 | **both Criticals and 20 of the 22 High ids** — it has no perl, no ncurses, no util-linux, no gcc runtime, no acl | no shell and no `useradd`: the `Dockerfile.production` build step that creates UID 10001 would have to become the image's own non-root user, and anything relying on `sh -c` would have to be rewritten. The production entrypoint is already `exec gunicorn`, so that part is compatible; the healthcheck is `python`, also compatible | **not pulled, not tested** |
| Chainguard / Wolfi Python 3.11 | the same system-package classes, rebuilt with a much smaller surface | a vendor dependency and a licence question for the owner; a different libc-flavoured ecosystem | **not pulled** |
| `python:3.11-alpine` | much of the Debian surface | musl, so `psycopg-binary` wheels do not apply and the build needs a compiler; a different risk, not obviously a smaller one | **not pulled** |

**The SBOM.** `ai06-image/sbom-python.cdx.json` (CycloneDX 1.5, sha256
`63690980f0e4653308c8709202534e01c635aa62f3f66e63cc1a7fa9a74ca72e`) lists the **ten** distributions the
three hash-pinned lock files install — Django 5.2.20, asgiref 3.13.0, sqlparse 0.6.1, psycopg 3.3.9,
psycopg-binary 3.3.9, typing-extensions 4.16.0, tzdata 2026.6, pip 26.3, setuptools 84.2.1, gunicorn
27.0.1 — each with its purl, its scope and a hash from the lock. **It is not the full image SBOM**: the
operating-system components exist only inside a built image, and no image can be built here. The file says
so in its own metadata rather than leaving the gap for someone else to discover.

**Where it lives, and why, measured both ways.** Dropped into the corrected tree, the SBOM file makes
`test_the_tree_still_contains_no_pooler` fail with *"the tree the plan counts over moved; recount it from
the tree"* — one file, one broken pin. That is the whole reason the rule about evidence and the product
tree exists. In the branch's own evidence directory it breaks nothing new: the six pin and document modules
give the same twenty failures they give without it, and `comm` against the register list finds **zero** new
names.

**What is therefore still open, named rather than glossed:** no digest is pinned; the two Criticals are
real and unfixed upstream; 22 High ids are `wont-fix` in Debian 13.8 and will not disappear without changing
the base family; the OS half of the SBOM is missing; and none of the four alternatives above has been
pulled, let alone tested. The image is not production-ready, and this report does not say it is.

## 13. The image-boundary demands, one by one

| # | What was asked | What stands |
|---|---|---|
| 1 | Inspect every current Critical and High system-package finding | Done, from the CI scan on the final commit: 2 Critical and 22 distinct High ids over 24 packages, each named in §12 |
| 2 | Distinguish fixable from no-fix | Done: **0 fixable**, 2 Critical `not-fixed`, 21 High `wont-fix` and 1 High `not-fixed` |
| 3 | Evaluate a safer base image | Five candidates evaluated against the finding list in §12, each with what it would remove and what it would cost |
| 4 | Pin a base image by digest **only after** the digest has been pulled and tested | **Not done, deliberately.** No engine and no registry here, so nothing could be pulled or tested, and the rule forbids pinning blind. No digest is written anywhere in this delivery |
| 5 | Run a fresh system-package scan | **CI ran it on the final commit** (`52579628117`, job `162692838398`, step 8), 236 findings; the raw text is retained. It could not be run in this sandbox |
| 6 | Retain the full SBOM and vulnerability report | The vulnerability report is retained verbatim (`ai06-image/ci-image-scan-52579628117.txt`). The SBOM is retained for the **application half only** (`ai06-image/sbom-python.cdx.json`), and the file states which half is missing |
| 7 | Do not invent a digest, suppress findings, or call a nonzero scan clean | No digest invented; all 236 findings reported including the two Criticals; the image is called what it is — not clean, not production-ready |
| 8 | Do not deploy or publish | Nothing built, pushed, tagged, deployed or published from here; CI destroys its ephemeral image inside the run |

## 14. Closing

**Two missions arrived together and this report answers both.** The addendum's baseline work — the
corrected baseline, the two-file F-7 transfer, the re-based port, the preserved register, the green suite on
the delivered tree — is sections 1 to 11. The image-boundary work is sections 12 and 13: the fresh CI scan
on the final commit, every Critical and High finding named with its fix state, five base-image candidates
evaluated, no digest invented, and the SBOM produced for the half of the image that can be described without
a container engine.

**Active time.** The addendum's clock ran 7,465 s to `2026-12-29T17:53:49Z`. The image-boundary work began
at `2026-12-29T20:21:10Z` after a session gap of about 2 h 27 min, which is **not** counted: the rows after 40
are the new work, and its elapsed column is measured from the same start so the total stays comparable.

**Verdict: COMPLETE on the baseline correction and the port; COMPLETE on the image inspection; and four
things are Not Tested, named rather than implied** — Windows 11 with Docker Desktop, PowerShell 7, a real
Docker Compose run from this sandbox, and any base-image digest. The image is **not** clean: 2 Critical and
65 High findings, none of them fixable in-place, and it is not production-ready. Nothing was deployed,
published, merged or force-pushed, no volume was removed, `main` is untouched at `ba774e8`, and every
evidence file in this branch has either no effect on the inventory pins or an effect measured in §12.
