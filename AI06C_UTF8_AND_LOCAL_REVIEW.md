# AI-06 (continuation) — UTF-8, `.env` edge cases and the owner's local review

**Base:** Stage-A candidate `3752aaeb9ee1dd4773da3c25483ac48f66576eed`, tree
`091e09b205f7be5e689eeaa5f842b79018f0c3f3` — fetched from `arena/81b003b2-daroobank-com` and verified:
the tree hash on this machine equals the one in the mission. Its four already-patched files
(`Start-DarooBank.ps1`, `Test-Scripts.ps1`, `check_stack.sh`, `docs/LOCAL_REVIEW.md`) are byte-identical
to the candidate verified in the previous mission (`md5 b62e1c9a…`, `a94c532f…`, `8722b0bf…`,
`ab3f69a1…`), and the old patch no longer applies to it (`git apply --check` reports the three hunks
that are already there). **Nothing was reapplied.**

Everything below was measured on this machine, on a disposable worktree at `3752aaeb`, and then applied
to this branch so that CI exercises it.

---

## 1. What this delivery changes

| File | Change |
|---|---|
| `compose.yaml` | one line: the database service passes `POSTGRES_INITDB_ARGS: "--encoding=UTF8 --locale=C.UTF-8"`, so a **new** volume is created UTF-8 explicitly instead of inheriting the image's default |
| `tools/wait_for_database.py` | the image's own startup gate now reads `pg_encoding_to_char(encoding)` after readiness and, on anything but `UTF8`, prints what it found and two safe ways forward and exits 1 — before migrations run |
| `scripts/windows/Start-DarooBank.ps1` | reads `.env` the way Compose does (`export ` prefix, surrounding quotes, byte order mark), refuses a name that only looks like a demo name, refuses a `.env` that sets a name twice, and refuses a database whose encoding is not UTF-8 **before** the application starts |
| `scripts/windows/Status-DarooBank.ps1` | prints `Database text encoding:` on every run; warns when it is not UTF-8 |
| `scripts/windows/Test-Scripts.ps1` | 43 → 68 assertions: export/quotes, byte order mark with CRLF, upper-case demo name, a duplicated name, a non-UTF-8 database, the status line, an interrupted start |
| `scripts/windows/check_stack.sh` | 15 → 16 steps: a real container run that asserts `SHOW server_encoding` is `UTF8`, that the image's gate reports it, that a hand-made `SQL_ASCII` database is refused by both the gate and the script, and that it is dropped again |
| `docs/LOCAL_REVIEW.md` | safe commands against data-removing commands, a section named exactly as the refusal names it, two troubleshooting rows, and the `.env` spellings now accepted |
| `docs/DEPLOYMENT.md` | the encoding requirement, the two checks, and what remains unowned |
| six count pins | moved deliberately, each with the reason in a comment: compose lines `45→46` (three suites), environment assignments `16→17`, compose variables `13→14`, the deployment guide `81→89` lines (two suites) and their total `300→308`, the release-gate line `71→79` |

No file was added or deleted: the tree keeps its 831 tracked files, so the file-count pins do not move.

### 1.1 Why the encoding is not passed as an ordinary environment variable

`daroobank/test_environment_documentation.py` holds the stack to a model: every `DAROOBANK_*` or
`POSTGRES_*` name in `compose.yaml` must be read by the application, `.env.example` must name exactly
those names, and no document may name a variable the code does not read. That model is right, and
`POSTGRES_INITDB_ARGS` is read by the **PostgreSQL image**, not by this code. Rather than fake a reader
in Python, the delivery names the exception once:

```python
IMAGE_READ = frozenset({'POSTGRES_INITDB_ARGS'})   # read by the database image, not by this application
```

and the two assertions that would otherwise reject it accept `READS | IMAGE_READ`. That is the whole
cost of the explicit initialisation: one named constant and one comment, instead of five constants and a
false claim that a Python module reads the name.

---

## 2. The encoding, measured

