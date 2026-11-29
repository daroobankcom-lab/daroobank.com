# 0240 — the architecture and hosting plan, and what this repository can enforce about its own shape

Date: 2026-11-28
Status: accepted
Suite: `daroobank/test_architecture_hosting_plan.py` (54 tests, ~1.2 s, all of them database-free)

## Context

`docs/PHASE1_RELEASE_EVIDENCE.md` has eleven release gates. Ten of them now carry a measurement
in the second column; this one carries 52 characters — *"ADRs and a modular Django/PostgreSQL
skeleton exist."* — and its open cell asks for something the other ten rows assume and none of
them records: *"**Open:** owners approve architecture, data classification, provider/region, legal
and operational responsibilities; assess connectivity, vendor and data-residency constraints.
Document decisions and exceptions."* 211 characters about a person, a place and a piece of paper.

The row is the foundation of the table rather than one column of it.
[ADR 0234](0234-network-tls-plan.md) measured what the edge emits and said nothing about whether
there is an edge; [ADR 0238](0238-secrets-access-plan.md) measured what the one key can prove and
left the host unnamed; [ADR 0237](0237-monitoring-response-plan.md) measured what this repository
would notice and found no owner to notice it; [ADR 0239](0239-data-governance-plan.md) measured
what the tree can enforce about its own records and found 34 documents saying there is no owner.
Each of them prices a control that somebody would have to run somewhere, and the somewhere has
never been chosen.

`docs/SYSTEM_ARCHITECTURE.md` is 31 lines and separates what exists from what is proposed in its
first sentence: *"There are no workers, schedulers or production services yet. **Target
architecture below is proposed:** a modular monolith with carefully designed transaction
boundaries and separate operational processes, not premature microservices."* Its last line is the
instruction this record follows — *"Actual implementation must make architectural deviations
explicit through ADRs"* — and no record in the repository has ever recorded a deviation, because
no record has ever recorded the architecture being implemented. `docs/TECH_STACK_DECISIONS.md:33`
declines to choose a host: *"Linux containers/processes, reverse proxy, web, database, scheduled
workers, monitoring and backups on infrastructure chosen after Iranian connectivity, data
residency, legal and operational review … No chosen cloud vendor or deployed environment yet."*
`docs/DEPLOYMENT.md:3` says *"there is no production deployment configuration or
infrastructure"*, and `docs/OPERATIONS_RUNBOOK.md:3` calls itself *"mostly a prospective
checklist"*.

The two hosting files agree with all of it in their own first lines: `Dockerfile:1` reads
*"Development image; not a hardened production deployment."* and `compose.yaml:1` reads *"Local
development only."* Neither is a claim to disprove. What had never been measured is the distance
between them and a deployment, or between the diagram and the tree.

Ten records had measured around this surface and each said what it left alone.
[ADR 0217](0217-deployment-readiness-report.md) built the only readiness mechanism and titled its
own status *"narrow operational foundation; not deployment approval or a complete readiness
check."* [ADR 0183](0183-nondebug-config-guards.md) is *"fail-closed configuration guard, not
authorization to deploy."* [ADR 0184](0184-trusted-proxy-scheme.md) is *"configuration foundation
only; no proxy, firewall, TLS endpoint or deployment is established."*
[ADR 0226](0226-ci-artifact-gate.md) established that CI builds an image and never publishes one.
[ADR 0218](0218-no-django-admin.md) recorded that there is no admin, which is how the architecture
document's promise that *"Domain services enforce workflows even when called through admin"* is
satisfied — by absence. None of them asked whether the architecture had been accepted, whether the
diagram has code behind it, whether the modular boundary is a boundary, or whether the tree can be
deployed at all.

## Decision

Record the architecture and hosting surface as it is, at one commit, in the vocabulary the tree
already uses; price eleven ways to change it; choose none of them; and pin every measurement in a
database-free suite so that a change to any of them fails a test rather than leaving the documents
quietly wrong.

Concretely, this delivery:

1. writes `docs/ARCHITECTURE_HOSTING_PLAN.md`, which measures before it prices: ten measured
   subsections, nine decisions, eleven priced options, nine verification items and a closing
   statement of what it does not establish;
2. records the measurement here, with one red check per test;
3. adds `daroobank/test_architecture_hosting_plan.py`, 54 database-free tests;
4. writes one sentence each into the gate row, `docs/CHANGELOG.md`, `docs/TESTING_STRATEGY.md` and
   the record index, citing this record and the plan rather than restating them.

Nothing else changes. No architecture is accepted, no provider is chosen, no owner is named, no
image is hardened, no server is added and no code path is altered. The gate stays open; what moves
is that each of its five promises now has a number behind it.

## Measured behavior

Every number was counted on 2026-11-28 against `origin/main` at `1867af4`, 756 tracked files, in a
container with no Docker daemon, no reverse proxy, no TLS endpoint, no object store and no
outbound
network except to package indexes. Django 5.2.19 and psycopg 3.3.9 came from a `.venv` rebuilt
from
the hash-pinned lock files. The database facts come from PostgreSQL 16.2 on port 5433, started
from
a stock `initdb` cluster with `trust` authentication and one superuser login role, migrated with
`manage.py migrate --noinput` — 32 migrations across 17 modules.

### The architecture has never been accepted

239 records, `0001` to `0239`, with no gap and no duplicate. 238 carry a line-level `Status:`
field; the one that does not is [ADR 0001](0001-initial-stack.md) — the record that chose this
architecture — which states its status as a bullet, *"**Status:** Proposed, 2026-11-22; validate
through an implementation spike and real workloads."*, and has said `Proposed` since the day it
was
written. **30** records carry a status beginning `accepted`, and they are `0210` through `0239`
with no gap: twelve are plans, eighteen are inventories, negative findings and drills. **200** of
the 238 status lines contain the word `development`, and **23** explicitly disclaim a deployment,
a
production setup or an authorization. 78 of the 239 records name architecture or hosting in their
text. Not one accepted record accepts an architecture, a host, a provider, a region, a topology or
an owner.

### The diagram names ten nodes and the tree has code behind four

Searched in the 232 tracked non-test code and configuration files — the 478 non-document text
files
minus the 246 test modules and this suite:

| node | what is behind it |
| --- | --- |
| `Browser / future mobile` | real, as a client: synthetic Chromium in `daroobank/test_browser.py` |
| `SSR web / versioned REST API` | real: the 12 public routes and the OpenAPI document |
| `PostgreSQL` | real: 99 code or configuration files name it |
| `Authorized admin` | real but debug-gated: the 43 staff routes, all of them 404 outside debug |
| `Scheduler` | one module, `ingestion/schedule.py`, which computes an interval and dispatches nothing |
| `Redis queue` | **nothing**: 0 of the 232, no Redis client in either lock file, 7 documents name it |
| `Separate ingestion worker + source adapters` | **nothing**: 0 adapters, 0 workers, 0 crawlers |
| `Optional restricted raw object storage` | **nothing**: 0 of the 232 |
| `Source` | **nothing**: no module contacts a network source |
| `Optional independent AI / external clients` | **nothing**: 0 of the 232 |

Each empty node is disclaimed by the document that draws it: *"Redis is an operational dependency
only after queues are implemented"*; *"no network source adapter, crawler, scheduler, credentials,
source permissions or inspected Iranian source API exists"*; *"There is no schedule persistence,
rights check, scheduler, worker, network access, dispatch, run history, lock, checkpoint or
publication"*; *"No object store is needed for a documentation-only repository."* The only lock in
the tree is `ingestion/locks.py`, whose docstring reads *"PostgreSQL transaction-scoped
coordination for development CSV staging"* — a staging lock for concurrent web requests
([ADR 0010](0010-staging-concurrency.md)), not the DB lease the crawler document describes.

### The modular boundary is 23 import edges, nine of them running both ways

