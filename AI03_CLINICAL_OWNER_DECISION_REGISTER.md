# AI-03 — Clinical owner-decision register (PR #37)

- PR: #37 `arena/95be7ba5-daroobank-com`, exact head `82b5805e1008b8dfff142ae05d604926fcf2fa8b`, base `main` `ba774e87449e376fcf750c3feff8345403fa6edc`
- Register date: 2026-12-25 (UTC). Prepared from the audit in `AI03_DEEP_CLINICAL_SECURITY_AUDIT.md`.
- **Status of every item: OPEN. No option is selected here.** The "Default" column is the behavior the PR ships today, not a recommendation. Tests passing does not decide any item (see the prior closeout §7: policy values are unapproved proposals).
- Each entry lists the current implementation, the default, the risk, the options, the consequences of each option, and the one question the owner must answer.

Legend for evidence: **[T]** verified by a test or probe in this session (log named); **[S]** static reading of the exact tree; **[D]** documentation text only.

---

### OD-01 — Keying of the publication, check and qualification fingerprints
- **Current implementation:** `publication_sha256`, `check_fingerprint` and `qualification_fingerprint` are unkeyed SHA-256 digests over stored fields [S: `clinical/publications.py` `valid_publication`, `clinical/statements.py`].
- **Default:** unkeyed (as shipped; the PR body lists this as a known limit).
- **Risk:** [T] `log_41`, `evidence/scratch_public_privacy_results.json`: a privileged database writer who edits a published title and rebuilds `search_text` and `publication_sha256` makes the altered text **served** by the public API (HTTP 200), while the staff chain check returns `False`. The fingerprint detects accidental change only.
- **Options:** (a) accept the unkeyed digest as accidental-change detection, with the threat model stated in the owner documents; (b) keyed HMAC with a key held outside the database, plus a rotation and restore procedure and a re-sealing step for existing rows; (c) keep unkeyed and add an append-only audit with a separate, least-privilege writer role.
- **Consequences:** (a) no change, the public-read bypass by a DB writer remains; (b) key custody, rotation and backup/restore of the key become operational duties; existing rows need re-sealing; (c) does not stop a writer who can also alter the audit.
- **Question:** Which adversary must the integrity claim withstand — accidental edits only, or a party with direct database write access — and who holds the key if the answer is the latter?

### OD-02 — Whether a later confirmed check clears an earlier mismatch (F-1)
- **Current implementation:** `publication_problem` (`clinical/statements.py` ~316) reads only the newest check per citation (`citation['check']`, from `latest_check`). `earlier_mismatch` is annotated in `statement_state` (~212) and never read [S].
- **Default:** latest-check-wins (as shipped).
- **Risk:** [T] `log_20_scratch_mismatch.txt`: after a mismatch recorded by reviewer A, a confirmed check by qualified reviewer B on the same citation lets approval (S1), publication (S2) and reaffirmation (S3) succeed. ADR 0245 §2 says "A recorded mismatch blocks approval, publication and reaffirmation." The existing test (`test_statement_governance.py:1344`) covers only the mismatch-as-latest case. This is a contradiction between the ADR text and the code.
- **Options:** (a) a mismatch in a citation's history blocks until the citation is replaced by a new citation; (b) latest-check-wins (code as shipped) and the ADR is amended; (c) a mismatch clears only when the citation is re-recorded with a new source location.
- **Consequences:** (a) strictest, needs a replacement path for mistaken mismatches; (b) code and ADR are reconciled in the code's favour; (c) allows re-verification but needs a clear rule on who may clear.
- **Question:** Should a recorded mismatch remain blocking for that citation permanently, or may a later confirmed check by another qualified reviewer clear it?

### OD-03 — Direct SQL changes to published rows (F-3)
- **Current implementation:** the database accepts a plain `UPDATE` to a published `clinical_clinicalpublication` row; no trigger guard [T] `drill/verify_populated.out` (`publication_edit_via_sql_is_allowed_by_db(no trigger)`: ACCEPTED). Application code and the public read detect a changed title through the fingerprint (OD-01).
- **Default:** application-level enforcement only (as shipped; stated limit in the PR body).
- **Risk:** a privileged writer can alter a published record. Detection depends on the fingerprint and the staff chain check, not on prevention.
- **Options:** (a) database trigger that rejects updates to published publications; (b) a restricted application database role with no UPDATE on those tables; (c) accept the limit with monitoring and an operating rule.
- **Consequences:** (a) and (b) add migrations or grants, which are changes to schema or permissions and need their own review; (c) keeps the current risk.
- **Question:** Is application-only enforcement acceptable for published clinical text, given that a database writer can change it?

