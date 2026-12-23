# Official source intelligence

Status: development-only implementation, reachable only by staff while `DEBUG` is on. **No real source is registered, authorized or contacted.** Decision: [ADR 0245](ARCHITECTURE_DECISIONS/0245-official-source-intelligence.md). Research on candidate sources: [data sources](DATA_SOURCES.md).

## What it is for

An administrator registers an official source, records who authorized reading it and until when, and compares each delivery with the previous one and with the internal catalog. Differences become findings with evidence, a confidence label and a suggested action.

It is advisory. It never creates or edits a medicine, a price or clinical content. A person who agrees with a finding makes the change by hand elsewhere. `sources/intelligence/` reads `ProductPresentation` in one module, `catalog_match.py`. One test fails if any module there gains a catalog write, and another records every SQL write of a whole workflow and fails if one leaves the feature's own tables.

## Access comes first

Registration grants nothing. A check runs only while all of these hold, and they are checked again before every request, including a retry, before every stored page and before comparison. A running read also stops if its authorization was replaced or its configuration edited:

1. The access method is an authorized CSV export, JSON export or HTTPS JSON API. The default, `undetermined`, never runs. There is no page-scraping method.
2. The latest authorization decision is `allow`, today is inside its dates (at most 366 days), and the authorized URL, method, coverage and column mapping have not changed since. Reading a different external column needs a new authorization, even under the same field name.
3. The decision cites a [source-rights claim](DATA_SOURCES.md#implemented-development-ledger-versus-planned-authorization) for the same official URL that claims collection and storage, is in date and unmodified, and whose latest review is a referral, not a rejection. The person who recorded the claim cannot authorize it.

The gate enforces a named person's decision. It does not establish a legal right.

| Permission (`sources.`) | Allows |
|---|---|
| `view_sourceintelligence` | Read all pages; required by every other permission |
| `manage_sourceintelligence` | Register and configure sources |
| `authorize_sourceintelligence` | Record or withdraw an authorization |
| `run_sourceintelligence` | Upload a file for comparison; a file check always has a named person |
| `review_sourceintelligence` | Review findings; release or discard held checks |

Current catalog values are shown beside a finding only to staff who also hold `catalog.view_productpresentation`.

## How a check runs

1. **Start.** One check per source, under a row lock and a 15-minute lease. A crashed check is closed as `interrupted`; a writer that lost its lease cannot write.
2. **Read.** At most 10 MB per file or page and 50,000 rows. Only mapped columns are kept. Prices and clinical text cannot be mapped. The raw file is not stored.
3. **Stage.** Rows and the checkpoint after them are saved in one transaction. A transient API failure can resume from the last stored page within six hours, up to five attempts.
4. **Compare.** Only a complete delivery is compared. All changes and findings are saved in one transaction.

| State | Meaning | Moves the comparison state |
|---|---|---|
| `applied` | Compared | Yes |
| `duplicate` | Same bytes and configuration as the last applied file | No |
| `held` | Looks wrong as a whole; a person must release or discard it | Only if released |
| `partial`, `failed`, `refused`, `discarded` | Not compared | No |

### API contract

`GET <endpoint>` returns `application/json`: a list of objects, or `{"records": [...], "total": n, "next": "cursor"}`. The cursor is sent back as `?cursor=`. A real API is likely to need its own adapter behind the same runner.

The client sends no credentials, follows no redirects, uses no proxy and connects only to public addresses. One response, headers included, has a fixed total time limit. A transient failure is tried three times with capped, jittered backoff, and `Retry-After` is honoured. JSON that repeats a name inside one object is refused, and a cursor loop of any length ends the read. It does not retry 401, 403, redirects, certificate errors or an unexpected content type.

## What is reported

| Finding | Rule | Confidence |
|---|---|---|
| Possible new entry | Key not seen before and no shared IRC in the catalog | High with an IRC and no similar name; medium without an IRC; low if a similar catalog entry exists |
| Registration identifier changed | IRC differs, or exactly one vanished and one new key share name, maker, form, strength and package | High; medium for the linked case |
| Name, maker or detail changed | A mapped value differs after spelling, case and spacing are normalized; digits are never dropped | High; low if the value only became empty |
| Status changed | The source's own wording changed and its mapped meaning differs | High; low if the wording is not mapped |
| No longer listed | Absent from two different deliveries that each prove they are complete | Medium |
| Listed again | A removed entry returned | High |
| Differs from the catalog | Same IRC, different name, maker, strength or form | Medium |
| Conflicting duplicates, source structure changed | Observed directly | High |
| Check failed, check held, access blocked | One per episode, not one per attempt | High; medium for held |

Confidence is a rule label about how direct the evidence is. It is not a probability and does not say the source is right. An unmapped status is shown as unknown, never as active. Absence from a list is never described as withdrawn or unsafe.

### Guards against false positives

- The first check produces one baseline finding, not one per medicine.
- An absence counts only when the delivery states its total and every counted row is a different accepted entry. A plain list or CSV states no total, so the person uploading it may enter the one the source published. Without a total, new and changed entries are still reported but nothing is reported as removed.
- Incremental sources never imply removal. Neither does a delivery with rejected or repeated rows, or a repeated file.
- Mapping an additional column or editing the status mapping is not reported as a source change. Pointing a field at a different column can be, so expect a held check after that.
- A delivery is held when more than 5% of rows are rejected, more than 20% of entries vanish, more than 30% are new or changed, or an older file is submitted again. These limits are provisional: no Iranian source data was available to derive them. The last three need at least five affected or listed entries.

## Findings page

`/staff/intelligence/` lists open findings with filters for state, kind, importance and source, then each source's health, last successful check, block reason and authorizations ending within 30 days. Notification is in-app only; nothing is emailed.

A review is `acknowledge` or `confirm` (stays open), or `false_positive` or `resolve` (closes). Reviews, findings, authorizations and registry changes are append-only through the models. Direct SQL and bulk operations bypass that guard.

## Failure and recovery

| Situation | What happens | What to do |
|---|---|---|
| Outage or timeout | Last good state is kept; health shows failing | Let the next due run retry |
| Partial read | Not compared; resumed if transient | Same |
| Rate limited | Not contacted again before `Retry-After` (at most a day) or the authorized minimum interval; a refused check does not reset either | Wait, or agree a different rate with the source |
| Mapped column missing | Check fails with a structure finding | Review the mapping, then run again |
| Held check | Nothing is compared | Inspect the sample, then release or discard |
| Authorization expired or changed | Check refused, one finding | Renew the evidence and authorization |
| Crash while comparing | The transaction rolls back | Run again; nothing is duplicated |

To stop a source at once, withdraw its authorization or disable it. A read in progress stops before its next request, and its stored rows are deleted when the check closes or at the next attempt.

## Running due API checks

```bash
python manage.py check_official_sources                  # read-only: lists due sources
python manage.py check_official_sources --apply          # contacts due sources
python manage.py check_official_sources --source CODE --apply
```

The command refuses to run outside `DEBUG` and exits with an error if any check needs attention. No scheduler is installed and nothing runs it automatically. File sources are compared only when a person uploads a file.

## Before a real source is used

1. Obtain written permission from the source owner that covers collection and storage, and record it as a claim.
2. Obtain a sample; confirm which field is a stable key and what the IRC identifies.
3. Convert the official list if needed. It is published as a legacy `.xls` file, which this code does not read.
4. Set hold limits from observed deliveries.
5. If credentials are required, design secret handling first. None exists here.
6. Assign owners for authorization and finding review, and decide when findings and external records are deleted. Nothing deletes them today.
