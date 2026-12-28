# AI-00 — Local Review Handoff

## Exact candidate

- Branch: `arena/81b003b2-daroobank-com` (fixed session branch; no alternate branch was created).
- Reconstructed code commit: `5b97cb6295eff4b368895de184bf6e8700eaed8d`
- Reconstructed code tree: `c20a698835be047f7084a81c39b41f8979a2b8a2`
- Validated final tree: `see post-commit delivery identity`
- Session-branch commit/tree: post-commit `AI00_DELIVERY_IDENTITY.json`
- Verdict: **PENDING**

The earlier local-only `62f8e22…` candidate was not remotely reachable and is not the basis of
this handoff. The candidate was reconstructed from live refs in a fresh detached clone.

## Start, status, and stop (Windows local review)

Run from the candidate checkout with Docker and PowerShell available:

```powershell
pwsh -File scripts/windows/Start-DarooBank.ps1 -Demo
pwsh -File scripts/windows/Status-DarooBank.ps1
pwsh -File scripts/windows/Stop-DarooBank.ps1
```

The start script binds the review site to loopback and uses a separate `*_demo` database. With
the AI-06 patch, switching back to a normal database clears a stale demo flag instead of leaving
an ambiguous failed start. Do not run `scripts/windows/check_stack.sh` or `Test-RealStack.ps1`
outside a throwaway CI checkout: their cleanup paths contain `docker compose down -v` and volume
removal. Never run `docker compose down -v`, `docker volume rm`, or prune against review data.

## Demo isolation evidence

On the reconstructed candidate working tree, explicit PostgreSQL 16.2 assertions passed **41
checks** (`candidate-demo-check.json`): 36 fabricated products, an idempotent second seed, and 36
rows after two concurrent seeds (exit codes `0,0`). Counts for prices, price candidates, clinical
drafts, source claims, and users were zero in the demo database; normal-name and occupied demo
invocations were refused without writes. The debug-off invocation used a valid non-debug synthetic
key shape, reached the `may only be opened in debug` guard, and wrote zero rows. Disposable databases
were dropped after the assertions. The code candidate's local-review suite also passed **11 tests**.

## Verification and rollback

Use the commands in `AI00_STAGE_A_TEST_MATRIX.md` for the exact test matrix. Restore and encrypted
restore passed; populated rollback/reversibility passed. Rollback of catalog `0009`/`0010` drops
columns/tables and must only be performed on disposable databases with a verified backup.

Windows 11 + Docker Desktop remains **NOT TESTED**. The production image is not ready and was not
published or deployed. See `AI00_OWNER_DECISIONS_AND_EXCLUSIONS.md` for the single-writer
restriction and all excluded lanes.

The start checks the database's text encoding and stops with a plain sentence if it is not UTF-8;
docs/LOCAL_REVIEW.md, under "If the database was created with another encoding", says what to do.
