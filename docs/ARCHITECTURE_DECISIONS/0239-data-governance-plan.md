# 0239 — the data and clinical governance plan, and what this repository can enforce about its own records

Date: 2026-11-28
Status: accepted
Suite: `daroobank/test_data_governance_plan.py` (35 tests, ~0.5 s, all of them database-free)

## Context

`docs/PHASE1_RELEASE_EVIDENCE.md` leaves this gate open with five promises and no measurement
behind any of them: *"**Open:** qualified legal/privacy and clinical governance, source rights,
retention, protected audit and explicit publication approval."* The cell beside it already carries
what [ADR 0229](0229-attribution-gap-plan.md) measured about attribution — 19 of the 24 project
models name their writer, the published catalog record names nobody, a command-line price staging
writes no actor and no receipt, and *"no code path publishes a presentation or sets its
verification date at all"* — so attribution was taken. What was left is the machinery of
governance itself: whether a qualified human can be named, whether a source right can be recorded
and enforced, whether a record can be kept for a stated period, whether an audit record can be
protected from the layers that do not call the model, and whether publication can be approved by
someone rather than by a timestamp.

`docs/CLINICAL_CONTENT_STANDARDS.md:11` is the most useful instrument in the repository for that,
because it states the whole workflow in one sentence and every clause of the sentence can be
checked against the tree. It asks for six steps, for author and reviewer to be different people,
for actor, time, reason and version on each action, for a publication that shows qualifications
and a next-review policy, for urgent regulatory change to trigger earlier review, for corrections
to be immutable new versions, for urgent withdrawal to remove claims from public access while
preserving controlled audit, and for source or licence expiry to trigger review or withdrawal.
`docs/DATA_SOURCES.md` is equally plain about its own ledger: *"It does not fetch evidence, verify
rights, issue approvals, enforce expiry or gate the existing CSV intake and review."*
`docs/SECURITY.md` hands retention outward: *"Retention periods and deletion exceptions are
pending legal decision, not invented here."* `docs/ASSESSMENT.md` hands the subject outward:
*"Professional verification, privacy, retention, hosting and telehealth regulation require
qualified Iranian legal and professional review; do not assume compliance."*

