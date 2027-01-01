# AI-07 clinical evidence policy

This policy governs the clinical drafts prepared for DarooBank by the acquisition pipeline. It does not approve anything. Clinical approval and publication belong to AI-03's governance process.

## Source hierarchy

1. **Iranian official sources**: the Iranian Food and Drug Administration, the Ministry of Health and Medical Education, official Iranian formularies and national guidelines. They establish Iranian regulatory context.
2. **International regulators and government sources**: FDA, EMA, MHRA, TGA, Health Canada, DailyMed, WHO and other national regulators. A foreign label does not prove Iranian registration.
3. **Independent scientific evidence**: PubMed-indexed research, systematic reviews, Cochrane reviews and recognised professional guidelines.

Commercial proprietary monographs (UpToDate, Lexicomp, Micromedex, Medscape monographs) are **not** copied or paraphrased into drafts. They may be used only for functional benchmarking, under a content-reuse licence that is not held.

## Mandatory reference fields

Each reference used by a statement must have: `id`, `title`, `organisation` (or authors), `url` (plain HTTPS, no credentials, query or fragment), `location` (section, table or label heading), `jurisdiction` (IR, US, EU, UK, CA, AU or INT), `evidence_type`, `accessed_on` (ISO date), `verified_resolves` (a human has opened the link). `published_on` and `identifier` (DOI or PMID) are required where they exist.

The code in `catalog/acquisition/clinical/evidence.py` checks these fields. It cannot check whether a citation is accurate or current. A human must.

## Rules

- **No unsupported statement.** A statement without a reference is `INCOMPLETE`.
- **No fabricated citation.** Unverified or unresolvable references block the draft.
- **Jurisdiction.** A claim of Iranian approval requires an IR-jurisdiction source. Otherwise the draft is flagged.
- **Conflicts.** Conflicting references are preserved and flagged for adjudication; they are never resolved silently.
- **Off-label use** must be labelled and reviewed.
- **Outdated evidence.** The validator requires an access date but does not decide what is outdated. Currency is a reviewer judgement, and no age threshold is invented.
- **Patient text.** Individual treatment directives (for example "stop taking", "double the dose") are flagged. Patient text must not give individual prescribing guidance.
- **Two audiences.** Patient and professional sections are separate and must match the draft audience.
- **Never approved.** The maximum outcome is `CLINICAL_REVIEW_REQUIRED`. AI-generated text is a draft, not clinical content.

## Review path (owned by AI-03)

A draft is reviewed by a qualified professional who did not write it, checks each statement against the cited location, and records a decision in AI-03's workflow. Patient and professional drafts are published separately. Withdrawal and periodic re-review are part of the existing lifecycle. This pipeline has no publish call.

## Status of this delivery

No clinical drafts for real medicines have been prepared. The pilot presentations have not been identified from an authorised source, and drafting clinical content for unidentified products would be fabrication. The validator is tested with synthetic drafts only.

Back to the [acquisition overview](AI07_OFFICIAL_CATALOG_ACQUISITION.md).