### OD-04 — Destructive downgrade of `clinical/0004` (F-2)
- **Current implementation:** reversing to `clinical/0003` drops 5 tables and 4 publication columns and deletes their rows. Reapplying restores the schema but not the data [T] `drill/mig_03_REVERSE_to_0003.txt`, `drill/mig_04_REAPPLY_0004.txt`, `drill/canary_*.json`. The migration is not modified in this audit.
- **Default:** migration as shipped; rollback behavior unchanged (mission restriction).
- **Risk:** loss of typed statements, citations, checks, qualifications, notices and the publication snapshot. A typed publication (pk4 in the drill) becomes hidden after reapply (fails closed) and its evidence is recoverable only from a pre-reverse dump.
- **Options:** (a) accept the destructive downgrade and require a verified backup before any reverse, recorded in the operating procedure; (b) a new, separate migration that archives rows before any drop (this changes migration history and needs a separate decision); (c) forbid reverse past 0004 in operations.
- **Consequences:** (a) relies on people following the procedure; (b) adds a migration and must be tested on disposable databases; (c) blocks a legitimate rollback path.
- **Question:** Is a destructive reverse of `clinical/0004` an accepted operational risk, and who may authorize one?

### OD-05 — Approver re-recognition revives an earlier approval (Q09)
- **Current implementation:** an approval recorded before a qualification withdrawal is used again once the reviewer is re-recognized. [T] `log_52` / `evidence/scratch_qualification_results.json`: `Q09_publish_old_approval_after_withdraw_then_requalify` = ACCEPTED. Publication is refused while the withdrawal is in force (`Q07` = REFUSED).
- **Default:** the approval counts again (as shipped; the closeout lists this as open question Q10).
- **Risk:** a withdrawal, which may follow a discovered licensing problem, does not void approvals already given; a later re-recognition brings them back without a new review.
- **Options:** (a) a withdrawal voids that reviewer's unpublished approvals permanently; (b) approvals stay void until repeated after re-recognition; (c) as shipped.
- **Consequences:** (a) needs a re-review of drafts; (b) adds friction after re-recognition; (c) keeps the revival.
- **Question:** After a qualification is withdrawn and later re-recognized, should an approval given before the withdrawal count again?

### OD-06 — Approval recorded before a mismatch leaves an approval row (C6)
- **Current implementation:** when a mismatch is recorded after an approval, the approval row remains in history. Publication is refused by the publish gate [T] `conc/conc_run2.out` (C6: both committed), `conc/conc_run3.out` (C6b: mismatch before approval refused; C6c: approval → mismatch → publish refused). Evidence fingerprint change makes the stored approval stale [S].
- **Default:** approval stays as history; the publish gate blocks.
- **Risk:** the review history shows an approval that is no longer usable, which a reader could misread. Blocking depends on the publish gate being called.
- **Options:** (a) a mismatch record writes an explicit supersession of existing approvals; (b) keep the history, and label stale approvals in staff views; (c) as shipped.
- **Consequences:** (a) adds a write path to a concurrency-sensitive transaction; (b) presentation change only; (c) relies on the gate.
- **Question:** Should a recorded mismatch void existing approvals explicitly, or leave them as history that the publish gate ignores?

### OD-07 — Lineage independence for drafts without typed statements (Q06)
- **Current implementation:** a writer of an earlier version may approve a revision that carries no typed statements (ACCEPTED). If typed statements are carried forward, the same writer is refused (`PermissionDenied`) [T] `log_52`. ADR 0245 §6 says "Drafts without typed statements keep the narrower ADR 0243 rule."
- **Default:** the ADR 0243 narrower rule for statement-less drafts (as shipped; documented carve-out).
- **Risk:** for statement-less drafts, the first writer of the version text can later approve it. The ADR's first sentence in §6 reads as universal, so a reader may expect the wider rule.
- **Options:** (a) apply the lineage rule to all drafts; (b) keep the carve-out and state it in §6 as the explicit rule; (c) keep as shipped.
- **Consequences:** (a) changes behavior for statement-less drafts, needs test updates; (b) documentation only; (c) same as (b) without the wording change.
- **Question:** Should the earlier-writer independence rule cover drafts that have no typed statements?

