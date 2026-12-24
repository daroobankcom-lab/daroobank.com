"""Editorial clinical publication, withdrawal, and periodic re-review lifecycle."""
import hashlib
import json
from datetime import date, datetime, timedelta
from urllib.parse import urlsplit

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.validators import URLValidator
from django.db import connection, transaction
from django.db.models import F, Value
from django.db.models.functions import Coalesce, Length, Substr
from django.utils import timezone

from catalog.normalization import normalize_search
from daroobank.account_checks import current_account_exists
from daroobank.actor_recheck import recheck_actor
from daroobank.validation import has_control_or_surrogate, valid_private_source_url, valid_review_reason
from daroobank.write_conflict_boundary import write_conflict_boundary
from .evidence import (ASSERTION_FIELDS, RELATION_LABELS, evidence_fingerprint, evidence_state, reference_data,
                       reference_fingerprint,
                       serialize as serialize_reference)
from .models import (ClinicalCitationCheck, ClinicalDraft, ClinicalDraftReview, ClinicalPeriodicReview,
                     ClinicalPublication, ClinicalPublicationWithdrawal)
from .qualifications import (PROFESSION_LABELS_FA, current_qualification, hold_entries, is_recognition_of,
                             require_qualification)
from .review_inspection import classify_review
from .services import (FIELDS, HASH, INTERACTION_STATUSES, LIMITS, MAX_PK, PUBLISH, REVIEW, VIEW,
                       DraftConflict, DraftError, _valid_draft_for_update, bounded_draft_own_text,
                       draft_data, materialize_draft_own_text, require_staff, valid_payload, validate_reference_data)
from .statements import (checker_ids, checker_problem, compact, contributor_ids, lineage_contributor_ids,
                         publication_problem, search_terms, statement_state, valid_frozen)

MAX_SCOPE_NOTICE_LENGTH = 300
MIN_SCOPE_NOTICE_LENGTH = 12
MAX_REVIEW_HORIZON_DAYS = 730
MAX_CITATIONS = 10
MAX_STATEMENT_BYTES = 4000
MAX_SEARCH_TEXT_LENGTH = 15_000
PERIODIC_SCAN_LIMIT = 50
REVIEW_NOTICE_DAYS = 30
# Past this many days after the due date a publication leaves every public read until it is re-reviewed.
REVIEW_EXPIRY_GRACE_DAYS = 90
MIN_CHANGE_NOTE_LENGTH = 12
MAX_CHANGE_NOTE_LENGTH = 300
APPROVED_TEXT_FIELDS = (*FIELDS, 'interaction_status')

CHANGE_KIND_LABELS_FA = {
    ClinicalPublication.CORRECTION: 'اصلاح خطا در نسخه پیشین',
    ClinicalPublication.UPDATE: 'به‌روزرسانی بر پایه شواهد جدیدتر',
}

INTERACTION_LABELS_FA = {
    ClinicalDraft.INTERACTION_NOT_ASSESSED: 'ارزیابی‌نشده',
    ClinicalDraft.INTERACTION_UNKNOWN: 'وضعیت تداخل نامشخص',
    ClinicalDraft.INTERACTION_INCOMPLETE_EVIDENCE: 'شواهد ناکافی برای ارزیابی تداخل',
    ClinicalDraft.INTERACTION_VERIFIED_NONE: 'عدم تداخل دارویی تأییدشده با منبع',
    ClinicalDraft.INTERACTION_KNOWN: 'دارای تداخل دارویی مستند',
}

RELATION_LABELS_FA = {
    'supports': 'پشتیبان ادعایی',
    'contradicts': 'متناقض ادعایی',
    'context': 'زمینه ادعایی',
    'unclear': 'رابطه نامشخص',
}

INTERACTION_NOTICES_FA = {
    ClinicalDraft.INTERACTION_NOT_ASSESSED:
        'بخش تداخل‌های دارویی هنوز ارزیابی نشده است؛ نبود گزارش به معنی نبود تداخل نیست.',
    ClinicalDraft.INTERACTION_UNKNOWN:
        'وضعیت تداخل‌های دارویی در منابع در دسترس نامشخص اعلام شده و به معنی نبود تداخل نیست.',
    ClinicalDraft.INTERACTION_INCOMPLETE_EVIDENCE:
        'شواهد موجود برای نتیجه‌گیری درباره تداخل دارویی ناکافی است؛ فرض ایمنی یا نبود تداخل مجاز نیست.',
    ClinicalDraft.INTERACTION_VERIFIED_NONE:
        'عدم تداخل دارویی مستند برای دامنه ذکرشده با ارجاع پشتیبان بررسی شده است.',
    ClinicalDraft.INTERACTION_KNOWN:
        'تداخل دارویی مستند ثبت شده است؛ متن علمی و ارجاع‌های منبع را بررسی کنید.',
}


def digest(value):
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(payload.encode('utf-8')).hexdigest()


def _subject_lock_id(subject_normalized, audience):
    raw = hashlib.sha256(f'clinical_pub:{subject_normalized}\0{audience}'.encode('utf-8')).digest()[:8]
    return int.from_bytes(raw, 'big', signed=True)


