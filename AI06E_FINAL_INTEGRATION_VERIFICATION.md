# AI-06 (continuation) — the UTF-8 and `.env` change inside the final Stage-A candidate

**Mission:** integrate the verified UTF-8 and environment-handling change into the final AI-02 + AI-01 +
AI-05 application candidate, and re-run the Docker, Windows and owner checks on that clean tree.

**Base candidate:** `3752aaeb9ee1dd4773da3c25483ac48f66576eed`, tree
`091e09b205f7be5e689eeaa5f842b79018f0c3f3`, 831 tracked files.

**Patch:** `ai06-patches/ai06c-utf8-and-env-fixes.diff`, 14 files, +263/−21,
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
it**: before touching anything, `git apply --check` of the new patch against a clean worktree at
`3752aaeb` reported that it applies (the new patch is a superset that includes those four files in their
already-patched form), and the four files on the candidate are byte-identical to the reviewed ones.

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
| Full synthetic suite | `manage.py test --settings=daroobank.synthetic_test_settings --noinput` | **`Ran 2227 tests in 1199.487s` — `OK (skipped=10)`** at 05:13:17Z |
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

### 4.1 What only CI can answer, and how that is being answered

The four script jobs need Docker and PowerShell, which this machine does not have. The branch carries the
integrated tree, so the CI run on it is the evidence for: Compose parsing and startup, the real PostgreSQL
volume and its UTF-8 initialisation, the `SQL_ASCII` refusal inside a real container, PowerShell 5.1 and
PowerShell 7 over the harness in `Test-Scripts.ps1` (68 assertions: occupied port, missing Docker,
interrupted start, byte-order mark, duplicates, upper-case demo name), and `check_stack.sh`'s 16 steps.
The run and its job-by-job result are quoted in §7.

**Pins.** No constant was changed in this delivery. The seven moves in §4.2 were counted on this exact
tree — `a2993b35…` — and the suite above passes with them, which is the check: if the counts had been
taken from a different tree, this suite would have failed.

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

## 6. The production image

Inspected, not published, not deployed — and, in this sandbox, not rebuilt and not scanned either.

| Item | State on the integrated tree |
|---|---|
| Base image | `Dockerfile.production:3` and `Dockerfile:2` both say `FROM python:3.11-slim` — **a tag, not a digest** |
| Non-root | yes: `useradd --system --uid 10001 …`, `USER 10001`; the code stays root-owned so the server cannot rewrite it |
| Healthcheck | yes: `HEALTHCHECK … CMD ["python", "deploy/healthcheck.py"]` |
| Command | `gunicorn --config deploy/gunicorn.conf.py daroobank.wsgi:application`; migrations are a separate release step |
| Python packages | `pip-audit -r requirements-production.txt` and `-r requirements.txt`: **no known vulnerabilities** (fresh run, 2026-12-29) |
| System packages | **not scanned** — the image was not built |
| Scanner | `deploy/scan_image.sh` pins Grype by digest (`anchore/grype@sha256:1f1dad75…`) and refuses a report with no distro name |

**Why the digest was not pinned here.** `registry-1.docker.io` and `auth.docker.io` are unreachable from
this sandbox (both answer nothing, not even a redirect), and there is no Docker engine, so the digest of
`python:3.11-slim` could not be resolved, pulled, or verified. Pinning a digest that was not resolved and
not tested would be worse than leaving the tag: it would look verified. The exact procedure for a machine
that can reach the registry is in §7 of the handoff, and the finding stands until then: **an unpinned base
tag is not a pinned, tested base image**, and a clean `pip-audit` says nothing about the operating system
packages inside that image.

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
