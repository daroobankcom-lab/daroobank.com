# The architecture and hosting plan, and what this repository can enforce about its own shape

`docs/PHASE1_RELEASE_EVIDENCE.md` is the only place in this repository that lists its release
gates, and of its eleven rows this is the one whose measured cell is shortest. It says, in full:
*"ADRs and a modular Django/PostgreSQL skeleton exist."* Fifty-two characters. The cell beside
it says: *"**Open:** owners approve architecture, data classification, provider/region, legal and
operational responsibilities; assess connectivity, vendor and data-residency constraints.
Document decisions and exceptions."* Two hundred and eleven characters, and every one of them
is a promise about a person, a place or a piece of paper rather than about a line of code.

Ten of the eleven rows now carry a measurement. This row does not, and it is the row the other
ten sit on: the network and TLS record measures what the edge emits, the secrets record measures
what the one key can prove, the monitoring record measures what this repository would notice,
the governance record measures what it can enforce about its own records — and all of them assume
an architecture that somebody approved and a host that somebody chose. Nothing in the repository
records either. This plan measures that absence rather than describing it, and it measures five
things, in this order:

1. whether the architecture has ever been accepted, in the repository's own vocabulary;
2. how much of the diagram in `docs/SYSTEM_ARCHITECTURE.md` has code behind it;
3. whether the modular boundary the documents promise is a boundary the imports respect;
4. whether this tree can be deployed at all, and what the only readiness mechanism says when it
   is asked;
5. whether anything anywhere decides a provider, a region, an owner or an exception.

Nothing here is implemented and no option is chosen. What is repeated from a neighbouring record
is cited rather than re-measured, and the citations are load-bearing: the headers this tree emits
in both configurations belong to
[ADR 0234](ARCHITECTURE_DECISIONS/0234-network-tls-plan.md) and
[the network and TLS plan](NETWORK_TLS_PLAN.md); the shape of the one secret belongs to
[ADR 0183](ARCHITECTURE_DECISIONS/0183-nondebug-config-guards.md) and
[ADR 0238](ARCHITECTURE_DECISIONS/0238-secrets-access-plan.md); the artifact gate and the workflow
shape belong to [ADR 0226](ARCHITECTURE_DECISIONS/0226-ci-artifact-gate.md); backups to
[ADR 0232](ARCHITECTURE_DECISIONS/0232-backup-recovery-plan.md); monitoring and response to
[ADR 0237](ARCHITECTURE_DECISIONS/0237-monitoring-response-plan.md); migration reversibility to
[ADR 0233](ARCHITECTURE_DECISIONS/0233-database-migration-plan.md); what a connection costs to
[ADR 0236](ARCHITECTURE_DECISIONS/0236-database-connection-plan.md); route authorization to
[ADR 0235](ARCHITECTURE_DECISIONS/0235-api-permissions-plan.md); data classification and
retention to [ADR 0239](ARCHITECTURE_DECISIONS/0239-data-governance-plan.md); attribution to
[ADR 0229](ARCHITECTURE_DECISIONS/0229-attribution-gap-plan.md); the absence of rate limiting to
[ADR 0223](ARCHITECTURE_DECISIONS/0223-no-abuse-protection.md) and
[ADR 0228](ARCHITECTURE_DECISIONS/0228-public-read-limit.md); and the readiness report itself,
which this plan runs thirteen times but does not re-derive, to
[ADR 0217](ARCHITECTURE_DECISIONS/0217-deployment-readiness-report.md).

The documents that describe the architecture are short and unusually candid about themselves.
`docs/SYSTEM_ARCHITECTURE.md` is 31 lines and opens by separating what exists from what is
proposed: *"**Current:** Django SSR and a small catalog/search and presentation-detail slice run
locally on PostgreSQL … There are no workers, schedulers or production services yet. **Target
architecture below is proposed:** a modular monolith with carefully designed transaction
boundaries and separate operational processes, not premature microservices."* Its last sentence
is the instruction this plan follows: *"Actual implementation must make architectural deviations
explicit through ADRs."* `docs/TECH_STACK_DECISIONS.md:33` declines to choose a host: *"Linux
containers/processes, reverse proxy, web, database, scheduled workers, monitoring and backups on
infrastructure chosen after Iranian connectivity, data residency, legal and operational review …
No chosen cloud vendor or deployed environment yet."* `docs/DEPLOYMENT.md:3` says *"there is no
production deployment configuration or infrastructure"*, and
`docs/OPERATIONS_RUNBOOK.md:3` says *"This is mostly a prospective checklist"*. The two hosting
files say it in their own first lines: `Dockerfile:1` reads *"Development image; not a hardened
production deployment."* and `compose.yaml:1` reads *"Local development only."*

## What is true today, measured

### The environment behind every number

Every number below was counted on 2026-11-28 against `origin/main` at `1867af4`, with 756 tracked
files, in a container that has no Docker daemon, no reverse proxy, no TLS endpoint, no object
store and no outbound network except to package indexes. Python 3.11, Django 5.2.19 and
psycopg 3.3.9 came from a `.venv` rebuilt from `requirements.txt`, whose six runtime entries are
hash-pinned. The database facts come from PostgreSQL 16.2 on port 5433, started from a stock
`initdb` cluster with `trust` authentication and one superuser login role, and migrated with
`manage.py migrate --noinput`, which applied 32 migrations across 17 modules. That cluster is the
shape the merged records measured and the shape CI's `postgres:16` service has; it is not a
production cluster, and the readiness command's `database_reachable` check passes against it
without ever testing a password, because `trust` does not ask for one. The route census and the
thirteen readiness runs are both real process runs against that cluster, in the configurations
named in each table.

