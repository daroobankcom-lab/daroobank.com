# AI-00 handoff — the integrated Stage-A candidate with the UTF-8 and `.env` change

**From:** AI-06 continuation, branch `arena/4155a4b9-daroobank-com`
**To:** AI-00
**Base candidate:** `3752aaeb9ee1dd4773da3c25483ac48f66576eed`, tree
`091e09b205f7be5e689eeaa5f842b79018f0c3f3`, 831 tracked files — the final AI-02 + AI-01 + AI-05
integration, which already contains the four-file AI-06 script patch.
**Patch:** `ai06-patches/ai06c-utf8-and-env-fixes.diff`, 14 files, **+294/−22**,
`sha256 3b469389d1342c77e7de5b93b034c46956257e61e683b6c1c5d81e846f29f65f`
**Integrated tree after applying it:** `a2993b353f1a2a05f43c17ecfd617631e6c558ae`

## 1. What to do, in this order

```
git rev-parse HEAD                    # 3752aaeb9ee1dd4773da3c25483ac48f66576eed
git rev-parse HEAD^{tree}             # 091e09b205f7be5e689eeaa5f842b79018f0c3f3
sha256sum ai06c-utf8-and-env-fixes.diff   # 3b469389d1342c77e7de5b93b034c46956257e61e683b6c1c5d81e846f29f65f
git apply --check ai06c-utf8-and-env-fixes.diff
git apply ai06c-utf8-and-env-fixes.diff
git status --short                    # exactly the fourteen files listed in section 3
git ls-files | wc -l                  # 831, unchanged: the patch adds and removes no file
```

If the first three disagree with the values above, stop: the patch was verified against exactly that
commit and that tree.

**Do not** reapply the older four-file patch (`4aec14bc…0eaea16`). Those four files are already in the
candidate at step 6 of `AI00_STAGE_A_MERGE_AND_CONFLICT_MANIFEST.csv`, and the new patch carries their
final form. Applying the old one would reject or double-apply.

## 2. What the patch does

1. **UTF-8 is asked for on a new volume** — `compose.yaml` passes
   `POSTGRES_INITDB_ARGS: "--encoding=UTF8 --locale=C.UTF-8"`. Not a migration; an existing volume keeps
   its encoding.
2. **The encoding that is actually there is read and enforced** — `tools/wait_for_database.py` (the image's
   gate, before migrations) prints `Database encoding: UTF8.` and exits 1 with a plain message and safe
   recovery instructions on anything else. `Start-DarooBank.ps1` refuses the same way before the site
   starts, and `Status-DarooBank.ps1` prints `Database text encoding:` every run.
3. **`.env` is read the way Compose reads it** — `export ` prefix, quotes, byte-order mark, CRLF; a name
   that only looks like a demo name is refused; a name set twice is refused instead of guessed.
4. **The guide gained** a safe-command list, the section `If the database was created with the wrong
   encoding`, two troubleshooting rows, and the `.env` spellings that now work.

## 3. The fourteen files

```
compose.yaml
docs/DEPLOYMENT.md
docs/LOCAL_REVIEW.md
daroobank/test_architecture_hosting_plan.py
daroobank/test_backup_operating_service_plan.py
daroobank/test_database_connection_plan.py
daroobank/test_environment_documentation.py
daroobank/test_monitoring_response_plan.py
daroobank/test_secret_rotation_plan.py
scripts/windows/Start-DarooBank.ps1
scripts/windows/Status-DarooBank.ps1
scripts/windows/Test-Scripts.ps1
scripts/windows/check_stack.sh
tools/wait_for_database.py
```

## 4. The pins the patch moves, and why

