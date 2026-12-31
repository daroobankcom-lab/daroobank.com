# AI-07 official catalogue acquisition

Status: **implemented as a compliant, owner-export-only pipeline with synthetic fixtures**. No live official data has been collected. See [source status](AI07_SOURCE_STATUS.md) for the access position.

## Scope

Build the controlled pipeline for Iranian medicine presentations, their official prices and separately researched clinical drafts. The pipeline stages only. It does not approve prices, publish clinical content or merge product identities.

## Baseline

- Repository `daroobankcom-lab/daroobank.com`, base `ba774e87449e376fcf750c3feff8345403fa6edc`, tree `bfcd2f4887616ae720849a4448eb35e6bfd8493e` (matches `origin/main` and the session branch `arena/e6789020-daroobank-com` at the time of work).
- AI-00's accepted integration record was **not provided in this session**. The baseline above is the one named by the session branch note. Confirm with AI-00 before merge.
- Branch: the session is fixed to `arena/e6789020-daroobank-com`. The requested name `arena/ai07-official-catalog-content` cannot be used in this session.

## Layout

```
catalog/acquisition/
  source_status.py          registry of sources and access state
  adapters/
    base.py                 contract, errors, manifest
    blocked.py              NFI adapters: fail closed, no network
    owner_export.py         reads an owner-supplied CSV + manifest with an AI-04 reference
  normalization/
    text.py                 search keys only; original text is kept unchanged
    irc.py                  IRC comparison key; format is not verified
    price.py                exact Toman/Rial conversion; rejects rounding and separators
  matching/identity.py      exact rules; fuzzy suggestions only when there is no IRC
  validation/quality.py     explicit quality outcomes
  batching/
    checkpoint.py           atomic JSON checkpoint, manifest/revision guard
    pipeline.py             per-record processing, five-record batches, staging outputs
  clinical/evidence.py      reference and draft validation; cannot reach "approved"
  cli.py                    status / run / inspect (local files only)
  tests/                    86 unittest tests, synthetic fixtures only (no Django, no database)
```

## Separation of stages

1. **Discovery** — `OwnerExportAdapter` reads a file. The blocked NFI adapters refuse all retrieval.
2. **Product identity staging** — `process_record` validates and classifies each presentation. Output is `product_candidates.csv`, in the exact column order of `catalog.intake.FIELDS`.
3. **Price observation staging** — the same record's price fields are validated and converted. Output is `price_candidates.csv`, in the exact column order of `pricing.importer.FIELDS`. It is staged, never approved.
4. **Clinical research** — `clinical/evidence.py` validates structured drafts that a human has written with sourced references. No research engine is included.
5. **Clinical draft creation** — drafts are validated for citations, jurisdiction and audience. The maximum result is `CLINICAL_REVIEW_REQUIRED`.
6. **Human review and publication** — owned by AI-03 (clinical), AI-05 (prices) and the existing catalog review. This pipeline has no path to publication.

## Integration with existing services

The output CSVs are designed for the existing attested staff upload routes (`staff/products/import/` and `staff/prices/import/`). Those routes already record the uploader, rights attestation, receipts and per-row outcomes. The pipeline does not call `stage_products` or `stage_csv` directly and does not write to the database. A drift test pins the column headers to the source of `catalog/intake.py` and `pricing/importer.py`.

Not exercised: the upload routes themselves. They need PostgreSQL, which this environment lacks. The first live staging must be run by an authorised staff user in an environment with PostgreSQL.

## Operating limits

- Batch size is fixed at **5** presentations. The runner rejects any other value.
- Failed records are retried by the next run, not in a loop within the same run.
- A manifest or revision change refuses to resume the checkpoint. A declared-total mismatch stops before staging.
- Staging files and checkpoints live under `.cache/acquisition/`, which is already git-ignored. `.gitignore` is not edited.

## Repository guard pins (handoff to AI-00)

This delivery adds six documents and 20 non-test Python modules under `catalog/acquisition/`. Several repository guard suites pin exact counts of documents, links, modules or tree lines, so they are affected. Those pins belong to other lanes' guard files, so this branch **does not edit them**. AI-00 should recount and update them at integration.

Measured on this branch (`python -m unittest daroobank.test_document_links`, with the environment variables listed in the runbook):

| Guard | Pin | Base value | This branch |
|---|---|---|---|
| `test_document_links` | `DOCUMENT_COUNT` | 285 | 291 |
| `test_document_links` | `LINK_COUNT` | 1508 | 1522 |

Other guards that move, measured only as pass/fail against the base commit (values not recorded here):

- `test_backup_operating_service_plan`, `test_backup_recovery_plan` (document totals)
- `test_database_connection_plan`, `test_monitoring_response_plan` (documents, module counts, tree lines)

`test_architecture_hosting_plan` and `test_ci_supply_chain_plan` do not change. The changelog was **not** edited, because the CI supply-chain guard pins its entry position. AI-00 should add the changelog line at integration.

Several suites, and all the PostgreSQL-backed ones, also fail on the base commit here, because no PostgreSQL server is available. Compare against an untouched base copy to separate regressions from environment failures.

## Not implemented

- Live NFI collection (blocked; see the source status).
- Clinical research automation. Clinical drafts for real products are not produced in this delivery.
- Any database write, approval, publication or deletion.
- Full PostgreSQL integration tests of the new code (no PostgreSQL in this environment).

## Document set

This delivery's documents: [source status](AI07_SOURCE_STATUS.md) · [field mapping](AI07_FIELD_MAPPING.md) · [clinical evidence policy](AI07_CLINICAL_EVIDENCE_POLICY.md) · [batch runbook](AI07_BATCH_INGESTION_RUNBOOK.md) · [data quality report](AI07_DATA_QUALITY_REPORT.md). Each links back here.
