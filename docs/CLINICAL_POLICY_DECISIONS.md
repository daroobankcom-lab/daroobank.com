# Clinical policy decisions for the owner

Date: 2026-12-23, two questions added 2026-12-24. Status: **nothing here is approved.** The clinical workflow in
[ADR 0245](ARCHITECTURE_DECISIONS/0245-clinical-statement-evidence-and-reviewer-qualification.md) is
built and tested with invented data only. It uses starting values so that it can run; they are proposals
until you confirm them. Do not enter or publish real clinical content before then.

## Short version

| # | Question | In the code now | Recommendation |
|---|---|---|---|
| 1 | Seven clinical sections | all seven | Approve |
| 2 | Pharmacist and physician only | those two | Approve for launch, plus one rule on who may approve what |
| 3 | Colleague check or licence validation | colleague check | Require an outside licence check before real content |
| 4 | 90 days public after the review date | 90 days for everything | Shorten to 30 days; 0 for dosage and contraindications |
| 5 | Notice 30 days before the date | 30 days | Change to 60 days |
| 6 | Qualification entry lasts up to 730 days | 730 days | Shorten to 365 days, never past the licence's own end date |
| 7 | Scheduled or manual notices | manual command | Require a daily schedule before launch |

The recommendations are engineering and safety judgments. They are not legal or medical advice. A responsible
clinician should confirm 1, 2 and 4, and an Iranian legal adviser should confirm 2 and 3.

## 1. Why seven sections?

They are indications, contraindications, warnings, adverse effects, interactions, dosage and special
populations. With one free-text field, a reader cannot tell "no contraindication was found" from
"nobody looked". Separate sections let each claim carry its own source and reviewer check, and let the page say
which topics were never assessed.

The cost is more work per medicine, since each claim needs its own source check. Fewer sections would hide gaps.
Mechanism, storage, overdose and patient counselling are in the
[content standards](CLINICAL_CONTENT_STANDARDS.md) but have no section yet; each would need a database
migration.

**Decide:** approve the seven, or name what to add or remove.

## 2. Should only pharmacists and physicians review?

They fit the "qualified pharmacist/medical review" that the content standards already require. A nurse,
dentist or midwife cannot be recorded today. Adding a profession needs a small migration.

One gap to know about: either profession may approve any section. The system does not ask for a physician on
indications, or a pharmacist on interactions, and does not record a specialty.

**Decide:** are these two enough, and does any section need a particular one of them?

## 3. Is a colleague's record enough?

Today a staff member with a special permission writes that they checked someone's qualification, on what basis,
and until when. Nobody can record their own. This proves who made the statement, not that a licence exists. If
the colleague is mistaken or dishonest, the software will not notice.

- **Colleague record only:** quick, and enough for testing with invented data.
- **Manual outside check (recommended):** before recording, a named person confirms the licence with the
  licensing body, then writes the date and method in the basis. This needs no new software.
- **Automatic check:** only if the licensing body offers a lawful, official service. None has been
  identified, and none should be assumed.

**Decide:** the level required, and who is responsible for the check.

## 4. Is the 90-day grace period safe?

After the review date the content stays public with an "overdue" label. After 90 more days it leaves the page,
the API and search. A review date can be set up to 730 days ahead, so the longest a text can stay public without
a new review is about 820 days.

Ninety days is long for dosage or contraindications, because many readers will miss the label. Zero days for
everything is the strictest choice, but a late reviewer would then remove useful warnings as well.

A known error must not wait for this timer. A publisher can withdraw it at once, whatever number you choose.
Recording that a text needs revision, or that its source did not match, does **not** hide it.

One number for all content is a small change. The recommended split needs a small design choice, because a
page is published as a whole: if it holds dosage or contraindications, the whole page would use the shorter
limit.

**Decide:** the number of days, and whether high-risk sections get a shorter one. Also decide whether a
recorded source mismatch should hide the text automatically.

## 5. Is 30 days of notice enough?

A re-review means finding a qualified, uninvolved reviewer and reading the sources again, and perhaps a new
version. Thirty days leaves little room for holidays or a missing reviewer. Sixty costs nothing except a longer
list. If you shorten the grace period in question 4, the earlier notice matters more.

**Decide:** 30, 60 or another number.

## 6. Should a qualification entry last 730 days?

This is only our upper limit. The person recording it can choose an earlier date, and should use the licence's
own end date when that comes first. The software cannot check that. A shorter limit catches a suspended or lapsed
licence sooner, at the cost of one more check per reviewer per year.

