# AI-07 data quality report

Generated from the synthetic test fixture only. **No official Iranian record has been processed.** These numbers describe the pipeline's behaviour, not the catalogue.

## Pilot status

- Official presentations discovered from an authorised source: **0**. The NFI addresses are blocked, and no owner export was supplied.
- Presentations processed in the pilot: **0 real**. The synthetic fixture (`catalog/acquisition/tests/fixtures/SYNTHETIC_owner_export.csv`, 7 invented rows) was run through the CLI to exercise the pipeline.
- Pilot acceptance: **not met**. The pilot requires real presentations from an authorised official source.

## Synthetic run (7 invented rows, batch size 5)

Command: `python -m catalog.acquisition.cli run --manifest m.json --csv SYNTHETIC_owner_export.csv --max-batches 5`, run in two invocations (batch 1 then resume).

| Measure | Value |
|---|---|
| Discovered | 7 |
| Processed | 7 (batches of 5 and 2) |
| Product candidates staged | 5 (`SYN-0001`, `0002`, `0003`, `0006`, and the potential duplicate `0005`, staged for review and never merged) |
| Potential duplicate, staged for review | 1 (`SYN-0005`; no IRC, similar name; not merged) |
| Identity conflict, held back | 1 (`SYN-0004`; same IRC, different package size) |
| Incomplete, held back | 1 (`SYN-0007`; manufacturer missing) |
| Exact duplicates | 0 in the fixture (tested separately with a catalogue snapshot) |
| Price observations staged | 3 |
| Price warnings | 1 (`SYN-0003`: effective date blank; not inferred) |
| Failures | 0 |
| Review queue | 4 (`SYN-0003` price warning; `SYN-0004` conflict; `SYN-0005` potential duplicate; `SYN-0007` incomplete) |
| Clinical drafts | 0 |
| Coverage | `verifiable` (manifest declared 7) |

These counts are a behavioural check on invented data. They say nothing about the Iranian catalogue.

## Test results

Command: `python3 -m unittest discover -s catalog/acquisition/tests -t .` (no Django, no database). Result: **86 tests, 0 failures, 0 errors** (`Ran 86 tests … OK`).

Repository guards: `daroobank.test_adr_index` passes. `daroobank.test_document_links` has **two measured pins** that this delivery moves (document count and link count); they are listed as a handoff in the acquisition overview, section "Repository guard pins (handoff to AI-00)". The orphan check passes.

Not run here: the full Django suite, which needs PostgreSQL, and the browser suite. CI on PostgreSQL is the place to run them.

## Quality outcomes in use

`VALID`, `VALID_WITH_WARNINGS`, `INCOMPLETE`, `IDENTITY_CONFLICT`, `PRICE_CONFLICT`, `SOURCE_NOT_AUTHORIZED`, `CLINICAL_REVIEW_REQUIRED`, `REJECTED`. Each is produced by code in `validation/quality.py` or `clinical/evidence.py`.

## Known gaps

1. **No live source.** Coverage of the national catalogue cannot be measured.
2. **Identifier format unverified.** The IRC shape check is conservative and only a warning. No official specification has been read.
3. **Price categories unverified.** The five categories are the ones the existing pricing service accepts, not confirmed NFI categories.
4. **Effective dates.** Some owner exports may omit them. They stay blank and need source confirmation.
5. **Database integration not exercised.** Staging depends on existing upload routes that need PostgreSQL.
6. **Clinical content absent.** No monograph was drafted for a real product.
7. **Extended fields.** `generic_name`, `atc_code`, `route` and `package_quantity` stay in the staging JSON only; the candidate CSV cannot carry them.

## Requests raised

See the governance section of the delivery report and the batch runbook for the AI-02, AI-03, AI-04, AI-05, AI-01 and AI-06 requests.

Back to the [acquisition overview](AI07_OFFICIAL_CATALOG_ACQUISITION.md).