def bounded_publication_text(queryset):
    """Bound text columns for list/detail queries without transferring megabyte bypass payloads."""
    return queryset.defer('statement', 'search_text').annotate(
        statement_preview=Substr(Coalesce('statement', Value('')), 1, MAX_STATEMENT_BYTES + 1),
        statement_length=Length(Coalesce('statement', Value(''))),
        search_text_length=Length(Coalesce('search_text', Value(''))),
    )


def materialize_publication_text(publication):
    length = getattr(publication, 'statement_length', None)
    search_len = getattr(publication, 'search_text_length', None)
    if (length is not None and length > MAX_STATEMENT_BYTES) or (
            search_len is not None and search_len > MAX_SEARCH_TEXT_LENGTH):
        publication.bounded_text_oversized = True
        publication.statement = ''
        return publication
    publication.bounded_text_oversized = False
    if hasattr(publication, 'statement_preview'):
        publication.statement = publication.statement_preview
    return publication


def _serialize_citations(assertions):
    return [{
        'id': item.pk,
        'recorded_by_id': item.recorded_by_id,
        'payload_sha256': item.payload_sha256,
        'reference': serialize_reference(reference_data(item)),
    } for item in assertions]


def _valid_citations_snapshot(items, *, require_support=False):
    if not isinstance(items, list) or len(items) > MAX_CITATIONS:
        return False
    has_support = False
    for entry in items:
        if not isinstance(entry, dict) or set(entry) != {'id', 'recorded_by_id', 'payload_sha256', 'reference'}:
            return False
        if (type(entry['id']) is not int or not 1 <= entry['id'] <= MAX_PK
                or type(entry['recorded_by_id']) is not int or not 1 <= entry['recorded_by_id'] <= MAX_PK
                or not isinstance(entry['payload_sha256'], str) or not HASH.fullmatch(entry['payload_sha256'])):
            return False
        ref = entry['reference']
        if not isinstance(ref, dict) or set(ref) != set(ASSERTION_FIELDS):
            return False
        if not isinstance(ref['relation'], str) or ref['relation'] not in RELATION_LABELS:
            return False
        parsed_ref = {key: ref[key] for key in ASSERTION_FIELDS if key != 'relation'}
        for key in ('reference_published_on', 'reference_accessed_on'):
            val = parsed_ref[key]
            if val is not None:
                if not isinstance(val, str):
                    return False
                try:
                    parsed_ref[key] = date.fromisoformat(val)
                except ValueError:
                    return False
        try:
            validate_reference_data({k: parsed_ref[k] for k in parsed_ref})
        except DraftError:
            return False
        if ref['relation'] == 'supports':
            has_support = True
    if require_support and not has_support:
        return False
    return True


def publication_search_text(publication):
    """Search text rebuilt from verified fields; never trust the stored projection."""
    return normalize_search(f'{publication.subject} {publication.title} {publication.statement} '
                            f'{search_terms(publication.statements_snapshot)}')


def frozen_evidence_matches(publication):
    """The frozen citations and statements must still be the exact evidence that was approved.

    Needs no extra query, so public reads use it too. Call it after both snapshots passed their
    structural checks.
    """
    references = publication.citations_snapshot
    return (all(reference_fingerprint(entry['reference'], publication.draft_id, publication.draft_payload_sha256)
                == entry['payload_sha256'] for entry in references)
            and evidence_fingerprint([{'id': entry['id'], 'payload_sha256': entry['payload_sha256'],
                                       'recorded_by_id': entry['recorded_by_id']} for entry in references],
                                     compact(publication.statements_snapshot)) == publication.evidence_fingerprint)


def valid_change(publication):
    """Versions superseded before ADR 0245 have neither a kind nor a note."""
    kind, note = publication.change_kind, publication.change_note
    if kind == '' and note == '':
        return True
    return publication.supersedes_id is not None and kind in CHANGE_KIND_LABELS_FA and _valid_change_note(note)


def _valid_change_note(note):
    return (isinstance(note, str) and note == note.strip() and not has_control_or_surrogate(note)
            and MIN_CHANGE_NOTE_LENGTH <= len(note) <= MAX_CHANGE_NOTE_LENGTH and bool(normalize_search(note)))


def publication_payload(publication):
    # Fields added by ADR 0245 enter only when set, so earlier fingerprints still verify.
    added = {key: getattr(publication, key)
             for key in ('statements_snapshot', 'change_kind', 'change_note', 'reviewer_profession')
             if getattr(publication, key)}
    return {
        **added,
        'draft_id': publication.draft_id,
        'draft_payload_sha256': publication.draft_payload_sha256,
        'approving_review_id': publication.approving_review_id,
        'evidence_fingerprint': publication.evidence_fingerprint,
        'supersedes_id': publication.supersedes_id,
        'supersedes_sha256': publication.supersedes_sha256,
        'version_number': publication.version_number,
        'subject': publication.subject,
        'subject_normalized': publication.subject_normalized,
        'search_text': publication.search_text,
        'audience': publication.audience,
        'title': publication.title,
        'statement': publication.statement,
        'interaction_status': publication.interaction_status,
        'scope_notice': publication.scope_notice,
        'reference_title': publication.reference_title,
        'reference_url': publication.reference_url,
        'reference_location': publication.reference_location,
        'reference_author': publication.reference_author,
        'reference_version': publication.reference_version,
        'reference_published_on': (publication.reference_published_on.isoformat()
                                   if isinstance(publication.reference_published_on, date)
                                   else publication.reference_published_on),
        'reference_accessed_on': (publication.reference_accessed_on.isoformat()
                                  if isinstance(publication.reference_accessed_on, date)
                                  else publication.reference_accessed_on),
        'citations_snapshot': publication.citations_snapshot,
        'reviewed_at': (publication.reviewed_at.isoformat()
                        if isinstance(publication.reviewed_at, datetime)
                        else publication.reviewed_at),
        'published_by_id': publication.published_by_id,
        'next_review_due_on': (publication.next_review_due_on.isoformat()
                               if isinstance(publication.next_review_due_on, date)
                               else publication.next_review_due_on),
    }


