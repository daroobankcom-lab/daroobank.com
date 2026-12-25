# Security and production deployment plan

Status: proposal, 2026-12-22. Nothing here is deployed, bought or authorized. The development
`Dockerfile` and `compose.yaml` run Django's development server and must not be used in
production. This document orders the work that the measured plans linked below describe one topic
at a time, and adds the Iran hosting evaluation that none of them contains.

## What blocks a launch today

| Order | Gap in this repository | Work needed | Done when |
| --- | --- | --- | --- |
| 1 | `main` still locks Django 5.2.19, which fails `pip-audit --strict` with seven CVEs | Merge the 5.2.20 update (PR #34; PR #36 carries the same commit) | The audit step is green on `main` |
| 2 | A [production image](#the-production-image) is built and scanned in CI but not published or deployed; the scan leaves 23 serious findings without a fix | Accept or remove those findings, publish the image by digest and rehearse a release | The deployed digest is the one CI tested |
| 3 | The image collects static files and CI serves them through `deploy/nginx.conf`, but no real proxy exists | Choose the proxy, set the real host name and certificate, and copy `/app/staticfiles` from the same image to it | CSS, fonts and `js/site.js` load with debug off |
| 4 | The staff portal exists only in debug, because there is no second factor or login audit, and the login limit is opt-in and counts addresses only | Build a second factor, an account-aware login limit and a security event log, then decouple the portal from debug | A password alone cannot open a staff session outside debug |
| 5 | Failed requests are logged to stderr, but nothing keeps or watches the lines | Collect the container's stderr with a retention limit; log staff sign-ins with item 4 | A failed login, a denial and a 500 can each be found in the logs |
| 6 | The development stack connects as a database superuser, and no runtime role exists in a real database | Use separate owner, migration and runtime roles; CI proves the runtime role on synthetic data | The runtime role cannot create, alter or drop a table |
| 7 | No scheduled or off-host backup exists | Take encrypted daily backups, keep a copy with a second provider, and rehearse restores | A restore on a clean host meets the agreed recovery targets |
| 8 | No monitoring and no named responder | Watch the probes, 5xx rate, disk, backup age and certificate expiry | A test alert reaches a named person |

What remains of items 2, 3 and 5 needs a host. Items 4, 6, 7 and 8 need the owner decisions listed
at the end.

## The production image

`Dockerfile.production` is separate from the development image. CI builds it, runs it with debug off
and a read-only filesystem, and probes it with `deploy/check_image.sh`. Nothing publishes it.

- **Server.** Gunicorn, locked by hash in `requirements-production.txt`, runs as user 10001. The code
  belongs to root. `WEB_CONCURRENCY` sets the worker count; each worker has four threads, and each
  busy thread can hold one PostgreSQL connection. It refuses to start with `DAROOBANK_DEBUG=1` or
  fewer than one worker.
- **Release order.** The image never migrates. Run `python manage.py migrate` once per release with the
  migration role, then replace the containers.
- **Proxy.** `deploy/nginx.conf` is a tested example: it ends TLS, serves `/static/`, overwrites every
  forwarded header, hides `/health/`, refuses bodies over 64 KB and limits each address to 5 pages a second with a burst
  of 20. Its log holds no address, path or search term. CI runs it unprivileged in front of the image
  with `deploy/check_proxy.sh`. Visitors behind one shared address share the limit, so review it with
  real traffic. Set `DAROOBANK_TRUST_PROXY_SSL_HEADER=1` and list the proxy's network in
  `DAROOBANK_TRUSTED_PROXY_CIDRS`. Without both, every request is redirected to HTTPS forever.
- **Database role.** With the staff portal off, the server only reads. It needs `SELECT` on five tables
  (`catalog_productpresentation`, `clinical_clinicalpublication`, `clinical_clinicalpublicationwithdrawal`,
  `clinical_clinicalperiodicreview`, `pricing_priceobservation`) and on `django_migrations` for the
  readiness report. CI runs the image with exactly that role and proves that it cannot create a table,
  write a price or read an account. Set the role's own limits as CI does: 10 seconds for a statement
  and 30 seconds for an idle transaction. Neither the application nor the server ends a slow request, so
  without them one slow query holds a thread and a connection until it finishes. No such role exists in a real database yet.
- **Vulnerability scan.** `deploy/scan_image.sh` checks the built image, system packages included, on
  every CI run. It fails on a high or critical finding that has a fix, and names the others in a CI
  notice. On 2026-12-24 those were 2 critical (`perl-base`) and 21 high CVEs in Debian packages;
  someone must accept them or move to a smaller base image. The scan does not cover the proxy,
  PostgreSQL or the OpenSSL bundled with `psycopg`, and it only runs when somebody pushes.
- **Health.** The container check proves that the process answers. It does not test the database: with the
  database down it stays healthy, `/about/` works, `/prices/` is a 500 page and readiness is 503.
- **Logs.** Each failed request is one JSON line on stderr: time, status, method, route pattern, and
  for an exception its type and code location. Paths, search terms, addresses, accounts and exception
  messages are left out. Successful requests are not logged; the proxy owns any access log.

## Target shape

```text
visitor -> TLS proxy (limits, static files) -> Django (WSGI, non-root) -> PostgreSQL 16 (private)
                                                                             |
                                             encrypted backups -> second provider, separate account
```

- The proxy terminates TLS, removes any forwarded headers it receives, refuses oversized bodies
  before buffering them, and limits requests per client.
- Leave `DAROOBANK_PUBLIC_READ_LIMIT` off behind a proxy. It counts by connection address, which is then
  the proxy's, so all visitors would share one limit of 120 pages a minute. The staff login window has
  the same limit of ten sign-ins; both need a trusted client address before they can help here.
- Only the proxy is reachable from the internet. PostgreSQL has no public address.
- Start with a single web host. PostgreSQL connections, not CPU, are the first limit: the
  [connection plan](DATABASE_CONNECTION_PLAN.md) measured refusal at the 98th ordinary connection.
- Images are built and scanned in CI, tagged by commit and deployed by digest. The host never builds
  an image and never needs a package index.

## Control review

| Area | Works today | Still needed | Detail |
| --- | --- | --- | --- |
| Sign-in and sessions | CSRF, one-hour sessions, HttpOnly cookies, secure cookies outside debug, sessions ended when access changes | Second factor, recovery path, account-aware limit | [MFA](MFA_IMPLEMENTATION_PLAN.md) |
| Roles | Permission checks, denials that reveal nothing, author never reviews own work | Owner sign-off, periodic access review, limits on superuser use | [Permissions](API_PERMISSIONS_PLAN.md) |
| Secrets | A weak or missing key stops startup outside debug | Secret store, named holders, a rehearsed rotation using fallback keys | [Rotation](SECRET_ROTATION_PLAN.md) |
| Abuse | Bounded queries, opt-in limiters | Proxy limits and a load test | [Deployment](DEPLOYMENT.md) |
| Audit | Append-only review and decision records | Login, denial and read events with a retention rule | [Read audit](READ_AUDIT_PLAN.md) |
| Supply chain | Hash-locked packages, commit-pinned actions, audits in CI | Base images by digest, SBOM, image signature | [Supply chain](CI_SUPPLY_CHAIN_PLAN.md) |
| Backup | Synthetic restore and encrypted-copy drills in CI | Schedule, off-host copy, key custody, recovery targets | [Backup service](BACKUP_OPERATING_SERVICE_PLAN.md) |
| Monitoring | Opt-in live and ready probes | External checks, alert routing, incident owner | [Monitoring](MONITORING_RESPONSE_PLAN.md) |

## Hosting in Iran

The owner prefers hosting in Iran. The evidence below was gathered on 2026-12-22 from public
sources. It is not legal advice, and no provider was contacted.

**For.** Domestic hosting is the option most likely to stay reachable for the intended audience.
International access was cut from 28 February 2026 for 88 days, while the domestic network stayed
active ([Filterwatch][filterwatch], [RFE/RL][restore]). Connectivity was reported as still degraded
in December 2026 ([State of Surveillance][degraded]).

**Against.** Being in Iran did not guarantee availability: the January 2026 shutdown also disrupted
domestic infrastructure, and access was controlled by allow-lists at data-centre level
([Foreign Policy][fp]). Rationed power cuts of up to two hours a day were announced for November
2026 ([State of Surveillance][degraded]). The domestic network is reported to be monitored by the
government ([The Guardian][guardian]).

**Sanctions.**

- ArvanCloud, a well-known domestic provider, was designated by the United States in June 2023
  ([US Treasury][arvan]). As of April 2024 the United Kingdom still listed it and the European Union
  had removed it ([RFE/RL][arvan-eu]). Check every provider and its parent company against current
  lists before any contact or payment.
- US rules allow many internet communication services to Iran, but exclude web hosting for websites
  of commercial entities located in Iran ([31 CFR 560.540(b)(3)][cfr]). A US cloud or CDN is
  therefore not a safe assumption, even as a fallback.
- GitHub states that it holds a US licence covering developers in Iran, with exceptions for blocked
  parties and certain officials ([GitHub][github]). Equivalent terms for Docker Hub, PyPI and npm
  were not verified.
- The European Union reimposed its Iran measures on 29 and 30 September 2025
  ([Mondaq][eu]). Where the owner, staff and payments are located changes which rules apply.

**Data protection.** The 2018 draft data protection act was reported as not enacted in April 2025
([Law Gratis][draft-law]). The draft would require Iranians' personal data to be stored in Iran or in
approved foreign centres ([ARTICLE 19][article19]). Its status, and any licence that a
pharmaceutical information site needs, must be confirmed by a lawyer in Iran. The public site holds
no visitor accounts or patient data, which keeps this exposure small. Keep it that way for launch.

### Options

| Option | Reachable in a shutdown | Main risk |
| --- | --- | --- |
| A. One provider in Iran | Likely, not certain | One company, one power region, one legal order |
| B. Primary in Iran, encrypted backups with a second provider in Iran | Likely, and data survives the loss of one provider | Both copies fall under the same jurisdiction |
| C. As B, plus an encrypted backup outside Iran | As B, and data survives a national event | Sanctions and export review; uploads stop during a shutdown |
| D. Hosting outside Iran only | No | Fails the audience when it matters most |

**Recommendation: B for launch, moving to C once counsel clears a lawful foreign destination.** No
provider is recommended here, because none has been screened.

An Iranian host must be able to run without foreign services. Copy release images, the Python and
npm locks' artifacts and the offline restore tools to domestic storage before launch. Keep DNS,
certificate renewal and alerting working when the international link is down, and test that by
blocking outbound traffic on the staging host for a day.

### Questions for each provider

1. Legal name, owners and parent company, for sanctions screening.
2. Data-centre locations, generator runtime and power-cut history for 2026.
3. Whether hosted sites stayed reachable in January and from February to May 2026.
4. Private networking, disk encryption, two-factor access to the control panel and access logs.
5. Snapshot and export formats, and the notice given before data is deleted.
6. Who can access a customer's server, under what process, and whether the customer is told.
7. Service credits, support hours and a named incident contact.

## Launch gates

The owner wants one public launch rather than a staged one. Each gate can still be passed privately.

1. **Buildable:** items 1, 2, 3 and 5 done, with the production image tested in CI.
2. **Protected:** items 4 and 6 done, with an independent security review.
3. **Recoverable:** items 7 and 8 done, with one full restore and one alert rehearsed on staging.
4. **Allowed:** hosting, licensing and sanctions answers received in writing.
5. **Approved:** content and prices signed off by qualified reviewers, and launch authorized by the
   owner.

If a release fails, redeploy the previous image digest. Do not reverse a migration on live data:
ship schema changes in two steps so that the previous image still works.

## Incident response, first hour

1. Record the time and the symptom, and name one person in charge.
2. Contain: turn off the staff portal, block the source at the proxy, or withdraw the affected
   content. Keep logs and a database copy before changing anything.
3. For a leaked key, rotate it. Every staff session ends, which is expected.
4. For wrong clinical content or a wrong price, withdraw it first and investigate second.
5. Tell the owner, and ask counsel whether anyone else must be notified.

## Decisions for the owner

1. Who holds production access, who is on call and who approves a release?
2. Which second factor do staff use, and who can recover a locked account?
3. How much data may be lost, and how long may the site be down? Suggested start: 24 hours and
   8 hours.
4. Which lawyer reviews Iranian licensing and data rules, and which reviews sanctions?
5. Is an encrypted backup outside Iran acceptable once it is cleared?

[filterwatch]: https://filter.watch/wp-content/uploads/sites/2/2026/03/Wartime-Digital-Isolation-Irans-Strategic-Internet-Shutdown.pdf
[restore]: https://www.globalsecurity.org/wmd/library/news/iran/2026/05/iran-260526-rferl02.htm
[degraded]: https://stateofsurveillance.org/news/iran-internet-blackout-january-2026/
[fp]: https://foreignpolicy.com/2026/02/24/tehran-internet-tiered-connectivity-shutdown/
[guardian]: https://www.theguardian.com/technology/2026/apr/06/iran-internet-blackout-is-longest-national-shutdown-since-arab-spring
[arvan]: https://home.treasury.gov/news/press-releases/jy1518
[arvan-eu]: https://www.rferl.org/a/iran-eu-sanctions-arvancloud-internet-censorship/32897604.html
[cfr]: https://www.ecfr.gov/current/title-31/subtitle-B/chapter-V/part-560/subpart-E/section-560.540
[github]: https://docs.github.com/en/site-policy/other-site-policies/github-and-trade-controls
[eu]: https://www.mondaq.com/uk/export-controls-trade-investment-sanctions/1688850/the-eu-reimposes-nuclear-related-sanctions-on-iran
[draft-law]: https://www.lawgratis.com/blog-detail/privacy-law-at-iran
[article19]: https://www.article19.org/wp-content/uploads/2019/06/Legal-Analysis-of-Draft-Data-Protection-Act.pdf
