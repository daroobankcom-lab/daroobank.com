# The data and clinical governance plan, and what this repository can enforce about its own records

`docs/PHASE1_RELEASE_EVIDENCE.md` leaves this gate open in one cell: *"**Open:** qualified
legal/privacy and clinical governance, source rights, retention, protected audit and explicit
publication approval. No clinical or pricing accuracy is established here."* Five promises, and
the row beside it already carries what
[ADR 0229](ARCHITECTURE_DECISIONS/0229-attribution-gap-plan.md) measured about attribution,
including *"no code path publishes a presentation or sets its verification date at all"*.
Attribution is not repeated here. This plan measures the other five: whether a qualified human can
be named, whether a source right can be recorded and enforced, whether a record can be kept for a
stated period, whether an audit record can be protected, and whether publication can be approved
by someone.

`docs/CLINICAL_CONTENT_STANDARDS.md` states the whole workflow in one sentence, and that sentence
is the most useful instrument in the repository, because every clause of it can be checked:
*"Draft → evidence attachment → qualified pharmacist/medical review → editorial approval →
publication → scheduled re-review; rejection returns to draft. Author and final reviewer must be
different people. Each action has actor, time, reason and version. The publication shows
author/reviewer qualifications, last reviewed and next review policy; urgent regulatory changes
trigger earlier review. Corrections create a new immutable version, link the prior version and log
reason; urgent withdrawal immediately removes affected claims from public access while preserving
controlled audit. Source/licence expiry or unresolved serious contradictions triggers review or
withdrawal."*

The source-rights document is equally plain about itself. `docs/DATA_SOURCES.md` opens with
*"Evidence below is not authorization for automated collection or commercial republication"* and
closes its ledger section with *"It does not fetch evidence, verify rights, issue approvals,
enforce expiry or gate the existing CSV intake and review."* `docs/SECURITY.md` hands retention
outward: *"Retention periods and deletion exceptions are pending legal decision, not invented
here."* `docs/ASSESSMENT.md` hands the whole subject outward: *"Professional verification,
privacy, retention, hosting and telehealth regulation require qualified Iranian legal and
professional review; do not assume compliance."* `docs/ROADMAP.md` names the same missing
authority in its consultation row: *"Qualified Iranian counsel, professional verification and
incident operations"*.

