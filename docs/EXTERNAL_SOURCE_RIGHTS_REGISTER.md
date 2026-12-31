# External source rights register and default-deny architecture (AI-04)

Status: **technical control implemented; no source is authorized.** Nothing here is legal clearance, clinical approval or price approval. Legal conclusions belong to the company and its legal advisers.

## 1. Baseline

- Remote `arena/81b003b2-daroobank-com`: `691b965b608b323a37ea6715bc5cf45e348f7606`, tree `70fcf2efc5e198215c31d91e21992f0d31183f6b`. Verified with `git ls-remote` and `git fetch`; matches the expected baseline.
- This work is on the session branch `arena/aab9fe4d-daroobank-com`, not on `arena/ai04-source-rights`. The session fixes the branch name, so no other branch was created. The branch sits on `main` `ba774e8` plus the earlier AI-04 round-2 commits (`3f39f1d`). It does **not** contain `691b965`. Anything that depends on the candidate's code must be checked after integration.

## 2. Five things that are never interchangeable

| # | Question | Where it is recorded | Grants anything? |
|---|---|---|---|
| 1 | Does the source exist? | `source_rights/registry.json` entry | No |
| 2 | Can it be technically reached? | `technical_status` (observation only) | No |
| 3 | May data be collected? | a grant with action `collect` | Only that action |
| 4 | May it be stored, transformed, cached, displayed or redistributed? | a grant with those actions, each separate | Only the named actions |
| 5 | Is it authorized for a defined DarooBank use case? | a grant with named `use_cases`, a validity window, an authority and a written decision | Only that use case, on that day |

Refused as grounds on their own: `robots.txt`, terms that were "checked", reachability, attribution, an informal statement, a registry entry, and any staff note.

## 3. Default-deny architecture (implemented)

- `source_rights/policy.py` `decide(source, grants, action, use_case, today)`: **DENY** unless a documented allow grant names the exact action and use case and is in force on `today`. A later withdrawal supersedes an earlier allowance without deleting it. A malformed allowance fails closed even when it names another action.
- A grant must have: a named decider, `authority` in `{owner, legal_counsel_written}`, a written `decision_ref`, a 64-hex `evidence_sha256`, a valid window (`starts_on <= expires_on`), known actions and use cases, a `legal_review_ref` when the source requires legal review, and `attribution_text` when attribution is required.
- `source_rights/guard.py` `require_use` / `guarded_fetch`: rechecks on **every call** with the day read at call time. An authorization that expires between two requests stops the next one. `guarded_fetch` calls the transport only after `collect` is in force. No transport is supplied in this mission.
- `source_rights/registry.py`: strict loader. Refuses unknown keys (including `approved`, `authorized`, `robots_*`), unknown enum values, duplicate IDs, and any source with no listed open question. Approval is never a stored field; it can only be derived from grants.
- No network, socket, database or Django access in `source_rights/`. It is not in `INSTALLED_APPS` and adds no migration.

### What is **not** implemented

- No persistence. Grants are plain data passed in by the caller. A durable, append-only store needs AI-02's schema (see `docs/AI02_SCHEMA_REQUEST_SOURCE_GRANTS.md`) before any real decision is recorded.
- The existing Django `sources` ledger (`SourceClaim`) records unverified assertions. Its own documentation says it does not verify rights, enforce expiry, or gate CSV intake. It is not a grant and is not wired to this policy.
- No connector exists. Adding one requires calling `require_use` before every request and every stored/displayed item.
- Nothing schedules or runs any collection.

## 4. Source inventory and evidence register

Source list from `docs/DATA_SOURCES.md` (research dated 2026-11-22) and `docs/ASSESSMENT.md`. All entries are in `source_rights/registry.json`.

**Evidence limit:** the AI-04 rights mission had no network access to these hosts (allowed hosts: GitHub, npm, PyPI only). No live check was made. No terms clause was verified. No snapshot was taken. Every `clause` and `snapshot_sha256` is `null` by design. Nothing below is a fact about a current licence.