Nothing was deployed, nothing was published, no provider was contacted and no owner was asked.
Where this plan says a thing is absent it means absent from the tree at that commit, counted by
the command quoted beside it, not absent from the world.

### The architecture has never been accepted, in the repository's own vocabulary

There are 239 decision records, numbered `0001` to `0239` with no gap and no duplicate. 238 of
them carry a line-level `Status:` field; the one that does not is
[ADR 0001](ARCHITECTURE_DECISIONS/0001-initial-stack.md), the record that chose this
architecture, which states its status as a bullet instead — *"**Status:** Proposed, 2026-11-22;
validate through an implementation spike and real workloads."* — and has been `Proposed` since
the day it was written.

Counting the status lines rather than reading them:

| what the status line says | records |
| --- | --- |
| begins `accepted` | **30**, and they are `0210` through `0239` with no gap |
| contains the word `development` | **200** of 239 |
| explicitly disclaims a deployment, a production setup or an authorization | **23** |

The 209 records before `0210` are not accepted; they are `development-only implementation` (51),
`development-only` (43), `development implementation` (9) and a long tail of one-off phrasings.
The disclaimers are in the status line itself, where a reader cannot miss them:
[ADR 0180](ARCHITECTURE_DECISIONS/0180-opt-in-process-database-probes.md) is *"narrow operational
foundation; not deployment approval or a complete readiness check."*;
[ADR 0183](ARCHITECTURE_DECISIONS/0183-nondebug-config-guards.md) is *"fail-closed configuration
guard, not authorization to deploy."*;
[ADR 0184](ARCHITECTURE_DECISIONS/0184-trusted-proxy-scheme.md) is *"configuration foundation
only; no proxy, firewall, TLS endpoint or deployment is established."*;
[ADR 0185](ARCHITECTURE_DECISIONS/0185-opt-in-hsts.md) is *"optional HTTP header configuration,
not an established TLS deployment or production …"*.

Of the 30 accepted records, twelve are the measurement plans `0227` to `0239` — including this
one's neighbours — and the other eighteen are inventories, negative findings and drills
(`no-django-admin`, `no-read-audit`, `no-abuse-protection`, `documentation-graph`,
`populated-rollback-drill`, `ci-artifact-gate`, `migration-reversibility` and the rest). Not one
of the 30 accepts an architecture, a host, a provider, a region, a topology or an owner. The
vocabulary exists and is used consistently; the subject has simply never been put to it.

78 of the 239 records mention architecture or hosting in their text, so the subject is not
avoided — it is described, measured and deferred. What no record does is decide it.

### The diagram names ten nodes and the tree has code behind four

`docs/SYSTEM_ARCHITECTURE.md` draws ten nodes in a `mermaid` block. Each one was searched for in
the **232** tracked non-test code and configuration files — the 478 tracked non-document text
files, minus the 246 test modules and this suite — with documents and tests excluded, because a
document or a test naming a node is a claim about the node, not an implementation of it:

| node in the diagram | what the tree has |
| --- | --- |
| `Browser / future mobile` | real, as a client: `daroobank/test_browser.py` drives synthetic Chromium |
| `SSR web / versioned REST API` | real: 12 public routes, `catalog/views.py` and the OpenAPI document |
| `PostgreSQL` | real, and the largest thing here: 99 code or configuration files name it |
| `Authorized admin` | real but debug-gated: 43 staff routes, all of them 404 outside debug |
| `Scheduler` | one module, `ingestion/schedule.py`, which computes an interval and dispatches nothing |
| `Redis queue` | **nothing**: 0 of the 232, and no Redis client in either lock file |
| `Separate ingestion worker + source adapters` | **nothing**: 0 adapters, 0 workers, 0 crawlers |
| `Optional restricted raw object storage` | **nothing**: 0 of the 232 |
| `Source` | **nothing**: no network source is contacted by any module |
| `Optional independent AI / external clients` | **nothing**: one test file mentions the idea |

The four real nodes are the ones a browser can reach today. The five empty ones are each
disclaimed by the document that draws them, which is why the diagram is honest and still not an
architecture anybody has approved:

* `Redis` is named in seven documents and in **0** of the 232 code and configuration files, and
  `docs/SYSTEM_ARCHITECTURE.md:23` says so itself — *"Redis is an operational dependency only
  after queues are implemented."* Neither `requirements.txt` nor `requirements-build.txt` contains
  `redis`, `celery`, `gunicorn`, `uwsgi`, `uvicorn`, `whitenoise` or `boto`, counted as 0 matches; `gunicorn` has its own lock.
* The worker and adapter node is disclaimed at `docs/CRAWLER_ARCHITECTURE.md:3`: *"no network
  source adapter, crawler, scheduler, credentials, source permissions or inspected Iranian source
  API exists"*, and again at line 30: *"There is no schedule persistence, rights check,
  scheduler, worker, network access, dispatch, run history, lock, checkpoint or publication."*
  The `ingestion` app has ten non-test modules, and the only locking among them is
  `ingestion/locks.py`, whose own docstring reads *"PostgreSQL transaction-scoped coordination
  for development CSV staging"* — a staging lock for concurrent web requests
  ([ADR 0010](ARCHITECTURE_DECISIONS/0010-staging-concurrency.md)), not the DB lease the crawler
  document describes for a dispatched run.