### OD-08 — Delivery of review notices
- **Current implementation:** `record_review_notices` appends `ClinicalReviewNotice` rows; the staff notices page shows them. No scheduler, no email or SMS [S: no `send_mail`/`EmailMessage` in `clinical/`; no cron or deploy job calls the command]. [T] `clinical/test_statement_governance.py` notice tests; drill counts `review_notices = 2` written by the command (`drill/populated_counts_pre_reverse.txt`). Nothing in the repo sends them.
- **Default:** store and display only; manual command (as shipped).
- **Risk:** the content review depends on a person opening the notices page and running the command. Overdue content is not escalated.
- **Options:** (a) a daily scheduled run of the command (scheduling is an operations change); (b) add a named delivery channel with recipients; (c) keep the staff page as the only channel.
- **Consequences:** (a) needs an owner for the job and monitoring; (b) requires recipients, privacy review and a new integration; (c) keeps current manual dependency.
- **Question:** Who receives review notices, through what channel, and who runs the command, and on what schedule?

### OD-09 — Grace period after the review date (90 days)
- **Current implementation:** content more than 90 days past its review date is hidden from page, API and search (`REVIEW_EXPIRY_GRACE_DAYS = 90`, `clinical/publications.py:42`). [T] `log_40`: 404 on page, API, search after the grace; overdue label visible inside grace.
- **Default:** 90 days for all sections (as shipped; proposal in `docs/CLINICAL_POLICY_DECISIONS.md` Q4).
- **Risk:** with the 730-day horizon, the longest public-without-review period is about 820 days.
- **Options:** (a) 90 days for all sections (as shipped); (b) 30 days for all; (c) 0 days for dosage and contraindications and 30 days for the rest (the documented alternative).
- **Consequences:** shorter grace hides more content more often and increases staff workload; longer grace keeps text public longer after review is due.
- **Question:** What is the maximum public time after a review date, by section?

### OD-10 — Notice window before the review date (30 days)
- **Current implementation:** `REVIEW_NOTICE_DAYS = 30` (`clinical/publications.py:40`); `due_soon` notice written at 30 days [D: ADR 0245 §5; S].
- **Default:** 30 days (as shipped).
- **Risk:** with manual notices (OD-08), 30 days may be too short for staff to act.
- **Options:** (a) 30 days; (b) 60 days (proposal in policy Q5); (c) a per-section window.
- **Consequences:** a longer window creates more notices earlier; a per-section window needs a new constant set and tests.
- **Question:** How long before a review date must staff be told, and does that differ by section?

### OD-11 — Qualification entry duration and loss of qualification
- **Current implementation:** entries last at most `MAX_QUALIFICATION_DAYS = 730` (`clinical/qualifications.py:17`); 730 accepted, 731 refused [T] `log_52` (Q03). Losing a qualification stops unpublished approvals and checks from counting; published text stays public [D: policy Q6; S].
- **Default:** 730 days (as shipped; proposal).
- **Risk:** a long entry allows two years of reviews after the licence may have lapsed, if the licence end date is not recorded; there is no action that reviews everything a reviewer approved when a licence proves false.
- **Options:** (a) 730 days (as shipped); (b) 365 days; (c) never past the licence's own end date, plus a review trigger on loss.
- **Consequences:** (b) doubles renewal work; (c) needs the licence end date as a recorded input and a verification procedure; a review trigger needs a workflow.
- **Question:** What is the maximum qualification duration, and should losing a qualification trigger review of everything that person approved?

### OD-12 — Review horizon (730 days)
- **Current implementation:** a review date may be set up to `MAX_REVIEW_HORIZON_DAYS = 730` ahead (`clinical/publications.py:35`); publish with 731 days refused, 730 accepted [T] `log_52` (Q10).
- **Default:** 730 days (as shipped; proposal).
- **Risk:** combined with OD-09 the longest unreviewed public period is about 820 days.
- **Options:** (a) 730 days; (b) a shorter horizon per section; (c) a shorter horizon for dosage and special populations.
- **Consequences:** shorter horizons increase review frequency; per-section horizons need constants and tests.
- **Question:** What is the longest interval a clinical text may go without a scheduled review?

