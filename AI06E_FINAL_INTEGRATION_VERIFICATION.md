# AI-06 (continuation) — the UTF-8 and `.env` change inside the final Stage-A candidate

**Mission:** integrate the verified UTF-8 and environment-handling change into the final AI-02 + AI-01 +
AI-05 application candidate, and re-run the Docker, Windows and owner checks on that clean tree.

**Base candidate:** `3752aaeb9ee1dd4773da3c25483ac48f66576eed`, tree
`091e09b205f7be5e689eeaa5f842b79018f0c3f3`, 831 tracked files.

**Patch:** `ai06-patches/ai06c-utf8-and-env-fixes.diff`, 14 files, **+294/−22**,
`sha256 3b469389d1342c77e7de5b93b034c46956257e61e683b6c1c5d81e846f29f65f` — the mission's own checksum,
recomputed here before anything was applied.

**Integrated application tree:** `a2993b353f1a2a05f43c17ecfd617631e6c558ae` — the tree you get by applying
that patch to that candidate, with no report file in it. Every number below was measured on it.

---

## 1. What was integrated, and what was left alone

The candidate is the final Stage-A integration. Its own merge manifest
(`AI00_STAGE_A_MERGE_AND_CONFLICT_MANIFEST.csv`, step 0–6) records what it contains: main `ba774e8`, PR #34,
PR #35 with AI-01's normalized IRC projection, PR #42 with AI-02's final catalog work, the three AI-01
catalog conflict resolutions, and — as step 6 — **the four-file AI-06 script patch**, applied from the
validated blobs of `c72e637b` with `patch_sha256 4aec14bc…0eaea16`.

So the candidate already carries the earlier AI-06 script work. This delivery therefore **did not reapply
it**: the older patch was not run at all, and `git apply --check` of the new one against a clean worktree at
`3752aaeb` was clean — no rejected hunk, no fuzz.

What the new patch does to those four files is **add to** what Stage-A has, not replace it:

| File | In the candidate | After the patch | Lines removed |
|---|---|---|---|
| `scripts/windows/Start-DarooBank.ps1` | 175 lines | 247 lines | 5, all of them the pieces it replaces: the two bare regexes, the demo `-like` test and the stand-in's fixed database list |
| `scripts/windows/Status-DarooBank.ps1` | 25 | 34 | none |
| `scripts/windows/Test-Scripts.ps1` | 182 lines, **43 assertions** | 263 lines, **68 assertions** | 1, the old stand-in line |
| `scripts/windows/check_stack.sh` | 142 | 161 | none |
| `docs/LOCAL_REVIEW.md` | 80 | 105 | 3, three rewritten sentences |

Nothing the earlier patch added is lost: the assertion count rises from 43 to 68, the CRLF-safe regex it
introduced is still there, and the guide's safe-command list still stands.

| Step | Result |
|---|---|
| Candidate checked out at `3752aaeb` in a fresh worktree | tree `091e09b2…`, 831 tracked files |
| Patch SHA-256 recomputed | `3b469389…f29f65f` — matches the mission |
| `git apply --check` | clean, no rejection, no fuzz |
| `git apply` | **14 files changed**, nothing added or deleted, 831 tracked files still |
| Tree after applying | `a2993b353f1a2a05f43c17ecfd617631e6c558ae` |
| The same 14 files on this review branch | byte-identical to the integrated tree (14 of 14) |

Nothing from the AI-06 review branch was merged: the branch is a report head. `main` and PR #36 were not
touched, and no volume was removed.

## 2. UTF-8, explicitly

**A new volume is asked for UTF-8, not given it by luck.** `compose.yaml` line 11:

```yaml
      POSTGRES_INITDB_ARGS: "--encoding=UTF8 --locale=C.UTF-8"
```

The database image applies it while it initialises a **new** volume. It is not a migration: an existing
volume keeps the encoding it was created with, and no line in the change tries to change that.

**The readiness gate reads the encoding that is actually there.** `tools/wait_for_database.py` is already
the gate the `Dockerfile` runs before `migrate`. It now asks
`SELECT pg_encoding_to_char(encoding) FROM pg_database WHERE datname = current_database()`, prints
`Database encoding: UTF8.` when it is right, and otherwise prints the refusal below and exits 1 — before
any migration, any seed and any write.