* Object storage is declined by `docs/TECH_STACK_DECISIONS.md:31`: *"No object store is needed for
  a documentation-only repository."*
* The scheduler node's one module is measured by
  [ADR 0002](ARCHITECTURE_DECISIONS/0002-offline-ingestion-window.md), which is
  `development-only implementation` and computes a half-open interval for a supplied instant.

The last sentence of `docs/SYSTEM_ARCHITECTURE.md` asks that deviations be made explicit through
ADRs. There are 239 ADRs and none of them records a deviation, because none of them records the
architecture being implemented at all.

### The modular boundary is 23 import edges, nine of them running both ways

The gate's measured cell promises *"a modular Django/PostgreSQL skeleton"*. Modularity is a claim
about imports, so the imports were counted. The population is the seven packages' non-test,
non-migration modules — `catalog`, `clinical`, `ingestion`, `pricing`, `sources`,
`staff_security` and `daroobank/` — which is **120 modules**, 40 of them inside `daroobank/`, and
is the same population `daroobank/test_monitoring_response_plan.py` pins as `PROJECT_MODULE_COUNT`
rather than a second definition of it. `tools/` (6 modules) and `manage.py` sit outside the
packages and are excluded; migrations and `tests.py` are excluded because neither is a boundary a
module chooses to cross. An `import` or `from … import` line in one package naming a module of
another is one edge:

| measurement | value |
| --- | --- |
| cross-package import edges between non-test modules | **23** |
| distinct package pairs importing each other in both directions | **9** |
| pairs that run one way only | **5** |
| modules that reach into another package at all | **47 of 120** |

The nine two-way pairs, with the module count on each side: `catalog<->daroobank` 16 and 4,
`clinical<->daroobank` 8 and 2, `daroobank<->pricing` 4 and 7, `daroobank<->sources` 2 and 4,
`daroobank<->ingestion` 3 and 4, `catalog<->ingestion` 2 and 1, `ingestion<->pricing` 1 and 3,
`catalog<->sources` 1 and 1, `daroobank<->staff_security` 1 and 1. The five one-way pairs are
`catalog->clinical`, `catalog->pricing`, `clinical->sources`, `pricing->sources` and
`pricing->staff_security`. Two of every five modules cross a package line, six of the nine
two-way pairs run through `daroobank/`, and the busiest line — 16 `catalog` modules importing
`daroobank`, 4 going back — is the project package itself.

The document promises more than adjacency. `docs/SYSTEM_ARCHITECTURE.md:21` says *"Public
controllers query approved projections only; draft, raw, PHI and administrative tables are not
public. Domain services enforce workflows even when called through admin."* — and
[ADR 0218](ARCHITECTURE_DECISIONS/0218-no-django-admin.md) records that there is no admin, so the
second clause is satisfied by absence. Line 22 says *"API/worker independently deployable as
processes from one codebase"*, which the empty worker node makes untestable. Line 20 names six
owning domains and a *"separate **consultation** domain … reserved, disabled and not a dependency
of public reading"*; there is no `consultation` package, no `consultation` app in
`INSTALLED_APPS` and no module by that name, so the reservation is a sentence.

By filename the layers are uneven: every app has `models.py`; `catalog` also has `comparisons.py`,
`identity.py`, `intake.py`, `services.py`, `staff_views.py` and `views.py`; `clinical` has
`evidence.py`, `forms.py`, `inspection.py`, `services.py` and `staff_views.py`; `pricing` has
`comparisons.py`, `forms.py`, `importer.py`, `reviews.py` and `staff_views.py`; `sources` has
`forms.py`, `services.py` and `staff_views.py`; `ingestion` has ten modules; and
`staff_security` has nine modules of which the only layer file is `models.py` — no service, no
view, no form. No app has an `admin.py`. There is no
`daroobank/apps.py`-style dependency declaration and no import linter configuration, so nothing
in the tree would refuse a new edge that crosses a boundary the documents drew.

### Two hosting files, both of which say they are not production

Of the 756 tracked files, exactly two describe how this application is hosted, and both open by
saying they do not describe production.

`Dockerfile`, **10 lines**, in full: a comment, `FROM python:3.11-slim`, one `ENV` line, `WORKDIR
/app`, a `COPY` of the two lock files, one `RUN` that installs both with `--require-hashes`,
`COPY . .`, `EXPOSE 8000`, and a `CMD` of
`python -m tools.wait_for_database && python manage.py migrate --noinput && exec python manage.py
runserver 0.0.0.0:8000`. Counted against what a production image needs:

| check | result |
| --- | --- |
| `USER` directive, so the process is not root | **0** — it runs as root |
| `HEALTHCHECK` | **0** |
| multi-stage build | **no**, one stage |
| `collectstatic` | **0** occurrences in this file; `Dockerfile.production` runs it |
| an application server in the `CMD` | **no** — `runserver`, Django's own development server |
| the image migrates the database on every start | **yes**, `migrate --noinput` is in the `CMD` |

