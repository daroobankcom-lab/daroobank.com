# AI-03 Clinical and Catalogue Policy Decision Request

Baseline audited: `691b965b608b323a37ea6715bc5cf45e348f7606` (tree `70fcf2efc5e198215c31d91e21992f0d31183f6b`).
Companion report: `AI03_CLINICAL_CATALOGUE_GOVERNANCE_AUDIT_691b965.md`.

These decisions must be made by an authorized human reviewer. AI-03 has not made any of them, and no clinical content has been added, inferred or marked approved.

## Decisions

**D1. Catalogue publication: second person?** (gap G1)
Today one user with add and change permission can create and publish a medicine presentation record in a single step.
- A. Require a second, different reviewer before publication (recommended for a trustworthy catalogue).
- B. Keep single-person publication, with an audit note.

**D2. Verification date: what backs `verified_at`?** (gap G4)
Today the editor types the verification date and the source URL. Nothing links them to a reviewed source record.
- A. Require a reviewed source-claim record (`sources`) and AI-04 source authorization.
- B. Keep free-text sources, labelled as editor-asserted.

**D3. Overdue or flagged monographs: stay public?** (gap G5)
Overdue, revision-needed and withdraw-recommended monographs are still publicly visible with a notice.
- A. Hide them from the public until re-reviewed.
- B. Keep them visible with the notice.

**D4. Who is a qualified clinical reviewer?** (gap G3)
Today "reviewer" means only a Django permission. There is no credential, profession, expiry or revocation check.
- A. Define a reviewer-qualification record (profession, source of credential, validity period, revocation). Required before any clinical approval can be called authorized.
- B. Keep permission-only review, with explicit disclaimer that approvals are not clinical authorization.

**D5. Public medicine fields** (gap G7)
The public API omits generic name, brand, route and active ingredients.
- A. Add them (after a content review).
- B. Keep them internal.

**D6. Material edits to a published record** (gap G2)
Today an edit to a published record goes live immediately and keeps the old verification date.
- A. Unpublish on any content change and require re-verification.
- B. Allow edits, but reset the verification date and require re-verification of changed fields.

**D7. Public "not clinically approved" labelling** (earlier observation)
Public synthetic or trial labelling relies on author-written text.
- A. Mandatory fixed label on public clinical and catalogue pages.
- B. Keep author-written notice.

## Dependencies

- Schema changes (S1 to S4 in the audit report) require AI-02 and AI-00 agreement before any migration.
- Source authorization (D2) requires AI-04.
- Baseline and branch (B1) must be confirmed by AI-00; the session branch is fixed to `arena/18e29e7b-daroobank-com`.

## Answers

| ID | Choice (A or B) | Authorized reviewer | Date |
|---|---|---|---|
| D1 | | | |
| D2 | | | |
| D3 | | | |
| D4 | | | |
| D5 | | | |
| D6 | | | |
| D7 | | | |