def publication_fingerprint(publication):
    return digest(publication_payload(publication))


def valid_publication(publication, *, check_editorial_chain=False):
    """Verify immutable publication integrity, plus upstream draft/review chain when requested.

    Only the chain check compares the main text with the approved draft. Public reads cannot: a public
    database role may not read drafts, so there an altered text needs a matching recomputed fingerprint.
    """
    if getattr(publication, 'bounded_text_oversized', False):
        return False
    try:
        if (not publication.pk or not 1 <= publication.pk <= MAX_PK
                or not publication.draft_id or not 1 <= publication.draft_id <= MAX_PK
                or not publication.approving_review_id or not 1 <= publication.approving_review_id <= MAX_PK
                or not publication.published_by_id or not 1 <= publication.published_by_id <= MAX_PK
                or type(publication.version_number) is not int or publication.version_number < 1):
            return False
        for h in (publication.draft_payload_sha256, publication.evidence_fingerprint, publication.publication_sha256):
            if not isinstance(h, str) or not HASH.fullmatch(h):
                return False
        if publication.supersedes_id is None:
            if publication.supersedes_sha256 != '' or publication.version_number != 1:
                return False
        elif (not 1 <= publication.supersedes_id < publication.pk
              or not isinstance(publication.supersedes_sha256, str)
              or not HASH.fullmatch(publication.supersedes_sha256)
              or publication.version_number < 2):
            return False
        if publication.audience not in dict(ClinicalDraft.AUDIENCES):
            return False
        if publication.interaction_status not in INTERACTION_STATUSES:
            return False
        if (not isinstance(publication.scope_notice, str) or publication.scope_notice != publication.scope_notice.strip()
                or not MIN_SCOPE_NOTICE_LENGTH <= len(publication.scope_notice) <= MAX_SCOPE_NOTICE_LENGTH
                or has_control_or_surrogate(publication.scope_notice) or not normalize_search(publication.scope_notice)):
            return False
        for field in ('subject', 'title', 'statement', 'reference_title', 'reference_location',
                      'reference_author', 'reference_version'):
            val = getattr(publication, field)
            if not isinstance(val, str) or val != val.strip() or len(val) > LIMITS[field]:
                return False
        if not valid_private_source_url(publication.reference_url):
            return False
        parsed = urlsplit(publication.reference_url)
        try:
            URLValidator(schemes=['https'])(publication.reference_url)
        except ValidationError:
            return False
        if parsed.username is not None or parsed.password is not None:
            return False
        if (publication.subject_normalized != normalize_search(publication.subject)
                or not publication.subject_normalized):
            return False
        if (not valid_frozen(publication.statements_snapshot, publication.interaction_status,
                             publication.draft_id, publication.draft_payload_sha256)
                or not valid_change(publication)
                or publication.reviewer_profession not in ('', *PROFESSION_LABELS_FA)
                or (publication.statements_snapshot and not publication.reviewer_profession)
                or publication.published_by_id in (contributor_ids(publication.statements_snapshot)
                                                   | checker_ids(publication.statements_snapshot))):
            return False
        expected_search = publication_search_text(publication)
        if not isinstance(publication.next_review_due_on, date):
            return False
        if not _valid_citations_snapshot(
                publication.citations_snapshot,
                require_support=(publication.interaction_status == ClinicalDraft.INTERACTION_VERIFIED_NONE),
        ):
            return False
        if (any(entry['recorded_by_id'] == publication.published_by_id for entry in publication.citations_snapshot)
                or not frozen_evidence_matches(publication)):
            return False
        if check_editorial_chain:
            review = publication.approving_review
            draft = publication.draft
            if (review.pk != publication.approving_review_id or draft.pk != publication.draft_id
                    or review.draft_id != draft.pk or review.decision != ClinicalDraftReview.APPROVE
                    or not valid_payload(draft) or draft.payload_sha256 != publication.draft_payload_sha256
                    or any(getattr(draft, field) != getattr(publication, field) for field in APPROVED_TEXT_FIELDS)
                    or review.draft_payload_sha256 != publication.draft_payload_sha256
                    or review.created_at != publication.reviewed_at
                    or review.reviewer_id == publication.published_by_id
                    or draft.author_id == publication.published_by_id
                    or review.reviewer_id == draft.author_id):
                return False
            if (any(entry['recorded_by_id'] == review.reviewer_id for entry in publication.citations_snapshot)
                    or review.reviewer_id in contributor_ids(publication.statements_snapshot)
                    or bool(publication.reviewer_profession) != (review.qualification_id is not None)
                    or review.review_snapshot.get('evidence_fingerprint') != publication.evidence_fingerprint):
                return False
            if review.qualification_id is not None and (
                    not is_recognition_of(review.qualification, review.reviewer_id)
                    or review.qualification.profession != publication.reviewer_profession):
                return False
        # Recompute canonical fingerprint using normalized search_text reconstructed from verified fields.
        reconstructed = ClinicalPublication(
            draft_id=publication.draft_id, draft_payload_sha256=publication.draft_payload_sha256,
            approving_review_id=publication.approving_review_id, evidence_fingerprint=publication.evidence_fingerprint,
            supersedes_id=publication.supersedes_id, supersedes_sha256=publication.supersedes_sha256,
            version_number=publication.version_number, subject=publication.subject,
            subject_normalized=publication.subject_normalized, search_text=expected_search,
            audience=publication.audience, title=publication.title, statement=publication.statement,
            interaction_status=publication.interaction_status, scope_notice=publication.scope_notice,
            reference_title=publication.reference_title, reference_url=publication.reference_url,
            reference_location=publication.reference_location, reference_author=publication.reference_author,
            reference_version=publication.reference_version,
            reference_published_on=publication.reference_published_on,
            reference_accessed_on=publication.reference_accessed_on,
            citations_snapshot=publication.citations_snapshot,
            reviewed_at=publication.reviewed_at, published_by_id=publication.published_by_id,
            next_review_due_on=publication.next_review_due_on,
            statements_snapshot=publication.statements_snapshot, change_kind=publication.change_kind,
            change_note=publication.change_note, reviewer_profession=publication.reviewer_profession,
        )
        return publication_fingerprint(reconstructed) == publication.publication_sha256
    except (ClinicalDraft.DoesNotExist, ClinicalDraftReview.DoesNotExist, TypeError, ValueError, AttributeError, OverflowError):
        return False