`compose.yaml`, **44 lines**, two services. `db` is `postgres:16`, publishes on
`127.0.0.1:${POSTGRES_PORT:-5432}:5432` so it is reachable from the host loopback only, has the
file's one `healthcheck` (`pg_isready`, 5 s interval, 12 retries) and `restart: unless-stopped`.
`web` is `build: .`, depends on `db` with `condition: service_healthy`, publishes `'127.0.0.1:8000:8000'`
on the host loopback only, and has `restart: on-failure`. Its environment sets
`DAROOBANK_DEBUG: ${DAROOBANK_DEBUG:-1}` — debug **on** unless the operator says otherwise — and
`DAROOBANK_ALLOWED_HOSTS: ${DAROOBANK_ALLOWED_HOSTS:-localhost,127.0.0.1}`. Seven variables are
required with no default (`:?Set …`) and seven have one (`:-`). Counted against what a production
stack needs: **0** of `mem_limit`, `cpus`, `deploy:`, `replicas`, `read_only`, `cap_drop`,
`security_opt`, `user:` and `networks:`, and **0** healthchecks on `web`.

`.dockerignore` exists, is 22 lines, and excludes both `.env` and `.git`, so the build context
does not carry secrets or history into the image. `.github/workflows/checks.yml` is 251 lines with
four jobs, `django`, `local-review`, `windows-scripts` and `compose`, and **0** lines naming a registry, a tag, a push, a publish or a
deploy target — CI builds the image and never publishes it, which is what
[ADR 0226](ARCHITECTURE_DECISIONS/0226-ci-artifact-gate.md) measured from the artifact side and
is not repeated here.

The consequence is exact: **there is no path from this repository to a running production
process.** `Dockerfile.production`, added on 2026-12-22, is built in CI and never published. The development image starts Django's development server as root,
migrates on start, serves no collected static files and publishes its port on the host loopback only
with debug on by default. Every one of those is deliberate and documented as such; the plan's
job is to price what replacing them costs.

### What a deployment needs and what this tree has

| a deployment needs | this tree |
| --- | --- |
| a production WSGI or ASGI server | gunicorn, in `requirements-production.txt` and `Dockerfile.production` only |
| `daroobank/asgi.py` | **absent** |
| `daroobank/wsgi.py` | present, 4 lines |
| `STATIC_ROOT` | present, `BASE_DIR / 'staticfiles'`, with `STATIC_URL = '/static/'` and `STATICFILES_DIRS = [BASE_DIR / 'static']` |
| a backend that serves collected static files | **absent** — no `STORAGES`, no `STATICFILES_STORAGE`, no whitenoise |
| `collectstatic` run anywhere | `Dockerfile.production` only |
| `LOGGING` | outside debug, one JSON line per event on stderr; `{}` in debug |
| `CSRF_TRUSTED_ORIGINS` | **absent** |
| health endpoints | present, `/health/live/` and `/health/ready/`, behind `DAROOBANK_HEALTH_PROBES_ENABLED`, off by default |
| a wait-for-database step | present, `tools/wait_for_database.py`, called by the image before migrating |
| `SECURE_SSL_REDIRECT`, secure cookies, HSTS, a proxy-header switch, trusted proxy networks | present, all of them, all set only outside debug — [ADR 0234](ARCHITECTURE_DECISIONS/0234-network-tls-plan.md)'s territory |
| a reverse proxy, TLS endpoint, scheduler, worker, queue or off-host backup | **absent**, 0 code or configuration files each |

`daroobank/settings.py` is 145 lines, of which **8 are gated on `DEBUG`** and **5 differ between
the two configurations**. `STAFF_PORTAL_ENABLED = DEBUG`, so the portal is not a deployment
decision but a consequence of the debug switch; `SECURE_HSTS_SECONDS = 0 if DEBUG else …`; and in
debug the secret falls back to the literal `'development-only-not-for-production'` while
`ALLOWED_HOSTS` widens to include `.e2b.app` and `testserver`. `TIME_ZONE = 'Asia/Tehran'` is the
only geographic fact in the code, and no provider name appears in any code or configuration file.

### The route surface in the configuration the readiness command can call ready

All 55 routes in `daroobank/urls.py` — 12 public and 43 staff, the split
[ADR 0234](ARCHITECTURE_DECISIONS/0234-network-tls-plan.md) counted — were requested through the
project's own test client over HTTPS, each exactly as `urls.py` writes it. Three public routes
(`robots.txt`, `sitemap.xml`, `api/v1/openapi.json`) are registered **without** a trailing slash;
appending one to every route, which the first version of this census did, invents three 404s of
the probe's own making and is recorded here because it is the kind of error a census makes
silently. Converters were given sample values (`<int:pk>` → `1`, `<str:kind>` → `package`).

| configuration | all 55 | the 12 public | the 43 staff | middleware |
| --- | --- | --- | --- | --- |
| `DEBUG=1` | `{302: 41, 200: 9, 404: 4, 405: 1}` | `{200: 8, 404: 4}` | `{200: 1, 302: 41, 405: 1}` | 13 entries |
| **`DEBUG=0`, the only deployable shape** | `{404: 47, 200: 8}` | `{200: 8, 404: 4}` | `{404: 43}` | 14, `XFrameOptionsMiddleware` added |
| `DEBUG=0` with the health probes on | `{404: 45, 200: 10}` | `{200: 10, 404: 2}` | `{404: 43}` | 14 |

