# AI-07 field mapping

This page maps the **owner-export CSV** columns (the only accepted input) to the staging formats of the existing services. The NFI interface's own field names are not verified (see [source status](AI07_SOURCE_STATUS.md)), so no mapping from NFI is claimed.

## Product presentation columns

| Owner-export column | Staged as (`catalog.intake.FIELDS`) | Required | Notes |
|---|---|---|---|
| `source_record_id` | `source_record_id` | yes | Stable within the source. Duplicates in one export are flagged as identity conflicts. |
| `name_fa` | `name_fa` | yes | Original Persian text, unchanged. |
| `name_en` | `name_en` | no | Original English text, unchanged. |
| `manufacturer` | `manufacturer` | yes | Original text. A manufacturer mismatch with the same IRC is an identity conflict. |
| `strength` | `strength` | yes | Original text with unit, e.g. `10 mg`. Not converted. |
| `dosage_form` | `dosage_form` | yes | Original text. |
| `package_description` | `package_description` | yes | Original text. |
| `irc` | `irc` | no | Original value, unchanged. Comparison key only removes separators and maps Persian/Arabic digits. Shape is checked conservatively; a non-matching shape is a warning, not a rejection. |
| `generic_name` | (JSON only, not in the candidate CSV) | no | Kept in the staging record. |
| `atc_code` | (JSON only) | no | Kept verbatim. Not mapped to a classification. |
| `route` | (JSON only) | no | Kept verbatim. Part of the identity comparison. |
| `package_quantity` | (JSON only) | no | Kept verbatim. Part of the identity comparison. |

Extended fields cannot be uploaded through the current candidate CSV, which rejects unknown columns. This is an AI-02 request (see the [data quality report](AI07_DATA_QUALITY_REPORT.md)).

## Price columns

| Owner-export column | Staged as (`pricing.importer.FIELDS`) | Rule |
|---|---|---|
| `amount` | `amount` | Original decimal text, kept as written. Persian digits mapped to ASCII. Separators and exponents rejected. At most one decimal place. |
| `currency` | `currency` | **Must be explicitly `RIAL` or `TOMAN`.** Blank or any other value is rejected. |
| (derived) | `amount_rial` in the review | Exact integer. TOMAN ×10; a fractional Rial is rejected, never rounded. |
| `category` | `category` | Must be one of `official_consumer`, `retail`, `manufacturer`, `wholesale`, `unit`. Not inferred. |
| `unit` | `unit` | Must be one of `package`, `tablet`, `capsule`, `ampoule`, `vial`, `ml`. A unit price cannot use `package`. |
| `effective_date` | `effective_date` | ISO date or blank. **Blank stays blank**; it is never replaced with the collection date. |
| `source_published_date` | `source_published_date` | ISO date or blank. |

Price identity is the same presentation identity as the product columns (`irc`, `manufacturer`, `strength`, `dosage_form`, `package_description`), as in `pricing.importer.IDENTITY_FIELDS`.

## Pipeline fields (not sent to the database)

| Field | Meaning |
|---|---|
| `payload_sha256` | SHA-256 of the record's canonical fields. A changed payload under the same record ID is a new revision. |
| `line` | Line number in the export, for review. |
| `identity_outcome` | `new`, `exact_duplicate`, `identity_conflict`, `ambiguous`, `potential_duplicate` or `not_evaluated`. |
| `product_quality`, `price_quality` | One of the explicit outcomes in the validation module. |
| `problems`, `warnings` | Machine-readable reasons. |
| `suggestions` | Possible duplicates, with similarity. Never a merge. |

## Fields deliberately not collected

Clinical text, indications, adverse effects and interactions from the NFI interface are **not** collected. They are not part of the owner-export format, and any clinical content must come from the clinical research path with its own citations.

Back to the [acquisition overview](AI07_OFFICIAL_CATALOG_ACQUISITION.md).