| Constant | Before → after | Reason |
|---|---|---|
| `COMPOSE_LINES` (three suites) | 45 → 46 | the one line that asks for UTF-8 |
| `COMPOSE_ENVIRONMENTS` | 16 → 17 | the database service sets one more name |
| `LOCK_FACTS['compose variables']` | 13 → 14 | the same |
| `ARCHITECTURE_DOCUMENT_LINES['docs/DEPLOYMENT.md']`, `DEPLOYMENT_LINES` | 81 → 89 | the new "Database text encoding" section |
| the total of the eight architecture documents | 300 → 308 | the same eight lines |
| `DEPLOYMENT_GATE_LINE` | 71 → 79 | the release gates moved down by those lines |
| `IMAGE_READ` (new, one line) | — | `POSTGRES_INITDB_ARGS` is read by the database image, not by this application; the environment-documentation suite accepts it by that name instead of pretending a Python module reads it |

Every moved constant carries a comment saying why. The counts were taken from the integrated tree
`a2993b35…`, not from a draft.

## 5. Verification that was run on the integrated tree

* **full synthetic suite: `Ran 2227 tests in 1199.487s`, `OK (skipped=10)`** — no pin was changed in this
  delivery, because the pins the patch moves were counted against this exact tree;
* the owner-facing documentation groups: `Ran 33 tests in 2.077s`, OK;
* `.env` shapes: 49 checks against an independent implementation of Compose's rules — 48 agree, 1 refused
  by design (a name set twice);
* a PostgreSQL cluster created with exactly the new flags: `UTF8`, collation and ctype `C.UTF-8 / C.UTF-8`;
  the first demo name is 32 bytes / 18 characters and reads back unchanged; `ILIKE` finds 36 of 36;
* the image's gate: exit 0 on a UTF-8 database, exit **1** on a `SQL_ASCII` one, leaving **0 tables**;
* seed run twice: 36 → 36 rows; a non-demo database refused; 36 rows after the cluster was stopped and
  started again;
* an interrupted start: `migrate` killed 2.5 s in, the next start applied everything with 0 left;
* the repository's own browser harness on the demo database: `Local review checks passed.`; the empty
  database: 30 of 30 checks at 390 and 1280 pixels;
* `pip-audit` on both requirement sets: no known vulnerabilities.

## 6. What was not run, and must not be claimed

* **Windows 11 with Docker Desktop** — no Windows host here. CI runs Windows PowerShell 5.1 and 7 against
  real Docker in WSL 2; the owner's machine is still untested.
* **Containers and the image build on this machine** — no Docker engine and no registry access. They did
  run in CI on this tree (run `52454856356`): the development stack started, the production image was built
  and probed, its Python packages were audited, its **system packages were scanned**, and a volume survived
  a normal shutdown.
* **The image is not clean.** The CI scan reported `debian 13.8, 234 findings: Critical 2, High 65,
  Low 13, Medium 99, Negligible 55`; every Critical and High is `not-fixed` or `wont-fix` in `perl-base`,
  `openssl`, `libc`, `util-linux`, `libsqlite3`, `ncurses` and `gcc-14-base`. A clean `pip-audit` says
  nothing about those.
* **The base image digest is not pinned** — `registry-1.docker.io` is unreachable from the environment this
  was written in, so no digest could be resolved, pulled or tested. See §7 of this handoff and §6 of the
  report.
* **`check_stack.sh` guards on `.env`, not on the volume.** It refuses to run when an `.env` exists, which
  covers any configured stack, but a developer who deletes `.env` and keeps the volume could still have it
  removed by that harness's own cleanup. It is CI-only; the report's §8 has the one-line guard that would
  close it, left undone so the verified checksum stays the verified checksum.

## 7. The digest pin, for a machine that can reach the registry

Run these where Docker and Docker Hub are reachable, and commit only what the third command prints:

```
docker pull python:3.11-slim
docker inspect --format '{{index .RepoDigests 0}}' python:3.11-slim
# python:3.11-slim@sha256:…
```

Then change `Dockerfile.production:3` and `Dockerfile:2` to that `python:3.11-slim@sha256:…` line, rebuild,
run `deploy/check_image.sh` and `deploy/scan_image.sh`, and record the scan output beside the digest. Both
Dockerfiles must be changed together or the two images stop agreeing, and the documentation suite counts
the lines of neither file, so no pin moves for that edit.