The staff column confirms what ADR 0234 measured — 41 redirects, one 200 and one 405 at debug
import, and all 43 answering 404 in non-debug — and is cited, not re-measured. What that record
never counted is the public column by status, and it is the interesting half: **4 of the 12 public
routes answer 404 in every configuration**. Two are `/health/live/` and `/health/ready/`, which
404 because `DAROOBANK_HEALTH_PROBES_ENABLED` defaults to off, and two are `/products/1/` and
`/api/v1/products/1/`, which 404 because the database holds no rows. The eight that answer 200
are home, search, the search API, the OpenAPI document, prices, about, `robots.txt` and
`sitemap.xml`.

So in the configuration the readiness command can call ready, **47 of the 55 routes — 85% of the
route surface, and every staff route there is — answer 404**: 43 of them produced by one line of
`daroobank/middleware.py`, `if is_staff_path and not settings.STAFF_PORTAL_ENABLED: response =
HttpResponseNotFound()`; two by an opt-in flag that is off; two by an empty database. A
deployment of this tree, in the shape its own gate allows, is a process that serves eight public
pages and refuses everything else.

That is a finding about hosting, not about authorization — the authorization matrix belongs to
[ADR 0235](ARCHITECTURE_DECISIONS/0235-api-permissions-plan.md) — and it has a direct operational
consequence: a load balancer or container orchestrator pointed at `/health/ready/` in a non-debug
deployment gets **404** until somebody sets the flag, which is why the readiness command lists
`health_probes_reachable` as a review item rather than a required check.

### The readiness command, run thirteen times

`manage.py check_deployment_readiness` is the only mechanism in the repository that answers the
question *"can this be deployed?"*. It is 189 lines with **10 required checks** (`debug_disabled`,
`staff_portal_disabled`, `secret_key_shape`, `allowed_hosts_explicit`, `cookies_secure`,
`session_flags`, `ssl_redirect_enabled`, `migrations_applied`, `migration_history_consistent`,
`database_reachable`) and **6 possible review items** (`hsts_disabled`, `proxy_scheme_untrusted`,
`development_hosts`, `health_probes_reachable`, `synthetic_login_throttle`,
`clickjacking_middleware_absent`). It exits 0 when ready and 1 when not; `--strict` also demands
an empty review list. [ADR 0217](ARCHITECTURE_DECISIONS/0217-deployment-readiness-report.md)
measured its shape; what follows is it being run, thirteen times, against the migrated cluster:

| configuration | rc | ready | failed | review |
| --- | --- | --- | --- | --- |
| development, `DEBUG=1` | 1 | False | 4: `debug_disabled`, `staff_portal_disabled`, `cookies_secure`, `ssl_redirect_enabled` | `hsts_disabled`, `development_hosts`, `clickjacking_middleware_absent` |
| development, before migrating | 1 | False | the four above and `migrations_applied` | the same three |
| non-debug, unmigrated | 1 | False | 1: `migrations_applied` | `hsts_disabled`, `proxy_scheme_untrusted` |
| **non-debug, migrated** | **0** | **True** | **none** | `hsts_disabled`, `proxy_scheme_untrusted` |
| non-debug, migrated, `--strict` | 1 | True | none | the two review items are why |
| **non-debug, migrated, HSTS 31536000 and a trusted proxy network, `--strict`** | **0** | **True** | **none** | **none** |
| non-debug, no secret | 1 | — | `ImproperlyConfigured: DAROOBANK_SECRET_KEY must be a non-debug secret with a supported shape.` | — |
| non-debug, the development secret | 1 | — | the same refusal | — |
| non-debug, a 6-character secret | 1 | — | the same refusal | — |
| non-debug, no hosts | 1 | — | `ImproperlyConfigured: DAROOBANK_ALLOWED_HOSTS must explicitly list valid non-debug hosts.` | — |
| non-debug, `*` as the only host | 1 | — | the same refusal | — |
| non-debug, the database port closed | 1 | — | `OperationalError: connection refused`, as a traceback | — |
| non-debug, a wrong database password | 0 | True | none | the cluster authenticates by `trust`, so the password is never checked |

Three of the thirteen rows are the finding. The fourth says that a process with no application
server, no collected static files, no logging configuration, no TLS endpoint and no reverse proxy
reports `ready=True` and exits 0. The sixth says the command can be made to report
`ready=True review=[]` with **rc=0** under `--strict` — fully green — by setting two environment
variables, in a tree that still has none of the four artifacts above. The seventh to twelfth say
that a bad secret, a bad host list or an unreachable database does not produce a report at all:
the process raises before the JSON is written, so the failure mode of the only readiness
mechanism is a traceback rather than a finding.

### Thirteen things the only readiness mechanism never looks at

Searching the command's own 189 lines for the vocabulary of deployment, each of the following
appears **0** times — the exception is item 12, which says what it finds instead — and each of
them
is a thing a host must provide and this tree does not:

1. collected static files, or any static-files serving backend;
2. a production WSGI or ASGI server, or the word `gunicorn`;
3. logging, or `LOGGING`;
4. clock skew, or NTP;
5. a rate limit or a request ceiling: `rate limit`, `ratelimit`, `429` and `Retry-After` each
   appear 0 times, and the only throttle the command names is its own `synthetic_login_throttle`
   review item, which is about the debug-only login window — the finding
   [ADR 0223](ARCHITECTURE_DECISIONS/0223-no-abuse-protection.md) reached from the other side;