def withdrawal_fingerprint(withdrawal):
    return digest({
        'publication_id': withdrawal.publication_id,
        'publication_sha256': withdrawal.publication_sha256,
        'reason': withdrawal.reason,
        'withdrawn_by_id': withdrawal.withdrawn_by_id,
    })


def valid_withdrawal(withdrawal):
    try:
        return (bool(withdrawal.pk) and 1 <= withdrawal.pk <= MAX_PK
                and 1 <= withdrawal.publication_id <= MAX_PK
                and 1 <= withdrawal.withdrawn_by_id <= MAX_PK
                and isinstance(withdrawal.publication_sha256, str)
                and bool(HASH.fullmatch(withdrawal.publication_sha256))
                and valid_review_reason(withdrawal.reason) and withdrawal.reason == withdrawal.reason.strip()
                and isinstance(withdrawal.withdrawal_sha256, str)
                and withdrawal_fingerprint(withdrawal) == withdrawal.withdrawal_sha256)
    except (TypeError, ValueError, AttributeError):
        return False


def periodic_review_fingerprint(review):
    return digest({
        'publication_id': review.publication_id,
        'publication_sha256': review.publication_sha256,
        'reviewer_id': review.reviewer_id,
        'decision': review.decision,
        'reason': review.reason,
        'next_review_due_on': (review.next_review_due_on.isoformat()
                               if isinstance(review.next_review_due_on, date) else review.next_review_due_on),
        **({'qualification_id': review.qualification_id} if review.qualification_id is not None else {}),
    })


def valid_periodic_review(review, publication=None, *, check_editorial_chain=False):
    """Public reads use the default, which needs no table that a public database role may not read."""
    try:
        if (not review.pk or not 1 <= review.pk <= MAX_PK
                or not review.publication_id or not 1 <= review.publication_id <= MAX_PK
                or not review.reviewer_id or not 1 <= review.reviewer_id <= MAX_PK
                or review.decision not in dict(ClinicalPeriodicReview.DECISIONS)
                or not valid_review_reason(review.reason) or review.reason != review.reason.strip()
                or not isinstance(review.publication_sha256, str) or not HASH.fullmatch(review.publication_sha256)
                or not isinstance(review.review_sha256, str) or not HASH.fullmatch(review.review_sha256)):
            return False
        if review.decision == ClinicalPeriodicReview.REAFFIRMED:
            if type(review.next_review_due_on) is not date:
                return False
        elif review.next_review_due_on is not None:
            return False
        if publication is not None:
            if (review.publication_id != publication.pk
                    or review.publication_sha256 != publication.publication_sha256
                    or review.reviewer_id == publication.published_by_id):
                return False
            # Releases that name a profession postdate ADR 0245, so their reaffirmations carry an entry.
            if (review.decision == ClinicalPeriodicReview.REAFFIRMED and publication.reviewer_profession
                    and review.qualification_id is None):
                return False
        # Whose entry it is, not whether it still runs: a later end does not undo a reaffirmation.
        if (check_editorial_chain and review.qualification_id is not None
                and not is_recognition_of(review.qualification, review.reviewer_id)):
            return False
        return periodic_review_fingerprint(review) == review.review_sha256
    except (TypeError, ValueError, AttributeError):
        return False


