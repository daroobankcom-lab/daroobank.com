# AI-07 batch ingestion runbook

## Preconditions

1. A written AI-04 authorisation covering the exact source, fields, access method, frequency, storage, retention, display and redistribution. Without it, the only permitted input is a file the owner supplies, and the manifest still needs an authorisation reference.
2. A manifest JSON with exactly these keys: `source_key`, `source_url` (HTTPS), `source_revision`, `declared_total` (integer, or `null` when the source does not state a verifiable total), `authorization_ref`.
3. The export CSV in the documented columns (see the [field mapping](AI07_FIELD_MAPPING.md)).

## Commands

```bash
python -m catalog.acquisition.cli status                       # writes .cache/acquisition/source_status.json
python -m catalog.acquisition.cli run --manifest m.json --csv export.csv --max-batches 1
python -m catalog.acquisition.cli inspect                      # checkpoint summary
```

`run` processes **one batch of five** by default. A further batch needs another run with a higher `--max-batches`. Output files:

- `.cache/acquisition/checkpoint.json` — the checkpoint (atomic writes).
- `.cache/acquisition/staging/product_candidates.csv` — for the staff product upload.
- `.cache/acquisition/staging/price_candidates.csv` — for the staff price upload.
- `.cache/acquisition/staging/review_queue.jsonl` — every record that needs a person.
- `.cache/acquisition/staging/run_report.json` — counts. Coverage says `verifiable` only when the manifest carries a declared total.
- `.cache/acquisition/staging/records/` — one JSON per processed record.

## Batch behaviour

- A batch takes the next five unprocessed records in stable `source_record_id` order.
- Each record is checkpointed as soon as it is processed. An interruption loses at most the record in progress.
- Resuming finishes the open batch first, then continues. Finished records are never reprocessed; identical reruns change nothing.
- A record that raises an error is counted in `failures` with only the exception class name (no source values). It is retried by the **next** run.
- A changed manifest or revision, a different batch size, or an unreadable checkpoint **stops** the run. Do not overwrite the checkpoint by hand; see reconciliation below.
- A declared-total mismatch stops before any staging.

## Staging into the database (human-operated)

1. An authorised staff user uploads `product_candidates.csv` through `staff/products/import/`, with the rights attestation. Review it in the product review queue.
2. Upload `price_candidates.csv` through `staff/prices/import/`. Matching uses the existing suggestion rules. Ambiguous or unmatched rows stay unmatched.
3. Price observations go through AI-05's submit, approve and publish decisions. Nothing here approves them.

Use a separate run per source revision.

## Reconciliation

1. Run `inspect` and compare `processed` with the report's `discovered`.
2. For each `review_queue.jsonl` item, decide: accept as new, reconcile to an existing presentation, or reject. Record the decision outside the pipeline.
3. Exact duplicates are counted, not staged. Check the count against the catalogue.
4. Missing records from a later export are **not** treated as discontinued. Discontinuation needs its own sourced decision.

## Resume after an interruption

1. Do not delete `checkpoint.json`. Run the same command with the same manifest and CSV.
2. If the error is a checkpoint or manifest refusal, stop. Compare the manifest with the checkpoint's `source` block. If the revision really changed, start a new run directory and reconcile the two runs manually.
3. If a checkpoint file is corrupt, keep it and restore it from a copy. A fresh start would re-stage records that were already staged.

## Failure and retry

| Symptom | Meaning | Action |
|---|---|---|
| `BLOCKED` exit 3 | No authorisation reference in the manifest. | Stop; obtain an AI-04 decision. |
| `STOPPED` exit 2, format error | Export does not match the documented columns or count. | Fix the export with the owner; do not edit by hand. |
| `failures > 0` | Per-record fault. | Re-run; the record is retried. |
| `review_queue` non-empty | Items need a person. | Reconcile as above. |

## Not in this runbook

Scheduling, Windows operations and Docker are owned by AI-06. The pipeline has no network access and no scheduler.

Back to the [acquisition overview](AI07_OFFICIAL_CATALOG_ACQUISITION.md).