The population is the seven packages' non-test, non-migration modules — **120**, the same
population `daroobank/test_monitoring_response_plan.py` pins as `PROJECT_MODULE_COUNT` — of which
**40** are inside `daroobank/`. Cross-package import edges: **23**. Distinct pairs importing each
other in both directions: **9**, six of them running through `daroobank/`, the busiest being
`catalog<->daroobank` at 16 modules one way and 4 the other. Pairs that run one way only: **5**.
Modules that reach into another package at all: **47 of 120**. `staff_security` has nine modules,
of which the only layer file is `models.py`. No app has an `admin.py`, no app has an `apps.py`,
there is no import-linter configuration, and nothing in the tree would refuse a new edge that
crosses a boundary the documents drew.

### Two hosting files, neither of them production

`Dockerfile`, **10 lines**: `FROM python:3.11-slim`, a hash-pinned install of both lock files,
`COPY . .`, `EXPOSE 8000`, and a `CMD` that waits for the database, runs `migrate --noinput` and
then `exec python manage.py runserver 0.0.0.0:8000`. **0** `USER` lines, **0** `HEALTHCHECK`, one
stage, **0** `collectstatic` — in the image, in the compose file, in the workflow or anywhere in
the 232 code and configuration files. `compose.yaml`, **44 lines**, two services: `db` publishes
on
`127.0.0.1` only and holds the file's one healthcheck; `web` builds from the local context,
publishes `'8000:8000'` on every interface, sets `DAROOBANK_DEBUG: ${DAROOBANK_DEBUG:-1}` — debug
on unless told otherwise — and has **0** of `mem_limit`, `cpus`, `deploy:`, `replicas`,
`read_only`, `cap_drop`, `security_opt`, `user:` and `networks:`. `.dockerignore` is 22 lines and
excludes both `.env` and `.git`. The base-image tags, the artifact tokens and the workflow shape
belong to [ADR 0226](0226-ci-artifact-gate.md) and are cited, not re-measured.

`daroobank/settings.py` is 137 lines, **7** of them gated on `DEBUG` and **5** differing between
the two configurations. `STAFF_PORTAL_ENABLED = DEBUG`. There is no `ASGI_APPLICATION`, no
`LOGGING`, no `CSRF_TRUSTED_ORIGINS`, no `STORAGES` and no `STATICFILES_STORAGE`; there is a
`STATIC_ROOT`, a `WSGI_APPLICATION` and a four-line `daroobank/wsgi.py`, and no
`daroobank/asgi.py`.

### The route census in the deployable configuration

All 55 routes — 12 public and 43 staff, the split [ADR 0234](0234-network-tls-plan.md) owns —
requested through the project's own test client over HTTPS, each exactly as `daroobank/urls.py`
writes it, with sample values for the converters:

| configuration | all 55 | the 12 public | the 43 staff | middleware |
| --- | --- | --- | --- | --- |
| `DEBUG=1` | `{302: 41, 200: 9, 404: 4, 405: 1}` | `{200: 8, 404: 4}` | `{200: 1, 302: 41, 405: 1}` | 13 entries |
| **`DEBUG=0`, the only deployable shape** | `{404: 47, 200: 8}` | `{200: 8, 404: 4}` | `{404: 43}` | 14, `XFrameOptionsMiddleware` added |
| `DEBUG=0` with the health probes on | `{404: 45, 200: 10}` | `{200: 10, 404: 2}` | `{404: 43}` | 14 |

The staff column confirms ADR 0234 and is cited. The public column is new, and 4 of the 12 answer
404 in every configuration: `/health/live/` and `/health/ready/` because
`DAROOBANK_HEALTH_PROBES_ENABLED` defaults to off, `/products/1/` and `/api/v1/products/1/`
because
the database holds no rows. So **47 of the 55 routes — 85% of the surface — answer 404** in the
configuration the readiness command can call ready: 43 of them from one line of
`daroobank/middleware.py`, `if is_staff_path and not settings.STAFF_PORTAL_ENABLED: response =
HttpResponseNotFound()`. Three public routes (`robots.txt`, `sitemap.xml`, `api/v1/openapi.json`)
are registered without a trailing slash, and the first version of this census appended one to
every
route, inventing three 404s of its own making; the correction is recorded because a census makes
that error silently.

