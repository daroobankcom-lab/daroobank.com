# AI-00 — Stage-A Security and Migration Gates

## Dependency and runtime gates

| Gate | Result |
|---|---|
| Python / Django | Python 3.11.2 / Django 5.2.20 |
| Hash-locked install | passed with `--require-hashes` |
| `pip check` | passed |
| `tools.verify_runtime_lock` | passed |
| `pip-audit --strict -r requirements.txt` | passed; no known vulnerabilities |
| `manage.py check` | passed on reconstructed candidate working tree; final-tree check retained in final evidence |
| `makemigrations --check --dry-run` | passed on reconstructed candidate working tree; final-tree check retained in final evidence |

PR #34's complete 10-file change is present. The `requirements.txt` blob is
`c1efa2e201b94a0111cef1dc3d456424a2ad2d4b`, identical to PR #34's canonical blob.

## Migration and schema gates

- Fresh disposable database: 36 migrations applied; schema inspection `no_selected_issues`.
- Schema: 40 tables, 376 columns, 67 foreign keys, 63 unique keys, 43 CHECK constraints,
  75 field indexes, 7 named indexes.
- Graph: 36 nodes, one leaf per app, no missing dependencies, cycles, or conflicts.
- Catalog: `0009_manual_entry` → `0010_identitypackage_irc_normalized`; migration blobs
  `d3c58cb535c4aa3d61f0a2d09665c23122f8a016` and
  `29a0f65cb43cb3c52d23450798765495bfacae1e` are unchanged from AI-01/PR #35.
- Populated rollback/reversibility: Ran 18 tests in 68.392s — OK (skipped=0).
- Restore: Ran 6 tests in 21.943s — OK (skipped=0); encrypted restore/guard: Ran 11 tests in 11.277s — OK (skipped=0).

Rollback of `0009`/`0010` drops schema and data; use disposable databases and a verified backup.

## Security residuals

#37 Clinical, #38 Source Intelligence, and #39 Pricing are excluded. The clinical F-1/Q09 and
14 owner decisions remain open; Source Intelligence's multicast/NAT64 patch is unpublished; AI-05
Pricing's five decisions and Patch 5 full tree remain unresolved. No production staff route,
real data, deployment, or production image publication is part of this candidate.

AI-06's quoted production scan remains 215 findings (2 Critical, 64 High, 81 Medium, 13 Low,
55 Negligible), with 23 High/Critical without a fix. No fresh scan was possible without Docker
or registry access; the production image is not ready.