```
This database was created with the text encoding SQL_ASCII, and DarooBank needs UTF-8.
Persian product names and search terms cannot be stored in a database that is not UTF-8, so the
site would fail on its first Persian record. Nothing has been deleted or changed.

What to do, in order of preference:
  * If this database is empty and you do not need it, you can deliberately recreate its volume:
    `docker compose down -v` deletes that one volume, and the next start creates a UTF-8 database.
    No script runs this for you, and it is the only command here that removes data.
  * If it holds data you want to keep, copy it out before you touch the volume: docs/LOCAL_REVIEW.md
    gives the exact commands, in order, and they are the only ones you need.
  * docs/LOCAL_REVIEW.md, section "If the database was created with the wrong encoding", has the
    same steps with the paths and the checks.

Do not remove a volume that holds records you still need.
```

**The owner's script refuses before the site starts**, with a message that names the encoding it found,
says nothing was deleted, and points at the guide section whose heading is exactly
`If the database was created with the wrong encoding`. It also refuses a `POSTGRES_DB` the volume does
not hold, and lists the databases it *does* hold, so a hand-edited name cannot look like a missing volume.

**Nothing deletes a volume.** `Start-DarooBank.ps1`, `Status-DarooBank.ps1` and `check_stack.sh` contain
no `compose down`, no `volume rm`, no `prune` and no `-v`; the repository's own `test_local_review` suite
asserts that, and it passes on the integrated tree (§4).

### 2.1 A note on the mission's own file list

The mission names eight files and "five relevant test modules", which adds up to thirteen; the patch
carries **fourteen**, because it updates **six** test modules, not five:
`test_architecture_hosting_plan`, `test_backup_operating_service_plan`, `test_database_connection_plan`,
`test_environment_documentation`, `test_monitoring_response_plan`, `test_secret_rotation_plan`. The
checksum in the mission is the one this file has, so the fourteen-file patch is the intended one; the
count in the prose is one short. Nothing was added to or removed from the file list here.


### 2.2 A correction to a figure this delivery had wrong

Earlier drafts of this report described the patch as `+263/−21`. `git apply --stat` on the patch file
itself says **14 files changed, 294 insertions(+), 22 deletions(-)**, and `git diff --numstat 3752aaeb HEAD`
over the same fourteen paths agrees. The smaller figure came from counting `^+[^+]` in the diff, which
silently skips **added blank lines** — there are 31 of them, and 263 + 31 = 294. Nothing else changes: the
checksum `3b469389…` is the same file, and the same count appears in the patch's own headers. The two older
documents on this branch were corrected the same way.

## 3. `.env`, read the way Compose reads it

`Start-DarooBank.ps1` now reads values through one function that accepts an optional `export ` prefix,
surrounding single or double quotes, a byte-order mark, and CRLF line endings; it refuses a name that only
looks like a demo name (`SHOP_DEMO`, `shop_Demo`) and refuses a file that sets a name twice rather than
guessing which line Compose used.

The port of those functions was run again against the integrated tree, beside an independent
implementation of Compose's rules: **49 checks, 48 agree, 1 divergence** — the divergence *is* the case the
refusal exists for (a name set twice: Compose takes the last line, a person reads the first, so the script
refuses it).

## 4. What was run, on which tree

Everything in this table ran on the integrated tree `a2993b35…` itself, at the times given. The suite
started at 04:53:24Z and the rest followed it so nothing shared a database with it.