def recent_periodic_reviews(rows):
    """The newest reviews of one publication, plus its newest reaffirmation when that one is older.

    The reaffirmation sets the due date, so later concerns must never push it out of the window: the date
    would silently fall back to the one chosen at publication. `rows` must be ordered newest first.
    """
    kept, reaffirmed = [], False
    for row in rows:
        sets_due_date = not reaffirmed and row.decision == ClinicalPeriodicReview.REAFFIRMED
        if len(kept) < PERIODIC_SCAN_LIMIT or sets_due_date:
            kept.append(row)
        reaffirmed = reaffirmed or sets_due_date
    return kept


def load_periodic_reviews(queryset):
    """One bounded query, and a second only when a full window holds no reaffirmation."""
    ordered = queryset.order_by('-pk')
    rows = list(ordered[:PERIODIC_SCAN_LIMIT])
    if len(rows) == PERIODIC_SCAN_LIMIT and not any(
            row.decision == ClinicalPeriodicReview.REAFFIRMED for row in rows):
        rows += ordered.filter(decision=ClinicalPeriodicReview.REAFFIRMED)[:1]
    return rows


def effective_review_state(publication, *, periodic_reviews=None, today=None, check_editorial_chain=False):
    """Compute effective periodic review due date and lifecycle status from verified rows."""
    current_day = today or timezone.localdate()
    reviews = (list(periodic_reviews) if periodic_reviews is not None
               else load_periodic_reviews(publication.periodic_reviews))
    corrupt = False
    due_on = publication.next_review_due_on
    latest_valid = None
    reaffirmed_seen = False
    for item in reviews:
        if not valid_periodic_review(item, publication, check_editorial_chain=check_editorial_chain):
            corrupt = True
            break
        if latest_valid is None:
            latest_valid = item
        if not reaffirmed_seen and item.decision == ClinicalPeriodicReview.REAFFIRMED:
            reaffirmed_seen = True
            due_on = item.next_review_due_on
    overdue = current_day > due_on
    # Subtract, never add: a corrupted far-future date must not overflow and take public search down.
    expired = (current_day - due_on).days > REVIEW_EXPIRY_GRACE_DAYS
    if corrupt:
        status_code = 'corrupt'
    elif latest_valid and latest_valid.decision == ClinicalPeriodicReview.WITHDRAW_RECOMMENDED:
        status_code = ClinicalPeriodicReview.WITHDRAW_RECOMMENDED
    elif latest_valid and latest_valid.decision == ClinicalPeriodicReview.REVISION_NEEDED:
        status_code = ClinicalPeriodicReview.REVISION_NEEDED
    elif expired:
        status_code = 'expired'
    elif overdue:
        status_code = 'overdue'
    else:
        status_code = 'current'
    return {
        'due_on': due_on,
        'overdue': overdue,
        'expired': expired,
        'latest_decision': latest_valid.decision if latest_valid else None,
        'latest_review': latest_valid,
        'status': status_code,
        'corrupt': corrupt,
    }


def validate_publication_inputs(scope_notice, next_review_due_on, *, today=None):
    current_day = today or timezone.localdate()
    if (not isinstance(scope_notice, str) or has_control_or_surrogate(scope_notice)
            or not MIN_SCOPE_NOTICE_LENGTH <= len(scope_notice.strip()) <= MAX_SCOPE_NOTICE_LENGTH
            or not normalize_search(scope_notice)):
        raise DraftError('یادآوری محدوده کاربرد باید بین ۱۲ تا ۳۰۰ نویسه معتبر باشد.')
    if type(next_review_due_on) is not date:
        raise DraftError('تاریخ سررسید بازنگری دوره‌ای معتبر نیست.')
    if next_review_due_on <= current_day or next_review_due_on > current_day + timedelta(days=MAX_REVIEW_HORIZON_DAYS):
        raise DraftError('تاریخ سررسید بازنگری باید در آینده و حداکثر تا ۷۳۰ روز آینده باشد.')
    return scope_notice.strip(), next_review_due_on


def validate_change(change_kind, change_note):
    """Both values are public: they tell a reader why the previous version was replaced."""
    if not isinstance(change_kind, str) or change_kind not in CHANGE_KIND_LABELS_FA:
        raise DraftError('برای جایگزینی نسخه منتشرشده، نوع تغییر (اصلاح خطا یا به‌روزرسانی) الزامی است.')
    if (not isinstance(change_note, str) or has_control_or_surrogate(change_note)
            or not _valid_change_note(change_note.strip())):
        raise DraftError('توضیح عمومی تغییر باید بین ۱۲ تا ۳۰۰ نویسه معتبر باشد.')
    return change_kind, change_note.strip()


def validate_withdrawal_reason(reason):
    if not valid_review_reason(reason):
        raise DraftError('دلیل لغو انتشار باید بین ۱۲ تا ۱۰۰۰ نویسه معتبر باشد.')
    return reason.strip()


