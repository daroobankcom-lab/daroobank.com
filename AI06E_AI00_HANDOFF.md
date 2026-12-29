# AI-00 handoff — the integrated Stage-A candidate with the UTF-8 and `.env` change

**From:** AI-06 continuation, branch `arena/4155a4b9-daroobank-com`
**To:** AI-00
**Base candidate:** `3752aaeb9ee1dd4773da3c25483ac48f66576eed`, tree
`091e09b205f7be5e689eeaa5f842b79018f0c3f3`, 831 tracked files — the final AI-02 + AI-01 + AI-05
integration, which already contains the four-file AI-06 script patch.
**Patch:** `ai06-patches/ai06c-utf8-and-env-fixes.diff`, 14 files, +263/−21,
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

* full synthetic suite: see report §4 — `Ran 2227 tests`, and the outcome is quoted there verbatim;
* the pin and documentation modules, including the moves above;
* `.env` shapes: 49 checks against an independent implementation of Compose's rules, 48 agree, 1 refused
  by design;
* Persian round-trip and the `SQL_ASCII` refusal on a real PostgreSQL cluster created with exactly the new
  flags; a seed run twice leaves the same number of records;
* the owner's pages in a real Chromium at 390 and 1280 pixels, on the demo database and on an empty one;
* `pip-audit` on `requirements.txt` and `requirements-production.txt`: no known vulnerabilities.

## 6. What was not run, and must not be claimed

* **Windows 11 with Docker Desktop** — no Windows host here. CI runs Windows PowerShell 5.1 and 7 against
  real Docker in WSL 2; the owner's machine is still untested.
* **Containers and the image build** — no Docker engine in this sandbox. See report §6.
* **The base image digest is not pinned.** `registry-1.docker.io` is unreachable from here, so no digest
  could be resolved, pulled or tested. The tag `python:3.11-slim` remains, and with it the finding that the
  image is not reproducible.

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
