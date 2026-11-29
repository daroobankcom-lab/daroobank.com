# 0243 — clinical editorial approval, immutable publication, supersession, withdrawal, and periodic re-review

Date: 2026-11-29
Status: development-only implementation; extends [ADR 0005](0005-clinical-draft-triage.md) and [ADR 0006](0006-clinical-evidence-assertions.md)
Suite: `clinical/test_publications.py`, `daroobank/test_staff_inflight_clinical_writes.py`

## Context

[ADR 0005](0005-clinical-draft-triage.md) and [ADR 0006](0006-clinical-evidence-assertions.md)
introduced private synthetic `ClinicalDraft`, `ClinicalReferenceAssertion`, and preliminary
`ClinicalDraftReview` triage (`reject` / `defer`), with no clinical approval decision, no
published clinical monograph surface, no withdrawal mechanism, and no periodic re-review cycle.
[Product requirements](../PRODUCT_REQUIREMENTS.md) and
[Clinical content standards](../CLINICAL_CONTENT_STANDARDS.md) describe:

1. Distinct interaction statuses (`not_assessed`, `unknown`, `incomplete_evidence`,
   `verified_no_interaction`, `known_interaction`) where `verified_no_interaction` cannot be
   published without a `supports` supplementary reference assertion.
2. Strict separation of duties across drafting, supplementary citation recording, approval,
   publication, and periodic re-review.
3. Immutable published monograph versions (`ClinicalPublication`) with explicit linear
   supersession (`version_number`, `supersedes`, `supersedes_sha256`), separate immediate
   withdrawal (`ClinicalPublicationWithdrawal`), and scheduled periodic re-reviews
   (`ClinicalPeriodicReview`: `reaffirmed`, `revision_needed`, `withdraw_recommended`).
4. Public monograph HTML and read-only JSON endpoints (`/clinical/<id>/`,
   `/api/v1/clinical/`, `/api/v1/clinical/<id>/`) and combined public search that read only
   active published projections without joining private draft, review, or user tables.

## Decision

1. **Draft and review extensions (`clinical/models.py`, `clinical/services.py`,
   `clinical/migrations/0003_editorial_publication_lifecycle.py`)**:
   - Add optional `interaction_status` on `ClinicalDraft` (default `not_assessed`, DB `CHECK`
     constraint across the five allowed values; backward-compatible 11-or-12-field snapshot
     hashing so pre-migration drafts remain valid).
   - Add `publish_clinicaldraft` permission on `ClinicalDraft` and `'approve'` decision on
     `ClinicalDraftReview`. Approving a draft with `interaction_status =
     'verified_no_interaction'` fails closed unless at least one current supplementary assertion
     has `relation = 'supports'`.
2. **Immutable publication, linear supersession, withdrawal, and periodic re-review
   (`clinical/publications.py`)**:
   - `ClinicalPublication` freezes all clinical fields, `interaction_status`, `scope_notice`,
     primary reference, `citations_snapshot` (including SHA-256 reference payloads),
     `reviewed_at`, `published_by`, `next_review_due_on`, and `publication_sha256`
     (`valid_publication`). `save()` and `delete()` raise `ValidationError` once persisted.
   - `publish_draft` executes inside `transaction.atomic()` with `pg_advisory_xact_lock` on
     `(normalized_subject, audience)` to serialize concurrent publishes, enforces strict
     separation of duties (`actor` cannot be the draft author, approving reviewer, or any
     supplementary reference recorder), verifies draft, evidence, review, and optional
     superseding publication integrity, checks `expected_supersedes_id` optimistically, and
     re-checks the actor's active session state (`recheck_actor`).
   - `withdraw_publication` appends a `OneToOneField` `ClinicalPublicationWithdrawal` row
     (`valid_withdrawal`, SHA-256 bound to `publication_sha256`), immediately excluding the
     publication from public visibility while retaining staff visibility and audit linkage.
   - `record_periodic_review` appends `ClinicalPeriodicReview` rows under optimistic
     `expected_periodic_review_id` and `expected_publication_hash` checks, forbidding the
     author, publisher, and supplementary reference recorders from conducting periodic re-review.
     Only a later `reaffirmed` decision updates the effective next-review due date;
     intermediate `revision_needed` or `withdraw_recommended` states surface publicly on active
     monographs without erasing their latest due-date context.
3. **Public read isolation & staff portal (`clinical/views.py`, `catalog/services.py`,
   `clinical/staff_views.py`, `docs/openapi.json`)**:
   - Public detail (`clinical_monograph_detail`), API (`clinical_search_api`,
     `clinical_monograph_api`), and `search` query `ClinicalPublication` exclusively with
     `valid_publication(..., check_editorial_chain=False)` and bounded projection checks
     (`search_text` deferred via `materialize_publication_text`), avoiding joins to
     `ClinicalDraft`, `ClinicalDraftReview`, `auth_user`, `ClinicalPublicationWithdrawal`, or
     `superseding` rows. Active filtering uses `withdrawal__isnull=True,
     superseded_by__isnull=True` and verifies absence separately before rendering.
   - Staff portal adds five routes (`staff_clinical_publications`, `staff_clinical_publish`,
     `staff_clinical_publication_detail`, `staff_clinical_publication_rereview`,
     `staff_clinical_publication_withdraw`) with CSRF, `no-store`, denial parity,
     `recheck_actor`, and localized Persian relation labels (`RELATION_LABELS_FA`).
   - `docs/openapi.json` documents `GET /api/v1/clinical/` and `GET /api/v1/clinical/{id}/`.

## Consequences

* Project schema expands by 3 models/tables (`clinical_clinicalpublication`,
  `clinical_clinicalpublicationwithdrawal`, `clinical_clinicalperiodicreview`), 1 permission
  (`clinical.publish_clinicaldraft`), 1 clinical migration (`0003`), 5 staff routes, and 3
  public routes (`63` total routes: `48` staff, `15` public; `27` project models; `36` public
  PostgreSQL tables; `64` `auth_permission` rows; `58` foreign keys; `18` project migration
  modules across `33` applied migrations).
* `daroobank/test_browser.py` seeds an approved and published draft (`pub_draft`, ID 24) to
  verify `/clinical/<id>/`, `/staff/clinical/publications/`, and
  `/staff/clinical/publications/<id>/` in Chromium, increasing the synthetic fixture's
  `ClinicalDraft` count from `23` to `24` and its `available` drafts from `22` to `23`;
  `tests/browser/smoke.cjs` (lines 826–827) updates the `/staff/clinical/inspection/` assertions
  from `23` scanned / `22` available to the new measured truth (`24` scanned / `23` available).
* Model-level `save()`/`delete()` guards, SHA-256 fingerprints, and application separation of
  duties remain application/PostgreSQL-development controls rather than qualified clinical
  sign-off, cryptographic signatures, or production database immutability triggers;
  `ProductPresentation` publication attribution, qualification models, DB triggers/RLS, and
  automated retention pruning remain unimplemented per [ADR 0239](0239-data-governance-plan.md).
* Only fictional synthetic data may enter this development workflow until clinical governance,
  qualified reviewer verification, source licensing, and operational authorization are approved
  separately.
