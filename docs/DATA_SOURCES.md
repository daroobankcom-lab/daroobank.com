# Data sources, discovery and permissions

Research performed 22 November 2026. Evidence below is not authorization for automated collection or commercial republication. Source rights, terms, robots, rate limits and current accessibility must be rechecked with the owner before ingestion. No credentials or data partnerships are in place.

| Source | Observed/reported capability | Access findings and restrictions | Proposed use |
|---|---|---|---|
| [Iran FDA NFI](https://irc.fda.gov.ir/nfi) | An FDA [systems directory](https://www.fda.gov.ir/fa/ارشیو-مخفی-معاونت-توسعه/اداره-امار-و-فناوری-اطلاعات/سامانه-ها), accessible to search indexing but not directly fetched, lists NFI; a historical [FDA notice](https://www.fda.gov.ir/fa/جزییات-خبر?id=12347) describes a searchable list and approved prices. | Direct fetch and `/robots.txt` returned tool HTTP 500 errors; origin status is unconfirmed. Pagination, API, fields, auth, terms, reuse and current operation unknown. | Seek an official approved feed/export and written publication/retention rights; no connector until verified. |
| [TTAC](https://ttac.ir/) | Same indexed directory identifies TTAC systems; historical FDA notice describes TTAC drug information. | Direct homepage and robots fetch returned tool HTTP 500 errors. APIs, availability/shortage claims, terms and permissions unverified. | Seek official information and authorization; do not imply stock or rely on third-party claims. |
| [Payam Daroosaz](https://payamdaroosaz.com/) | Direct homepage requests Persian/English name or code and advertises price update files; [vendor page](https://payamdaroosaz.com/payam-landing/) describes price and insurance updates. | Private benchmark, not a regulator; results/download contents, API, licence, reuse and gated functions not checked. | Competitive product research; commercial data only under explicit rights and source verification. |
| [Medscape](https://reference.medscape.com/public/about) | Public description covers professional monographs, interaction checker and licensed third-party data. | Proprietary content; no reuse licence obtained. | Functional benchmark only, no copying. |
| [DailyMed](https://dailymed.nlm.nih.gov/dailymed/about-dailymed.cfm) | NLM describes submitted in-use US labels and warns they may not match FDA-approved labels, are not reviewed by NLM before publication and coverage is incomplete. | US-specific, not Iranian regulatory status. Check terms per data/media before reuse. | Potential evidence input under clinical review, never automatic local approval. |
| [RxNorm](https://www.nlm.nih.gov/research/umls/rxnorm/overview.html) | NLM describes normalized US drug concepts and relationships. | Some source vocabularies have additional licensing; US scope excludes many product categories. | Optional terminology mapping, not an Iranian price/product registry. |
| [NHS Medicines A–Z](https://www.nhs.uk/medicines/) | Public patient-oriented medicine index. | UK context and content rights need independent assessment. | UX and editorial benchmark, not copied clinical content. |

## Update, 22 December 2026

Evidence below is from public pages and search excerpts. None of it is permission.

- **Official Iranian drug list.** [Iran University of Medical Sciences' food and drug deputy](https://fdo.iums.ac.ir/فهرست-داروهای-ایران) links a file it titles as the update of the list for Tir 1405, edition 1405/05/05. It is a legacy `.xls` behind a plain-HTTP link with a dated file name, so there is no stable URL. The page states no reuse terms. The file was not downloaded and its columns are unverified.
- **NFI (`irc.fda.gov.ir`).** The page and its `robots.txt` still returned tool HTTP 500 errors, so terms and robots remain unread. A third-party page claims an "export to Excel" button without login; this is unverified. No public API or reuse permission was found.
- **IRC scope.** A system developer's guide describes the 16-digit IRC as the code of a sub-product licence, with several possible under one parent licence. Confirm this with the regulator before treating an IRC as a unique product key.
- **TTAC.** The public inquiry checks one package at a time by its unique or authenticity code. A keyed web service exists for insurers and the ministry, for prescriptions and authenticity rather than a drug list; its document asks not to be distributed, so it is not described further here. Neither is a drug-list feed.

**Position:** the realistic route is a written request for an approved periodic export, which an administrator would upload. Until then every Iranian source stays `undetermined` in the [source registry](SOURCE_INTELLIGENCE.md) and cannot be read. Third-party copies and scrapers of these systems are not evidence of permission and must not be used.

## Acquisition checklist

1. Record owner, contact, official status evidence, specific licence/permission, allowed uses/fields, attribution, redistribution, geography, duration and renewal.
2. Verify API/exports, robots, terms, authentication, permitted collection frequency and limits; retain date and evidence of approval. Rights can be revoked, so expiry disables new collection/publishing pending review.
3. Obtain representative authorized samples and record identifier semantics, unit/currency and effective date definitions; resolve ambiguous IRC scope and packaging.
4. Assess accuracy, completeness, latency, update cadence, historical coverage, conflict resolution and access constraints. Never assume registration implies availability.
5. Perform legal and clinical review; test adapter with sanitized permitted fixtures; enable manual approval first. Keep source ownership and permissions distinct from source claim accuracy.


## Implemented development ledger versus planned authorization

The development-only `sources` ledger records unverified assertions, evidence URL references, claimed scopes and optional dates; another staff user can record preliminary triage. It does not fetch evidence, verify rights, issue approvals, enforce expiry or gate the existing CSV intake and review. A product/price candidate page can show capped exact-URL hints to separately authorized staff; absence or presence of an assertion proves nothing. The acquisition checklist above remains a future operational requirement, not an implemented enforcement mechanism. Never use synthetic ledger entries as evidence of a real licence.
