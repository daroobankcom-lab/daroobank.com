# Schema request to AI-02: external source registry and grants

Requested by AI-04. Status: **requested, not implemented. AI-02 has not responded from this session; no migration exists.** No migration, model or table has been added to the repository. This request is needed only before a real authorization decision is recorded in a database. The file-based policy in `source_rights/` runs without it.

Routing: this file must be delivered to AI-02 and AI-00 by the session owner. AI-04 has no direct messaging channel.

## Why

Grants must be durable, append-only, attributable, and checked at the point of use. They cannot live in a registry JSON file, which can be edited.

## Proposed model (for AI-02 to review, not to adopt verbatim)

`ExternalSource` (mutable metadata only; no approval field)
- `key` (slug, unique), `name`, `operator`, `official_url`, `terms_url` (nullable), `jurisdiction`
- `planned_role` (enum: candidate_data_source, benchmark_only, terminology_only, context_only)
- `technical_status` (enum: unverified, unreachable_in_research, observed_reachable), an observation only
- `legal_basis` (enum: none_recorded; more values only after a documented decision)
- `legal_review_required`, `attribution_required` (booleans)
- `registered_by` (PROTECT), `registered_at`; `delete` refused, disable instead

`SourceGrant` (append-only; withdrawal is a new row; `save` on an existing row refused)
- `source` (FK PROTECT), `decision` (allow | withdraw)
- `actions` (set drawn from collect, store, transform, cache, display, redistribute)
- `use_cases` (set drawn from the policy vocabulary)
- `starts_on`, `expires_on` (dates; `starts_on <= expires_on`; CHECK constraint)
- `decided_by` (FK PROTECT), `authority` (enum: owner, legal_counsel_written)
- `decision_ref` (text, non-empty), `evidence_sha256` (char 64, hex CHECK)
- `legal_review_ref` (nullable, required by policy when the source requires legal review)
- `attribution_text` (nullable, required by policy when the source requires attribution)
- `recorded_at` (auto_now_add)

## Constraints requested

- Database CHECKs for enum values, date order, and hex-64 hash shape.
- Append-only enforcement on `SourceGrant` in the same style as existing append-only guards (AI-02 to choose the mechanism; a trigger has been tested elsewhere in the repo).
- No cascade delete of grants, ever.

## Non-requests

- No change to existing `sources.SourceClaim` or PR #38 tables.
- No public read path.
- No data migration of real sources.

## Acceptance for AI-02

AI-02 to confirm the model, the migration number after the current leaf, and whether the append-only mechanism matches the repository convention. Until then `source_rights/` stays file-based and unused by any connector.

## Status update (AI-04 completion mission)

- Still requested. The Candidate has no `origin` field on any staged row, so origin cannot be classified at rest. That also needs AI-02.
- Required additions for the integrated design: an `origin` enum on candidate and observation rows (first-party, synthetic, owner-file, external-source, clinical-reference, price-observation) and a foreign key from an external-source row to `ExternalSource`.
- Until AI-02 implements or rejects this request in writing, the application is fail-closed: no grant can be read from the database, so every external-source operation refuses.

See also: [External source rights register](EXTERNAL_SOURCE_RIGHTS_REGISTER.md).
