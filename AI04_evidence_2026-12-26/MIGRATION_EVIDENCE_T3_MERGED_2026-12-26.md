# Migration evidence: merged tree T3 (integration 504e72ee + PR #38 c956d569 resolved)

Scope: a disposable merged tree, not a branch, PR, or main. Patch v3 applied on top for the SSRF
checks (migration-neutral: it touches only `sources/intelligence/fetch.py` and its test file).

Database: PostgreSQL 16.2 via pgserver, database `dbm` (lower-case; an unquoted `dbM` is folded to `dbm`,
which caused a first-attempt "database does not exist" error that was corrected and not counted as a result).

| Step | Command | Result |
|---|---|---|
| Model drift | `manage.py makemigrations --check --dry-run` | rc=0, "No changes detected" |
| Forward | `manage.py migrate` (empty DB) | rc=0 |
| Reverse | `manage.py migrate sources 0001` | rc=0, `sources.0002_source_intelligence` unapplied |
| Re-forward | `manage.py migrate` | rc=0 |
| Applied count | `showmigrations` after re-forward | 37 applied, 0 unapplied |

Schema effect (public base tables): 48 after forward; 40 after `sources 0001`; 48 after re-forward.
Tables removed by reversing `sources.0002` (the 8 Source Intelligence tables):
`sources_externalrecord`, `sources_monitoredsource`, `sources_sourceauthorization`, `sources_sourcecheck`,
`sources_sourcecheckrow`, `sources_sourcefinding`, `sources_sourcefindingreview`, `sources_sourceregistrychange`.
Note: reverse-then-forward restores the schema but NOT data. Rolling back `sources.0002` destroys any
intelligence rows, so it is not a safe rollback once data exists.

Not claimed: production migration safety, data-preserving rollback, or a sign-off on the 21-vs-20 project-migration
count conflict (see the resolution report; the count is still PROVISIONAL).