def validate_periodic_review_inputs(decision, reason, next_review_due_on, *, today=None):
    current_day = today or timezone.localdate()
    if not isinstance(decision, str) or decision not in dict(ClinicalPeriodicReview.DECISIONS):
        raise DraftError('نتیجه بازنگری دوره‌ای معتبر نیست.')
    if not valid_review_reason(reason):
        raise DraftError('توضیح بازنگری دوره‌ای باید بین ۱۲ تا ۱۰۰۰ نویسه معتبر باشد.')
    if decision == ClinicalPeriodicReview.REAFFIRMED:
        if type(next_review_due_on) is not date:
            raise DraftError('برای تأیید تداوم اعتبار، تاریخ سررسید بازنگری بعدی الزامی است.')
        if next_review_due_on <= current_day or next_review_due_on > current_day + timedelta(days=MAX_REVIEW_HORIZON_DAYS):
            raise DraftError('تاریخ سررسید بازنگری بعدی باید در آینده و حداکثر تا ۷۳۰ روز آینده باشد.')
    elif next_review_due_on is not None:
        raise DraftError('تاریخ سررسید بعدی فقط برای تصمیم «تأیید تداوم اعتبار بالینی» مجاز است.')
    return decision, reason.strip(), next_review_due_on


def publish_draft(*, actor, draft_id, expected_draft_hash, expected_evidence_hash, expected_review_id,
                  expected_supersedes_id=None, scope_notice, next_review_due_on, change_kind='', change_note='',
                  session_auth_hash=None):
    require_staff(actor, VIEW, PUBLISH)
    if (type(draft_id) is not int or not 1 <= draft_id <= MAX_PK
            or not isinstance(expected_draft_hash, str) or not HASH.fullmatch(expected_draft_hash)
            or not isinstance(expected_evidence_hash, str) or not HASH.fullmatch(expected_evidence_hash)
            or type(expected_review_id) is not int or not 1 <= expected_review_id <= MAX_PK
            or (expected_supersedes_id is not None and (type(expected_supersedes_id) is not int
                or not 0 <= expected_supersedes_id <= MAX_PK))):
        raise DraftConflict('اطلاعات انتشار یا شناسه‌های هم‌زمانی معتبر نیستند.')
    clean_scope, clean_due = validate_publication_inputs(scope_notice, next_review_due_on)
    normalized_expected_supersedes = None if expected_supersedes_id in (None, 0) else expected_supersedes_id
    with write_conflict_boundary(DraftConflict):
        try:
            draft = bounded_draft_own_text(ClinicalDraft.objects.select_for_update(of=('self',))).get(pk=draft_id)
        except ClinicalDraft.DoesNotExist as exc:
            raise DraftConflict('پیش‌نویس یافت نشد.') from exc
        materialize_draft_own_text(draft)
        if draft.author_id == actor.pk:
            raise PermissionDenied
        valid = _valid_draft_for_update(draft)
        if getattr(draft, 'writer_text_uninspected', False) or not valid or draft.payload_sha256 != expected_draft_hash:
            raise DraftConflict('پیش‌نویس تغییر کرده یا ناسازگار است؛ عملیات انتشار متوقف شد.')
        evidence = evidence_state(draft, lock=True)
        if evidence['status'] != 'available':
            raise DraftConflict('ارجاع‌های تکمیلی ناسازگارند یا از سقف مجاز بیشترند.')
        entries = evidence['statement_entries']
        if actor.pk in evidence['contributor_ids'] | checker_ids(entries):
            raise PermissionDenied
        if evidence['fingerprint'] != expected_evidence_hash:
            raise DraftConflict('ارجاع‌های تکمیلی تغییر کرده‌اند؛ صفحه را تازه کنید.')
        latest = (ClinicalDraftReview.objects.filter(draft_id=draft.pk)
                  .order_by('-pk').select_for_update(of=('self',)).first())
        if latest is None or latest.pk != expected_review_id or latest.decision != ClinicalDraftReview.APPROVE:
            raise DraftConflict('تأییدیه بالینی معتبر و به‌روز برای این نسخه وجود ندارد.')
        if latest.reviewer_id == actor.pk:
            raise PermissionDenied
        status_label, comparison = classify_review(latest, draft, True)
        if (status_label, comparison) != ('consistent', 'same') or not current_account_exists(latest.reviewer_id, using=draft._state.db):
            raise DraftConflict('تصویر بازبینی تأیید با نسخه یا شواهد فعلی هم‌خوانی ندارد.')
        if latest.review_snapshot.get('evidence_fingerprint') != evidence['fingerprint']:
            raise DraftConflict('تصویر شواهد در بازبینی تأیید با وضعیت فعلی متفاوت است.')
        if (draft.interaction_status == ClinicalDraft.INTERACTION_VERIFIED_NONE
                and not any(item.relation == 'supports' for item in evidence['items'])):
            raise DraftConflict('انتشار وضعیت «عدم تداخل دارویی تأییدشده با منبع» نیازمند حداقل یک ارجاع تکمیلی پشتیبان است.')
        hold_entries({latest.reviewer_id} | checker_ids(entries))
        qualification = current_qualification(latest.reviewer_id)
        if latest.qualification_id is None or qualification is None:
            raise DraftConflict('صلاحیت حرفه‌ای بازبین تأییدکننده ثبت نشده، منقضی یا لغو شده است؛ بازبینی تأیید باید تکرار شود.')
        if not is_recognition_of(latest.qualification, latest.reviewer_id):
            raise DraftConflict('صلاحیت پیوست‌شده به بازبینی تأیید با بازبین آن هم‌خوانی ندارد؛ بازبینی تأیید باید تکرار شود.')
        problem = publication_problem(entries, draft.interaction_status) or checker_problem(entries)
        if problem:
            raise DraftConflict(problem)
        if ClinicalPublication.objects.filter(draft_id=draft.pk).exists():
            raise DraftConflict('این نسخه پیش‌تر منتشر شده است.')

        subject_normalized = normalize_search(draft.subject)
        if not subject_normalized:
            raise DraftConflict('موضوع پیش‌نویس برای انتشار معتبر نیست.')
        if connection.vendor == 'postgresql':
            with connection.cursor() as cursor:
                cursor.execute('SELECT pg_advisory_xact_lock(%s)', [_subject_lock_id(subject_normalized, draft.audience)])

        active_priors = list(
            bounded_publication_text(
                ClinicalPublication.objects.filter(
                    subject_normalized=subject_normalized,
                    audience=draft.audience,
                    withdrawal__isnull=True,
                    superseded_by__isnull=True,
                ).select_related('draft', 'approving_review__qualification').select_for_update(of=('self',)).order_by('-pk')
            )
        )
        # After the last lock, so a permission withdrawn while this release waited still counts.
        recheck_actor(actor, (VIEW, PUBLISH), session_auth_hash=session_auth_hash)
        if len(active_priors) > 1:
            raise DraftConflict('وضعیت انتشار فعال قبلی نامعتبر است؛ عملیات متوقف شد.')
        if active_priors:
            prior = materialize_publication_text(active_priors[0])
            if normalized_expected_supersedes != prior.pk:
                raise DraftConflict('نسخه منتشرشده فعال برای این موضوع تغییر کرده است؛ صفحه را تازه کنید.')
            if not valid_publication(prior, check_editorial_chain=True):
                raise DraftConflict('رکورد منتشرشده قبلی ناسازگار است و جایگزینی خودکار متوقف شد.')
            change_kind, change_note = validate_change(change_kind, change_note)
            supersedes = prior
            supersedes_sha256 = prior.publication_sha256
            version_number = prior.version_number + 1
        else:
            if normalized_expected_supersedes is not None:
                raise DraftConflict('نسخه منتشرشده فعالی برای جایگزینی وجود ندارد؛ صفحه را تازه کنید.')
            if change_kind != '' or change_note != '':
                raise DraftError('نوع و توضیح تغییر فقط هنگام جایگزینی یک نسخه منتشرشده مجاز است.')
            supersedes = None
            supersedes_sha256 = ''
            version_number = 1

        data = draft_data(draft)
        candidate = ClinicalPublication(
            **data,
            draft=draft,
            draft_payload_sha256=draft.payload_sha256,
            approving_review=latest,
            evidence_fingerprint=evidence['fingerprint'],
            supersedes=supersedes,
            supersedes_sha256=supersedes_sha256,
            version_number=version_number,
            subject_normalized=subject_normalized,
            scope_notice=clean_scope,
            citations_snapshot=_serialize_citations(evidence['items']),
            statements_snapshot=entries,
            change_kind=change_kind,
            change_note=change_note,
            reviewer_profession=latest.qualification.profession,
            reviewed_at=latest.created_at,
            published_by=actor,
            next_review_due_on=clean_due,
        )
        candidate.search_text = publication_search_text(candidate)
        candidate.publication_sha256 = publication_fingerprint(candidate)
        candidate.save()
        return candidate


