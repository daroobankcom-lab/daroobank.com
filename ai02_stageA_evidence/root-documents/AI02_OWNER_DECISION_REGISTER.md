# Owner decision register — IRC integrity

Every item below is a decision **only the owner can take**. None has been taken by this
mission. Each row states the decision, the evidence, what each choice costs, and what this
mission recommends **as engineering input, not as a decision** (the recommendation is a
separate, explicitly-labelled column).

| id | decision | options | evidence | cost of each option | engineering input |
| --- | --- | --- | --- | --- | --- |
| **D-1** | Is an acknowledged duplicate a legitimate state? | (a) keep it; (b) abolish it | semantics in report §2; acknowledgement lives only in revision JSON; 13 of 431 catalog tests create duplicates on purpose (measured this mission: B+ adds 1 setUpClass error + 13 test failures over the control; D adds 1 + 12) | (a) needs a universal guard that admits duplicates → D; (b) simplest guard is B+, but the operator loses the workflow and the data must be cleaned first | (a) matches what the product documents and what the suite encodes; (b) is a policy change, not a bug fix. **New this segment:** the contract is *not on `main`* — `DuplicateAcknowledgementRequired` and its test exist only on the unmerged #35/#42 line, so (b) is cheaper today than it will ever be again, and (a) is not yet a shipped promise |
| **D-2** | Identity packages: protect, accept the gap, or defer | (a) accept documented gap; (b) commission a package design; (c) block package creation until designed | `W14`, `W15`; a unique index there is impossible while revisions repeat the parent IRC | (a) zero work, documented risk; (b) schema decision on revision IRC duplication; (c) blocks a workflow | (a) is defensible **only** with the gap written into the operator docs |
| **D-3** | Which writer is allowed to acknowledge? | (a) any writer that sets `daroobank.irc_ack`; (b) only the service, enforced by a signed token the trigger verifies against a server-held secret | `s_raw_sql_with_token`: a raw writer can acknowledge today and is recorded | (a) no cryptography, auditable, simple; (b) more moving parts, secret management, same refusal semantics | (a), with the evidence table as the control; (b) only if raw SQL authors are untrusted insiders |
| **D-4** | If B+ is chosen: when is the census and cleanup? | (a) before the migration; (b) staged: index on a cleaned replica, then swap | `migrate` on populated duplicate data **fails** for B+; D applies and backfills | (a) downtime/coordination; (b) longer project | B+ needs a census either way; D removes that prerequisite |
| **D-5** | The five new defects: fix now, or with the remedy? | (a) separately, now; (b) together with the chosen remedy | N-1 blank projection, N-2 repair creates duplicates, N-3 model-level synonym bound, N-4 a swap cannot be expressed under B+, N-5 the inspection policy flags the partial index; m bound | (a) three small patches, independent of the concurrency decision; (b) one release, larger blast radius | (a) — they are defects regardless of which architecture wins |
| **D-6** | Does the single-writer operational restriction stay in place meanwhile? | (a) yes, documented; (b) no | the previous mission's §8 restriction; this mission shows the race is present in Candidate B (23/31, 26/31) | (a) a coordination cost for operators; (b) an unmitigated race on the service paths | (a) until a remedy lands; it costs nothing in code |
| **D-7** | Must the schema-inspection policy accept a partial unique index? | (a) add an explicit, commented allow-list entry for `catalog_irc_holder_…`; (b) create the index with `RunSQL` so no model constraint exists; (c) leave it failing | (a) keeps the policy honest and visible; (b) hides the index from the policy *and* from the model; (c) blocks any suite run | measured: `unsupported_unique_constraints 1 != 0`, 12 suite assertions fail on D for this alone (finding N-5) | (a) unless the owner prefers no partial index at all, which returns to D-1(b)/B+ |

## Decisions this mission did **not** take, and will not

* No remedy was selected, merged, applied to a branch/PR/`main`, or described as approved.
* No product contract was changed: the acknowledged-duplicate path still works exactly as
  before on every tree that was not deliberately modified for the experiment.
* No PR was merged, no branch pushed over AI-01's work, no migration written outside the
  experimental patch.

## What would change each recommendation

* If the owner says the acknowledgement workflow is obsolete → D-1(b), and B+ becomes the
  cheapest universal answer; D's registry loses its reason to exist.
* If raw SQL authors are considered trusted and audited → D-3(a) stays acceptable.
* If identity packages are about to be redesigned anyway → D-2(b) folds into that work.
* If the operator-facing surface must stay byte-identical → D is the only measured option
  that changes nothing an operator does today, apart from new refusals on paths that
  previously created duplicates silently.
