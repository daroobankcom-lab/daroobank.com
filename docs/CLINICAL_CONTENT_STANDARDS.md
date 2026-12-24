# Clinical content and evidence standards

There is now a development-only workflow for synthetic drafts, review, publication and re-review; the clinical standards below remain release goals. There are no reviewed monographs or licensed interaction data. Original Persian patient content and professional clinical content require independent qualified review; AI-generated text is not evidence. Do not copy proprietary databases or imply that foreign labels establish Iranian product approval.

## Content model and evidence

Sections include identification, mechanism, indications, dosing by population, administration, contraindications, precautions, adverse reactions, interactions, overdose, pregnancy/lactation, renal/hepatic issues, kinetics, storage and patient counseling. Populate only if evidence is suitable for the indication, age, route and formulation. Link each material clinical statement to exact reference(s) and location, including title, authors, journal/organization, date, DOI/PMID, URL, type, access date and source version; capture evidence quality when appropriate and identify uncertainty, jurisdiction and gaps.

## Workflow

Draft → evidence attachment → qualified pharmacist/medical review → editorial approval → publication → scheduled re-review; rejection returns to draft. Author and final reviewer must be different people. Each action has actor, time, reason and version. The publication shows author/reviewer qualifications, last reviewed and next review policy; urgent regulatory changes trigger earlier review. Corrections create a new immutable version, link the prior version and log reason; urgent withdrawal immediately removes affected claims from public access while preserving controlled audit. Source/licence expiry or unresolved serious contradictions triggers review or withdrawal.

## Safety and future tools

No statement of a verified negative interaction unless supported by validated data and explicit coverage. Unknown, not assessed, and incomplete evidence must be distinct from verified negative. A checker needs licensed/legitimate structured pairs, severity, mechanism, recommendations, review and audit before release; free label prose alone is not a complete interaction dataset. High-risk calculators, pregnancy advice, dose support and pill identification need independent validation, defined intended use, usability and regulatory review. Patient pages provide clear direction to appropriate qualified help for concerning symptoms without making diagnoses. AI can draft or retrieve only for review; no autonomous publishing, prescribing, fabricated citations or silent uncertainty.


## Implemented development-only editorial slice

`clinical/` allows active staff with separate view/add/review permissions to create a synthetic text draft with one primary and up to ten supplementary asserted citations and record independent preliminary triage. The free-text subject is not linked to any ingredient, generic, product or package; a draft is never public, and only a version that was separately approved and published can be read outside. Citation title, location and HTTPS URL are mandatory; author, version and Gregorian publication/access dates are optional, user-entered and unverified. The field is intended for one statement, but the software cannot enforce that it contains only one. It does not fetch or check references, establish permissions, assess evidence or verify reviewer qualifications. An exact-URL source claim hint for the primary citation is optional and independently permission-gated, not authorization.

A new version explicitly links an immediate parent, original parent fingerprint and reason; subject/audience stay exactly the same, branching is allowed and previous reviews do not carry over. Only the current draft and immediate parent payload are checked, not the full ancestry. A staff reviewer different from the draft author and every current supplementary-reference recorder can record a reasoned referral for more review, rejection or deferral; none of these is clinical approval; approval and publication are separate steps, described below. A draft is not a monograph, clinical decision support or a safe source of patient advice. Use only fictional, non-sensitive values until governance, rights, review and production safeguards are established. See [ADR 0005](ARCHITECTURE_DECISIONS/0005-clinical-draft-triage.md).


Supplementary reference relationships (support, contradiction, context or unclear) are user assertions, not evidence-quality assessments or facts established from a source. The reference set is bound to one draft version and is not copied to revisions. New preliminary reviews snapshot the current validated set; older reviews have no such snapshot and are not backfilled. Changed-set and same-fingerprint labels are only consistency checks, not approval, source verification or proof of completeness. See [ADR 0006](ARCHITECTURE_DECISIONS/0006-clinical-evidence-assertions.md).

## Implemented development-only statement evidence and reviewer qualification

[ADR 0245](ARCHITECTURE_DECISIONS/0245-clinical-statement-evidence-and-reviewer-qualification.md) replaces two limits described above. Clinical claims can now be recorded as typed statements, each with its own evidence status and citations, and approval requires a recorded reviewer qualification. The sections, professions and time limits are proposals that [nobody has approved yet](CLINICAL_POLICY_DECISIONS.md).

Rules an editor will meet:

- Use `not_assessed` when nobody has looked and `unknown` when the sources do not answer. Neither may carry text, and neither ever means safe.
- A finding, positive or negative, needs a supporting citation whose source a qualified reviewer opened and confirmed at the stated location. The reviewer cannot be anyone who wrote that evidence.
- Dosage is recorded only as a sourced finding for a named population, or as a gap.
- A single "no interaction" status cannot sit beside an interaction that is unassessed, unknown or incomplete.
- Mark a statement `ai_assisted` when a language tool helped write it. The mark is public and does not replace review.
- After publication nothing is edited. Make a revision, choose which statements to carry, have the sources checked again, then publish it as a `correction` or an `update` with a public note.
- Content more than 90 days past its re-review date is hidden until a qualified reviewer reaffirms it or a new version replaces it.

The software records who asserted and who checked. It does not judge whether a claim is medically correct, and it does not verify a licence with any authority.

## Implemented development-only publication, supersession, withdrawal, and periodic re-review

Extending [ADR 0005](ARCHITECTURE_DECISIONS/0005-clinical-draft-triage.md) and [ADR 0006](ARCHITECTURE_DECISIONS/0006-clinical-evidence-assertions.md), [ADR 0243](ARCHITECTURE_DECISIONS/0243-clinical-editorial-publication-lifecycle.md) adds `interaction_status` on drafts, `'approve'` review decisions (gating `verified_no_interaction` on at least one `supports` supplementary assertion), immutable `ClinicalPublication` snapshots with linear supersession per subject/audience, non-destructive `ClinicalPublicationWithdrawal`, periodic `ClinicalPeriodicReview` tracking (`reaffirmed`, `revision_needed`, `withdraw_recommended`), and read-isolated public HTML (`/clinical/<id>/`) and JSON (`/api/v1/clinical/`, `/api/v1/clinical/<id>/`) monograph endpoints. This remains a development-only synthetic workflow and is not qualified medical governance or production evidence approval.
