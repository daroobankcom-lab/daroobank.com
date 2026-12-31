# AI-07 source status

Verification date: **2026-12-31** (UTC). Scope: the official Iranian medicine catalogue and price sources. This page records what was observed, what is only reported, and what is not authorised. It is not a legal opinion, and no statement here is permission to collect, store or republish anything.

## Source register

| Key | Address | Observed on 2026-12-31 | Access status |
|---|---|---|---|
| `nfi_legacy` | <https://irc.fda.gov.ir/nfi> | Direct fetch returned **HTTP 500** from the verification tool. Redirect behaviour not observed. `/robots.txt` not retrieved. | `blocked_not_authorized` |
| `nfi_current` | <https://nfi.ttac.ir/> | Direct fetch returned **HTTP 500** from the verification tool. Named as the new official NFI address in press reports (IRIB news item dated 2026-11-23; a mirrored article describes it as a national drug-information system with multi-parameter search). | `blocked_not_authorized` |
| `owner_export` | a file supplied by the source owner | Not applicable until an owner supplies one. | `owner_export_only` (requires a manifest with an AI-04 authorisation reference) |

The registry lives in `catalog/acquisition/source_status.py`; `python -m catalog.acquisition.cli status` writes the same status to `.cache/acquisition/source_status.json`.

## What is verified and what is only reported

**Verified (from primary pages):** none. Neither NFI address could be read from this environment, so no field, export, API, pagination, price category or terms-of-use claim has been verified against the live interface.

**Reported by official IFDA notices (secondary text, not re-verified):**

- An IFDA notice dated 2017-04-03 (`https://www.fda.gov.ir/fa/جزییات-خبر?id=12347`) says the approved list and prices of dispensable drugs are searchable in the NFI system at `http://irc.fda.gov.ir/nfi`.
- An IFDA item (`http://www.fda.gov.ir/item/3712`, dated 2017-03-01) says that, from that date, insurers and distributors are to report drug prices only through web services of the Organization. It states that public price queries on `irc.fda.gov.ir/nfi` are possible only after the registration particulars are entered in the system. It also says prices are published after the relevant commission approves them.
- A 2022 press item quotes the same legacy address and lists the fields a user can see: price, dosage form, administration, adverse effects, interactions, warnings, manufacturer, distributor and similar products.

**Reported by press in late 2026 (secondary, unverified):**

- The new system is said to support search by brand name, generic name, ATC code, price and IRC.
- A press article describing the new site says a drug page shows a consumer price, package count, licence holder, indications, adverse effects and interactions, and that the site is free and linked from the FDA site.
- The TTAC application is said to show a per-package consumer price and a unit price in a drug-information section.

These reports conflict with nothing observed here, but none of them has been checked against a working page. Press text is not an official technical specification.

## Unresolved questions (blocking)

1. Whether either address is currently the operating interface, and whether `irc.fda.gov.ir` redirects to `nfi.ttac.ir`.
2. Whether the public search works without registration, and whether any page is gated.
3. Whether an official export, documented API or authorised data feed exists. None was located.
4. Field list, IRC format, price categories, currency and unit declarations, effective dates and discontinued/suspended status markers.
5. Terms of use, robots policy, rate limits and redistribution rights. None retrieved.
6. Owner and contact for the source, and a written AI-04 decision.

## Other sources noted in the repository

`docs/DATA_SOURCES.md` already records TTAC, Payam Daroosaz (private, commercial), Medscape (proprietary), DailyMed (US labels, not Iranian registration), RxNorm (US terminology, licence terms) and NHS Medicines A–Z (UK context). None of them has been used by this pipeline.

## Access decision

No automated retrieval is implemented or enabled for any NFI address. `catalog/acquisition/adapters/blocked.py` raises `SourceNotAuthorized` before any network access. The only accepted input is an owner-supplied CSV with a manifest that carries an authorisation reference; the pilot used synthetic data only, so no live data has been ingested.

Back to the [acquisition overview](AI07_OFFICIAL_CATALOG_ACQUISITION.md).