| Check | How | Result |
|---|---|---|
| Full synthetic suite | `manage.py test --settings=daroobank.synthetic_test_settings --noinput` | **`Ran 2227 tests in 1199.487s` — `OK (skipped=10)`** at 05:13:17Z, and again after every other check had run: **`Ran 2227 tests in 1189.579s` — `OK (skipped=10)`** at 06:31Z |
| `.env` shapes | the port of the changed functions beside an independent Compose implementation | **49 checks: 48 agree, 1 divergence**, which is the duplicate name the script now refuses |
| Database encoding, new-style cluster | `SHOW server_encoding`, `pg_database` | `UTF8`, collation and ctype `C.UTF-8 / C.UTF-8` |
| The image's gate, UTF-8 database | `python -m tools.wait_for_database` | exit **0**, prints `Database encoding: UTF8.` |
| The image's gate, `SQL_ASCII` database | the same, against a database made with `TEMPLATE template0 ENCODING 'SQL_ASCII' LC_COLLATE 'C'` | exit **1**, names the encoding, prints both safe ways forward, **0 tables** written |
| Persian text | insert-free round trip on the seeded demo database | `فرآوردهٔ ساختگی 01` is **32 bytes / 18 characters**, read back unchanged; `ILIKE '%ساختگی%'` finds **36 of 36** |
| Seed run twice | `manage.py seed_demo_data` twice | 36 → **36** rows, `The demo records are already there; nothing was changed.` |
| Demo isolation | `seed_demo_data` asked for `daroobank_fresh_dev` | refused: `The database name must end in "_demo". No other database is ever changed.`, 0 rows added |
| Persistence across a stop and a start | `pg_ctl stop` then `start` on the cluster, then count | **36** rows after the restart |
| The owner's pages, demo database | the repository's own `tests/browser/local_review.cjs` in Chromium 158.0.8127.0 | `Local review checks passed.` (exit 0) at 05:13:46Z |
| The owner's pages, empty database | the same launcher, 390 and 1280 pixels | **30 checks, 0 failed**, including "the empty database search says nothing was found" and "demo banner absent" |
| Production Python packages | `pip-audit -r requirements.txt`, `-r requirements-production.txt` | no known vulnerabilities, both fresh at 04:54Z |
| Windows PowerShell 5.1, PowerShell 7, Compose, containers, image build | CI only | see §4.1 |
| Base image digest, rebuild, system-package scan | not possible here | **NOT TESTED**, §6 |

The full logs are `/tmp/ai06e_suite.log`, `/tmp/ai06e-db-checks.log`, the two server logs and the
screenshots under `/tmp/ai06e-shots/`.

### 4.1 What only CI can answer — and what it answered on this tree

The four jobs need Docker and PowerShell, which this machine does not have. The branch carries the
integrated tree, so the run on it is the evidence. CI run **`52454856356`** on `277658a`, which contains
tree `a2993b35…`:

| Job | Steps that matter | Result |
|---|---|---|
| `compose` | "Validate and start development stack" | success |
| `compose` | "Build and probe the production image" | success |
| `compose` | "Audit Python packages installed in both images" | success |
| `compose` | "Scan the production image's system packages" | success — report in §6.1 |
| `compose` | **"Check volume survives normal shutdown"** | success — the owner's restart-without-data-loss path, in a container |
| `windows-scripts` | "Run the owner's scripts in Windows PowerShell with a stand-in for Docker" | success — PowerShell 5.1, 68 assertions |
| `windows-scripts` | **"Run the documented commands on Windows against real Linux containers"** | success — PowerShell driving a real stack |
| `local-review` | **"Run the owner's scripts on the real local stack"** | success — `check_stack.sh`'s 16 steps: UTF-8 initialisation, the `SQL_ASCII` refusal, the Persian round-trip, the seed |
| `django` | "Run synthetic tests on PostgreSQL" | fails on this branch only, on the population pins the report files move — the same suite on the clean tree is green (§4) |

So the container-level items of the mission's list — real Compose startup, real PostgreSQL, UTF-8
initialisation, the `SQL_ASCII` refusal inside a container, the demo seed in a container, the volume that
survives a shutdown — are covered by `compose` and `local-review`, and the Windows scripts by
`windows-scripts`. What is still not covered anywhere is Windows 11 with Docker Desktop, which is the
owner's machine and remains **NOT TESTED**.

### 4.2 The pin moves, re-counted on the integrated tree

