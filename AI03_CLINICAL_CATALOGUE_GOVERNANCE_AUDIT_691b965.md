# AI-03 Medicine-Catalogue and Clinical-Governance Audit — target 691b965

Status: audit only. No product code, migration, or commit was made. Not pushed.

## 1. Baseline verification

| Item | Expected | Observed |
|---|---|---|
| Branch | `arena/81b003b2-daroobank-com` | exists on `origin` at `691b965` |
| Commit | `691b965b608b323a37ea6715bc5cf45e348f7606` | `691b965b608b323a37ea6715bc5cf45e348f7606` (`Complete AI-00 local-demo Candidate integration`) |
| Tree | `70fcf2efc5e198215c31d91e21992f0d31183f6b` | `70fcf2efc5e198215c31d91e21992f0d31183f6b` |

Mismatch to report: the session branch is `arena/18e29e7b-daroobank-com`, branched from `main` at `ba774e8`. That commit is an ancestor of `691b965` (verified with `git merge-base --is-ancestor`), but the session branch itself does not point at `691b965`.

Also mismatched: the requested worktree branch `arena/ai03-clinical-governance` cannot be created. The session is fixed to `arena/18e29e7b-daroobank-com`, and I must not create or push to other branches.

Audit checkout: detached worktree `/home/user/ai03/target` at `691b965` (read-only use). No branch created.

## 2. Medicine catalogue audit (`catalog/`)

The catalogue is a set of manually entered **presentation** records (`ProductPresentation`). It is not a drug-monograph model. Generic and brand names are plain text fields, not linked entities.

| Area | Finding | Evidence |
|---|---|---|
| Identifiers | Primary key plus optional IRC (normalised, unique when unacknowledged, enforced by a DB trigger). No medicine-level ID. | `catalog/models.py` (`IrcHolder`, `IrcAcknowledgement`) |
| Generic / brand | Free text (`generic_name_fa/en`, `brand_name`). No generic–brand relationship table. | `catalog/models.py:19–` |
| Dosage forms / strength | Free text (`strength`, `dosage_form`). Not normalised or validated against a list. | same |
| Duplicates | Blocked unless acknowledged; acknowledgement stored append-only. Good. | `catalog/manual_entry.py` `DuplicateAcknowledgementRequired` |
| Searchability | Public search uses `public_candidates()` and `is_public_presentation()`. | `catalog/services.py:65–85` |
| Status | Boolean `published` plus `verified_at`. Check constraint: published requires verified_at. No review status. | `catalog/models.py` constraints |
| Provenance | `source_name` and `source_url` (HTTPS) are free text entered by the editor. Not linked to `sources.SourceClaim` review records. | `catalog/manual_entry.py`; no import of `sources` in catalog models |
| Version history | Append-only `PresentationRevision` (create/update) with editor, reason, JSON change set. Docstring says "not a tamper-proof audit log". | `catalog/models.py:438` |
| Correction / withdrawal | Withdrawal = set `published=False` via update (revision records it). No withdrawal entity with reason and reviewer as in clinical. | `update_presentation` |
| Edit after publication | **Published record stays published, and the verification date is not reset.** Content changes go live immediately. See G2. | `update_presentation` → `_save_guarded` (no reset) |

## 3. Clinical governance state model (`clinical/`)

| Capability | Status | Evidence |
|---|---|---|
| Draft / versioned revisions | Yes; drafts immutable, revisions link to parent hash | `clinical/models.py:7` |
| Submission and review | Yes; reviews immutable, bound to payload hash, evidence fingerprint and author | `clinical/services.py:217–270` |
| Self-review block | Yes (author and evidence recorder cannot review) | `clinical/services.py` `PermissionDenied` |
| Approval staleness | Yes; publish requires the latest review to be APPROVE, same hash, same evidence fingerprint | `clinical/publications.py:413–460` |
| Self-publication block | Yes (author and approving reviewer cannot publish) | `clinical/publications.py:432–449` |
| Publication immutability / withdrawal | Yes; `ClinicalPublicationWithdrawal`, supersession chain | `clinical/models.py:140–230` |
| Periodic review / overdue | Computed. Overdue, revision-needed and withdraw-recommended states are **still publicly visible** with a notice. | `clinical/publications.py:338`; `clinical/views.py` |
| Reviewer identity and time | Yes (`reviewer`, `created_at`, snapshot) | `ClinicalDraftReview` |
| **Reviewer qualification** | **Absent.** No qualification or credential model on this target. Any user with the review permission can approve. | grep: no `Qualif` model |
| Reference provenance | Free-text citation fields and HTTPS URL validation; not linked to `sources` claims or AI-04 source authorization | `clinical/services.py:30–70` |