| Source | Official URL | Terms located? | Technical status (research) | Planned role | Authorization | Blocking legal gaps |
|---|---|---|---|---|---|---|
| Iran FDA NFI | irc.fda.gov.ir/nfi | No | HTTP 500 on fetch and robots.txt | candidate data source | **None — unreviewed** | Operator status unconfirmed; no terms; no rights to store, cache or redistribute; attribution form unknown; research recommends an official feed plus written rights |
| TTAC | ttac.ir | No | HTTP 500 on homepage and robots.txt | candidate data source | **None — unreviewed** | No API or export verified; availability and shortage claims have unknown rights; no owner or contact for an authorization request |
| Payam Daroosaz | payamdaroosaz.com | No | Homepage and vendor page read | benchmark only | **None — unreviewed** | Licence and terms for price files unchecked; commercial competitor, so any collection needs explicit written rights |
| Medscape | reference.medscape.com | No (About page only) | Public About page read | benchmark only | **None — unreviewed** | Proprietary content; licensed third-party inputs; no reuse licence; research says no copying |
| DailyMed (NLM) | dailymed.nlm.nih.gov | No (About page only) | Public About page read | context only | **None — unreviewed** | Terms per data set and per media not checked; US scope; labels not reviewed by NLM before publication (research note); evidence input would need clinical review (AI-03) |
| RxNorm (NLM) | nlm.nih.gov/research/umls/rxnorm | No (overview only) | Overview read | terminology only | **None — unreviewed** | Some source vocabularies carry extra licences; US scope excludes many product categories |
| NHS Medicines A–Z | nhs.uk/medicines | No | Index read | benchmark only | **None — unreviewed** | UK content rights need independent assessment; research says no copying of clinical content |

**Summary:** 7 sources, 0 authorized, 7 with `legal_review_required = true`. Every source needs a written owner decision plus, where required, legal review, before any grant is recorded. None of them has an observed terms clause.

## 5. Existing PR and design warnings

- PR #38 (source intelligence, `c956d569`) is **not merged, not cherry-picked and not reviewed as a merge candidate here.** Its rights gate (`sources/intelligence/registry.py`) is database-backed and fail-closed, and was already reviewed in `AI04_SOURCE_RIGHTS_AND_ATTRIBUTION_REPORT_2026-12-28.md`. That review found open gaps that this register does not close: no review independence between check starter and finding reviewer, no retention period, and mutable `ExternalRecord` rows. Those gaps stay open.
- PR #38's provisional thresholds (`MAX_DROP_RATIO`, `MAX_CHANGE_RATIO`, and others) were not derived from observed Iranian data. They stay owner decisions.
- No automatic collection, crawler or external API call was enabled to demonstrate a connector.

## 6. Open owner and legal decisions (blockers)

1. For each source: does DarooBank want to use it, for which use case (section 2, row 5)? Owner decision required.
2. For each source: obtain the official terms, or a written permission, and record the clause and its hash. Legal review required.
3. Whether any source is to be stored, cached, transformed, displayed or redistributed. Each action is a separate decision.
4. Whether a DB-backed grant store is wanted (AI-02 schema request).
5. Attribution wording for any source that requires it.
6. Retention and expiry-revalidation periods for grants.

## 7. Ownership boundaries

- AI-04 owns this register, the policy, and the registry.
- AI-02 owns shared schema. The request is in `docs/AI02_SCHEMA_REQUEST_SOURCE_GRANTS.md`.
- AI-03 owns clinical content. A source grant is not clinical approval.
- AI-05 owns price approval and publication. A source grant is not price approval.

## 8. Verdict

- **Technical implementation:** default-deny policy, strict registry loader, point-of-use guard, and tests that refuse every source with no grant. Tests are listed in the commit report.
- **Legal authorization:** **none.** No source is authorized. All seven remain unreviewed and blocked.
- This document is not legal clearance on behalf of the company or its advisers.

## 9. Test results (commit `source_rights`)

- `python3 -m unittest source_rights.test_policy`: 25 tests, OK.
- Repository census suites (`daroobank.test_architecture_hosting_plan`, `test_data_governance_plan`, `test_backup_operating_service_plan`, `test_ci_supply_chain_plan`, `test_secrets_access_plan`, `test_document_links`, `test_adr_index`, `test_command_documentation`, `test_environment_documentation`), run with `manage.py test --settings=daroobank.synthetic_test_settings`: 258 tests, 23 failures.
  - 21 of these failures already exist on the branch without this change (count pins that earlier rounds left out of step).
  - 2 are new and come from the two new markdown documents: `test_document_links.DocumentSetTests.test_the_document_set_is_pinned` (287 != 285, pin shared by eight other suites) and `test_no_document_is_orphaned` (nothing links to the new documents). Fixing them means moving the shared pins and the link census, which belongs to the owner of those suites and AI-00. This change does not do it.