6. a provider, a cloud or a vendor;
7. a region, a datacentre or data residency;
8. an image digest, a tag or any build artifact;
9. the number of processes, workers or replicas;
10. database capacity, or a connection-pool size —
    [ADR 0236](ARCHITECTURE_DECISIONS/0236-database-connection-plan.md)
    priced the pool and the command does not read it;
11. `CSRF_TRUSTED_ORIGINS`, which the settings module does not define either;
12. a backup, except to say in its own scope line that backups are out of scope;
13. an owner: the word appears **0** times. The docstring does say *"a zero exit status is not a
    deployment authorization"*, but it never says whose authorization that would be.

The command's scope line is explicit and correct: *"settings and database shape for this process
only; not monitoring, alerting, MFA, TLS issuance, backups, network isolation or an independent
security assessment"*, and *"a zero exit status is not a deployment authorization"*. The plan's
point is not that the command overclaims — it does not — but that it is the only mechanism, that
`docs/DEPLOYMENT.md:74` tells an operator to run it *"for each process before and after a
deploy"*, and that a green run of it is compatible with a tree that cannot be deployed.

### No provider, no region, no owner

The gate's open cell asks for three named things: owners, a provider and a region. Each was
searched for.

* **Provider.** Of the 474 tracked non-document text files — code, configuration, lock files,
  templates, `.env.example`, the workflow and the two hosting files — **0** name a cloud provider,
  counted against a 28-name list (`aws`, `ec2`, `s3`, `rds`, `gcp`, `google cloud`, `azure`,
  `heroku`, `render.com`, `fly.io`, `railway`, `digitalocean`, `hetzner`, `ovh`, `linode`,
  `vultr`, `arvancloud`, `arvan`, `sotoon`, `parspack`, `vercel`, `netlify`, `kubernetes`,
  `openshift` and the rest). In the documents, **22** of the 273 counted name a provider, a region
  or a residency question, **7** name `data residency`, **15** name Iran or Iranian and **1**
  names
  a jurisdiction, and not one records a decision. `docs/TECH_STACK_DECISIONS.md:33` is the closest
  the repository comes, and
  it ends *"No chosen cloud vendor or deployed environment yet."* `docs/ASSESSMENT.md` hands the
  subject outward: *"Professional verification, privacy, retention, hosting and telehealth
  regulation require qualified Iranian legal and professional review; do not assume compliance."*
* **Region.** Two non-test modules name a place and both name the same one:
  `daroobank/settings.py:115` sets `TIME_ZONE = 'Asia/Tehran'` and `ingestion/schedule.py:9` sets
  `DEFAULT_ZONE = 'Asia/Tehran'`. Three test modules repeat it.
  `docs/CRAWLER_ARCHITECTURE.md:11` fixes an intended window of *"23:00–01:00 Asia/Tehran"* for a
  scheduler that does not exist. A timezone is not a datacentre. No document states where data
  would be stored, and `docs/DEPLOYMENT.md:66` proposes a topology —
  *"TLS-terminating reverse proxy → independent Django web processes → PostgreSQL; separate
  scheduler and bounded worker processes → Redis queue"* — in which six of the seven elements have
  0 code or configuration files behind them.
* **Owner.** 56 of the 273 counted documents contain the word `owner`; **30 of them say there is
  none**, in phrases
  like `no owner`, `without an owner` and `owner is not`. `docs/OPERATIONS_RUNBOOK.md:17` is the
  plainest: *"Before deployment, define ownership, encrypted backup cadence, off-host retention,
  RPO/RTO and recovery environment according to business and legal requirements; no values have
  been approved."* `docs/DEPLOYMENT.md:74` asks the operator to *"Obtain owner sign-off"* on two
  plans, and this repository contains no record of a signature, a name or a date.

The document population behind those three counts is the 273 tracked markdown files other than the
six this delivery writes — this plan, its record, the record index, the gate row, the changelog
and
the testing strategy — so that a sentence added here does not move a number that was measured
before the delivery landed.

There is also no exceptions register. The gate cell ends *"Document decisions and exceptions."*
No document in the tree is an exceptions register, no model holds one, and the 23 status lines
that disclaim a deployment are the closest thing to a recorded exception — each one saying, in
effect, *this record is not the decision you are looking for*.

## Candidate approach and decisions required

1. **Record the surface, change nothing.** This plan, its record and its suite are the delivery.
   The gate stays open, but each of its five promises now has a number behind it: 30 accepted
   records of which 0 accept an architecture; 4 of 10 diagram nodes with code; 23 import edges of
   which 9 run both ways; 2 hosting files of which 0 describe production; 47 of 55 routes
   answering 404 in the deployable configuration; 13 readiness runs of which 1 is fully green in
   a tree that cannot be deployed; 0 providers, 0 regions and 30 documents saying there is no
   owner.
2. **Decide whether the architecture is accepted.**
   [ADR 0001](ARCHITECTURE_DECISIONS/0001-initial-stack.md)
   has said `Proposed` since 2026-11-22 and asks to be validated *"through an implementation
   spike and real workloads"*. The spike exists — a vertical slice runs — and the workloads do
   not. Accepting it, superseding it, or writing a new record that accepts a narrower
   architecture than the diagram draws are all one decision each, and until one is taken the
   repository's own vocabulary says its architecture is unapproved.