| Constant | Value there | Why |
|---|---|---|
| `COMPOSE_LINES` (three suites) | 46 | `compose.yaml` is 46 lines |
| `COMPOSE_ENVIRONMENTS` | 17 | the database service sets one more name |
| `LOCK_FACTS['compose variables']` | 14 | the same |
| `ARCHITECTURE_DOCUMENT_LINES['docs/DEPLOYMENT.md']`, `DEPLOYMENT_LINES` | 89 | `docs/DEPLOYMENT.md` is 89 lines |
| the eight architecture documents together | 308 | the same eight lines |
| `DEPLOYMENT_GATE_LINE` | 79 | the release gates are 8 lines lower |
| `IMAGE_READ` | present | `POSTGRES_INITDB_ARGS` is read by the image, not by a Python module |


### 4.3 The failure modes, exercised at the level this machine reaches

| Case | What was done | Result |
|---|---|---|
| Interrupted start | `migrate` was killed with `SIGKILL` 2.5 s in, on a scratch database | 40 tables, nothing rolled back by hand |
| The start after an interrupted one | `migrate` again | exit 0, all migrations applied, **0 left**, third start applies nothing |
| A port that is already taken | a listener held `127.0.0.1:8000`, then the site was started on it | **refused**: `Error: That port is already in use.`, exit 1 |
| The script's own answer to that | read from `Start-DarooBank.ps1` | `Port 8000 is used by another program. Close that program, then try again.` |
| Missing Docker, Docker not running, Windows containers, no Compose | read from `scripts/windows/Common.ps1::Assert-Docker` | six distinct refusals, each naming the next action; exercised by the CI harness |
| `SQL_ASCII` refusal, seed twice, demo isolation, restart persistence | §4 | all pass |

PowerShell itself cannot run here, so the last three rows are the *source* of those messages plus CI's
execution of them — not a local run of the script.


### 4.4 The owner's loop, end to end at this machine's level

A scratch demo database was created, seeded, served, written to, stopped and served again:

| Step | Result |
|---|---|
| Fresh demo database, `seed_demo_data` | 36 rows |
| Site started on `127.0.0.1:8000` | `200` |
| A record written while the site ran | 1 marker row |
| Site stopped | process gone |
| Site started again | `200` |
| The record, after the restart | **still there**, 37 rows in total |
| The scratch database | dropped; it was created by this check |

That is the owner's restart-without-data-loss path at the application level. The container-level version of
it — a volume that survives a normal shutdown — is CI's `compose` step "Check volume survives normal
shutdown", green on this tree (§4.1).

## 5. The owner's local review

`docs/LOCAL_REVIEW.md` on the integrated tree is 105 lines and covers the whole loop in order:

| The owner needs to | The guide says |
|---|---|
| clone | `git clone`, or an unpacked ZIP, and what to install (Docker Desktop only) |
| start Docker Desktop | how to tell the engine is running, and that the WSL 2 engine in Linux-container mode is what is expected |
| run one command | `powershell -ExecutionPolicy Bypass -File .\scripts\windows\Start-DarooBank.ps1 -Demo` |
| open the site | <http://127.0.0.1:8000>, and that the first start takes several minutes |
| inspect the demo | a section on what the 36 fabricated products are, and that the banner marks them |
| read status or logs | `Status-DarooBank.ps1`, what each line means, including `Database text encoding:` |
| stop | `Stop-DarooBank.ps1`, and that the data stays in the volume |
| restart without losing data | "Your data", and why the start refuses to make a new `.env` while the volume exists |

The demo banner is part of the layout, the fabricated prices carry a demo label, and the demo records live
in a separate database (`daroobank_demo`), so the empty `daroobank_dev` database never receives them and
the script refuses to seed a database that is not a demo one. No real price or clinical content is
fabricated anywhere in the change.


### 5.1 The demo-only claim, checked in the files and in the browser

