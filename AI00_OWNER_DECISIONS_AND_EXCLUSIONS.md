# AI-00 — Owner Decisions and Exclusions

## Mandatory operating restriction

**Single-writer catalog creation is required until the owner decides the IRC concurrency remedy.**
AI-01/AI-02 evidence reports 31/31 deterministic and 31/31 uninstrumented cross-session duplicate
creations. This candidate adds no uniqueness constraint, index, or lock. Concurrent multi-user
catalog writes are not labelled safe.

## Owner decision register

| Decision | State | Required owner action |
|---|---|---|
| IRC race remedy | **OPEN** | Choose advisory lock, serializable retry, audited constraint, or accepted limitation; preserve acknowledged-duplicate semantics. |
| AI-01 CHANGE permission gate | **OPEN** | Confirm add-only staff may create drafts but not verified/published records. |
| Landing composition | **OPEN** | Confirm only the three catalog resolutions are desired; historical integration content was not merged. |
| Clinical F-1 and Q09 | **OPEN / #37 EXCLUDED** | Owner ruling required; reversing `clinical.0004` deletes typed evidence. |
| Clinical OD-01 through OD-14 | **ALL UNAPPROVED / #37 EXCLUDED** | Do not treat tests or CI as policy approval. |
| Source Intelligence multicast/NAT64 | **OPEN / #38 EXCLUDED** | Publish and test the security patch and complete the 46-path reconciliation. |
| Pricing: approver authority; package/unit matching; flagging rules; anomaly threshold; staging rules; publication authority | **ALL SIX OPEN / #39 EXCLUDED — explicitly blocked pending owner approval** | No threshold or publication policy is selected by code (`PRICE_ANOMALY_THRESHOLD = None`). AI-05's final audit remains not certified; Patch 5 full tree is unreproducible. |
| Windows 11 + Docker Desktop | **NOT TESTED** | Run the owner checklist on the target platform; Windows Server 2025 is not a substitute. |
| Production image | **NOT READY** | Address the quoted Critical/High findings and pin the base image digest before any release. |

## Fresh-review branch decisions — not a reopening of #39

The current task requests and implements the following four decisions only on
`arena/1c20c96b-daroobank-com`. They are recorded here as branch scope, not as
owner approval for production or as a reversal of the pricing row above. The
full context and existing-versus-new behavior are in
[ADR 0247](docs/ARCHITECTURE_DECISIONS/0247-price-observation-fresh-review.md).

| Decision | State | Required owner action |
|---|---|---|
| Fresh-review cycle and publication authority | **REQUESTED / IMPLEMENTED IN THIS BRANCH; PRODUCTION DECISION OPEN** | Review the normal PR; an old approval cannot publish after a fresh cycle starts, and only the latest approver may publish. |
| Current medicine, IRC, package, and evidence validation | **REQUESTED / IMPLEMENTED IN THIS BRANCH; PRODUCTION DECISION OPEN** | Review the snapshot and legacy-row behavior; changed evidence requires explicit fresh validation, never silent reuse. |
| Append-only cycle history, concurrency, and safe retries | **REQUESTED / IMPLEMENTED IN THIS BRANCH; PRODUCTION DECISION OPEN** | Review the migration and PostgreSQL regression evidence; preserve every historical decision and prevent duplicate transitions. |
| Flagged-publication justification and anomaly threshold | **REQUESTED / IMPLEMENTED IN THIS BRANCH; THRESHOLD REMAINS OPEN** | Keep `PRICE_ANOMALY_THRESHOLD = None`; require a meaningful non-empty reason without inventing a minimum length. |

## Missing handoff artifacts

The following referenced files were not reachable in any accessible ref or GitHub code search:
`AI02_PR42_DJANGO_520_FINAL_VALIDATION.md`, the AI-03 audit/rollback/owner-register files, the
AI-04 full report file, and `AI05_PRICING_PATCH_MANIFEST_AND_FINAL_AUDIT.md`. Requests were posted
on PRs #42, #37, #38, and #39. Refreshed closeout comments were inspected (including PR #37 comment
`8074550833`, PR #38 comment `8066840293`, PR #39 comment `8073149824`, and PR #42 comment
`8074043572`); they are interim evidence, not the missing standalone files. No missing artifact
content was invented.

## Exclusions

#37, #38, and #39 are excluded. #33 and historical integration-only non-catalog content are not
merged. No PR was merged into `main`, and no production route, data, deployment, or image was
published.