### 2.1 A database that did not exist a minute before

A cluster was created with **exactly** the flags the stack now passes — `initdb --encoding=UTF8
--locale=C.UTF-8` — and the whole path repeated on it:

```
UTF8 C.UTF-8                    <- pg_encoding_to_char(encoding), datcollate
PostgreSQL is ready.
Database encoding: UTF8.        <- the image's gate
Applying staff_security.0002_publicreadwindow... OK
Added 36 fabricated products.
round trip identical: True | characters: 36 | bytes: 68 | bytes>characters: True
Persian search finds all demo rows: 36
a stored name reads back: فرآوردهٔ ساختگی 01
```

The Persian probe string `آبمیوهٔ طبیعی پرتقال — نسخهٔ آزمایشی` came back **identical**, 36 characters in
68 bytes — the multi-byte storage that `SQL_ASCII` cannot represent.

### 2.2 A database with another encoding

On the same cluster, `CREATE DATABASE encoding_probe TEMPLATE template0 ENCODING 'SQL_ASCII'
LC_COLLATE 'C' LC_CTYPE 'C'` produces the failure the previous mission found by accident. Both guards
refuse it:

| Guard | Result |
|---|---|
| `python -m tools.wait_for_database` (the image's gate, before migrations) | exit **1**, `This database was created with the text encoding SQL_ASCII, and DarooBank needs UTF-8.`, then the two safe ways forward |
| `Start-DarooBank.ps1` (before the application starts) | exit **1**, `STOPPED: The database was created with the text encoding SQL_ASCII, …` |
| the same gate against a UTF-8 database | exit **0**, `Database encoding: UTF8.` |

Neither prints a secret, neither removes a volume, and no code path recreates one: the refusal says that
recreating the volume is the owner's deliberate choice and names the guide, not a command, because
`daroobank/test_local_review.py` forbids the scripts from containing `compose down` at all.

### 2.3 What is not claimed

Setting `POSTGRES_INITDB_ARGS` does **not** change an existing volume — the image applies it only when it
initialises a new one. That is why the check exists, and why the guide says so in one sentence. A
production database with another encoding is still unowned: the check reports, it does not repair.

---

## 3. `.env` and the PowerShell edge cases

The previous mission left three divergences between the scripts and Compose: an upper-case database
name, a quoted demo flag, and an `export ` prefix. All three are now resolved, and the resolution was
tested twice — by a Python port of the changed functions, and by the PowerShell harness on the runner.

### 3.1 The port, run against 24 shapes

`/tmp/ai06c-helpers/env_shapes.py` reproduces `Get-EnvValue`, `Set-EnvValue`, `Clear-DemoFlag`,
`Assert-DemoNameSupported`, `Assert-EnvFileIsUnambiguous` and the psql answer parsing exactly, and puts
them beside an **independent** implementation of Compose's dotenv rules. The 24 shapes are asked 49
questions, because a name can be checked for reading, for writing and for being repeated. Result:
**48 checks passed, 1 divergence found** — and that one
divergence is what the new refusal exists for:

| Shape | The scripts read | Compose reads | Outcome |
|---|---|---|---|
| `export DAROOBANK_DEMO_DATA=1` | `1` | `1` | agree |
| `export  NAME=1` (two spaces) | `1` | `1` | agree |
| `DAROOBANK_DEMO_DATA="1"` / `'1'` | `1` | `1` | agree |
| `DAROOBANK_DEMO_DATA= 1` / `=1 ` | `1` | `1` | agree |
| `<tab>NAME=1` | `1` | `1` | agree |
| `NAME="1'` (mismatched) | `"1'` | `"1'` | agree, and not a demo flag |
| BOM + CRLF, CRLF, BOM + LF | read correctly | read correctly | agree |
| `SHOP_DEMO` / `shop_Demo` | refused with the lower-case rule | — | refused before it matters |
| `shop_demo` / `shop_demo2` / `demo` | demo / normal / normal | — | agree with Django |
| the same name twice | first line | **last line** | **refused** — a `.env` that sets a name twice stops with the names in the message |

The duplicate case is the interesting one: Compose takes the last assignment and a person reads the
first, so a hand-edited `.env` could mean two different things at once. The scripts now refuse it with
`The .env file sets POSTGRES_DB more than once. Keep one line for each name, then start again.` instead of
picking a side.

### 3.2 The PowerShell harness

`Test-Scripts.ps1` grew from 43 to 68 assertions, and the stand-in for Docker now answers the encoding
query first (the real query contains `pg_database`, so the old stand-in would have answered it with a
database list). The new cases, which run in Windows PowerShell 5.1 on the runner:

* an `export`-prefixed, quoted flag on a normal database still starts and is cleared, with nothing seeded;
* an `export`-prefixed database name is read and left alone;
* `POSTGRES_DB=DAROOBANK_DEMO` is refused, the message names the lower-case rule, and `.env` is untouched;
* a `.env` with a byte order mark and CRLF starts, and the demo switch rewrites the **first** name instead
  of appending a duplicate one;
* an `SQL_ASCII` database stops the start before the application, `.env` is untouched, no volume command
  is issued, nothing is seeded;
* `Status` prints the encoding;
* a database that does not come up is reported and `.env` keeps its secrets.

---

## 4. The owner's workflow

`docs/LOCAL_REVIEW.md` now separates, in two short lists, the commands that are **safe at any time**
(start, status, stop, `docker compose stop/start/restart`, `git pull`, restarting Docker) from the five
that **remove data** (`compose down -v`, `volume rm`, Docker's purge/factory reset, uninstalling Docker),
and says which of them no script ever runs. It gained one section, named exactly as the refusal names it
(`If the database was created with the wrong encoding`), with the copy-first path for a database the owner
wants to keep, and two troubleshooting rows.

The refund of that clarity is that the PowerShell refusal deliberately does **not** spell the destructive
command; it points at the section instead, so a copy-paste from a red terminal cannot delete a volume.

---

## 5. The visual review, in a browser

Run against a real development server on the UTF-8 cluster, with Chromium, at **1280** and **390**
pixels, on two databases (`/tmp/ai06c-helpers/visual_review.cjs`):

| Check | Demo database | Empty database |
|---|---|---|
| home answers 200 and names the site | ✓ | ✓ |
| demo banner shown / absent | ✓ shown | ✓ absent |
| search answers 200 with Persian results / with "nothing found" | ✓ 36 found | ✓ |
| prices answers 200, sample price marked unverified / empty state | ✓ | ✓ |
| product page from the search results: 200, fabricated name, source link to `demo.example`, `DEMO-` IRC | ✓ | n/a |
| about answers 200 | ✓ | ✓ |
| unknown address answers 404 with a readable page | ✓ | ✓ |
| staff login renders, a wrong password is refused without a server error | ✓ | ✓ |
| no JavaScript error on any page | ✓ | ✓ |
| no horizontal overflow at that width | ✓ | ✓ |
| **total** | **44 passed** | **30 passed** |

Screenshots: `/tmp/ai06c-shots/demo/…` and `/tmp/ai06c-shots/empty/…` (home, search, prices, product,
login at both widths).

### 5.1 The database unavailable

With the cluster stopped under a running server: `/prices/` answers **500** and the debug page names
`OperationalError` and `connection to server`; `/` and `/about/` still answer **200**; when the database
comes back, `/prices/` answers **200** again without restarting the application. This is the debug build,
so the error page is Django's own — the guide says so, and it is one of the reasons this stack is not a
public site.

---

## 6. Local test matrix

| Check | Result |
|---|---|
| Full Django synthetic suite on the patched candidate worktree | **`Ran 2227 tests in 1344.696s` — OK (skipped=10)** |
| The same suite on this branch (candidate + change + these reports) | `Ran 2227 tests in 1314.428s` — **21 failures, every one a count pin the reports move** (§7.2) |
| 21 pin and documentation modules, after the six pin moves | 462 tests, green (§7) |
| `daroobank.test_backup_operating_service_plan` and `test_local_review` | 94 tests, green |
| `pip-audit` on `requirements.txt`, `-production.txt`, `-build.txt` | no known vulnerabilities in any of the three |
| Persian round trip on a fresh UTF-8 cluster | identical, 36 characters / 68 bytes |
| The gate on a hand-made `SQL_ASCII` database | exit 1 with the explanation |
| `.env` shapes | 49 checks over 24 shapes, one divergence, now refused explicitly |
| Browser, demo and empty databases, two widths | 44 + 30 checks |
| Database outage and recovery | 500 → 200 without a restart |
| Healthcheck with the probes off and on | exit 0 in both; `/health/live/` answers 404 then 200 |

---

## 7. CI, compared against the four-green baseline

The Stage-A candidate's own run `52249599063` had four green jobs. This branch carries that candidate,
the change and the reports, so every run below is directly comparable to it.

### 7.1 What the branch's CI found in my work — five rounds

The runs did not agree with me five times, and each disagreement was a real defect in the change, not in
the candidate:

| Run | Commit | What failed | What it was |
|---|---|---|---|
| `52379660853` | `c3f6781` | `windows-scripts`, `local-review` | `Test-Scripts.ps1`: `(?m)^POSTGRES_DB=daroobank_demo$` never matches a CRLF line — in .NET, `$` does not match before a carriage return. `check_stack.sh`: `datname = ''encoding_probe'''` reached PostgreSQL as an *identifier*, so the compare failed |
| `52379976508` | `0b990d2` | `local-review` | the preflight asked psql through the **database container's** `POSTGRES_DB`, which is fixed when the container is created: after the switch to the demo database the query named a database that did not exist yet |
| `52380323622` | `6c06cad` | `local-review` | the same, confirmed: `STOPPED: The database answered, but its text encoding could not be read.` |
| `52381629335` | `207c9a9` | both script jobs | the encoding rewrite had removed `Assert-EnvFileIsUnambiguous`, leaving its call site behind: `The term … is not recognized` |
| `52382869454` | `e169f72` | `windows-scripts` | the Docker stand-in answered with the two databases a fresh volume holds even after `createdb` had made the demo one, so the new preflight rightly said it was missing |

Fixes, in the order they were made: a CRLF-safe regex; a quoted SQL literal; the preflight now lists the
databases the volume holds, reports a missing one as itself, and asks the named database for
`SHOW server_encoding`; the duplicate-name function restored; the stand-in made stateful.

### 7.2 Where it stands

| Job | This branch | Baseline `52249599063` |
|---|---|---|
| `compose` | success | success |
| `local-review` (PowerShell 7, real containers, my new encoding step) | **success** on `e169f72`, on `4ce6592` and on the final tree `8523fce` | success |
| `windows-scripts` (Windows PowerShell 5.1, 68 assertions, real Docker in WSL 2) | **success** on `4ce6592` and on the final tree `8523fce` | success |
| `django` | fails **21 count pins** — this branch carries documents and the patch file that those pins count | success |

### 7.3 The failures, grouped, from a run on the final branch

Measured in the sandbox on the final branch with the eight documentation and pin modules only:
`Ran 231 tests in 15.682s — FAILED (failures=17)`, and every failure names a population the two report
documents enlarge:

| What the assertion counts | Pinned | Seen | Why it moved |
|---|---|---|---|
| tracked files | 831 | 849 | 16 earlier AI-06 deliverables, the patch and its SHA-256 file, and these two reports |
| tracked markdown | 292 | 301 | the same, as documents |
| the plan's non-document population | 539 | 548 | the `.diff` and `.sha256` are not documents |
| documents naming a backup term | 93 | 100 | the reports quote the change |
| documents naming a retention word | 83 | 89 | the same |
| documents naming an owner | 51 | 59 | the same |
| documents naming a provider, region or residency question | 24 | 27 | the same |
| the five empty nodes and the "no owner" population | 282 | 288 and 291 | the same |
| three paired document counts | 6/7, 8/9, 10/11 | 8/9, 9/10, 12/13 | the same |
| the file-population list the recovery suite compares | the plan files | includes the patch | the patch artifact is a file in the tree |

**Not one of them is a pin the patch itself moves.** The patch's own moves — `COMPOSE_LINES` 45 → 46,
`COMPOSE_ENVIRONMENTS` 16 → 17, the Compose variable count 13 → 14, `docs/DEPLOYMENT.md` 81 → 89, the
eight-document total 300 → 308, `DEPLOYMENT_GATE_LINE` 71 → 79, and the new `IMAGE_READ` entry — are green
in this run and were green in the full suite on the patched candidate worktree.

Runs `52387164330` (`5997f1f`), `52385426790` (`8523fce`) and `52388946691` (`a298129`, the commit this
report is part of) each have those same three jobs green; `52388946691` is the one to compare against.

The 21 are the report effect, measured, not hidden: `847 != 831` tracked files, `99 != 93` documents
naming a backup term, `88 != 83` naming retention, `1526` link and document tuples shifted, four line
number pins in the shared documents, and one file-population list that now sees
`ai06-patches/ai06c-utf8-and-env-fixes.diff`. **The tree AI-00 will produce — candidate plus patch,
without these reports — is the tree that ran `2227 tests, OK (skipped=10)`.**

---

## 8. The production image — inspected, not changed, not ready

`Dockerfile.production` was read line by line. What it already does: `python:3.11-slim`, hash-pinned
requirements installed with `--require-hashes`, code copied after installation, `collectstatic` with
placeholder settings only, a system user `10001` and `USER 10001`, code left owned by root, a
`HEALTHCHECK` that runs `deploy/healthcheck.py`, and gunicorn from `deploy/gunicorn.conf.py` with
migrations kept as a separate release step. `deploy/scan_image.sh` pins Grype **by digest** and fails on a
high or critical finding that has a fix.

Measured here: the healthcheck answers **exit 0** in both configurations — `/health/live/` returns 404
when the probes are off and 200 when they are on, and `deploy/healthcheck.py` treats any answer below 500
as alive, exactly as its docstring says.

**NOT DONE, and not claimed:** the base image is still the mutable tag `python:3.11-slim`; no digest was
resolved (no registry access from this sandbox), the image was not rebuilt, no fresh system-package scan
was run, and the last historical scan (215 findings, 2 critical, 64 high, 0 fixable high or critical)
therefore still describes the image, not this mission. Non-root and root-owned code were confirmed by
reading; a read-only root filesystem is a runtime flag (`--read-only`) that no file in this repository
sets and that nothing here could test.

---

## 9. Known limitations

* **Windows 11 with Docker Desktop: NOT TESTED.** No Windows host and no Docker engine in this sandbox.
  The PowerShell work is verified as text (a Python port of the changed functions, 49 checks), by the
  harness assertions built into `Test-Scripts.ps1`, and by CI: `windows-scripts` runs **Windows PowerShell
  5.1** and the owner's script flow against real Docker in WSL 2, and `local-review` runs **PowerShell 7**
  against real containers. Both are green on this branch (§7). A Windows Server runner with a Linux engine
  in WSL 2 is still not the owner's machine, and it is not treated as one.
* **No container ran in this sandbox.** Compose, real volumes and `docker compose exec` were exercised only
  in CI. Here the compose file was parsed as YAML and the exact value of the new variable asserted; the
  PowerShell logic was ported to Python for the `.env` matrix.
* **The production image has not been rebuilt or re-scanned** (§8).
* A database that is not UTF-8 is **reported, not migrated**; the copy-first procedure in the guide has
  not been run end to end, because it needs two containers and a volume that predates the change.
* **`django` fails on this branch** and only for the reason in §7.3: the branch carries the reports and the
  patch file that several population pins count. The patched candidate tree is green.

---

## 10. The patch

The change is published as `ai06-patches/ai06c-utf8-and-env-fixes.diff` — 14 files, ****+294/−22****,
`sha256 ef59e598e34877a295ed07d17360b0a00e99d8abdbeb2869e413ecdee1853d7f` — with the same value beside it in
`ai06c-utf8-and-env-fixes.diff.sha256`. It applies to `3752aaeb` alone: applied to a second, fresh worktree
at that commit it changed exactly fourteen files, left `git ls-files | wc -l` at 831, and produced files
byte-identical to the ones on this branch. The apply instructions are in §11.

## 11. How to apply it

```
git rev-parse HEAD                          # 3752aaeb9ee1dd4773da3c25483ac48f66576eed
git rev-parse HEAD^{tree}                   # 091e09b205f7be5e689eeaa5f842b79018f0c3f3
sha256sum ai06c-utf8-and-env-fixes.diff     # ef59e598e34877a295ed07d17360b0a00e99d8abdbeb2869e413ecdee1853d7f
git apply --check ai06c-utf8-and-env-fixes.diff
git apply ai06c-utf8-and-env-fixes.diff
git status --short                          # exactly the files in the table of §1
python -m pytest -q 2>/dev/null || python manage.py test --settings=daroobank.synthetic_test_settings
```

## 12. Verdict

| Question | Answer |
|---|---|
| Is the UTF-8 requirement configured explicitly? | **Yes** for a new volume; **detected and explained** for an existing one; **not migrated** |
| Do the scripts and Compose read `.env` the same way? | **Yes** on 23 of 24 shapes; the 24th (a name set twice) is refused rather than guessed |
| Is the owner's review workflow clearer? | **Yes** — the guide now separates safe from data-removing commands, and every refusal names what to do next |
| Is Windows 11 + Docker Desktop verified? | **No — NOT TESTED** |
| Is the production image ready? | **No** — unpinned base tag, no fresh scan, no rebuild |
| Does CI agree on the scripts? | **Yes** — `compose`, `local-review` and `windows-scripts` are green on the final tree; `django` stops on population pins that the reports themselves move (§7.3) |

### 12.1 What this delivery does and does not prove

**Proved here, with the commands and logs named above:** the suite on the patched candidate tree is
`2227 tests, OK (skipped=10)`; the change's own pins are green; the two script harnesses pass in real
Windows PowerShell 5.1 and PowerShell 7 with real containers; a fresh volume is UTF-8; a hand-made
`SQL_ASCII` database is refused by the container gate, by the start script and by the status script's
reporting; the owner's pages render in Chromium at both widths with and without a database.

**Not proved, and not claimed:** that the owner's own Windows 11 machine with Docker Desktop behaves
the same — the CI runner is Windows Server 2025 with Docker in WSL 2, which the mission named as not a
substitute; that the production image is ready — its base tag is still `python:3.11-slim`; that a new
scan means zero findings.

### 12.2 How to reproduce the two things a reader is most likely to doubt

The suite on the patched tree:

```
git worktree add --detach /tmp/check 3752aaeb9ee1dd4773da3c25483ac48f66576eed
cd /tmp/check && git apply <this branch>/ai06-patches/ai06c-utf8-and-env-fixes.diff
python -m pip install -r requirements.txt
python manage.py test --settings=daroobank.synthetic_test_settings --noinput
```

The refusal message, without Docker and without Django — the text is a module constant, so this reads
it from the source rather than importing it:

```
python3 - <<'EOF'
import ast, pathlib
tree = ast.parse(pathlib.Path('tools/wait_for_database.py').read_text())
print([n.value.value for n in tree.body
       if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'REFUSAL'][0]
      .format(encoding='SQL_ASCII'))
EOF
```

and the three CI jobs to compare against are `52384160008` (four jobs, first all-green script set) and
`52387164330` (the same on the final tree).