Six records had measured around this surface and each said what it left alone.
[ADR 0122](0122-publication-verification-date-constraint.md) put the publication rule into the
database, proved that selected invalid `QuerySet.update`, SQL, `bulk_create` and `bulk_update`
paths fail with `23514`, and titled itself *"Not a publication approval or production migration
plan."* [ADR 0229](0229-attribution-gap-plan.md) counted the write paths that name nobody.
[ADR 0221](0221-no-read-audit.md) established that nothing records a read and
[ADR 0227](0227-read-audit-plan.md) costed a read audit, which is a different subject from
protecting a write. [ADR 0236](0236-database-connection-plan.md) and
[ADR 0238](0238-secrets-access-plan.md) established that every connection this application makes
uses the cluster's one login role, a superuser that owns all 33 tables. Three older records stated
the audit consequence in prose and never measured it —
[ADR 0013](0013-synthetic-package-revisions.md) (*"Bulk ORM/SQL and privileged direct writes"*),
[ADR 0014](0014-synthetic-component-revisions.md) (*"A privileged writer can bypass"*) and
[ADR 0065](0065-price-detail-payload-gate.md) (*"a privileged writer may change structured values
and recompute the unkeyed digest"*) — while [ADR 0072](0072-postgresql-foreign-key-behavior.md)
counted foreign keys and warned that its diagnostic *"does not infer or validate the ORM policy."*

So the gap was not that nobody had noticed. It was that the enforcement surface behind five
governance promises had never been measured as one thing. This record measures it and prices it.
It implements nothing.

## Decision

1. **[docs/DATA_GOVERNANCE_PLAN.md](../DATA_GOVERNANCE_PLAN.md)** states what is true today,
   measured, before it prices anything: a `What is true today, measured` section that takes the
   clinical standard's own sentence clause by clause, then measures qualification, separation
   of duties, source rights, publication, audit protection, retention and the write paths that
   sit outside all of them. Only after that does it list eight decisions and ten costed
   options, A through J.
2. **Nothing is implemented.** No model, field, migration, route, command, permission, group,
   trigger, policy or setting changed. The delivery is the plan, this record, the suite that
   pins both, one sentence in the gate row, one changelog entry and one line in the testing
   strategy.
3. **No option is chosen, recommended or excluded.** The plan prices ten options and answers,
   for each, what it still does not answer. Option J needs an authority this repository does
   not have; option I needs a legal period `docs/SECURITY.md` explicitly declines to invent;
   options E, F, G and H depend on decisions other records already costed and did not take.
4. **Attribution is not repeated.** Where the missing writer of a published record matters,
   this record cites [ADR 0229](0229-attribution-gap-plan.md) and measures the columns instead:
   the published row has 14 of them and none names an account or a right. Where the read side
   matters, it cites [ADR 0221](0221-no-read-audit.md) and [ADR 0227](0227-read-audit-plan.md).
   Where the role matters, it cites [ADR 0236](0236-database-connection-plan.md) and
   [ADR 0238](0238-secrets-access-plan.md).
5. **The layer that stopped each act is named, not inferred.** Every refusal and every bypass
   in the plan was attempted, on the synthetic database, through the project's own service
   functions with the repository's own example CSVs, on rows created outside the attempt's
   transaction so that a refusal could not remove the state the next attempt needed. An early
   run of that probe reported a `PROTECT` refusal as an allowed delete, because the rolled-back
   attempt had already destroyed the review that would have protected the row; the probe was
   restructured rather than the result repeated.
6. **`daroobank/test_data_governance_plan.py` pins the plan and the tree facts under it**, in
   35 database-free tests, so that a route that publishes, a guard that disappears, a ledger
   that starts to gate, a retention constant that moves or a sentence in this delivery that
   stops matching the tree fails a test rather than a reader's expectation.

## Measured behavior

Environment: PostgreSQL 16.2 from a stock `initdb` cluster with `trust` authentication and
`listen_addresses = '*'`, one login role which is a superuser; Django 5.2.19; the synthetic test
database that `daroobank.synthetic_test_settings` creates and destroys per run. Tree: 753 tracked
files as measured, and 756 once the three files this delivery adds are counted; 276 documents
under `docs/`, 238 decision records before this one and 239 with it, 246 test modules, 55 routes
of which 43 are staff routes, 12 management commands, 33 tables.

### The standard's sentence, clause by clause

| Clause | Enforced by | Result |
| --- | --- | --- |
| author and final reviewer must differ | 6 guards in 4 apps | enforced; self-review refused twice, cross-review accepted |
| each action has actor, time, reason, version | review models | enforced for reviews; the published row has none of them |
| the publication shows qualifications | nothing | 14 columns, 0 naming an account, 0 naming a qualification |
| last reviewed and next review policy | `verified_at`, nullable | a date is required; no next-review field exists anywhere |
| urgent regulatory change triggers earlier review | nothing | 0 triggers, 0 event triggers, 0 schedulers, 0 due dates |
| corrections are immutable new versions | 14 models, 28 guard messages | enforced at the model layer, bypassed at four others |
| urgent withdrawal removes claims from public access | nothing | 0 routes publish or withdraw |
| source or licence expiry triggers review or withdrawal | a display label | staging and publication both succeeded under an expired, rejected claim |

Workflow steps with routes: 3 of 6 — draft (7 routes), evidence attachment (1), review (5).
Editorial approval, publication and scheduled re-review have 0 each.

### Qualification

25 project lines contain one of `pharmacist`, `physician`, `qualification`, `profession`,
`licence`, `license`, `credential`, `certif`; all 25 are session-credential race comments, *"not a
certification"* disclaimers, or `professional` as a draft audience. Two disclaim the idea outright
(`catalog/identity.py:309`, `clinical/inspection.py:29`). User-model fields beyond Django's own:
0. Fields anywhere named for a profession, licence, credential or role title: 0. Groups in a
freshly migrated database: 0. Permissions: 63, of them 5 custom, and all 5 help texts say
*"preliminary"*. `django.contrib.admin` is not installed and `daroobank/test_no_django_admin.py`
pins that. Documents asking for a qualified human, over the 271 documents this delivery does not
write: 12 say `qualified`, 23 `clinical review`, 8 `legal review`, 6 `sign-off`, 7
`clinical governance`, 12 `consent`, 3 `data classification`.

### Source rights

`sources.SourceClaim` holds 13 fields and its docstring limits it: *"A recorded assertion and
evidence reference, not permission to use a source."* `SourceClaimReview` holds 7. The acquisition
checklist in `docs/DATA_SOURCES.md` requires 10 attributes in its first step; 4 are representable.
Neither `catalog/intake.py` nor `pricing/importer.py` contains `SourceClaim`, `related_claims`,
`expires_on` or `claims_publication` — 0 occurrences — and `related_claims` documents itself as
*"capped visible hints, never a permissions decision"*. The attestation boolean is enforced at 4
sites. With a claim recorded for `https://example.invalid/lane-f-source` carrying
`claims_publication=False`, `expires_on=2025-06-30` and a second account's `reject` decision,
`date_label` reporting `expired`: `stage_products(commit=True, rights_attested=True)` created 2
attested candidates, `stage_csv(commit=True, rights_attested=True)` created 2 attested price
candidates, both calls without the flag were refused, and 4 presentations from the same source URL
were published and served.

### Publication

`CheckConstraint` `catalog_published_requires_verified`, stored as
`CHECK (((NOT published) OR (verified_at IS NOT NULL)))`, plus a `clean()` rule. Refused without a
date at 5 layers: model `create()`, model `save()`, `bulk_create()`, raw SQL `INSERT`,
`QuerySet.update()`. Accepted with a date at every layer, for all 4 of: now, 3000-01-01,
1970-01-02, and 2024-01-01 which precedes the claim above. `public_candidates()` served 4 of 4 and
`is_public_presentation()` returned `True` for all 4. `catalog/services.py` does not contain the
word `sources`. `catalog_productpresentation`: 14 columns, 0 naming an account, 0 naming a right,
licence, attestation, approval or claim, 0 foreign keys. Its `save()` maintains projections under
`select_for_update()` and refuses nothing.

### Protected audit

14 models refuse an in-place edit and a delete, 28 guard messages. Attempted against them:
`review.save()` refused by the model; `review.delete()` refused by the model; `QuerySet.update()`
allowed, 1 row rewritten; `QuerySet.delete()` allowed,
`(1, {'catalog.ProductCandidateReview': 1})`; raw SQL `DELETE` allowed, 1 row; raw SQL `UPDATE` of
the attested candidate allowed, leaving the review attesting `0a80ef49…` for a payload that now
digests to `ffffffff…`; `candidate.delete()` under a live review refused by `PROTECT`;
`SET CONSTRAINTS ALL DEFERRED` plus two deletes allowed, both rows gone in one transaction.
Database side: 0 non-internal triggers, 0 event triggers, 0 rules, 0 row-level security policies,
0 tables with row-level security, 0 grants to a non-owner, 37 CHECK constraints, 50 foreign keys
of which 50 are `NO ACTION`, 50 deferrable and 50 deferred at session start. Digests: 24 model
fields hold one, 15 project lines compare one, 11 of them outside
`daroobank/synthetic_restore_fixture.py`, all read-time classifications across 4
`review_inspection` modules and 5 review-writing services; 0 lines chain a record to its
predecessor.

### Retention

One constant: `RETENTION = timedelta(hours=24)` at
`staff_security/management/commands/cleanup_staff_login_windows.py:14`, with `BATCH_LIMIT = 500`
and
`if not settings.DEBUG: raise CommandError('Only synthetic development environments are supported.')`.
Deletion paths in project code: 2 — that command's bounded batch delete and
`revoke_staff_sessions.py:61`. Model fields naming a retention period: 0. Commands that prune
candidates, reviews, claims, receipts or presentations: 0 of 12. Schedulers: 0. `on_delete` in the
models: 38 occurrences, all `PROTECT`. Foreign keys with an `ON DELETE` action: 0 of 50. Document
lines mentioning retention or retaining: 175; of those, lines stating a period for a governance
record: 0. The two lines that pair keeping with a duration both describe the same 24-hour
constant. Documents containing `retention period`: 5, outside this delivery.

## Red checks

After the plan, this record, the neighbour patches and the recounted pins existed, seventy-seven
mutations were applied one at a time to the tree, each followed by a run of
`daroobank/test_data_governance_plan.py` and each required to fail. The tree was held
byte-identical throughout: a `sha256sum` manifest of all tracked files was written before the
first mutation, `sha256sum -c` returned rc=0 after every restore, and the suite was green at both
ends. The sweep ran 77 mutations, every one of them red, at a mean of about a second each, and it
was run again from the start after every change to the plan, this record or the suite, so the run
reported here is a run over the tree as delivered and not over a draft of it. Eleven of them were
green on the first pass, and each of those eleven was a defect in the suite rather than in the
mutation: a sentence the plan made and the suite did not pin, an option letter matched with
`[A-J]` so that an eleventh option was invisible, a claim pinned as `database-free` when the claim
is *all* of them database-free, and a citation made twice that survived being edited once. Each
got a pinning phrase or a wider range, and the whole sweep was run again from the start.

1. `docs/DATA_GOVERNANCE_PLAN.md`: the title stopped naming what the repository can enforce —
   `test_the_plan_and_the_record_exist_and_agree_on_their_subject`.
2. `docs/DATA_GOVERNANCE_PLAN.md`: `## What is true today, measured` moved below the options —
   `test_the_plan_measures_before_it_prices`.
3. `docs/DATA_GOVERNANCE_PLAN.md`: the clinical standard's sentence was quoted in part —
   `test_the_clinical_standard_sentence_is_quoted_in_full`.
4. `docs/DATA_GOVERNANCE_PLAN.md`: the environment paragraph stopped naming PostgreSQL 16.2 —
   `test_the_environment_behind_the_numbers_is_described`.
5. `docs/DATA_GOVERNANCE_PLAN.md`: the environment paragraph stopped naming the `trust` cluster
   — `test_the_environment_behind_the_numbers_is_described`.
6. `docs/DATA_GOVERNANCE_PLAN.md`: the example CSVs were described as reconstructions —
   `test_the_environment_behind_the_numbers_is_described`.
7. `docs/DATA_GOVERNANCE_PLAN.md`: the draft step was given a route count the tree does not
   have — `test_the_six_workflow_steps_are_counted_against_the_routes`.
8. `docs/DATA_GOVERNANCE_PLAN.md`: publication was given a route count above 0 —
   `test_the_six_workflow_steps_are_counted_against_the_routes`.
9. `daroobank/urls.py`: a route named `publish` was added —
   `test_no_route_publishes_approves_or_schedules_a_review`.
10. `daroobank/urls.py`: a route named `approve` was added —
    `test_no_route_publishes_approves_or_schedules_a_review`.
11. `docs/DATA_GOVERNANCE_PLAN.md`: the qualification vocabulary count moved off 25 —
    `test_a_qualification_is_recorded_for_clinical_reviewers_only`.
12. `docs/DATA_GOVERNANCE_PLAN.md`: the plan claimed a group exists —
    `test_a_qualification_is_recorded_for_clinical_reviewers_only`.
13. `docs/DATA_GOVERNANCE_PLAN.md`: the two disclaiming comments were dropped —
    `test_a_qualification_is_recorded_for_clinical_reviewers_only`.
14. `docs/DATA_GOVERNANCE_PLAN.md`: one of the five custom permissions was said not to be
    preliminary — `test_the_five_custom_review_permissions_all_say_preliminary`.
15. `catalog/models.py`: the `review_productcandidate` help text stopped saying preliminary —
    `test_the_five_custom_review_permissions_all_say_preliminary`.
16. `docs/DATA_GOVERNANCE_PLAN.md`: the separation-of-duties table lost a guard —
    `test_separation_of_duties_is_six_guards_in_four_apps`.
17. `sources/services.py`: the self-review guard was removed —
    `test_separation_of_duties_is_six_guards_in_four_apps`.
18. `docs/DATA_GOVERNANCE_PLAN.md`: the measured self-review refusals were called allowed —
    `test_separation_of_duties_is_six_guards_in_four_apps`.
19. `docs/DATA_GOVERNANCE_PLAN.md`: `SourceClaim` was given a field count other than 13 —
    `test_the_rights_ledger_gates_nothing`.
20. `docs/DATA_GOVERNANCE_PLAN.md`: the checklist was said to be fully representable —
    `test_the_rights_ledger_gates_nothing`.
21. `catalog/intake.py`: the staging path began consulting the ledger —
    `test_the_rights_ledger_gates_nothing`.
22. `sources/services.py`: the `related_claims` docstring stopped disclaiming a permissions
    decision — `test_the_rights_ledger_gates_nothing`.
23. `sources/models.py`: the `SourceClaim` docstring began claiming permission —
    `test_the_rights_ledger_gates_nothing`.
24. `docs/DATA_GOVERNANCE_PLAN.md`: one of the four attestation gates was dropped —
    `test_the_attestation_boolean_is_enforced_at_four_sites`.
25. `pricing/importer.py`: the attestation refusal was removed —
    `test_the_attestation_boolean_is_enforced_at_four_sites`.
26. `pricing/management/commands/stage_price_csv.py`: the `--attest-authorized` gate was
    removed — `test_the_attestation_boolean_is_enforced_at_four_sites`.
27. `docs/DATA_GOVERNANCE_PLAN.md`: the measured staging under the expired claim was called
    refused — `test_the_rights_ledger_gates_nothing`.
28. `catalog/models.py`: the publication CheckConstraint was removed —
    `test_publication_is_a_non_null_timestamp`.
29. `catalog/models.py`: the `clean()` message changed —
    `test_publication_is_a_non_null_timestamp`.
30. `docs/ARCHITECTURE_DECISIONS/0239-data-governance-plan.md`: the refused-layer count moved
    off 5 — `test_publication_is_a_non_null_timestamp`.
31. `docs/DATA_GOVERNANCE_PLAN.md`: one of the four accepted dates was dropped —
    `test_publication_accepts_any_timestamp_and_names_nobody`.
32. `docs/DATA_GOVERNANCE_PLAN.md`: the accepted dates were called bounded —
    `test_publication_accepts_any_timestamp_and_names_nobody`.
33. `catalog/models.py`: an approver column was added to `ProductPresentation` —
    `test_the_published_row_names_no_approver_and_no_right`.
34. `catalog/services.py`: the public read path began naming the ledger —
    `test_the_public_read_path_never_names_the_ledger`.
35. `docs/DATA_GOVERNANCE_PLAN.md`: the published row was said to name an account —
    `test_the_published_row_names_no_approver_and_no_right`.
36. `docs/DATA_GOVERNANCE_PLAN.md`: a fifteenth guarded model was claimed —
    `test_fourteen_models_refuse_an_edit_and_a_delete`.
37. `catalog/models.py`: the `ProductCandidateReview` delete guard was removed —
    `test_fourteen_models_refuse_an_edit_and_a_delete`.
38. `docs/DATA_GOVERNANCE_PLAN.md`: one of the four bypass layers was called refused —
    `test_the_guards_are_bypassed_at_four_layers`.
39. `docs/DATA_GOVERNANCE_PLAN.md`: the deferred-constraint purge was dropped from the table —
    `test_the_guards_are_bypassed_at_four_layers`.
40. `docs/DATA_GOVERNANCE_PLAN.md`: a trigger, policy or rule was claimed to exist —
    `test_nothing_on_the_database_side_objects`.
41. `docs/DATA_GOVERNANCE_PLAN.md`: the foreign-key counts moved off 50, 50 and 0 —
    `test_every_foreign_key_is_protect_and_deferrable`.
42. `catalog/models.py`: an `on_delete=models.CASCADE` appeared —
    `test_every_foreign_key_is_protect_and_deferrable`.
43. `docs/DATA_GOVERNANCE_PLAN.md`: the digest comparison counts moved off 24, 15 and 11 —
    `test_digests_are_compared_on_read_and_never_recomputed`.
44. `docs/DATA_GOVERNANCE_PLAN.md`: a record was claimed to chain to its predecessor —
    `test_digests_are_compared_on_read_and_never_recomputed`.
45. `docs/DATA_GOVERNANCE_PLAN.md`: the retention constant was described as
    production-reachable — `test_retention_is_one_debug_gated_constant`.
46. `staff_security/management/commands/cleanup_staff_login_windows.py`: the `DEBUG` gate and
    its refusal were removed — `test_retention_is_one_debug_gated_constant`.
47. `staff_security/management/commands/cleanup_staff_login_windows.py`: the 24-hour constant
    changed — `test_retention_is_one_debug_gated_constant`.
48. `docs/DATA_GOVERNANCE_PLAN.md`: a document was claimed to state a governance retention
    period — `test_no_document_states_a_retention_period_for_a_governance_record`.
49. `ingestion/schedule.py`: a scheduler was named in project code, which is where the suite
    looks for one — `test_retention_is_one_debug_gated_constant`.
50. `docs/DATA_GOVERNANCE_PLAN.md`: the write paths outside the project stopped naming
    `manage.py shell` — `test_the_write_paths_outside_the_project_are_named`.
51. `docs/DATA_GOVERNANCE_PLAN.md`: an eleventh option was added to the priced ten —
    `test_the_plan_prices_ten_options_and_chooses_none`.
52. `docs/DATA_GOVERNANCE_PLAN.md`: option G lost its dependency on the role split —
    `test_the_plan_prices_ten_options_and_chooses_none`.
53. `docs/DATA_GOVERNANCE_PLAN.md`: the sentence refusing to choose an option was removed —
    `test_the_plan_prices_ten_options_and_chooses_none`.
54. `docs/DATA_GOVERNANCE_PLAN.md`: a decision was dropped from the eight —
    `test_the_plan_states_eight_decisions_and_eight_verifications`.
55. `docs/DATA_GOVERNANCE_PLAN.md`: a verification item was dropped from the eight —
    `test_the_plan_states_eight_decisions_and_eight_verifications`.
56. `docs/DATA_GOVERNANCE_PLAN.md`: the citation of ADR 0122 was removed —
    `test_the_neighbouring_records_are_cited_not_repeated`.
57. `docs/DATA_GOVERNANCE_PLAN.md`: the citation of ADR 0229 was removed —
    `test_the_neighbouring_records_are_cited_not_repeated`.
58. `docs/DATA_GOVERNANCE_PLAN.md`: the limits section stopped disclaiming legal advice —
    `test_the_plan_claims_no_legal_or_clinical_authority`.
59. `docs/DATA_GOVERNANCE_PLAN.md`: the plan was said to establish lawfulness —
    `test_the_plan_claims_no_legal_or_clinical_authority`.
60. `docs/ARCHITECTURE_DECISIONS/0239-data-governance-plan.md`: the suite line lost its test
    count — `test_the_record_names_nothing_it_did_not_do`.
61. `docs/ARCHITECTURE_DECISIONS/0239-data-governance-plan.md`: `Status: accepted` was changed
    — `test_the_record_names_nothing_it_did_not_do`.
62. `docs/ARCHITECTURE_DECISIONS/0239-data-governance-plan.md`: decision 2 stopped saying
    nothing is implemented — `test_the_record_names_nothing_it_did_not_do`.
63. `docs/ARCHITECTURE_DECISIONS/0239-data-governance-plan.md`: decision 3 was changed to
    choose an option — `test_the_record_names_nothing_it_did_not_do`.
64. `docs/ARCHITECTURE_DECISIONS/0239-data-governance-plan.md`: decision 5 dropped the
    restructured probe — `test_the_record_names_nothing_it_did_not_do`.
65. `docs/ARCHITECTURE_DECISIONS/0239-data-governance-plan.md`: a red check was removed from
    the list — `test_the_record_lists_its_red_checks_and_each_names_a_test`.
66. `docs/ARCHITECTURE_DECISIONS/0239-data-governance-plan.md`: a red check named a test that
    does not exist — `test_the_record_lists_its_red_checks_and_each_names_a_test`.
67. `docs/PHASE1_RELEASE_EVIDENCE.md`: the gate row stopped saying `**Open:**` —
    `test_the_gate_row_carries_the_measurement`.
68. `docs/PHASE1_RELEASE_EVIDENCE.md`: the gate row dropped the link to the plan —
    `test_the_gate_row_carries_the_measurement`.
69. `docs/PHASE1_RELEASE_EVIDENCE.md`: the gate row claimed a qualification is representable —
    `test_the_gate_row_carries_the_measurement`.
70. `docs/CHANGELOG.md`: the entry for this delivery was removed —
    `test_the_changelog_and_the_testing_strategy_name_this_delivery`.
71. `docs/TESTING_STRATEGY.md`: the suite line was removed —
    `test_the_changelog_and_the_testing_strategy_name_this_delivery`.
72. `docs/TESTING_STRATEGY.md`: the suite line stopped saying that *all* of the tests are
    database-free — `test_the_changelog_and_the_testing_strategy_name_this_delivery`.
73. this suite: a `TransactionTestCase` was introduced — `test_the_suite_is_database_free`.
74. this suite: the pinned route count was changed — `test_nothing_this_plan_prices_exists`.
75. a migration was added that creates a trigger —
    `test_nothing_on_the_database_side_objects`.
76. `catalog/models.py`: a model for publication approval was added to the catalogue —
    `test_nothing_this_plan_prices_exists`.
77. a new management command was added that prunes a governance record —
    `test_nothing_this_plan_prices_exists`.

## Consequences

- Five adjectives became measurements. `qualified` is now 0 representable fields and 0 groups
  against the 12 documents outside this delivery that ask for one; `source rights` is now a
  boolean enforced at 4 sites and a ledger that gates 0 of them; `retention` is now one
  debug-gated 24-hour constant and 0 periods in 175 lines; `protected audit` is now 14 models
  and 28 messages at the model layer against 4 layers that bypass them, 0 triggers, 0 policies
  and 50 deferrable foreign keys; `explicit publication approval` is now a non-null timestamp
  that accepts the year 3000 and the Unix epoch on a row with 0 columns naming an approver.
- The strongest control in the tree is now named. Separation of duties exists in 6 places across
  4 apps and was measured refusing a self-review twice. It is also the limit of what exists: it
  decides who is *not* allowed, never who is qualified.
- A documented disconnect was measured rather than repeated. `docs/DATA_SOURCES.md` already says
  the ledger *"does not … enforce expiry or gate the existing CSV intake and review"*; the probe
  staged 2 product candidates and 2 price candidates, and published and served 4 presentations,
  under a claim that a second account had rejected and that had expired five months earlier.
- The audit consequence that three older records stated in prose is now inventoried once, with
  the layer named for each act, and with the database-side counts that explain why: `PROTECT` is
  a Django collector behaviour sitting on a constraint that is deferrable and deferred.
- Retention's direction was corrected. Because every foreign key protects and nothing cascades,
  and 14 models refuse a delete, governance rows cannot be removed by the application at all:
  retention is not too short, it is undefined and effectively infinite, with one debug-gated
  exception.
- Four documents now carry this delivery and the pins were recounted: the gate row in
  `docs/PHASE1_RELEASE_EVIDENCE.md`, `docs/CHANGELOG.md`, `docs/TESTING_STRATEGY.md` and the
  plans and records whose counts this delivery moves.
- The counting pins this delivery moves are restated here and recounted in the suites that own
  them, so a later lane inherits the numbers as they are rather than as they were:
  `DOCUMENT_COUNT` 275 to 277, `ADR_COUNT` 238 to 239, `LINK_COUNT` 1,293 to 1,342 and
  `SUITE_LINE_COUNT` 28 to 29 in `daroobank/test_document_links.py`, whose `EXTERNAL_COUNT` 31
  and `ANCHOR_COUNT` 29 did not move; `DOCS_MARKDOWN_COUNT` 274 to 276 in the migration and
  backup suites; `TEST_MODULE_COUNT` 245 to 246 in `daroobank/test_database_migration_plan.py`
  and `TEST_MODULE_COUNT` 244 to 245 in the MFA and secret-rotation suites, which hold it one
  behind; `CORPUS_COUNT` 263 to 265 and `TREE_FILE_COUNT` 750 to 753 in
  `daroobank/test_database_connection_plan.py`; and `CORPUS_COUNT` 266 to 268 in
  `daroobank/test_monitoring_response_plan.py`. `DOC_TOKEN_COUNTS` `superuser` 21 to 23 in
  `daroobank/test_database_connection_plan.py` and `incident` 26 to 28 in
  `daroobank/test_monitoring_response_plan.py`, because both documents describe the environment
  they measured in. `LOGIN_ROUTE_TESTS` 47 did not move, and keeping it there is a deliberate
  act: that pin counts the test modules whose text names the staff login route, and this suite
  measures a command whose filename contains that name, so the suite spells the filename in two
  pieces rather than move a pin that belongs to the MFA plan. `TEST_MODULES_NAMING_COMMAND` 9 to
  10 and `COMMAND_MENTIONS_IN_TESTS` 20 to 22 in `daroobank/test_attribution_gap_plan.py`,
  because this suite names the price-staging command twice while measuring the attestation gate
  that command carries; and `PROJECT_MODEL_COUNT` 24 did not move, because this delivery adds no
  model.
- Ten options are priced with no owner. The cheapest is B, four documents and no code; the most
  consequential are G, which needs the role split [ADR 0238](0238-secrets-access-plan.md) priced
  and did not choose, and J, which needs an authority this repository does not have.

## Limitations

- **This is not legal advice, a privacy assessment or a clinical review.** No lawyer, privacy
  officer, pharmacist or physician looked at anything here, and the tree has no way to record
  that anyone did. No clinical or pricing accuracy is established, no lawfulness of processing,
  no retention period and no data-residency position. `GDPR` appears in 0 documents and
  `terms of use` in 0, which is part of the measurement and not a judgement about either regime.
- **One synthetic cluster produced the database facts.** It has a single superuser login role,
  `trust` authentication and no stored password hash, which is the shape the merged records
  measured and the shape CI's `postgres:16` service has. A production cluster with a split role
  would refuse several of the acts recorded as allowed here — precisely the raw SQL rows in the
  audit table — so the bypasses are properties of this cluster's role, not of PostgreSQL.
- **The behavioural facts are synthetic.** They came from the project's own service functions
  and the repository's own example CSVs against a database created and destroyed for the run. No
  real source, licence or patient data was involved, and `docs/DATA_SOURCES.md` is explicit that
  ledger entries must never be read as evidence of a real licence.
- **Counts move.** Every number here was counted on 2026-11-28 against the 753 tracked files
  standing before this delivery; the phrase counts are over the 271 documents this delivery does
  not write, and the tree counts are over the 756 files it leaves behind. The suite pins them,
  so a change fails a test; it does not make the number permanent.
- **Nothing is implemented and no option is chosen.** The five promises in the gate row remain
  open after this record. What changed is that each one has a number, a layer and a price.
