# 0245 — advisory official source intelligence behind an explicit authorization gate

Date: 2026-12-22
Status: development-only implementation; no source is authorized or contacted
Suite: `sources/test_intelligence_detection.py`, `sources/test_intelligence_lifecycle.py`, `sources/test_intelligence_pages.py`, `daroobank/test_staff_inflight_intelligence_writes.py`

## Context

The owner enters the medicine catalog by hand and wants to know when an official list changes. The [crawler design](../CRAWLER_ARCHITECTURE.md) described adapters, checkpoints and fail-closed handling, but no registry, run history or notification existed. The `sources` ledger records unverified claims and says plainly that a claim is not permission.

No permitted API, reuse terms or stable export was found for the Iranian drug list or TTAC ([data sources](../DATA_SOURCES.md)). Building a connector for either would assume rights nobody has confirmed.

## Decision

1. **Extend `sources`, do not add an app.** Eight models live in `sources/intelligence/` with migration `sources/0002_source_intelligence`. It only creates tables.
2. **Authorization is a separate, expiring decision.** A claim review cannot approve anything, so `SourceAuthorization` records who authorized a specific URL, method, coverage and field set. It cites a claim recorded by someone else and is voided when its scope changes.
3. **Three access methods: CSV export, JSON export, HTTPS JSON API.** No scraping method exists. A new source starts as `undetermined` and cannot run.
4. **Stage, then compare whole deliveries.** An outage or partial read cannot look like removed medicines.
5. **Hold implausible deliveries for a person** instead of raising hundreds of findings or discarding the data.
6. **Findings carry evidence, not foreign keys to the catalog.** Internal IDs appear only as evidence, and no code path writes the catalog.
7. **Deduplicate by episode.** The same outage or change produces one finding however often it is retried.
8. **Scheduled reads act under the source authorization, not a user.** `check_official_sources` is read-only without `--apply`, and no scheduler is installed.

## Alternatives

- **Reuse `ImportReceipt` and `ProductCandidate`.** Rejected: candidates are proposals for the catalog, and the owner's policy is that monitoring creates no medicine records.
- **Scrape the public search pages.** Rejected: no permission, and robots and terms could not be read.
- **Report removal on first absence.** Rejected: one bad export would raise false withdrawals.
- **Add an HTTP library.** Rejected: the standard library covers one bounded GET without changing the hash-locked dependencies.

## Consequences

- An authorized export can be compared today without network access.
- Nothing can be monitored until the owner obtains permission. That is intended.
- Rows of the last applied state and all findings are kept indefinitely until a retention rule is set.

## Limitations

- Tested with synthetic data only. Hold limits and the JSON contract are provisional.
- No credentials, `.xls` parsing, scheduler, email or push delivery.
- Append-only guards cover ordinary model use, not SQL or bulk operations.
- An authorized user can stop future reads at once, but cannot cancel a request already on the wire.
- Matching uses exact normalized text. It is a clue, not identity verification.
