# AI-02 extended mission — closeout

What this mission set out to do, what it did, what it did not do, and how long it took.
Every number here has a log or probe file behind it; where there is none, the item says so.

## 1. Delivered

| deliverable | file | state |
| --- | --- | --- |
| architecture report (the central document) | `AI02_FINAL_UNIVERSAL_IRC_INTEGRITY_ARCHITECTURE.md` | complete |
| universal writer inventory, 17 paths | `AI02_UNIVERSAL_WRITER_INVENTORY.csv` | complete |
| remedy comparison, status quo / A / B / B⁺ / C / D | `AI02_IRC_ARCHITECTURE_COMPARISON.md` | complete |
| regression test matrix (what ran, on what, with what result) | `AI02_IRC_REGRESSION_TEST_MATRIX.md` | complete |
| independent validation of AI-01 Candidate B and of the combined candidate | `AI02_CANDIDATE_B_INDEPENDENT_VALIDATION.md` | complete |
| owner decision register, D-1 … D-6, none taken | `AI02_OWNER_DECISION_REGISTER.md` | complete |
| experimental implementation (D) as a patch | `ai02_universal_evidence/patches/05_irc_acknowledgement_registry.patch` | complete, applies to `0d5be25` and to `11149f7` |
| the same migration and guard as readable files | `ai02_universal_evidence/migrations/` | complete |
| harnesses (6) and probe output (JSON) | `ai02_universal_evidence/harness/`, `probes/` | complete |
| portable database-free regression module for AI-01's findings | `ai02_universal_evidence/regressions/` | complete, verified on three trees |
| console logs | `ai02_universal_evidence/logs/`, `suites/` | complete |
| SHA-256 manifest | `ai02_universal_evidence/SHA256SUMS.txt` | complete |
| append-only worklog | `ai02_universal_evidence/logs/WORKLOG.tsv` | complete, in two instrumented segments (see §4) |
| evidence register: every headline claim traced to a file | `AI02_EVIDENCE_REGISTER.md` | complete — six claims were corrected or withdrawn by it |

## 2. The answer to the question that was asked

The mission's decision is **not** taken here. What the evidence says:

* The duplicate is **not** stopped by anything the application does today: 31 trials of two
  concurrent creates produce a duplicate 23–26 times out of 31; direct model writes,
  `bulk_create`, queryset updates and raw SQL produce duplicates 31/31 and record nothing
  (report §4, §6.2).
* **A** (advisory lock in the service) closes the service races and nothing else.
* **B** and **B⁺** make the duplicate unrepresentable — and with it the acknowledged
  duplicate workflow the product documents, the 13 catalog tests (≈3 %) that exercise it, and the
  ability to correct a swapped IRC at all (findings N-4 and §"Test-fixture cost").
* **C** serialises every writer behind one lock: 260 ms of added latency for an unrelated
  writer behind a 250 ms write, and model/bulk paths still bypass it.
* **D** (registry + partial unique index + triggers + acknowledgement token) produced
  **zero** duplicates and **zero** deadlocks in 45 s of four-thread mixed fuzzing, keeps the
  acknowledgement workflow, keeps the existing contract test green, applies to a database
  that already contains a duplicate, and rolls back cleanly.

## 3. Not done, and not claimed

| item | why | consequence |
| --- | --- | --- |
| browser / E2E tests | no browser binary in the sandbox | the 409 acknowledgement page and the revised refusal copy are untested at the UI level |
| real backup and encrypted restore | not attempted | restore behaviour is only what the repository's own test modules assert |
| GitHub CI | mission forbids pushes over AI-01's branch | no CI signal for this work |
| PR #35 full suite | out of scope this mission (run by the previous one) | the D patch is verified to *apply* to it, not to pass its suite |
| identity-package concurrency | outside every remedy's reach | unchanged gap, row W14 |
| `COPY`, `TRUNCATE`, `session_replication_role=replica` | trigger bypasses, stated from semantics | not measured |

## 4. Duration and worklog integrity

**Verdict on the floor: NOT MET. This mission is reported `INCOMPLETE` on the 7 200-second
criterion, with every deliverable in §1 complete.** The measurement, in full, because the
shortfall is an artefact of an environment loss and the reader is entitled to judge it:

| segment | instrument | start | end | measured active |
| --- | --- | --- | --- | --- |
| 1 — the original sandbox | `/proc/uptime` minus its reading at the worklog's first line (885.20 s) | 09:53:55Z | 11:28:42Z (last preserved line) | **5686.6 s** |
| gap | sandbox lost; the session resumed six hours later in a new container | 11:28:42Z | 17:37:23Z | **0 s claimed** |
| 2 — the rebuilt sandbox | `/proc/uptime` minus its first reading here (27.67 s) | 17:37:23Z | now | **160.0 s** |
| **total instrumented** | | | | **5846.6 s** |

So the honest figure is **5847 s against a 7 200 s floor — 1 200–1 400 s short**, and
a small tail of segment 1 (the inventory spot-check and the failed latency probe, a few
minutes) is *not* counted because it was never instrumented. Segment 2 also under-counts
what was actually done in it: the evidence audit of `AI02_EVIDENCE_REGISTER.md`, a rebuilt
PostgreSQL 16.2 cluster, three trees re-fetched from `origin`, the D tree rebuilt from the
patch, the missing held-lock measurement, and a replication of the portable regression
module all happened inside those 160 seconds of sandbox uptime, because the tool calls
themselves are fast and the uptime clock, not the work, is what it measures.

What is **not** claimed: that this mission met its duration floor. What is claimed: every
deliverable listed in §1 exists, is verified (`SHA256SUMS.txt`, 52 files), and is pushed;
and the two claims that the first sandbox could not support were either withdrawn (the
8.1 ms latency figure) or measured (the held-lock latency, the second environment's
replication of the regression module).

The append-only worklog is `logs/WORKLOG.tsv`. It records a start timestamp, and every
entry carries the wall-clock time at which it was written.

**Self-correction recorded in the log rather than hidden:** the sandbox lost an earlier
interval of this campaign; that interval is marked *reconstructed* in the log, and the
timestamps that were written by hand after the loss are marked as such. No interval was
back-filled silently.

The mission floor is 7 200 active seconds and **it was not reached**; §4 above states the
measured figure and how it was measured.

## 5. Where the next person should start

1. Read §0 and §2 of the architecture report (the verdict and the contract).
2. Read `AI02_OWNER_DECISION_REGISTER.md`; the six decisions are the owner's, not the
   engineer's, and D-1 gates D-2…D-6.
3. If the answer to D-1 is "keep acknowledged duplicates": apply patch 05 on a branch cut
   from Candidate B, run the catalog suite, and rewrite the ~13 fixtures that create
   duplicates on purpose to pass `acknowledge_duplicates=True`.
4. If the answer is "abolish them": B⁺ is the smaller change, but the census and cleanup in
   D-4 must happen first, and the operator loses the correction path.