### The only readiness mechanism, run thirteen times

`check_deployment_readiness` is 189 lines with **10** required checks and **6** review items, both
lists owned by `daroobank/test_monitoring_response_plan.py`. Run against the migrated cluster, in
thirteen configurations: development reports `ready=False` with four failed checks; non-debug
unmigrated reports one; **non-debug migrated reports `ready=True`, `failed=[]` and exits 0**;
`--strict` then exits 1 on two review items alone; and non-debug migrated with HSTS at 31536000
and
a trusted proxy network reports **`ready=True`, `review=[]`, exit 0 under `--strict`** — fully
green, in a tree with no application server, no collected static files, no logging configuration,
no TLS endpoint and no reverse proxy. A bad secret, a bad host list or an unreachable database
produces no report at all: `ImproperlyConfigured: DAROOBANK_SECRET_KEY must be a non-debug secret
with a supported shape.`, `ImproperlyConfigured: DAROOBANK_ALLOWED_HOSTS must explicitly list
valid
non-debug hosts.` and `OperationalError: connection refused` are raised before the JSON is
written.
A wrong database password still reports `ready=True`, because the cluster authenticates by `trust`
and never asks.

Searching the command's own 189 lines, **13** categories of deployment vocabulary appear **0**
times: collected static files, a static-files backend, a production server, logging, clock skew, a
rate limit or request ceiling, a provider or vendor, a region or datacentre, data residency, a
build artifact, replicas or workers, a connection pool, and `CSRF_TRUSTED_ORIGINS`. The word
`owner` appears **0** times. The only throttle it names is its own `synthetic_login_throttle`
review
item, about the debug-only login window. Its scope line is exact and is quoted verbatim by the
plan:
*"settings and database shape for this process only; not monitoring, alerting, MFA, TLS issuance,
backups, network isolation or an independent security assessment"*, and its docstring says *"a
zero
exit status is not a deployment authorization"*.

### No provider, no region, no owner

Of the 478 tracked non-document text files, **0** name a cloud provider, counted against a 28-name
list. Of the 273 documents other than the six this delivery writes, **22** name a provider, a
region
or a residency question, **7** name `data residency`, **15** name Iran or Iranian and **1** names
a
jurisdiction; none records a decision. Two non-test modules name a place and both name the same
one
— `TIME_ZONE = 'Asia/Tehran'` and `DEFAULT_ZONE = 'Asia/Tehran'` — and a timezone is not a
datacentre. **56** documents contain the word `owner` and **30** say there is none.
`docs/OPERATIONS_RUNBOOK.md:17` asks that ownership, backup cadence, off-host retention, RPO/RTO
and the recovery environment be defined before deployment, and adds *"no values have been
approved"*. There is no exceptions register in any form: no document, no table, no model. The 23
status lines that disclaim a deployment are the closest thing to one.

## Red checks

One per test in `daroobank/test_architecture_hosting_plan.py`, in the order the suite runs them.

* the plan keeps its five sections, in order — `test_the_plan_keeps_its_five_sections`;
* the plan measures before it prices, decides before it prices, and ends with its limits —
  `test_the_plan_measures_before_it_prices`;
* the measured section keeps its ten subsections and opens with the environment —
  `test_the_plan_has_ten_measured_subsections`;
* both gate cells appear verbatim in the plan as the row carried them before this delivery wrote
  into it, they are 52 and 211 characters long, the row still opens with both, and no neighbouring
  row measured less — `test_the_plan_opens_with_both_gate_cells_verbatim`;
* the gate row now carries the measurement, cites this record, the plan and this suite, and claims
  nothing this delivery did not establish — `test_the_gate_row_carries_the_measurement`;
* the plan asks the five questions it promises, each of them under its own number in the
  introduction — `test_the_plan_names_the_five_questions_it_answers`;
* the plan cites all nineteen neighbouring records instead of repeating them —
  `test_the_plan_cites_the_neighbours_it_does_not_repeat`;
* the options table prices eleven lettered options in four cells each, and option A changes
  nothing — `test_the_options_table_prices_eleven_options`;