| Claim | Where it lives | What was verified |
|---|---|---|
| The banner is on the demo build | `templates/base.html:21`, shown when `demo_database` | the repository's browser harness asserts it on `/`, `/about/`, `/search/`, a product page, `/prices/` and `/staff/login/` — passed |
| The banner is absent elsewhere | `daroobank/settings.py:117`: `DEMO_DATABASE = is_demo_name(DATABASES['default']['NAME'])` | the empty-database run asserted "demo banner absent" at both widths — passed |
| The records say they are fabricated | `daroobank/demo_data.py`: names `فرآوردهٔ ساختگی NN`, makers `سازندهٔ ساختگی …`, forms `… نمایشی`, IRC `DEMO-NNNN` | read in the file and seen on the pages |
| No real source is cited | `SOURCE_URL = 'https://demo.example/fabricated'`; the price sample says `منبع: ندارد` | the only URL in the demo data is `demo.example` |
| The demo database is separate | `daroobank_demo` vs `daroobank_dev`; `seed()` refuses any name not ending in `_demo` | exercised: the non-demo database was refused, 0 rows added |
| Seeding needs two switches | `DEMO_DATA_ENABLED = DEBUG and DAROOBANK_DEMO_DATA == '1'` | the seed refused without `DAROOBANK_DEMO_DATA=1`; the suite covers it |

No price or clinical record in the demo data claims to be real: every value is labelled, and the banner says
in both languages that the records must not be used for consumption, purchase or pricing.

**Seen, not only asserted.** The final browser run wrote screenshots to `/tmp/ai06e-shots/final/`; the home
page at 1280 and 390 pixels shows the banner across the top with both sentences, a right-to-left layout that
does not break, the search box and the navigation in place, and no horizontal overflow at either width.


## 5.2 What the owner's scripts can and cannot do, read from their source

| Question | Answer, with the line that answers it |
|---|---|
| Can `Start-DarooBank.ps1` remove a volume? | **No.** The start, status and stop scripts contain no `compose down`, no `volume rm`, no `prune` and no `-v`. The only `down` in the repository's scripts is in the CI harnesses. |
| Does `Status-DarooBank.ps1` change anything? | **No.** It runs `docker compose ps --all`, one `psql` read for the encoding, and `docker compose logs`. Nothing writes. |
| Can a start overwrite the owner's `.env`? | **No.** It creates `.env` only when there is none, and refuses to make a new one while the volume exists. |
| Is `.env` ignored by Git? | **Yes** — `.gitignore:6` is `.env`, line 7 is `.env.*`. |
| Does the CI harness risk an owner's database? | It removes a volume, but **only after refusing to run when an `.env` exists**: `if [ -e .env ]; then … 'this check is for a throwaway checkout.'; exit 1; fi` (`scripts/windows/check_stack.sh:9`). An owner's stack always has an `.env`. See §8 for the one case that guard does not cover. |

## 6. The production image

Inspected here; **built and scanned in CI** on this integrated tree; not published and not deployed.

| Item | State |
|---|---|
| Base image | `Dockerfile.production:3` and `Dockerfile:2` both say `FROM python:3.11-slim` — **a tag, not a digest** |
| Non-root | yes: `useradd --system --uid 10001 …`, `USER 10001`; code stays root-owned so the server cannot rewrite it |
| Healthcheck | yes: `HEALTHCHECK … CMD ["python", "deploy/healthcheck.py"]` |
| Command | `gunicorn --config deploy/gunicorn.conf.py daroobank.wsgi:application`; migrations are a separate release step |
| Build | CI job `compose`, step **"Build and probe the production image"**: success |
| Python packages | CI step "Audit Python packages installed in both images": success; locally `pip-audit -r requirements.txt` and `-r requirements-production.txt`: no known vulnerabilities |
| System packages | CI step **"Scan the production image's system packages": success**, with the report below |
| Scanner | `deploy/scan_image.sh`, Grype pinned **by digest** (`anchore/grype@sha256:1f1dad75…`), reads a saved image tar, refuses an empty or distro-less report |

### 6.1 The system-package scan, as CI reported it on this tree

```
Image scan: debian 13.8, 234 findings: Critical 2, High 65, Low 13, Medium 99, Negligible 55
```

**The image is not clean.** The job is green because its gate fails only on a high or critical finding
that already has a fix; every Critical and High in this build is `not-fixed` or `wont-fix`. Two separate
builds on this tree (runs `52454856356` and `52460307013`) reported the identical line, so the numbers below
are reproducible for the tag as it resolved today:

| Severity | Example findings (package, state) |
|---|---|
| Critical ×2 | `CVE-2026-151128`, `CVE-2026-151129` — `perl-base 5.40.1-6+deb13u1`, both `not-fixed` |
| High | `openssl`/`libssl3t64 3.5.10-1~deb13u1`, `libsqlite3-0 3.46.1-7+deb13u2` (five CVEs), `libc6`/`libc-bin 2.41-12+deb13u6` (two), `util-linux`/`mount`/`login` (four, covering eight packages), `libacl1 2.3.2-2+b1` (two), `gcc-14-base`/`libstdc++6` (two), `ncurses` (one), `perl-base` (four) — all `wont-fix` |
| Remaining | 99 medium, 13 low, 55 negligible |

### 6.2 What that means, and what is still open

* **A clean `pip-audit` is not a clean image.** The Python packages have no known vulnerabilities; the
  Debian 13.8 base underneath carries 234 system findings, two of them Critical.
* **The findings are base-image debt, not application debt.** Every Critical and High is in a package the
  application installs nothing into — `perl-base`, `openssl`, `libc`, `util-linux`, `libsqlite3`,
  `ncurses`, `gcc-14-base` — and none of them has a fix published for this Debian release yet.
* **The base is unpinned, so the scan is a scan of today's tag.** `python:3.11-slim` resolved to Debian
  13.8 at 05:14Z on 2026-12-29. Nothing in the repository fixes that resolution, so a rebuild next week
  could carry different packages and different findings.
* **Digest pinning could not be done here** (below). It is the one open item in this section.

**Why the digest was not pinned in this environment.** `registry-1.docker.io` and `auth.docker.io` answer
nothing from this sandbox (curl status `000`), and there is no Docker engine, so the digest of
`python:3.11-slim` could not be resolved, pulled or tested. Pinning a digest that was neither resolved nor
built would look verified and be worse than leaving the tag. The exact three-command procedure for a
machine that can reach the registry is in the handoff, §7.

## 7. Deliverables

| Deliverable | Where it is |
|---|---|
| Patch, exact checksum | `ai06-patches/ai06c-utf8-and-env-fixes.diff`, `sha256 3b469389d1342c77e7de5b93b034c46956257e61e683b6c1c5d81e846f29f65f`, 14 files, **+294/−22** |
| Base candidate and its tree | `3752aaeb9ee1dd4773da3c25483ac48f66576eed`, tree `091e09b205f7be5e689eeaa5f842b79018f0c3f3`, 831 tracked |
| Final candidate tree | **`a2993b353f1a2a05f43c17ecfd617631e6c558ae`** — the base plus the patch, nothing else |
| Docker and Windows test matrix | §4, §4.1–§4.4, and §7.1 |
| `.env` handling tests | §3 and §4 — 49 checks: 48 agree with Compose, 1 refused by design |
| UTF-8 evidence | §2 and §4 — `UTF8` with `C.UTF-8 / C.UTF-8`, 32 bytes / 18 characters round-tripped, 36 of 36 found, refusal leaves 0 tables |
| Image scan report | §6.1 — debian 13.8, 234 findings, every Critical and High without a fix; base still unpinned |
| Owner instructions | `docs/LOCAL_REVIEW.md` on the integrated tree, mapped step by step in §5 |
| Worklog | `ai06e-worklog.md` — append-only, UTC, epoch and monotonic seconds |
| AI-00 handoff | `AI06E_AI00_HANDOFF.md` |

Report-only files live beside the application tree, not in it: `a2993b35…` contains no report, no
screenshot and no log — the only worklog-like file there is the candidate's own
`AI00_STAGE_A_WORKLOG.jsonl`, which came with it.

### 7.1 CI on the integrated tree

Run **`52454856356`** on `277658a`, which contains tree `a2993b35…`. The same three jobs are green on
every later run of this branch — `52459516793` (`5833b32`), `52460307013` (`bb1cd16`), `52461322601`
(`17b39cb`, the last commit whose source files are the final code state) and `52465033787` (`1182fae`) —
so the scripts and the stack are green on all five:

| Job | Result |
|---|---|
| `compose` | **success** — stack validated and started, production image built and probed, Python packages audited in both images, system packages scanned, volume survives a normal shutdown |
| `windows-scripts` | **success** — PowerShell 5.1 with a Docker stand-in, then the documented commands against real Linux containers |
| `local-review` | **success** — PowerShell 7 driving `check_stack.sh`'s 16 steps against the real stack, including the encoding refusal |
| `django` | **failure**, and only on this branch: population pins that the report files move |