def withdraw_publication(*, actor, publication_id, expected_publication_hash, reason, session_auth_hash=None):
    require_staff(actor, VIEW, PUBLISH)
    if (type(publication_id) is not int or not 1 <= publication_id <= MAX_PK
            or not isinstance(expected_publication_hash, str) or not HASH.fullmatch(expected_publication_hash)):
        raise DraftConflict('اطلاعات لغو انتشار معتبر نیست.')
    clean_reason = validate_withdrawal_reason(reason)
    with write_conflict_boundary(DraftConflict):
        try:
            publication = (bounded_publication_text(ClinicalPublication.objects.select_for_update(of=('self',)))
                           .get(pk=publication_id))
        except ClinicalPublication.DoesNotExist as exc:
            raise DraftConflict('نسخه منتشرشده یافت نشد.') from exc
        recheck_actor(actor, (VIEW, PUBLISH), session_auth_hash=session_auth_hash)
        materialize_publication_text(publication)
        if publication.publication_sha256 != expected_publication_hash:
            raise DraftConflict('اطلاعات این نسخه با مقدار ثبت‌شده هم‌خوانی ندارد؛ صفحه را تازه کنید.')
        if ClinicalPublicationWithdrawal.objects.filter(publication_id=publication.pk).exists():
            raise DraftConflict('این نسخه پیش‌تر لغو انتشار شده است.')
        if ClinicalPublication.objects.filter(supersedes_id=publication.pk).exists():
            raise DraftConflict('نسخه‌ای که جایگزین شده است قابل لغو مجدد نیست.')
        candidate = ClinicalPublicationWithdrawal(
            publication=publication,
            publication_sha256=publication.publication_sha256,
            reason=clean_reason,
            withdrawn_by=actor,
        )
        return ClinicalPublicationWithdrawal.objects.create(
            publication=publication,
            publication_sha256=publication.publication_sha256,
            reason=clean_reason,
            withdrawn_by=actor,
            withdrawal_sha256=withdrawal_fingerprint(candidate),
        )


