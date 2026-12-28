# Source rights and actor attribution — round 2 (2026-12-28)

Scope: the Source Intelligence code on PR #38 head `c956d569` with patch v3 and migration guard `0003`. Read from code and exercised by the existing synthetic tests. No real source was contacted. Nothing here approves a real source.

## 1. Rights gate (how a source may be read)

Read in `sources/intelligence/registry.py`, function `check_access`. A check runs only when **all** of these hold, otherwise the check is refused with the first failing code:

| Order | Condition | Refusal code |
|---|---|---|
| 1 | `access_method` is not `undetermined` | `access_undetermined` |
| 2 | source is `enabled` | `source_disabled` |
| 3 | an authorization exists | `authorization_missing` |
| 4 | latest authorization decision is `allow` (not `withdraw`) | `authorization_withdrawn` |
| 5 | `starts_on <= today` | `authorization_not_started` |
| 6 | `expires_on >= today` | `authorization_expired` |
| 7 | `scope_sha256` still matches the source configuration | `authorization_scope_changed` |
| 8 | the linked rights claim is valid today and its hash still matches | `claim_invalid` or the claim problem |

Authorization decisions (`decide_authorization`) additionally require a rights claim (`SourceClaim`) with a date window, a bounded authorization length (`MAX_AUTHORIZATION_DAYS`), and an `expires_on` that is not in the past. Changing the access path or retained fields changes `scope_sha256` and voids the authorization (step 7).

Fail-closed: every branch returns a refusal code. `access_method` defaults to `undetermined`, so a newly registered source reads nothing.

## 2. Actor attribution (who did what)

| Record | Attributed field(s) | Protection |
|---|---|---|
| `MonitoredSource` | `registered_by` (PROTECT) | `delete()` raises; disable instead |
| `SourceRegistryChange` | actor, action, before/after, reason | append-only (instance `save`/`delete` refused) |
| `SourceAuthorization` | `decided_by`, `claim`, `reason`, scope and claim hashes | append-only; withdraw is a new row |
| `SourceCheck` | `started_by`, `authorization` | state changes by `save`; staging rows deleted after apply (see §4) |
| `SourceFinding` | `source_check`, evidence hash; **no person field** | append-only |
| `SourceFindingReview` | `reviewer`, decision, reason, evidence hash | append-only; a new review row per decision |

Every human write path calls `recheck_actor(...)`. In `registry.py` the calls take `lock=True` with the permissions named in the call. The PR #38 head contains 25 such call sites in non-test code; 7 of them are `lock=True`. That count is for PR #38 only. See `D-06`.

## 3. Review independence (gap)

- `review_finding` requires `VIEW` and `REVIEW` permissions, rechecks the actor under a lock, and checks the review sequence and evidence hash before writing.
- It does **not** require the reviewer to differ from the person who started the check. Findings have no detector person; the check is machine-generated. The `started_by` of the check is not compared with `reviewer`.
- Consequence: one staff member with both permissions can start a check and review its findings. This is an owner decision, not a bug to patch silently. Recorded as a gap; no change made here.

## 4. Retention and deletion (gap)

- No retention period, purge job, or retention field exists in the Source Intelligence code.
- `SourceCheckRow` (staged delivery rows) is deleted after a check is applied or superseded (`checks.py`, "Superseded or applied staging is not evidence"). This is a deletion rule without a stated retention basis.
- `ExternalRecord` is mutable current state. Its `bulk_update` calls change it in place.
- `MonitoredSource` cannot be deleted, only disabled.
- Owner decision `D-07` covers this.

## 5. Publication (no publication path)

- Findings are visible to staff only through the staff pages. The code's own comment on `decide_held` says applying "still compares and alerts; it publishes nothing".
- Source findings do not reach the public catalogue or any other publication path in this code. This is what keeps Source Intelligence out of Stage A publication (`D-11`).

## 6. Synthetic evidence

- Synthetic check, authorization and review tests: the existing `sources` test modules, run in the full suite (see the failure register).
- Migration guard tests with a populated `MonitoredSource` row: `sources/test_intelligence_migration_guard.py` (green 2/2 on the guarded tree, red 2/2 on the unguarded control).
- The restore drills (`test_synthetic_restore`, `test_synthetic_encrypted_restore`) ran on synthetic data in isolated databases and passed.

## 7. What this report does not establish

- It does not establish that any real source may be read, or that any rights claim is valid.
- It does not establish legal rights in any jurisdiction.
- It does not replace an owner review of the rights model.