## 4. Gap register

Severity: H = could make unreviewed or stale clinical/medicine information publicly visible. M = weakens traceability or policy. L = completeness.

| ID | Sev | Gap | Evidence | Status |
|---|---|---|---|---|
| G1 | H | Catalogue publication has no independent reviewer. One user with add+change can create and publish a record. | `create_presentation` requires add+change for `published=True`; scratch test T1 returns public 200 right after one-user publish | Open; owner decision D1 |
| G2 | H | Editing a published record silently changes what is public. The record stays published and keeps its old `verified_at`, so the public API shows a verification date that predates the content. | `update_presentation` → `_save_guarded` (no unpublish/re-verify); scratch test T2 shows strength `1000 mg` with `source.verified_at` unchanged | Open; schema request S1 |
| G3 | H | No reviewer qualification. "Authorized reviewer" is only a Django permission, not a verified clinical credential. Clinical approval therefore cannot be shown to come from an authorized person. | No qualification model; `review_draft` checks `VIEW, REVIEW` only | Open; blocker B2 |
| G4 | M | Provenance is self-asserted. Catalogue `verified_at` and `source_url` and clinical reference fields are typed by the editor. Nothing links them to a reviewed `sources.SourceClaim` or to an AI-04 authorised source. | `catalog/manual_entry.py`; `clinical/services.py` reference validation | Open; needs AI-04 decision |
| G5 | M | Overdue, revision-needed and withdraw-recommended monographs remain publicly visible (with a notice). Whether they should be hidden is a clinical-policy decision. | `get_active_publication_for_public` filters only withdrawn/superseded | Open; decision D3 |
| G6 | M | Catalogue withdrawal has no dedicated entity, reason field or reviewer, unlike clinical. Withdrawal is an update with a free-text reason. | `update_presentation`; scratch test T3 shows the record hidden at detail, API and search | Open |
| G7 | L | Public API omits generic name, brand, route and active ingredients, so the medicine identifiers users need are not returned. Not an exposure risk but a completeness and consistency gap. | `serialize_presentation` (`catalog/services.py:155`) | Open; decision D5 |
| G8 | L | Revision history is documented as "not a tamper-proof audit log". Acceptable only if stated to users. | `PresentationRevision` docstring | Documented |

## 5. Public, staff and API exposure results

Dynamic (scratch tests on target, synthetic data, `catalog/test_ai03_catalog_scratch.py`, untracked):

| Test | Expectation | Result |
|---|---|---|
| T1 single-editor publish → public detail | Expected to be blocked for independent review (G1) | Public 200 immediately (gap confirmed) |
| T2 edit after publish | Expected: stale publication not silently live (G2) | Live strength changed to `1000 mg`, `source.verified_at` unchanged (gap confirmed) |
| T3 unpublish → detail, API, search | Hidden everywhere | 404 detail, 404 API, absent from search (pass) |
| T4 view-only user create/publish | Denied | `PermissionDenied`, no row (pass) |

Earlier boundary matrix (clinical, prior session on the same target): published monograph 200 with no private leaks; unpublished draft 404; withdrawn 404; staff role matrix and CSRF/POST checks passed.

## 6. Workflow implementation and files changed

None. This audit made no product change. The following are recommended, not implemented, because the base and branch decision is open (see blockers).

## 7. Database schema requests (for AI-02 and AI-00; not generated by me)