Four records had already measured pieces of this surface and each recorded what it left alone.
[ADR 0122](ARCHITECTURE_DECISIONS/0122-publication-verification-date-constraint.md) put the
publication rule into the database and proved that selected invalid `QuerySet.update`, SQL,
`bulk_create` and `bulk_update` paths fail with `23514` — and titled itself *"Not a publication
approval or production migration plan."*
[ADR 0229](ARCHITECTURE_DECISIONS/0229-attribution-gap-plan.md) counted the write paths that name
nobody. [ADR 0221](ARCHITECTURE_DECISIONS/0221-no-read-audit.md) established that nothing records
a read, and [ADR 0227](ARCHITECTURE_DECISIONS/0227-read-audit-plan.md) costed a read audit, which
is a different subject from protecting a write.
[ADR 0236](ARCHITECTURE_DECISIONS/0236-database-connection-plan.md) and
[ADR 0238](ARCHITECTURE_DECISIONS/0238-secrets-access-plan.md) established that every connection
this application makes uses the cluster's one login role, a superuser that owns all 43 tables (33 at ADR 0239 measurement).
Three older records stated the audit consequence in prose without ever measuring it:
[ADR 0013](ARCHITECTURE_DECISIONS/0013-synthetic-package-revisions.md) (*"Bulk ORM/SQL and
privileged direct writes"*),
[ADR 0014](ARCHITECTURE_DECISIONS/0014-synthetic-component-revisions.md) (*"A privileged writer
can bypass"*) and [ADR 0065](ARCHITECTURE_DECISIONS/0065-price-detail-payload-gate.md) (*"a
privileged writer may change structured values and recompute the unkeyed digest"*), while
[ADR 0072](ARCHITECTURE_DECISIONS/0072-postgresql-foreign-key-behavior.md) counted foreign keys
and warned that its diagnostic *"does not infer or validate the ORM policy"*.

So the gap is not that nobody noticed. It is that the enforcement surface behind five governance
promises had never been measured as one thing: which layer stops which act, what the documents
promise with nothing behind them, and what each missing mechanism would cost. That measurement is
below, and it is the whole of this delivery. No option is chosen, no owner is named, and nothing
in the application is changed.

## What is true today, measured

### The environment behind every number

PostgreSQL 16.2 — the version `postgres:16` gives CI and the version
[ADR 0236](ARCHITECTURE_DECISIONS/0236-database-connection-plan.md) measured — from a stock
`initdb` cluster with `trust` authentication and `listen_addresses = '*'`, one login role, a
superuser, which is the same shape the merged records describe. Django 5.2.19. Database facts were
measured on the synthetic test database that `daroobank.synthetic_test_settings` creates and
destroys per run, so no fact here depends on data anybody produced by hand. Behavioural facts were
measured by calling the project's own service functions with the repository's own example files
(`examples/product_candidates.synthetic.csv`, `examples/price_candidates.synthetic.csv`), not a
reconstruction of them. Tree facts at ADR 0239 measurement came from the 753 tracked files standing before that delivery,
and from the 756 files that delivery left behind: 276 documents under `docs/`, 239 decision
records, 246 test modules, 55 routes of which 43 were staff routes, 12 management commands and 33
tables. On the current tree (after ADRs 0242–0245): 797 tracked files, 286 documents under `docs/`,
245 decision records, 252 test modules, 69 routes of which 54 are staff routes (and 15 non-staff),
13 management commands, 34 project models and 43 tables. Phrase counts over documents are stated against the 271 this delivery does not write,
because a sentence written here would otherwise move its own count.

### The standard's own sentence, clause by clause

| The clause | What enforces it | Measured |
| --- | --- | --- |
| *"Author and final reviewer must be different people"* | nine guards in four apps (six at ADR 0239 measurement) | enforced — self-review refused twice, cross-review accepted; ADR 0243 extends SoD across editorial approval, publication and re-review |
| *"Each action has actor, time, reason and version"* | review, decision and clinical publication models hold actor, `created_at`, reason and/or digest | enforced for reviews, price-observation decisions and `ClinicalPublication`; legacy `ProductPresentation` still holds none |
| *"The publication shows author/reviewer qualifications"* | clinical publications show the approving reviewer's recorded profession (ADR 0245); nothing for the author or for catalog rows | 14 columns on `ProductPresentation`, 0 naming an account, 0 naming a qualification |
| *"last reviewed and next review policy"* | `verified_at`, nullable on `ProductPresentation`; `review_due_at` on clinical publications/re-reviews | a date is required to publish catalog rows; 2 clinical due-date fields exist; public reads stop 90 days after the due date (ADR 0245), but notices need an operator to run a command |
| *"urgent regulatory changes trigger earlier review"* | nothing | 0 triggers, 0 event triggers, 0 schedulers |
| *"Corrections create a new immutable version, link the prior version and log reason"* | 23 models refuse an edit and a delete (14 at ADR 0239 measurement) | enforced at the model layer; bypassed at four others |
| *"urgent withdrawal immediately removes affected claims from public access"* | synthetic `ClinicalPublicationWithdrawal` and supersession (ADR 0243) | development-only clinical routes publish and withdraw synthetic clinical publications; legacy `ProductPresentation` still has 0 publish or withdraw routes |
| *"Source/licence expiry … triggers review or withdrawal"* | a display label | staging and presentation publication both succeeded under an expired, rejected claim |

Of the six workflow steps the first sentence promises, three had routes at ADR 0239 measurement:
draft (7 routes), evidence attachment (1) and review (5), while editorial approval, publication
and scheduled re-review had 0. Under ADR 0243, synthetic clinical editorial approval (`'approve'`
review), publication (`staff/clinical/<int:pk>/publish/`), withdrawal
(`staff/clinical/publications/<int:pk>/withdraw/`) and re-review routes now exist alongside the five
review routes (`staff/clinical/<pk>/review/`, `staff/sources/<pk>/review/`,
`staff/catalog/identity/package/<pk>/review/`, `staff/products/<pk>/review/` and
`staff/prices/<pk>/review/`), while legacy `ProductPresentation` still has 0 publish or withdraw
routes; only the clinical ones ask a recorded qualification (ADR 0245).

### A qualification is recorded for clinical reviewers only

At ADR 0239 measurement a qualification could not be written down at all. [ADR 0245](ARCHITECTURE_DECISIONS/0245-clinical-statement-evidence-and-reviewer-qualification.md)
added `ClinicalReviewerQualification`: one staff member states another's profession and the basis for
it, with an end date. It is a recorded claim, not verification, because nobody here can check a licence.

Today 179 project lines (25 at ADR 0239 measurement) contain one of `pharmacist`, `physician`, `qualification`, `profession`,
`licence`, `license`, `credential` or `certif`. Outside the clinical qualification code every one of them is a comment about a session
credential racing a point-in-time check, a disclaimer that an instrument is *"not a
certification"*, or the word `professional` as a draft's *audience* (in `clinical/models.py`). Two lines disclaim the idea outright: `catalog/identity.py:309`
says *"Existence only, separate unlocked read; not identity or qualification proof."* and
`clinical/inspection.py:29` says *"Existence is a separate current observation, not identity or
qualification."*

| What could hold a qualification | Count |
| --- | --- |
| fields on the user model beyond Django's own | 0 — the fields are date_joined, email, first_name, id, is_active, is_staff, is_superuser, last_login, last_name, password, username |
| model fields anywhere named for a profession, licence, credential or role title | 6, all in `clinical/models.py` (0 at ADR 0239 measurement) |
| groups in a freshly migrated database | 0 |
| permissions in that database | 73, of them 10 custom (63 and 5 at ADR 0239 measurement) |
| custom permissions | `review_clinicaldraft`, `review_identityworkspace`, `review_pricecandidate`, `review_productcandidate`, `review_sourceclaim`, plus `approve_clinicaldraft`, `publish_clinicaldraft`, `withdraw_clinicalpublication`, `review_clinicalpublication` (ADR 0243) and `manage_clinicalqualification` (ADR 0245) |
| of the 5 review permissions, help texts that claim more than triage | 1 (`review_clinicaldraft` says *"editorial"* under ADR 0243; the other 4 say *"preliminary"*, down from all 5 at ADR 0239) |
| `django.contrib.admin` | not installed, and `daroobank/test_no_django_admin.py` pins that |

Meanwhile the documents ask for a qualified human constantly. Over the 271 documents this delivery
does not write, 12 say `qualified`, 23 say `clinical review`, 8 say `legal review`, 6 say
`sign-off`, 7 say `clinical governance`, 12 say `consent` and 3 say `data classification`. The
clinical register can only say that a colleague vouched for a reviewer; there are still 0 groups, no
legal or privacy role, and no authority that confirms a profession.

### Separation of duties is the one control that behaves like a qualification requirement

Nine guards refuse an account the record it wrote, across four apps (six at ADR 0239 measurement):

| Site | Refuses |
| --- | --- |
| `catalog/intake.py:191-192` | reviewing a candidate one staged |
| `catalog/identity.py:560` | reviewing an identity graph one authored |
| `clinical/services.py:242` | reviewing a draft one authored (line 214 at ADR 0239) |
| `clinical/services.py:253` | reviewing a draft whose evidence one contributed (line 225 at ADR 0239) |
| `clinical/publications.py:560` | publishing or acting against one's own clinical draft (ADR 0243) |
| `clinical/publications.py:569` | publishing clinical evidence one contributed or checked (ADR 0243, ADR 0245) |
| `clinical/statements.py:517` | checking a source on a draft one authored or contributed to (ADR 0245) |
| `pricing/reviews.py:106-107` | reviewing a price candidate one staged |
| `sources/services.py:156-157` | reviewing a claim one recorded |

Measured on the synthetic database with two staff accounts holding the same nine permissions and
neither a superuser: `review_claim` by the account that recorded the claim raised
`PermissionDenied`; `review_product` by the account that staged the candidate raised
`PermissionDenied`; the same review by the second account was accepted and created a review row.
This is the strongest governance mechanism in the tree, and it is a mechanism about *who is not
allowed*, never about *who is qualified*: the second account needed a permission, not a
profession.

### Source rights are one boolean, and the ledger that could hold them decides nothing

The ledger can represent a great deal. `sources.SourceClaim` has 13 fields — source_name,
source_url, owner, evidence_url, evidence_note, claims_collection, claims_storage,
claims_publication, starts_on, expires_on, payload_sha256, a `PROTECT` recorded_by and recorded_at
— and its own docstring limits it: *"A recorded assertion and evidence reference, not permission
to use a source."* `SourceClaimReview` adds 7 more fields and stores the claim's digest. Three
service docstrings say the same thing from three angles: `related_claims` returns *"capped visible
hints, never a permissions decision"*, `date_label` says *"Dates describe the claim, not
authorization or verified validity"*, and the module header says *"Internal source-rights
assertions, never authorization or source access."*

What the acquisition checklist in `docs/DATA_SOURCES.md` asks for is wider than that. Its first
step requires owner, contact, official status evidence, a specific licence or permission, allowed
uses and fields, attribution, redistribution, geography, duration and renewal — ten attributes.
Four are representable: owner, status evidence, allowed uses (as three booleans, not fields), and
duration. Contact, the specific licence, attribution, redistribution, geography and renewal have
nowhere to go.

The attestation that gates staging is a boolean, and it is enforced:

| Gate | Refusal |
| --- | --- |
| `catalog/intake.py:124` | `IntakeError('برای ثبت باید مجوز ذخیره داخلی را اظهار کنید.')` |
| `catalog/intake.py:195` | `ReviewConflict('اظهار مجوز یا ثبت‌کننده در دسترس نیست.')` |
| `pricing/importer.py:248` | `ImportValidationError('Staging requires an explicit source-rights attestation.')` |
| `stage_price_csv --commit` without `--attest-authorized` | `CommandError('Staging requires --attest-authorized; do not import data without permission.')` |

Neither staging path mentions the ledger at all: `catalog/intake.py` and `pricing/importer.py`
contain zero occurrences of `SourceClaim`, `related_claims`, `expires_on` or `claims_publication`.
The only cross-app callers of `related_claims` are three staff views that render hints
(`catalog/staff_views.py:122`, `clinical/staff_views.py:281`, `pricing/staff_views.py:128`) and
the synthetic restore fixture.

Then the disconnect was measured end to end, on the synthetic database, through the project's own
functions. A claim was recorded with `record_claim` for `https://example.invalid/lane-f-source`,
with `claims_publication=False`, `starts_on=2025-01-01` and `expires_on=2025-06-30`, and a second
account rejected it with `review_claim`; `date_label` reported `expired`. With that claim sitting
in the ledger, rejected and expired:

| Attempt | Result |
| --- | --- |
| `stage_products(commit=True, rights_attested=True)` | created 2 candidates, both `source_rights_attested=True` |
| `stage_products(commit=True, rights_attested=False)` | refused, as the table above says |
| `stage_csv(commit=True, rights_attested=True)` | created 2 price candidates, both attested |
| `stage_csv(commit=True, rights_attested=False)` | refused |
| publish four presentations from the same source URL | all four accepted and served |

The boolean is a promise the operator makes about themselves. The ledger is a note nobody reads at
the moment it would matter.

### Publication approval is a non-null timestamp

The rule is real and it is enforced at every layer this project can write from.
`catalog/models.py:30` carries
`CheckConstraint(condition=Q(published=False) | Q(verified_at__isnull=False), name='catalog_published_requires_verified')`,
which the database stores as `CHECK (((NOT published) OR (verified_at IS NOT NULL)))`, and
`:36-37` raises
`ValidationError({'verified_at': 'Published products need a verification date.'})`.

| Attempt to publish without a verification date | Stopped by |
| --- | --- |
| `ProductPresentation.objects.create(published=True)` | the model |
| setting `published = True` on a saved instance, then `save()` | the model |
| `bulk_create()` of the same row | the database |
| a raw SQL `INSERT` of the same row | the database |
| `QuerySet.update(published=True)` over unverified rows | the database |

That is [ADR 0122](ARCHITECTURE_DECISIONS/0122-publication-verification-date-constraint.md)'s
measurement, reproduced once here so the two halves sit together. What that record did not measure
is what the accepted path accepts. Publishing *with* a date succeeds at every layer, and the date
is not constrained in any way:

| `verified_at` | Result |
| --- | --- |
| now | accepted, and served publicly |
| 3000-01-01 | accepted, and served publicly |
| 1970-01-02 | accepted, and served publicly |
| 2024-01-01, before the source claim began | accepted, and served publicly |

All four rows came back from `catalog.services.public_candidates()`, which filters
`published=True`, `verified_at__isnull=False`, an `https://` source URL and a non-empty source
name, and all four passed `is_public_presentation()`. The word `sources` does not appear in
`catalog/services.py`: the public read path never consults the rights ledger, so the rejected,
expired claim above withheld nothing from a public page.

The published row itself carries no governance information. `catalog_productpresentation` has 14
columns — id, name_fa, name_en, manufacturer, strength, dosage_form, package_description, irc,
irc_normalized, source_name, source_url, verified_at, published, search_text. Zero of them name an
account, zero name a right, licence, attestation, approval or claim, and the table has zero
foreign keys. It is also the one governance row that can be edited in place:
`ProductPresentation.save()` contains `pk` logic, but that logic maintains the `search_text` and
`irc_normalized` projections under `select_for_update()` and refuses nothing. For legacy catalog presentations, no route publishes
and no route withdraws ([ADR 0229](ARCHITECTURE_DECISIONS/0229-attribution-gap-plan.md) decision
1), so the only writers of `ProductPresentation.published` are a shell, a management command that does not exist, or
SQL (whereas ADR 0242 and ADR 0243 add explicit publication workflows for pricing observations and synthetic clinical drafts). Three documents outside this delivery contain the phrase `publication approval`, and each of
the three is saying it has not happened.

### Protected audit: fourteen models refuse, and four layers do not

Twenty-three models refuse an in-place edit and a delete at the model layer, with 46 guard messages
between them (14 models and 28 guard messages at ADR 0239 measurement): ClinicalDraft, ClinicalDraftReview, ClinicalReferenceAssertion,
FormulationComponent, IdentityPackageReview, IdentityPackageRevision, ImportReceipt,
ImportReceiptItem, PriceCandidateReview, PrivateIdentityRecord, PrivateIdentityRevision,
ProductCandidateReview, SourceClaim and SourceClaimReview, joined by `PriceObservationDecision`
([ADR 0242](ARCHITECTURE_DECISIONS/0242-price-observation-publication.md)) and by `ClinicalPublication`,
`ClinicalPublicationWithdrawal` and `ClinicalPeriodicReview` (ADR 0243), and by `ClinicalStatement`, `ClinicalStatementCitation`,
`ClinicalCitationCheck`, `ClinicalReviewerQualification` and `ClinicalReviewNotice` (ADR 0245). Their words are consistent — *"Review
records cannot be edited; add a new review instead."*, *"Source claims cannot be deleted through
this model."*, *"Import receipts cannot be edited through this model."*

Each guard was then attacked from the layers that do not call it, on rows created outside the
attempt's own transaction so that a refusal could not remove the state the next attempt needed:

| Attempt | Result |
| --- | --- |
| `review.save()` on an existing review | refused by the model |
| `review.delete()` on an existing review | refused by the model |
| `QuerySet.update()` of that review's decision and reason | **allowed**, 1 row rewritten |
| `QuerySet.delete()` of that review | **allowed**, `(1, {'catalog.ProductCandidateReview': 1})` |
| raw SQL `DELETE` of that review | **allowed**, 1 row |
| raw SQL `UPDATE` of the candidate the review attests | **allowed** — the payload then digested to `ffffffff…` while the review still attested `0a80ef49…`, a mismatch nothing recomputes |
| `candidate.delete()` while a live review points at it | refused by `PROTECT` |
| `SET CONSTRAINTS ALL DEFERRED`, then delete the review and the candidate | **allowed**, both rows gone in one transaction |

Nothing on the database side objects to any of it. The synthetic cluster holds 0 non-internal
triggers, 0 event triggers, 0 rules, 0 row-level security policies, 0 tables with row-level
security enabled and 0 grants to a role other than the owner. It holds 71 CHECK constraints and 76
foreign keys, and all 76 foreign keys are `NO ACTION`, deferrable, and deferred at session start —
which is why the last row of the table above works: `PROTECT` is a Django collector behaviour
sitting on a deferrable constraint.

The digests that make an audit record describe what it reviewed are numerous and never re-checked
at write time. Thirty-eight model fields hold a digest (24 at ADR 0239 measurement). Twenty project lines compare one to
another, 16 of them outside `daroobank/synthetic_restore_fixture.py`, and outside the clinical release path every one is a read-time
classification: the four `review_inspection` modules return `'same'` or `'different'`,
`clinical/evidence.py:57` decides whether an item still belongs to its draft,
`pricing/reviews.py:67` and `catalog/comparisons.py:24` decide whether a candidate still matches
what a reviewer saw. None of those recomputes, repairs or refuses; the clinical review, source-check and release steps do refuse on a mismatch (ADR 0243, ADR 0245). No record chains to the one before it:
the six lines in project code matching `chain`, `previous` or `merkle` are one docstring, two
command-line help strings and three comments. Read auditing — who looked at any of this — is a
separate measured absence ([ADR 0221](ARCHITECTURE_DECISIONS/0221-no-read-audit.md)) with a
separate costed plan ([ADR 0227](ARCHITECTURE_DECISIONS/0227-read-audit-plan.md)).

### Retention: one constant, debug-gated, for login windows

The whole of retention in this project is one module-level constant:
`staff_security/management/commands/cleanup_staff_login_windows.py:14`,
`RETENTION = timedelta(hours=24)`, beside `BATCH_LIMIT = 500` on line 13, in a command whose help
reads *"Inspect or delete one bounded batch of old synthetic login windows."* and whose first act
is
`if not settings.DEBUG: raise CommandError('Only synthetic development environments are supported.')`.
The only other deletion in project code is
`staff_security/management/commands/revoke_staff_sessions.py:61`, which deletes sessions.
(`daroobank/postgresql_access.py:51` counts tables whose privilege list includes `TRUNCATE`; it
deletes nothing.)

| Retention question | Answer, measured |
| --- | --- |
| model fields that name a retention period | 0 |
| commands that prune candidates, reviews, claims, receipts or presentations | 0 of the 13 |
| scheduled jobs of any kind | 0 — no line in project code names cron, celery, APScheduler or a periodic task, and the two `interval` lines are `tools/wait_for_database.py` waiting for a server to start |
| `on_delete` strategies in the models | 64 occurrences, all `PROTECT` (38 at ADR 0239 measurement) |
| foreign keys in the database with an `ON DELETE` action | 0 of 76 — all are `NO ACTION` |
| document lines that mention retention or retaining, over the 271 documents this delivery does not write | 177 (175 at ADR 0239 measurement) |
| of those, lines stating a period for a governance record | 0 |

The two document lines that do pair keeping with a duration — in
[ADR 0231](ARCHITECTURE_DECISIONS/0231-secret-rotation-plan.md) and `docs/SECRET_ROTATION_PLAN.md`
— both describe the same 24-hour window constant. Five documents outside this delivery contain the
phrase `retention period`, and two of them are saying it does not exist: `docs/SECURITY.md`
(*"Retention periods and deletion exceptions are pending legal decision, not invented here."*) and
`docs/READ_AUDIT_PLAN.md:46`, which already knows what a prune would need — *"a documented
retention period, a dry-run mode, an actor recorded for the prune itself"*.

The consequence runs in the opposite direction from the one usually meant. Because every foreign
key protects and nothing cascades, and because 23 models refuse a delete at the model layer (14 at ADR 0239 measurement),
governance rows cannot be removed by the application at all. Retention here is not too short; it
is undefined and effectively infinite, with the single debug-gated exception above.

### Who can write outside all of it

Every guard measured above lives in Python, in a process whose database role is a superuser that
owns all 43 tables (33 at ADR 0239 measurement; [ADR 0236](ARCHITECTURE_DECISIONS/0236-database-connection-plan.md),
[ADR 0238](ARCHITECTURE_DECISIONS/0238-secrets-access-plan.md)). `django.contrib.admin` is not
installed, so the write paths that bypass the guards are the ones this repository already
documents: `manage.py shell`, named in two documents, the 13 management commands, and SQL issued
as the one login role. Nothing would notice any of it — there is no read audit
([ADR 0221](ARCHITECTURE_DECISIONS/0221-no-read-audit.md)) and nothing detects a condition
([ADR 0237](ARCHITECTURE_DECISIONS/0237-monitoring-response-plan.md)).

## Candidate approach and decisions required

1. **Record the surface, change nothing.** This plan, its record and its suite are the
   delivery. The five promises stay open, but each one now has a measured answer instead of an
   adjective, and the price of closing it is counted.
2. **Decide what publication is.** Today it is a non-null timestamp on a row with no approver,
   no rights field and no route. Either it stays an operator act performed from a shell, and
   the documents should say that in those words, or it becomes an attributed act with a bounded
   date and a named permission. The second depends on the attribution decision
   [ADR 0229](ARCHITECTURE_DECISIONS/0229-attribution-gap-plan.md) already costed.
3. **Decide whether the rights ledger gates anything.** It can hold owner, evidence, three
   scopes and two dates. It gates nothing: staging attests a boolean without reading it, and
   the public read path never joins it. Making it gate means deciding what an expired or
   rejected claim does to rows already public, which is a legal answer before it is a query.
4. **Decide whether a qualification is representable.** The schema holds a clinical reviewer's
   recorded profession (ADR 0245) and nothing for legal, privacy or catalog reviewers. The options are a field, a group, or an external register referenced by an account, and each
   needs an authority able to say who qualifies — the authority `docs/ASSESSMENT.md` and
   `docs/ROADMAP.md` both name and this repository does not have.
5. **Decide whether audit immutability belongs in the database.** Twenty-three models refuse an
   edit; four layers do not. Moving the refusal into the database means triggers, revoked
   `UPDATE` and `DELETE`, or row-level security on 14 tables, and every one of those needs a
   role that is not the owner — the split
   [ADR 0238](ARCHITECTURE_DECISIONS/0238-secrets-access-plan.md) priced and did not choose.
6. **Decide whether digests get recomputed.** Twenty lines compare a stored digest with the
   record it describes and report `'different'`. Only the
   clinical steps refuse. Whether a mismatch should block
   a review, block a publication, or only be reported is a policy choice with a small
   implementation.
7. **Decide whether retention gets a period and a pruner.** `docs/SECURITY.md` says the period
   is pending legal decision. The mechanism is not pending: one command exists, is debug-gated,
   is bounded, records no actor, and prunes login windows only.
8. **Decide whether withdrawal exists.** The standard promises that urgent withdrawal
   *"immediately removes affected claims from public access while preserving controlled
   audit"*. There is no route, no command and no field for it, and the audit half of the
   sentence is the part this plan measured as bypassable.

## Options and what each costs

| Option | What changes | Price, counted | What it still does not answer |
| --- | --- | --- | --- |
| **A. Leave the governance surface exactly as measured** | nothing | 0 code files, 0 settings, 0 documents. The gate stays open and the five promises stay adjectives | why the standard's sentence says what the tree cannot do |
| **B. Write the measured surface into the documents only** | this document, its record, and one sentence each in the gate row, the changelog and the testing strategy | 4 documents, 0 code files, 0 migrations | whether any of it will ever be enforced |
| **C. Pin the surface in a suite of its own** | `daroobank/test_data_governance_plan.py`, which this delivery adds | 1 test module, 0 code files changed, database-free, so it runs in every environment | whether the pin should have been a mechanism |
| **D. Bound `verified_at`** | `catalog/models.py` `clean()` and the CheckConstraint, one migration, the suites that publish in tests | 1 model, 1 migration, 0 new routes; a future date and an epoch date both become refusals | who approved the publication, and on what evidence |
| **E. Give publication an approver** | a column on `catalog_productpresentation`, a migration, a route, a permission, a template, and the attribution decision behind it | 1 model, 1 migration, 1 route, 1 permission, 1 template; depends on option 3 of [ADR 0229](ARCHITECTURE_DECISIONS/0229-attribution-gap-plan.md) | whether the approver is qualified, which no field can say |
| **F. Make the rights ledger gate the public read path** | `catalog/services.py:66-69` joins `sources.SourceClaim`, plus a rule for rows published before a claim expired | 1 query, 1 decision about retroactivity, 1 index on `source_url`; 0 new models | what a licence actually permits, which is a legal answer |
| **G. Move audit immutability into the database** | triggers or revoked `UPDATE`/`DELETE` on the 23 guarded tables (14 at ADR 0239 measurement), and a runtime role that is not the owner | 23 tables, 1 migration per mechanism, 1 role split; depends on the option [ADR 0238](ARCHITECTURE_DECISIONS/0238-secrets-access-plan.md) priced | whether a superuser shell still writes straight past it — it does, until the role split exists |
| **H. Recompute digests at write time** | the four `review_inspection` modules and the five services that write a review gain a refusal instead of a label | 9 modules, 0 migrations, 0 new models | whether a mismatch should block a review or only a publication |
| **I. Give retention a period and a pruner** | one command per record family, modelled on the existing bounded one, with an actor recorded for the prune | 5 record families, 5 commands, 1 legal period, 1 scheduler that does not exist yet | which period is lawful, which `docs/SECURITY.md` explicitly declines to invent |
| **J. Name a qualified role** | a group, a qualification field or an external register, and an authority to populate it | 1 model or 1 group, 1 migration, 1 authority; 0 code paths change until a reviewer is required to hold it. ADR 0245 did this for clinical reviewers only | who that authority is in Iran, and whether this repository may decide |

## Verification

Any future implementation of an option above has to demonstrate the following, and the suite added
by this delivery pins the measurements so that a change to any of them fails a test rather than a
sentence:

1. that publication without a verification date is still refused at all five layers, and that a
   future or epoch date is refused too if option D is taken;
2. that the published record names an approver if option E is taken, and that the approver is
   not the account that staged the row;
3. that a claim with `claims_publication=False`, or an expired claim, withholds a row from
   `public_candidates()` if option F is taken, and that the withholding is measured on rows
   published before the claim expired;
4. that an in-place `QuerySet.update()` and a raw SQL `UPDATE` of a guarded record are refused
   by the database, not only by the model, if option G is taken, and that a deferred-constraint
   purge inside one transaction is refused too;
5. that a digest mismatch refuses the write that caused it if option H is taken;
6. that a prune command records the actor who pruned, runs read-only by default, and is not
   debug-gated if option I is taken;
7. that a qualification is required of a reviewer, and is representable, if option J is taken;
8. that whatever is added does not become a write path that names nobody, which is the failure
   [ADR 0229](ARCHITECTURE_DECISIONS/0229-attribution-gap-plan.md) measured twice already.

## What this plan does not establish

This is not legal advice, not a privacy assessment and not a clinical review. No lawyer, privacy
officer, pharmacist or physician looked at anything here, and the repository has no way to record
that anyone did. It establishes no clinical or pricing accuracy, no lawfulness of processing, no
lawfulness of a retention period, and no data-residency position; `GDPR` appears in 0 documents
and `terms of use` in 0, which is itself part of the measurement rather than a judgement about
either regime.

The database facts come from one synthetic cluster with one superuser login role and `trust`
authentication. That is the shape the merged records measured and the shape CI's `postgres:16`
service has, but it is not a production cluster, and a production cluster with a split role would
refuse some of what was allowed here — the raw SQL rows in the audit table above are exactly the
rows a non-owner role could not perform. The behavioural facts come from the project's own service
functions and the repository's own example CSVs, on a database created and destroyed for the run;
they are reproducible, and they are synthetic. No real source, no real licence and no real patient
data was involved, and `docs/DATA_SOURCES.md` is explicit that its ledger entries must never be
read as evidence of a real licence.

Nothing here is implemented, and no option is chosen. The five promises in the gate row stay open
after this delivery; what changes is that each one now has a number behind it.