def record_periodic_review(*, actor, publication_id, expected_publication_hash, expected_periodic_review_id,
                           decision, reason, next_review_due_on=None, session_auth_hash=None):
    require_staff(actor, VIEW, REVIEW)
    if (type(publication_id) is not int or not 1 <= publication_id <= MAX_PK
            or not isinstance(expected_publication_hash, str) or not HASH.fullmatch(expected_publication_hash)
            or type(expected_periodic_review_id) is not int or not 0 <= expected_periodic_review_id <= MAX_PK):
        raise DraftConflict('اطلاعات بازنگری دوره‌ای معتبر نیست.')
    clean_decision, clean_reason, clean_due = validate_periodic_review_inputs(decision, reason, next_review_due_on)
    with write_conflict_boundary(DraftConflict):
        if clean_decision == ClinicalPeriodicReview.REAFFIRMED:
            # The draft first, as at release: a source check on it must not slip in before this commits.
            ClinicalDraft.objects.filter(publication=publication_id).select_for_update(of=('self',)).values('pk').first()
            hold_entries({actor.pk})
        try:
            publication = (bounded_publication_text(
                ClinicalPublication.objects.select_related('draft', 'approving_review__qualification').select_for_update(of=('self',))
            ).get(pk=publication_id))
        except ClinicalPublication.DoesNotExist as exc:
            raise DraftConflict('نسخه منتشرشده یافت نشد.') from exc
        recheck_actor(actor, (VIEW, REVIEW), session_auth_hash=session_auth_hash)
        materialize_publication_text(publication)
        if (actor.pk == publication.published_by_id or actor.pk == publication.draft.author_id
                or publication.draft.additional_references.filter(recorded_by_id=actor.pk).exists()
                or actor.pk in contributor_ids(publication.statements_snapshot)):
            raise PermissionDenied
        if publication.statements_snapshot:
            earlier = lineage_contributor_ids(publication.draft)
            if earlier is None or actor.pk in earlier:
                raise PermissionDenied
        if not valid_publication(publication, check_editorial_chain=True) or publication.publication_sha256 != expected_publication_hash:
            raise DraftConflict('نسخه منتشرشده تغییر کرده یا ناسازگار است.')
        if ClinicalPublicationWithdrawal.objects.filter(publication_id=publication.pk).exists():
            raise DraftConflict('این نسخه لغو انتشار شده است.')
        if ClinicalPublication.objects.filter(supersedes_id=publication.pk).exists():
            raise DraftConflict('این نسخه جایگزین شده است و بازنگری دوره‌ای روی نسخه فعال انجام می‌شود.')
        latest = (ClinicalPeriodicReview.objects.filter(publication_id=publication.pk)
                  .order_by('-pk').select_for_update().only('pk').first())
        if (latest.pk if latest else 0) != expected_periodic_review_id:
            raise DraftConflict('بازنگری دوره‌ای جدیدی ثبت شده؛ صفحه را تازه کنید.')
        qualification = None
        if clean_decision == ClinicalPeriodicReview.REAFFIRMED:
            qualification = require_qualification(actor)
            if source_mismatch(publication):
                raise DraftConflict('بررسی منبع یکی از ارجاع‌ها نادرستی آن را ثبت کرده است؛ تأیید تداوم اعتبار ممکن نیست.')
        candidate = ClinicalPeriodicReview(
            publication=publication,
            publication_sha256=publication.publication_sha256,
            reviewer=actor,
            decision=clean_decision,
            reason=clean_reason,
            next_review_due_on=clean_due,
            qualification=qualification,
        )
        return ClinicalPeriodicReview.objects.create(
            publication=publication,
            publication_sha256=publication.publication_sha256,
            reviewer=actor,
            decision=clean_decision,
            reason=clean_reason,
            next_review_due_on=clean_due,
            qualification=qualification,
            review_sha256=periodic_review_fingerprint(candidate),
        )


def source_outcomes(publication):
    """Newest recorded outcome of every source check, including later ones; None when they cannot be read."""
    if not publication.statements_snapshot:
        return set()
    state = statement_state(publication.draft)
    if state['status'] != 'available':
        return None
    return {citation['check']['outcome'] for entry in state['entries'] for citation in entry['citations']
            if citation['check'] is not None}


def source_mismatch(publication):
    """Whether a source check recorded after publication contradicts it, or the sources cannot be read."""
    outcomes = source_outcomes(publication)
    return outcomes is None or ClinicalCitationCheck.MISMATCH in outcomes


def shown_to_public(publication, periodic_reviews, *, today=None):
    """Whether public reads serve this active row now; staff pages check more and may still call it invalid."""
    if not valid_publication(publication):
        return False
    state = effective_review_state(publication, periodic_reviews=periodic_reviews, today=today)
    return not state['corrupt'] and not state['expired']


def get_active_publication_for_public(pk):
    """Return an active, integrity-verified ClinicalPublication and its review state, or None."""
    if type(pk) is not int or not 1 <= pk <= MAX_PK:
        return None, None
    publication = (
        bounded_publication_text(
            ClinicalPublication.objects.filter(pk=pk, withdrawal__isnull=True, superseded_by__isnull=True)
        ).first()
    )
    if publication is None:
        return None, None
    materialize_publication_text(publication)
    if not valid_publication(publication):
        return None, None
    review_state = effective_review_state(publication)
    if review_state['corrupt'] or review_state['expired']:
        return None, None
    return publication, review_state