**Why `django` is red here and green on the application tree.** This branch is the report head: it carries
this report, the handoff, the worklog and the patch artifacts, and several suites count the files and
documents in the tree. The failing tests are exactly those counts — GitHub shows the first ten, all in
`test_architecture_hosting_plan` and `test_backup_operating_service_plan`
(`test_the_five_empty_nodes_are_still_empty`, `test_the_document_totals_move_by_exactly_this_delivery`,
`test_the_neighbour_pins_this_delivery_moves_are_updated`, `test_the_document_counts_the_plan_quotes_are_reproducible`,
and so on). **None of them tests the change.** The measurement that settles it is §4: the same suite, on
the tree the patch actually produces, is `2227 tests, OK (skipped=10)`.

That is the same shape as the previous branch's run, which the mission asked to be re-run on the clean
candidate: the change and the scripts are green in CI, and the only red is the report head's own file
population. A branch that contains the application tree and nothing else — which is what `a2993b35…` is —
has no such failures.

### 7.2 The two runs side by side — measured, not asserted

| | Integrated application tree `a2993b35…` | This branch (application tree + reports) |
|---|---|---|
| Current directory | `/tmp/ai06e`, a worktree at `3752aaeb` with only the patch applied | `/home/user/daroobank.com` at `277658a` |
| Tests run | 2227 | 2227 |
| Duration | 1199.487 s, and 1189.579 s on the second run | 1221.457 s |
| Result | **`OK (skipped=10)`** | `FAILED (failures=21, skipped=10)` |
| Failing tests | none | 21, all in the population families: `the_tracked_population_is_what_the_plan_says`, `the_document_totals_move_by_exactly_this_delivery`, `the_document_counts_the_plan_quotes_are_reproducible` (3), `the_paired_counts_are_reproducible` (3), `the_five_empty_nodes_are_still_empty`, `the_tree_still_contains_no_pooler`, `the_named_role_exists_only_in_a_document`, `the_envelope_key_is_made_and_destroyed_by_the_test`, `the_pin_constants_are_read_from_their_owners`, and six more of the same kind |

Same tests, same code, one difference: 22 report files. That is the whole of the `django` job's red on this
branch, and it disappears on the tree AI-00 takes.

## 8. Known limitations

* **Windows 11 with Docker Desktop: NOT TESTED here.** No Windows host and no Docker engine in this
  sandbox. CI runs Windows PowerShell 5.1 and 7 against real Docker in WSL 2, which is not the owner's
  machine.
* **No container ran in this sandbox.** Compose, volumes, `docker compose exec` and the image build are
  CI-only. Everything asserted here about them is a static reading of the files plus the CI runs cited in
  §4.
* **The production image is not rebuilt, not pinned and not scanned** (§6).
* A database that is not UTF-8 is **reported, not migrated**; the copy-first procedure in the guide has not
  been run end to end, because it needs a volume that predates the change.
* **`check_stack.sh`'s guard checks `.env`, not the volume.** A developer who deletes `.env` but keeps the
  volume could run the harness against that volume, and its `finish()` trap runs `docker compose down -v`.
  Owners never run it — it is the CI harness, named only in the guide's "How this is tested" — and the
  guard stops the ordinary case. A one-line addition would close it: refuse when
  `docker volume ls -q --filter name=daroobank` is not empty. It is reported rather than changed, because
  changing it now would change the patch's checksum after it was verified.
* **This branch's `django` job is red** and the application tree's is not (§7.2). A reviewer who reads the
  branch's checks must read that table with it.

## 9. The mission's requirements, one by one