* the nine decisions are numbered from one and the first is the do-nothing one —
  `test_the_nine_decisions_are_numbered`;
* the verification list has nine items and says the suite holds the numbers —
  `test_the_verification_list_has_nine_items`;
* the plan states its own limits, including the commit, the cluster and the suite —
  `test_the_plan_says_what_it_does_not_establish`;
* this record is 0240, is the last record, and is listed in the index —
  `test_the_record_is_the_next_free_number_and_is_indexed`;
* this record names this suite, its test count, and that the suite needs no database —
  `test_the_record_names_this_suite`;
* this record keeps its six sections, its date and its `accepted` status —
  `test_the_record_keeps_its_six_sections`;
* every red check names a test that exists, and every test has a red check —
  `test_every_red_check_names_a_test_that_exists_here`;
* the record and the plan agree on the headline numbers and phrases, and every number the two of
  them share is spelled the same way in both —
  `test_the_record_and_the_plan_agree_on_the_headline_numbers`;
* there are 239 records, contiguous and unique, and 78 of them name architecture or hosting —
  `test_the_record_total_is_the_owner_pin`;
* exactly one record has no line-level `Status:` field, and it is `0001` —
  `test_exactly_one_record_has_no_line_level_status_field`;
* exactly 30 records are accepted, they are `0210`–`0239` with no gap, twelve are plans, and
  `0001`
  is not among them — `test_the_accepted_records_are_pinned_and_contiguous`;
* `0001` is still `Proposed`, still dated 2026-11-22, and still sets itself the condition it has
  not
  met — `test_the_record_that_chose_this_architecture_is_still_proposed`;
* 23 status lines disclaim a deployment, including the two this record quotes —
  `test_the_status_lines_disclaim_a_deployment`;
* 200 of the 238 status lines say `development` — `test_the_status_vocabulary_is_development`;
* the diagram names exactly ten nodes, in drawing order, and the eight architecture documents are
  288 lines in total — `test_the_diagram_names_ten_nodes`;
* the five empty nodes are still empty in the 232 code and configuration files, and the four
  sentences that disclaim them are still in the documents —
  `test_the_five_empty_nodes_are_still_empty`;
* neither lock file provides a queue, a server, a static backend or an object-store client —
  `test_no_lock_file_provides_a_queue_a_server_or_a_static_backend`;
* the architecture document still separates `**Current:**` from `**Target architecture below is
  proposed:**` and still requires deviations to be recorded as ADRs —
  `test_the_architecture_document_separates_current_from_proposed`;
* the boundary population is the owner's 120 modules, 40 of them in `daroobank/`, and
  `staff_security` has nine modules with no service, view or form layer —
  `test_the_module_population_is_the_owner_pin`;
* there are 23 cross-package import edges and 47 crossing modules, and the busiest line is
  `catalog` into `daroobank` at 16 and 4 — `test_the_cross_package_import_edges_are_pinned`;
* the nine two-way pairs and five one-way pairs are the pinned lists, the two lists between them
  cover every pair the imports make, and six of the nine run through `daroobank/` —
  `test_the_two_way_pairs_are_pinned`;
* nothing declares or enforces the boundary: no import-linter configuration, no dependency in
  either
  lock file, no `apps.py` and no `admin.py` —
  `test_nothing_declares_or_enforces_the_import_boundary`;
* the reserved consultation domain is still a sentence and still has no module —
  `test_the_reserved_consultation_domain_is_a_sentence`;
* there are exactly two hosting files, both say they are development-only in line one, and the
  deployment guide and runbook still say there is no deployment —
  `test_the_only_two_hosting_files_say_they_are_development`;
* the image's one `CMD` waits for the database, migrates, and then starts
  `runserver 0.0.0.0:8000`,
  in that order — `test_the_image_starts_the_development_server_and_migrates`;
* the image has 0 `HEALTHCHECK`, 0 `collectstatic`, one stage, and `collectstatic` is in none of
  the
  232 code and configuration files —
  `test_the_image_has_no_healthcheck_and_never_collects_static_files`;