### OD-13 — Public visibility of search terms and overdue text inside the grace period
- **Current implementation:** public search matches interaction counterparts and populations (`search_terms`, `clinical/statements.py:421`); overdue text inside the grace period is public and labelled overdue [S, T: `log_40`].
- **Default:** as shipped.
- **Risk:** counterparts and populations become searchable on public surfaces; overdue text remains readable and could be relied on after its review date.
- **Options:** (a) keep public search over those fields and overdue text as shipped; (b) keep the fields public but exclude them from search; (c) hide overdue text immediately (no grace for display, grace for notices only).
- **Consequences:** (b) and (c) reduce public exposure and change the public page wording.
- **Question:** Is searchable counterpart and population text intended for the public, and should overdue text remain readable during the grace period?

### OD-14 — Stage order: Django 5.2.20 (PR #34) before PR #37
- **Current implementation:** PR #37 pins Django 5.2.19 (`requirements.txt`, hashed). `pip-audit` on that pin reports 7 advisories fixed in 5.2.20 [T] `log_62` (`pip_audit_pr37.json`). On the overlay `django==5.2.20` `pip-audit` reports none [T] `log_63`. Live CI on `82b5805e…` fails only at the dependency-audit steps [live GitHub check, this session].
- **Default:** PR #37 merges after #34 (as the PR body and closeout state).
- **Risk:** merging #37 onto `main` before #34 would put a known-vulnerable pin on the stable line; re-rebasing #37 onto #34 changes its tested tree and requires a new full run.
- **Options:** (a) merge #34 first, then #37 with fresh CI; (b) rebase #37 onto #34 now and re-run all gates; (c) accept #37 pinned at 5.2.19 with an exception (not recommended by the audit, recorded here only as an option).
- **Consequences:** (a) keeps the tested tree and adds re-measurement of count pins after the #34 merge; (b) produces a new head and a new evidence set; (c) carries known advisories.
- **Question:** Which order and which tree will the owner accept for Stage-A review?

---

## Summary table

| ID | Topic | Default (as shipped) | Evidence strength |
|---|---|---|---|
| OD-01 | Fingerprint keying | unkeyed | [T] reproduced |
| OD-02 | Mismatch supersession (F-1) | latest check wins | [T] reproduced, contradicts ADR text |
| OD-03 | Direct SQL on published rows | accepted by DB | [T] reproduced |
| OD-04 | 0004 destructive downgrade | drops data | [T] drill |
| OD-05 | Re-recognition revives approval | counts again | [T] reproduced |
| OD-06 | Approval then mismatch | row kept, publish gate blocks | [T] C6, C6c |
| OD-07 | Lineage carve-out, statement-less drafts | narrower rule | [T] + ADR §6 text |
| OD-08 | Notice delivery | stored, not sent | [S] + [T] |
| OD-09 | 90-day grace | 90 days | [T] + [D] |
| OD-10 | 30-day notice | 30 days | [D] + [S] |
| OD-11 | 730-day qualification, loss review | 730, no review trigger | [T] cap + [D] |
| OD-12 | 730-day review horizon | 730 | [T] + [D] |
| OD-13 | Public search terms, overdue text | as shipped | [S] + [T] |
| OD-14 | Django 5.2.20 before #37 | #34 first | [T] pip-audit + live CI |

No option in this register has been selected. The final verdict in the audit is a technical verdict, not an owner decision.

## Session 5 note (AI-03, 2026-12-28)

- **No status changed. All 14 items remain OPEN. No option is selected.** Passing tests do not decide any item.
- New evidence recorded in `ai03_evidence/session5/`:
  - **OD-02 (F-1):** candidate tests R1–R3 and controls; 7 of 9 fail on the PR #37 code and 9 of 9 pass on the candidate. The candidate implements option (a); it is not approved.
  - **OD-04 (F-2):** populated reverse and recovery rehearsal (`F2_MIGRATION_STRATEGY.md`). Options (a), (b), (c) are unchanged. Option (b) is not applied.
  - **OD-05 (Q09):** lifecycle tests `clinical/test_q09_lifecycle.py` pin the **as-shipped** behaviour, with a docstring saying so. They are not an approval of that behaviour.
  - **OD-14:** candidate merged tree is PR #37 on top of PR #34. The stage order itself is unchanged.