| Mission requirement | Where it is answered | State |
|---|---|---|
| §1 Apply the exact patch; verify SHA-256 and contents; preserve the existing four-file patch; do not merge the review branch | §1, §2.1, §2.2 | done — checksum matches, 14 files, nothing reapplied, nothing merged |
| §2 Explicit UTF-8: `POSTGRES_INITDB_ARGS`, actual `server_encoding` at the gate, refusal before any write, no silent recreation, safe recovery instructions | §2, §4 | done locally and in CI |
| §3 `.env` correctness: `export`, quotes, BOM, CRLF, case-sensitive names, duplicates refused, stale demo flag, invalid demo configuration | §3, §4 | 49 checks; 48 agree with Compose; the 49th is the refusal |
| §4 Windows and Docker tests: PS 5.1, PS 7, real Compose, real PostgreSQL, UTF-8 init, `SQL_ASCII` refusal, Persian round-trip, seed, seed twice, stop/restart, volume persistence, occupied port, missing Docker, interrupted start | §4, §4.1, §4.3, §4.4, §7.1 | all covered — locally where possible, in CI for the container and PowerShell side; the exact split is in the tables |
| §4 "Re-run on the clean application candidate; do not change pins until the exact final tree has been counted" | §4, §4.2, §7.2 | the suite on `a2993b35…` is green with the pins as they are |
| §5 Owner's local review: one documented process, eight steps, demo banner, fabricated labels, separate demo database, no real price or clinical content | §5, §5.1, §5.2 | done; the repository's own browser harness passes and the screenshots show the banner |
| §6 Production image: pin a tested base digest, rebuild, scan Python and OS packages, report every remaining finding, no publication | §6, §6.1, §6.2 | **partly** — the image is built and scanned in CI with 234 findings reported; **the base digest is not pinned** and that is stated as an open item |
| §7 Deliverables, and report-only files kept out of the application tree | §7, §7.1 | all listed; the integrated tree contains no report, log or screenshot |
| §8 ≥7,200 s of genuine active work, append-only log with UTC, epoch and monotonic seconds | `ai06e-worklog.md` | see the log's last row |
| §9 Boundaries: no `main`, no PR #36, no destructive cleanup of the owner's database, no deployment | §1, §5.2, §7.2 | observed; the one volume-removing script is CI-only and guarded, with its blind spot reported (§8) |

### 9.1 What remains open after this delivery

1. **The base image digest.** Three commands, in the handoff §7; nothing else in this delivery blocks on it.
2. **Windows 11 with Docker Desktop.** Needs a Windows 11 machine; the guide's own "How this is tested"
   already says it is not automated.
3. **`check_stack.sh`'s guard** could also check the volume, not only `.env` (§8).
4. **The image's 234 system findings** — base-image debt with no fix published; a rebuild after the base
   digest is pinned is the next honest step, and its numbers will differ.


---

## 10. Verdict

| Question | Answer |
|---|---|
| Is the change integrated into the final AI-02 + AI-01 + AI-05 candidate? | **Yes** — applied as a patch to `3752aaeb`; the resulting tree is `a2993b35…`; the four-file AI-06 work already in Stage-A was preserved, not reapplied |
| Does the integrated tree pass the whole suite? | **Yes** — `Ran 2227 tests in 1199.487s` and again `in 1189.579s`, both `OK (skipped=10)`, with no pin changed in this delivery |
| Is a new volume UTF-8 by request? | **Yes** — `--encoding=UTF8 --locale=C.UTF-8`; the cluster made that way reports `UTF8`, `C.UTF-8 / C.UTF-8` |
| Is a database with another encoding refused with a plain message? | **Yes** — the image gate exits 1 with the encoding named and both safe ways forward; the owner's script refuses the same way before the site starts; **0 tables** written |
| Can the owner follow one documented process? | **Yes** — §5 maps all eight steps to `docs/LOCAL_REVIEW.md`, and the repository's own browser harness passes against the demo database |
| Is the demo-only claim true? | **Yes** — the banner is on every page of the demo build and absent on the empty one; the seed refuses any database not named `*_demo`; no real price or clinical content is fabricated |
| Is the production image ready? | **No** — CI builds and scans it and reports **234 system findings (2 Critical, 65 High)**, none fixable in this Debian release, and the base is still the unpinned tag `python:3.11-slim`, so a rebuild can produce different numbers tomorrow |
| Is Windows 11 with Docker Desktop verified? | **No — NOT TESTED**; CI's Windows runners with Docker in WSL 2 are not the owner's machine |

Nothing was deployed, nothing was published, no volume was removed, `main` and PR #36 were not touched.