* the compose stack defaults the debug switch on, publishes `web` on every interface, publishes
  `db` on loopback only, and requires seven variables while defaulting seven —
  `test_the_compose_stack_defaults_debug_on_and_publishes_every_interface`;
* the compose stack bounds nothing: 0 of the nine resource, security and network keys, one
  healthcheck on `db` and none on `web` — `test_the_compose_stack_bounds_nothing`;
* `.dockerignore` is 22 lines and excludes `.env` and `.git`, and the compose file has no
  `env_file:` — `test_the_build_context_carries_no_secrets_and_no_history`;
* `settings.py` is 137 lines with 7 gated on `DEBUG`, sets `STAFF_PORTAL_ENABLED = DEBUG`, and has
  no `ASGI_APPLICATION`, `LOGGING`, `CSRF_TRUSTED_ORIGINS`, `STORAGES` or `STATICFILES_STORAGE` —
  `test_the_deployment_pieces_the_tree_lacks_are_pinned`;
* the readiness command is 189 lines and reports the owner's 10 required checks and 6 review
  items,
  and still says a zero exit status is not a deployment authorization —
  `test_the_readiness_checks_are_the_owner_pins`;
* the scope line is verbatim what the plan quotes —
  `test_the_readiness_scope_line_disclaims_what_it_cannot_see`;
* all thirteen categories of deployment vocabulary are still absent from the command, its only
  throttle mention is its own review item, and the word `owner` appears 0 times —
  `test_the_thirteen_absences_are_still_absent_from_the_command`;
* the two refusals the plan reports are the guards' own messages, character for character —
  `test_the_refusals_the_plan_reports_are_the_guards_own_messages`;
* the plan reports thirteen runs, three of which exit zero and ready, and says what a green run is
  compatible with — `test_the_plan_reports_a_green_strict_run_in_a_tree_with_no_server`;
* the route counts are the owner's, and the owner's four classes add up to the 12 public routes —
  `test_the_route_counts_are_the_owner_pins`;
* exactly three public routes are registered without a trailing slash, and the plan records the
  trap — `test_three_public_routes_are_registered_without_a_trailing_slash`;
* the portal gate is one condition in one line of middleware answering `HttpResponseNotFound()`,
  and the plan quotes it — `test_the_portal_gate_is_one_line_of_middleware`;
* the census tables report `{302: 41, 200: 9, 404: 4, 405: 1}`, `{404: 47, 200: 8}` and
  `{404: 45, 200: 10}`, the public class is `{200: 8, 404: 4}` in both configurations, and the
  plan
  says the staff column is cited rather than re-measured —
  `test_the_census_tables_report_the_status_distributions`;
* no non-document text file names a cloud provider, and the population is the pinned 478 —
  `test_no_code_or_configuration_file_names_a_cloud_provider`;
* 56 documents name an owner, 30 say there is none, and the runbook and deployment guide still
  defer both — `test_the_documents_that_say_there_is_no_owner_are_pinned`;
* the seven sentences that defer the decision are quoted in the plan and still present in the
  documents they came from, and the four place-and-residency counts hold —
  `test_the_plan_quotes_the_sentences_that_defer_the_decision`;
* only two non-test modules name a place and both name `Asia/Tehran`, and the plan says a timezone
  is not a datacentre — `test_the_only_places_named_in_code_are_one_time_zone`;
* the document, record and suite-line totals hold the relation the owner pins state, and the
  population this suite counts over is the tracked total minus the six documents this delivery
  writes — `test_the_document_totals_move_by_exactly_this_delivery`;
* the test-module pins of the two suites that own them differ by exactly this file, this file is
  tracked, the tree gained exactly three files, and this suite never names the login route that
  another suite counts — `test_the_neighbour_pins_this_delivery_moves_are_updated`;
* the changelog entry, the testing-strategy paragraph and the record index entry all name this
  delivery, its suite and its test count —
  `test_the_changelog_and_the_testing_strategy_name_this_delivery`.

## Consequences

