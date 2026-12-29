# AI-02 handoff — duplicate normalized IRC under concurrency

For AI-00 (owner / Stage-A decision) and AI-01 (the sibling PR #35). Written
from this session's evidence only; nothing here is applied to any branch.

Start with `AI02_FINAL_IRC_CONCURRENCY_AUDIT.md` §1, then
`AI02_CONCURRENCY_REMEDIATION_COMPARISON.md` §2 (correctness) and §7 (cost
matrix). Machine-readable summary: `ai02_evidence/SUMMARY.json`. Claim-by-claim
proof: `ai02_evidence/VERIFICATION.md`. One-command reproduction:
`ai02_evidence/reproduce.sh`.

---

## 1. What is not in doubt

* Two independent PostgreSQL sessions can store the same `irc_normalized` value.
  Measured 60/60 in the forced interleaving, 59–60/60 with no interleaving at all
  (`trials/base-race/`, `trials/base-outcome/`), and reproduced on two further,
  independently initialised clusters.
* Every manual writer is affected: create, edit, CSV import, projection repair,
  and the model's own `save(update_fields=['irc'])`.
* The only lock in the code base is scoped to the **staff session key**, so it
  makes a double-clicked confirm button safe and does nothing for two operators
  (`probes/path_probes.json`, E1 vs E2).
* Passing catalog tests do not speak to any of this. In this sandbox 12 catalog
  tests fail on the untouched tree (§7 of the audit) — reported, not hidden.

## 2. What is in doubt — the owner's call

Three positions, one decision (comparison §8):

| position | remedy | cost |
| --- | --- | --- |
| duplicates must never exist | proposal **04** (partial unique index + savepoint mapping) | forbids acknowledged duplicates; migration after `0010`; test fixtures must change |
| acknowledged duplicates are legitimate, the timing must not bypass them | proposal **01** (scoped advisory lock) | none measurable; does not cover ORM/bulk writes |
| we cannot reason about this during Stage-A | proposal **02** (single-writer lock) | ~1 s head-of-line stall per unrelated writer behind a batch |

**The technical position of this audit**: the duplicate row is not the bug — the
missing acknowledgement is. The product documents duplicates as legitimate after
an explicit, recorded acknowledgement, and the suite contains fixtures that
depend on it. Proposal 01 fixes exactly that without touching policy; proposal 04
is the right shape *if* the owner decides duplicates are not a legal state.

Until a remedy is merged, §8 of the audit states the single-writer restriction
that is safe to use as-is. It is a documentation artefact, not code: nothing in
the repository enforces it today.

## 3. What AI-01 should look at in PR #35

1. **Duplicate evidence regressed.** `find_duplicates` went from two passes
   (exact IRC first, name matches in the remainder) to one bounded
   `Q(irc_normalized=…) | Q(search_text__contains=…)` query. With 50 lower-pk rows
   sharing a product-name substring, an exact-IRC row at a higher pk falls outside
   the 50-row bound: PR #42 reports `blocking_duplicates = 1`, PR #35 reports **0**
   (`probes/pr42_checks.json` vs `probes/pr35_checks.json`). An operator can then
   create a duplicate with no acknowledgement and no evidence shown.
2. **`0010` owns the `catalog` migration leaf.** Any uniqueness remedy authored on
   #42 as `0011` produces `CommandError: Conflicting migrations detected; multiple
   leaf nodes …` on #35's real tree. It needs a dependency on
   `0010_identitypackage_irc_normalized` (verified: clean plan).
3. **Identity packages** carry the same projection with no duplicate check at all,
   and they cannot take a unique index while a revision child repeats its parent's
   IRC (`Key (irc_normalized)=(pkg-irc-1) is duplicated`). If #35 later wants
   uniqueness there, the revision model has to change first.
4. **The synonym length guard was removed** from `validate_synonyms`
   (`len(key) > 200`). `term_normalized` is `varchar(200)`, so a normalisation
   that expands past 200 characters now reaches the `INSERT`. Outside this audit's
   scope, flagged only.

Proposal 01 applies cleanly to `11149f7` and prevents the race there in 10/10
trials of A, B, C2 and F2 — but its call site should use a dedicated exact-IRC
lookup rather than `blocking_duplicates` once #35's version lands (point 1).

## 4. What this audit did not do

* No owner data: every duplicate count and migration cost is synthetic.
* No production, staging or deployment work; no permissions, publication rules or
  schema changes on any branch.
* No decision: A, B, C and status quo are all still open.
* No claim that a green suite means concurrent safety — and no claim that these
  proposals are reviewed or approved.

## 5. Worklog

`ai02_evidence/logs/WORKLOG.tsv` is append-only (UTC, Unix epoch,
`/proc/uptime`), including three corrections where a first statement turned out
to be wrong: the killed harness run, the `quality_irc` duplicate claim, and the
"22 unloadable tests" wording. They are left in place rather than edited.