## 10. Source-data-flow inventory (Candidate 691b965, read-only review)

Every path below can take a `source_name` and `source_url` supplied by a person, or an external-origin row, into the database or onto a public page. None is wired to `source_rights` yet. Wiring them is blocked, as section 11 explains.

| # | Entry point | Operation | Origin the path declares | Actions it needs | Status |
|---|---|---|---|---|---|
| 1 | `catalog/staff_views.upload` → `catalog/intake.stage_products` / `stage_product_with_receipt` | product CSV staging | `source_name`, `source_url` | store, transform | NOT GATED |
| 2 | `catalog/manual_views.csv_import` → `catalog/manual_entry` | owner CSV aid (creates unpublished records) | `source_name`, `source_url` | store, transform | NOT GATED |
| 3 | `catalog/manual_views.create` / `edit` → `catalog/manual_entry.create_presentation` | manual entry with source fields | `source_name`, `source_url`, `verified_at` | store | NOT GATED |
| 4 | `pricing/importer.stage_csv` (via `pricing/staff_views` upload, `pricing/pipeline.run_authorized_price_import`, and `stage_price_csv` command) | price CSV staging | `source_name`, `source_url`, `rights_attested` flag | store, transform | NOT GATED; `rights_attested` is an operator assertion, not evidence |
| 5 | `pricing/approvals` `create_draft` / publish → `PriceObservation` | price observation creation and publication | candidate's source fields | store, transform, display | NOT GATED |
| 6 | `templates/prices.html`, `partials/price_observation.html` | public price display | observation source fields | display | NOT GATED |
| 7 | `templates/presentation_detail.html` | public product page shows source name and link | presentation source fields | display | NOT GATED |
| 8 | `templates/search.html` | public search result cards | presentation fields | display | NOT GATED |
| 9 | `catalog/identity.*` (`create_ingredient`, `create_formulation`, `create_product`, `create_package`) | identity records with claimed source | `source_name`, `source_url` on the record | store | NOT GATED |
| 10 | `clinical/evidence.py` reference assertions | literature/reference intake (AI-03) | reference fields | store, display (staff) | NOT GATED; clinical review is AI-03's, not source rights |
| 11 | `sources/` ledger (`SourceClaim`) | staff-entered source claims | `source_url`, `evidence_url` | (none; records only) | records assertions; does not gate anything |
| 12 | `source_rights/` | policy, registry, guard | — | all six actions | implemented, unwired |

**Origin distinction** (required by the mission and not yet encoded in the schema): first-party staff-authored text, synthetic test data, owner-supplied files, external-source data, clinical literature and price observations from official or commercial sources. The Candidate schema records no origin field, so the application cannot tell these apart at rest. That is an AI-02 schema dependency, not something this branch can infer.

## 11. Why the gate is not yet wired

- The Candidate tests call these paths about 80 times, using synthetic `example.org` sources. A fail-closed gate at these points refuses every one of them. Keeping those tests green would need either a test-only grant bypass or the origin schema. A bypass is the thing the mission forbids, so neither was added.
- Persistence is not available: the grant table is an AI-02 request, and AI-02 is not reachable from this session.
- Wiring every path is therefore a coordinated change across AI-01 (UI), AI-02 (schema), AI-05 (price), and AI-03 (clinical). It is listed as the remaining dependency.

## 12. Official NFI investigation (status: NOT VERIFIED)

- Direct fetches of `https://irc.fda.gov.ir/nfi` and `https://nfi.ttac.ir/` **failed** from this sandbox. Neither was read.
- Secondary public sources say the register is reachable only from inside Iran (a third-party GitHub comment, not verified); that research has used the `irc.fda.gov.ir/nfi` price pages since 2019; and that a news report dated November 2026 announced the official "national drug information system" at `nfi.ttac.ir`.
- Secondary sources also name a separate IFDA sales database, `publicbi.fda.gov.ir` (Amarnameh). It is not evaluated here.
- No secondary source provided terms, an API, an export, or a licence. Reuse, storage, caching, display and redistribution are therefore **unknown**. Nothing is inferred from public accessibility.
- Draft permission requests (Persian and English) are saved as an untracked workspace file and have **not** been sent. They need owner approval.

See also: [AI-02 schema request](AI02_SCHEMA_REQUEST_SOURCE_GRANTS.md).