When an entry ends or is withdrawn, that person can no longer approve, check a source or reaffirm. An approval or
source check of theirs that has not been published yet stops counting. **Content already published stays
public.** If a licence turns out to be false, someone must find that person's reviews and withdraw or repeat
them; there is no single button for that.

**Decide:** 365, 730 or another number, and whether losing a qualification should also trigger a review of
everything that person approved.

## 7. Scheduled or manual notices?

An operator must run `python manage.py record_clinical_review_notices`. If nobody does, nobody is told. Hiding
expired content does not depend on it: that is checked on every read.

Manual runs are enough for testing. Before launch a daily run is safer, because the failure is silent: useful
content would disappear with no warning. The command can be repeated without creating duplicates. A schedule
depends on the hosting choice, so nothing was installed. No email or SMS is sent; that would be separate work.

**Decide:** manual until launch and daily after it, or manual throughout with a named person.

## Other choices

- **"No interaction" without a specific statement.** Texts written in the older free-text form can still be
  published as "no interaction, confirmed by source" with one supporting reference that nobody had to open. Texts
  using the new sections cannot. Recommendation: end the older route before real content is entered.
- **Group names are free text.** An item marked "not assessed" cannot carry a claim, but someone could type one
  into the patient-group box, which is public. The form tells editors not to. Only the human reviewer can catch it.
  Recommendation: accept for now, and use a fixed list of groups once a clinician supplies one.
- **An approver who leaves before release.** If a reviewer's account is closed, or loses its review permission,
  an approval they gave earlier can still be published while their qualification entry runs. Withdrawing the entry
  stops it. Recommendation: require a repeated approval as soon as the account or permission is gone.
- **An approval from before a withdrawal.** If a qualification is withdrawn and later recorded again, an unpublished
  approval from before the withdrawal counts again. Recommendation: require a repeated approval.
- **One person checking and approving.** The same reviewer may open the source and approve the text, so two people
  (writer and reviewer) judge the claim, and a third publishes it. Requiring a separate source checker is stricter but
  needs a second qualified reviewer for every text. Recommendation: accept for low-risk sections, and require two
  for dosage and contraindications.
- **A source that can no longer be opened.** If a reviewer records after publication that a source was unreachable,
  the text stays public and can still be reaffirmed. Only a wrong source blocks reaffirmation. Recommendation:
  refuse reaffirmation until someone has opened the source again, but do not hide the text for it, because a
  website can be down for a day.
- **Rejecting a text that is already public.** A reviewer can reject the draft behind a published version. That is
  kept in the history, but the public page stays until a publisher withdraws it. Recommendation: keep it that way
  and tell reviewers to ask the publisher for a withdrawal.

## How to reply

Copy this, change what you want, and send it back. No answer means the item stays unapproved.

```
1. Seven sections: approve / change to ...
2. Professions: pharmacist and physician / add ...   Section-specific rule: none / ...
3. Licence check: colleague only / manual outside check by ... / automatic
4. Days public after review date: ...   Dosage and contraindications: ...   Hide on source mismatch: yes / no
5. Notice before review date: ... days
6. Longest qualification entry: ... days   Review past approvals when lost: yes / no
7. Notices: manual by ... / daily schedule before launch
8. End the older "no interaction" route: yes / no
9. Repeat an unpublished approval when its reviewer leaves or loses permission: yes / no
10. Repeat an unpublished approval from before a withdrawal: yes / no
11. Separate source checker and approver: never / dosage and contraindications / always
12. Refuse reaffirmation while a source is recorded as unreachable: yes / no
13. A later rejection of a published text: keep it public until withdrawn / hide it at once
```

## Where each value lives

Error messages, tests and documents that quote a number change with it.

| Value | Location | To change it |
|---|---|---|
| Sections | `ClinicalStatement` in `clinical/models.py` | migration |
| Professions | `ClinicalReviewerQualification` in `clinical/models.py` | migration |
| 90 days | `REVIEW_EXPIRY_GRACE_DAYS` in `clinical/publications.py` | one constant; pages change at once |
| 30 days | `REVIEW_NOTICE_DAYS` in `clinical/publications.py` | one constant |
| 730 days, qualification | `MAX_QUALIFICATION_DAYS` in `clinical/qualifications.py` | one constant; existing entries keep their date |
| 730 days, review date | `MAX_REVIEW_HORIZON_DAYS` in `clinical/publications.py` | one constant; existing dates stay |
