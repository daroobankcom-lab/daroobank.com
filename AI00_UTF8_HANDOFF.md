# AI-00 handoff — the UTF-8 and `.env` change for the Stage-A candidate

**From:** AI-06 continuation, branch `arena/4155a4b9-daroobank-com`
**To:** AI-00
**Base:** `3752aaeb9ee1dd4773da3c25483ac48f66576eed` (tree `091e09b205f7be5e689eeaa5f842b79018f0c3f3`)
**Patch:** `ai06-patches/ai06c-utf8-and-env-fixes.diff`, 14 files, **+294/−22**,
`sha256 3b469389d1342c77e7de5b93b034c46956257e61e683b6c1c5d81e846f29f65f`

## Two lines for AI-00's copy of the owner's handoff

`AI00_LOCAL_REVIEW_HANDOFF.md` gains one pointer, so a reviewer who reads the owner's handoff first
learns that the encoding is checked:

```
The start checks the database's text encoding and stops with a plain sentence if it is not UTF-8;
docs/LOCAL_REVIEW.md, under "If the database was created with the wrong encoding", says what to do.
```

The patch does not contain that file: it carries no change to the handoff AI-00 owns.

## What to do, in this order

```
git rev-parse HEAD                    # must print 3752aaeb9ee1dd4773da3c25483ac48f66576eed
git rev-parse HEAD^{tree}             # must print 091e09b205f7be5e689eeaa5f842b79018f0c3f3
sha256sum ai06c-utf8-and-env-fixes.diff
git apply --check ai06c-utf8-and-env-fixes.diff
git apply ai06c-utf8-and-env-fixes.diff
git status --short                    # the fourteen files named in the report, nothing else
```

If any of the first three disagree, stop: the patch was verified against exactly that commit and tree.

## What it does

1. **UTF-8 is asked for, not assumed.** `compose.yaml` gives the database service
   `POSTGRES_INITDB_ARGS: "--encoding=UTF8 --locale=C.UTF-8"`, which the image applies when it creates a
   **new** volume. An existing volume keeps its encoding; the line does not migrate anything.
2. **A database with another encoding is refused, not silently used.** `tools/wait_for_database.py` is
   already the image's own gate (the `Dockerfile` runs it before migrations). It now reads
   `pg_encoding_to_char(encoding)` and, on anything but `UTF8`, prints the encoding it found and two safe
   ways forward, then exits 1. `Start-DarooBank.ps1` runs the same query through `compose exec` before the
   application starts, so the owner reads the message before anything is written. `Status-DarooBank.ps1`
   prints `Database text encoding:` on every run.
3. **`.env` is read the way Compose reads it**: `export ` prefixes, surrounding single or double quotes, a
   byte order mark and CRLF are all handled. A name that only *looks* like a demo name
   (`SHOP_DEMO`) is refused with the lower-case rule in the message, and a file that sets a name twice is
   refused instead of guessed — Compose would take the last line while a person reads the first.
4. **The guide gained** a safe-commands list, a section named exactly as the refusal names it, two
   troubleshooting rows, and the note that the scripts now accept the spellings above.

## What moved in the pins, and why

| Constant | Before → after | Reason |
|---|---|---|
| `COMPOSE_LINES` (three suites) | 45 → 46 | the one line that asks for UTF-8 |
| `COMPOSE_ENVIRONMENTS` | 16 → 17 | the database service sets one more name |
| `LOCK_FACTS['compose variables']` | 13 → 14 | the same |
| `ARCHITECTURE_DOCUMENT_LINES['docs/DEPLOYMENT.md']`, `DEPLOYMENT_LINES` | 81 → 89 | the new "Database text encoding" section |
| the total of the eight architecture documents | 300 → 308 | the same eight lines |
| `DEPLOYMENT_GATE_LINE` | 71 → 79 | the release gates moved down by those lines |
| `IMAGE_READ` (new, one line) | — | `POSTGRES_INITDB_ARGS` is read by the database image, not by this application; the environment-documentation suite accepts it by that name instead of pretending a Python module reads it |

Every moved constant carries a comment saying why. No file was added or removed, so the file-count pins
do not move.

## Verification that was run here

* full synthetic suite on the patched candidate worktree: `Ran 2227 tests in 1344.696s`, `OK (skipped=10)`;
* the 21 pin and documentation modules: green after the moves;
* a cluster created with exactly the new flags: Persian text round-trips byte for byte (36 characters,
  68 bytes), 36 demo rows seeded, the Persian search finds all of them;
* a hand-made `SQL_ASCII` database: the gate and the script both refuse it, exit 1, nothing written;
* the owner's pages in Chromium at 1280 and 390 pixels: 44 checks on the demo database, 30 on an empty
  one, database outage answered with 500 and healed to 200 without a restart;
* `.env` shapes: 49 checks against an independent implementation of Compose's rules.

## What was not run here, and must not be claimed

* **Windows 11 with Docker Desktop** — no Windows host. The PowerShell assertions run in CI (Windows
  PowerShell 5.1 and PowerShell 7); the owner's own machine is still untested.
* **Containers on this machine** — no Docker engine in the sandbox where the change was written. The real
  stack did run in CI on `4ce6592`: `compose`, `local-review` (PowerShell 7, real containers, the new
  encoding step) and `windows-scripts` (Windows PowerShell 5.1, 68 assertions, real Docker in WSL 2) all
  succeeded in run `52384160008`.
* **The `django` job on that run** fails 21 count pins **because this branch carries the reports and the
  patch file those pins count**. The tree this patch produces — measured in a worktree at `3752aaeb` with
  only the patch applied — ran `2227 tests, OK (skipped=10)`. See report §7.2.
* **The production image** — not rebuilt, base tag not pinned by digest, no fresh scan.