3. **Decide what the diagram means when five of its nodes are empty.** Either the diagram is a
   target and the document says which nodes are targets (it partly does), or it is the
   architecture and the five empty nodes are deviations that the document's own last sentence
   requires be recorded as ADRs. Option two costs 5 records; option one costs 5 sentences.
4. **Decide whether the boundary is enforced.** 47 of 120 modules cross a package line and 9
   pairs do it both ways. An import linter, a `apps.py` dependency declaration or a CI check would
   make a new crossing edge fail a build; today nothing would notice. The price is one
   configuration file and one CI step, plus the work of deciding which of the 23 existing edges
   are allowed.
5. **Decide whether the staff portal stays coupled to debug.** `STAFF_PORTAL_ENABLED = DEBUG` is
   the single line that turns 43 of 55 routes off in every deployable configuration.
   `docs/DEPLOYMENT.md:74` already asks for owner sign-off *"before … decoupling the staff portal
   from debug mode"*, so the coupling is known and deliberate; what is missing is the decision
   that ends it, and [ADR 0235](ARCHITECTURE_DECISIONS/0235-api-permissions-plan.md) priced the
   authorization half of it.
6. **Decide what serves the application.** `Dockerfile.production` now runs gunicorn as a
   non-root user and collects static files, which the proxy must serve. No host, process manager
   or proxy is chosen, no ASGI module exists, and the development `CMD` still runs Django's
   development server as root.
7. **Decide whether the image is allowed to migrate on start.** `migrate --noinput` is in the
   `CMD`, so every container start mutates the schema, and
   [ADR 0233](ARCHITECTURE_DECISIONS/0233-database-migration-plan.md) measured that the rollback
   direction works only on a throwaway database. A separate migration step, or a refusal to start
   on an unmigrated database, is the alternative the readiness command's `migrations_applied`
   check already half-assumes.
8. **Decide the provider, the region and the residency answer.** This is the gate's own wording
   and it is not a code decision: 25 documents ask the question, 6 name data residency, 0 answer
   it. Whatever is chosen has to be recorded, because `docs/ASSESSMENT.md` says the Iranian legal
   and professional review cannot be assumed and this repository cannot perform it.
9. **Decide who owns what, and where that is written.** 30 documents say there is no owner and no
   document holds one. The gate asks for owners of architecture, data classification,
   provider/region, and legal and operational responsibilities. An owners register — a document,
   a table, or a field on a model — does not exist in any form, and the exceptions register the
   same cell asks for does not exist either.

## Options and what each costs

| Option | What changes | Price, counted | What it still does not answer |
| --- | --- | --- | --- |
| **A. Leave the architecture and hosting surface exactly as measured** | nothing | 0 code files, 0 settings, 0 documents. The gate stays open and its five promises stay adjectives | why the only readiness mechanism can be fully green in a tree with no server |
| **B. Write the measured surface into the documents only** | this document, its record, and one sentence each in the gate row, the changelog and the testing strategy | 4 documents, 0 code files, 0 migrations | whether any of it will ever be decided |
| **C. Pin the surface in a suite of its own** | `daroobank/test_architecture_hosting_plan.py`, which this delivery adds | 1 test module, 0 code files changed, database-free, so it runs in every environment | whether a pin should have been a mechanism |
| **D. Accept or supersede the architecture record** | `Status:` on [ADR 0001](ARCHITECTURE_DECISIONS/0001-initial-stack.md), or a new record that supersedes it with the narrower architecture the tree actually has | 1 status line or 1 new record; 0 code files. The accepted-record count moves from 30 | who is authorized to accept it, which no document names |
| **E. Mark the diagram's empty nodes as targets** | five sentences in `docs/SYSTEM_ARCHITECTURE.md`, or five deviation records as its own last line requires | 1 document or 5 records; 0 code files | when a queue, worker, adapter, object store or external client becomes real |
| **F. Enforce the import boundary** | an import-linter or CI configuration naming the allowed crossings among the 23 edges and 9 two-way pairs | 1 configuration file, 1 CI step, 1 decision per existing edge; 0 code files if the edges are grandfathered | whether the nine two-way pairs are a design or an accident |
| **G. Add a production server and a static strategy** | one lock-file entry, `daroobank/asgi.py` or a WSGI command, a `STORAGES` backend, a `collectstatic` step in the image, and a non-root `USER` | 1 dependency, 1 module, 2 settings, 4 image lines; 0 migrations. Every count in the hosting tables above moves | which server, which static backend, and who operates them |
| **H. Split migration out of the image `CMD`** | the `CMD` loses `migrate --noinput` and gains a refusal to start unmigrated, or a separate one-shot migration step in the compose file and the deploy procedure | 1 image line, 1 compose service or 1 runbook step; depends on [ADR 0233](ARCHITECTURE_DECISIONS/0233-database-migration-plan.md) | who runs the migration, with which credentials, under which rollback plan |
| **I. Decouple the staff portal from debug** | `STAFF_PORTAL_ENABLED` becomes its own variable, and the 43 staff routes need an authorization decision before they are reachable in a deployable configuration | 1 settings line, 1 middleware line, 1 documented variable, 1 compose entry; depends on [ADR 0235](ARCHITECTURE_DECISIONS/0235-api-permissions-plan.md) and [ADR 0230](ARCHITECTURE_DECISIONS/0230-mfa-implementation-plan.md) | whether 43 routes should be reachable from the internet at all |
| **J. Widen the readiness command toward hosting** | the 13 absences above become checks or review items: collected static files, a static backend, a production server, logging, replicas, pool size, `CSRF_TRUSTED_ORIGINS` | 1 command file, up to 13 new checks; 0 code files elsewhere. Its scope line, pinned by [ADR 0217](ARCHITECTURE_DECISIONS/0217-deployment-readiness-report.md), has to be rewritten | whether a wider self-report is still honest about what it cannot see |
| **K. Name a provider, a region and an owner** | a record stating the host, the region, the residency position and the accountable owner for each of the gate's five responsibilities, plus an exceptions register | 1 or 2 records, 1 register; 0 code files, 0 migrations; requires the Iranian legal and professional review `docs/ASSESSMENT.md` names and this repository cannot perform | whether the chosen host can lawfully hold this data, which is not a question a tree can answer |