* The gate row can now be read as a measurement rather than an adjective. Its second cell still
  says only that ADRs and a skeleton exist; the plan beside it says how many ADRs are accepted (30
  of 239, none of them an architecture), how much of the diagram has code (four of ten nodes), how
  modular the skeleton is (23 edges, nine of them two-way, 47 of 120 modules crossing), how
  deployable the tree is (47 of 55 routes answer 404 in the only deployable configuration), and
  what the only readiness mechanism can and cannot see (10 checks, 6 review items, 13 absences).
* A green readiness run is no longer ambiguous. `ready=True review=[] exit 0` under `--strict` is
  reachable with two environment variables in a tree that has no application server, no static
  backend, no logging and no collected files, and this record says so in the same sentence as the
  command's own disclaimer. Option J prices widening the command; the plan does not take it.
* The next lane that touches hosting has a floor. Any image, compose file, settings module,
  middleware line or readiness check that changes now fails a test that states what it was before,
  so a hardening step cannot land without either updating a measurement or explaining itself.
* The architecture question is now answerable in one line: it has never been accepted. Option D
  prices accepting or superseding [ADR 0001](0001-initial-stack.md), and the cost is one status
  line — but the plan does not say who is authorized to write it, because no document does.
* The three things the open cell asks for — owners, a provider, a region — are each measured as
  absent rather than described as pending: 0 provider names in 478 files, 30 documents saying
  there
  is no owner, 22 documents asking the residency question and none answering it. Option K prices
  the record that would answer them and states plainly that it requires the Iranian legal and
  professional review `docs/ASSESSMENT.md` names and this repository cannot perform.
* Four documents and one suite are the whole delivery. No code path, no migration, no setting and
  no dependency changed, so nothing that runs today behaves differently tomorrow.

## Limitations

- **This is not an architecture review, a hosting assessment or a capacity plan.** It records what
  this tree is at one commit. It does not recommend a provider, a region, a server, a topology or
  an owner, and it does not say whether the modular monolith is the right shape — only how much of
  it exists.
- **Absence means absent from the tree.** Every "0" here was counted over the 756 tracked files at
  `1867af4` by the search named beside it. A reverse proxy, TLS endpoint, queue, object store or
  monitoring stack could be running somewhere outside this repository and none of them would
  appear
  here, because none of them is in the tree.
- **One synthetic cluster produced the database and readiness facts.** It has a single superuser
  login role and `trust` authentication, which is why a wrong password still reports `ready=True`.
  A production cluster with `scram-sha-256` and a split role would refuse what was allowed here,
  and `database_reachable` would then mean something it does not mean in this environment.
- **The census and the readiness runs are synthetic.** They ran in the named configurations, over
  HTTPS through the project's own test client, against a migrated cluster holding no rows, on
  synthetic data only. No real source, no real licence, no real patient data and no real host was
  involved, and the readiness command was never run against a deployment, because there is no
  deployment. Two of the four public 404s are a consequence of the empty database and would be
  200s
  or 404s for a different reason against real rows.
- **The node search is a vocabulary search.** A node counts as having code when the words that
  name
  it appear in a non-test code or configuration file; that can miss an implementation which never
  uses the word, and it can flatter a module which does. Each empty node is also disclaimed by the
  document that draws it, which is the stronger half of the evidence.
- **Counts move.** Every number was counted on 2026-11-28 and is pinned by the suite, including
  the
  ones this suite reads out of another suite's file rather than copying. Where a number belongs to
  another suite — the routes, the middleware, the module population, the readiness checks, the
  document and record totals, the base-image tags and the artifact tokens — this record asserts
  the
  relation instead of pinning a second copy.
- **The legal and residency questions are not answered and cannot be.** `docs/ASSESSMENT.md` says
  Iranian hosting, privacy and professional regulation *"require qualified Iranian legal and
  professional review; do not assume compliance."* This record measures the distance to those
  answers; it does not shorten it.
- **Nothing is implemented and no option is chosen.** The eleven options are priced, the nine
  decisions are stated, and the gate stays open. What changed is that its five promises now have
  numbers behind them.