- **S1 (for G2):** store a content fingerprint on `ProductPresentation` and the fingerprint of the last verified content, so an edit can be detected and the record unpublished or re-verified. Fields: `content_sha256`, `verified_content_sha256` (nullable). A check that they match when `published=True`.
- **S2 (for G1):** a catalogue review table `ProductPresentationReview` (presentation FK, reviewer FK, decision, content hash, reason, created_at; append-only), plus a constraint that the reviewer differs from `published_by`.
- **S3 (for G6):** optional withdrawal table mirroring clinical withdrawal (presentation FK, actor, reason, hash, created_at).
- **S4 (for G3):** reviewer-qualification table. Schema design depends on decisions D4 and B2; do not implement from PR #37 without review.

## 8. Tests run (exact commands and counts)

```
cd /home/user/ai03/target
source /home/user/ai03/env.sh
../venv/bin/python manage.py test catalog.test_ai03_catalog_scratch --noinput
  -> Ran 4 tests, OK (scratch characterization tests, untracked)

../venv/bin/python manage.py test catalog clinical --settings=daroobank.synthetic_test_settings --noinput
  -> Ran 712 tests in 465.575s, OK (skipped=1)
     (includes the 4 scratch tests: 708 existing tests)
```

Environment: PostgreSQL 16 (pgserver), UTF-8 cluster, C.UTF-8, Django 5.2.20, DB `daroobank_ai03`. Full suite not re-run in this session; the earlier full run on this target is recorded in `AI03_FINAL_CLINICAL_AND_TEST_ISOLATION_AUDIT_691b965.md` (2400 tests, OK, skipped 10).

## 9. Clinical decisions requiring an authorized human reviewer

- **D1:** Must catalogue publication require a second, different person? (G1)
- **D2:** Must `verified_at` be backed by a specific reviewed source record, and who may set it? (G4)
- **D3:** Should overdue, revision-needed or withdraw-recommended monographs be hidden from the public? (G5)
- **D4:** Who qualifies as a clinical reviewer (profession, credential source, expiry, revocation)? (G3)
- **D5:** Which medicine identifiers (generic, brand, route, ingredients) may be public? (G7)
- **D6:** Does a material edit to a published record require unpublishing and re-approval? (G2)
- **D7:** Must public pages carry a fixed "not clinically approved" or synthetic label, rather than author-written text? (earlier observation)

No clinical content was added, inferred or marked approved. All monograph and medicine data in tests is synthetic.

## 10. Verdict

- **Technical readiness (workflow controls):** clinical review and publication controls are technically sound on this target (self-review and self-publication blocked, approval bound to hash and evidence, immutable history, withdrawal recorded). The catalogue path is weaker: single-person publication and silent edits of published records (G1, G2) are real defects for the stated goal.
- **Clinical authorization:** NOT established. No reviewer qualification (G3), no evidence that any monograph or medicine record was approved by an authorized person, and the clinical policy decisions D1–D7 are open.

Overall for this audit: **technical controls partly ready; clinical authorization not established; not approved for any clinical use.**

## 11. Blockers and limitations

- **B1 (branch and baseline):** the session branch is `arena/18e29e7b-daroobank-com` (base `ba774e8`), not the expected `arena/81b003b2-daroobank-com` (target `691b965`). The requested branch `arena/ai03-clinical-governance` cannot be created under the session rules. AI-00 must confirm the common frozen baseline and the branch to use.
- **B2 (clinical authorization):** reviewer qualification policy and model are undefined (D4). Owner and clinical decision needed.
- **B3 (schema):** S1–S4 require AI-02 and AI-00 agreement. I have not created a migration.
- **B4 (source authorization):** G4 depends on AI-04's authorised-source list.
- **B5 (pricing):** out of scope; AI-05 owns it.
- **Limitation:** the audit ran against `691b965` in a detached worktree. Scratch test file `catalog/test_ai03_catalog_scratch.py` remains untracked in `/home/user/ai03/target` and was not committed.
- **Limitation:** no commit, no push, no PR.

## 12. Commit SHA and pushed branch

None. No commit was made and nothing was pushed, because the branch and baseline decision is open (B1).