## Verification

Any future implementation of an option above has to demonstrate the following, and the suite added
by this delivery pins the measurements so that a change to any of them fails a test rather than a
sentence:

1. that the accepted-record count, the record total and the one record without a line-level
   `Status:` are still what this plan counted, so that accepting or superseding
   [ADR 0001](ARCHITECTURE_DECISIONS/0001-initial-stack.md) is a visible change rather than a
   quiet one;
2. that the diagram's node list is still ten nodes, and that any node gaining or losing code
   behind it moves a count in this plan's table;
3. that the cross-package import edges are still 23, the two-way pairs still 9 and the modules
   crossing a package line still 47 of 120, so that a new boundary crossing fails a test if
   option F is taken and is at least counted if it is not;
4. that the two development hosting files still say they are development-only in their first lines, that the
   development image still has 0 `USER`, 0 `HEALTHCHECK` and 0 `collectstatic`, and that the compose file
   still defaults the debug switch on — every one of which moves if option G or H is taken;
5. that the route census still answers `{404: 47, 200: 8}` across 55 routes in the non-debug
   configuration and `{200: 8, 404: 4}` across the 12 public routes in both, so that decoupling
   the portal (option I) or enabling the probes changes a pinned number;
6. that the readiness command still has exactly 10 required checks and 6 review items, and that
   its scope line still disclaims monitoring, alerting, MFA, TLS issuance, backups and network
   isolation, which option J would have to rewrite rather than leave stale;
7. that no code or configuration file names a cloud provider, until option K names one in a
   record with an owner and a date beside it;
8. that the count of documents saying there is no owner does not silently fall, because a falling
   count means somebody wrote an owner somewhere and the register that should hold it may not
   exist;
9. that whatever is added does not become a new executable hosting artifact that this plan's
   tables do not describe, which is the failure mode the whole lane exists to prevent.

## What this plan does not establish

This is not an architecture review, a hosting assessment, a security assessment or a capacity
plan, and it does not recommend a provider, a region, a server, a topology or an owner. It
records what this tree is, at one commit, in the vocabulary the tree already uses. No
architecture was accepted, no option was chosen, no code was changed and nothing was deployed.

The absence of a thing in this plan means the absence of that thing from the 756 tracked files at
`1867af4`, counted by the command or search quoted beside it. It does not mean the thing is
impossible, unnecessary or unlawful, and it says nothing about infrastructure that exists outside
this repository — a reverse proxy, a TLS endpoint, a queue, an object store or a monitoring stack
could all be running somewhere and none of them would appear here, because none of them is in the
tree.

The counts are properties of a single commit and they move. The 239 records, the 30 accepted, the
23 import edges, the 55 routes, the 137 settings lines, the 756 tracked files and every number in
every table were counted on 2026-11-28 and are pinned by
`daroobank/test_architecture_hosting_plan.py`, so a change to any of them fails a test instead of
leaving this document quietly wrong. Where a number belongs to another suite — the 55 routes, the
12 commands, the 24 project models, the 17 migration modules, the 32 applied migrations, the
document and record totals — this plan reads the owner's constant out of the owner's file and
asserts the relation rather than pinning a second copy.

The database facts come from one synthetic cluster with one superuser login role and `trust`
authentication. That is why the thirteenth readiness run reports `ready=True` against a wrong
password: the cluster never asks. A production cluster with `scram-sha-256` and a split role would
refuse what was allowed here, and the readiness command's `database_reachable` check would then
mean something it does not mean in this environment.

The route census and the thirteen readiness runs are real process runs, in the configurations
named, against that cluster, on synthetic data only. No real source, no real licence, no real
patient data and no real host was involved. The readiness command was never run against a
deployment, because there is no deployment.

The legal and residency questions the gate asks are not answered here and cannot be.
`docs/ASSESSMENT.md` says Iranian hosting, privacy and professional regulation *"require
qualified Iranian legal and professional review; do not assume compliance"*, and
`docs/PROJECT_OVERVIEW.md:18` gates any future release on *"verified sources, staffing, licensing
and safety review"*. This plan measures the distance to those answers; it does not shorten it.

Nothing here is implemented, and no option is chosen. The five promises in the gate row stay open
after this delivery; what changes is that each one now has a number behind it.
