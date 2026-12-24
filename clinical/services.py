"""Internal draft triage only: no verification, clinical approval or publication."""
import hashlib
import json
import re
from datetime import date

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.transaction import TransactionManagementError

from catalog.normalization import normalize_search
from daroobank.account_checks import current_account_exists
from daroobank.actor_recheck import recheck_actor
from daroobank.write_conflict_boundary import write_conflict_boundary
from daroobank.validation import (has_control_or_surrogate, has_forbidden_multiline_control,
                                  valid_private_source_url, valid_review_reason)
from .draft_reads import bounded_draft_own_text, materialize_draft_own_text
from .models import ClinicalDraft, ClinicalDraftReview

VIEW = 'clinical.view_clinicaldraft'
ADD = 'clinical.add_clinicaldraft'
REVIEW = 'clinical.review_clinicaldraft'
PUBLISH = 'clinical.publish_clinicaldraft'
INTERACTION_STATUSES = dict(ClinicalDraft.INTERACTION_STATUSES)
UNCERTAIN_INTERACTION_STATUSES = frozenset({
    ClinicalDraft.INTERACTION_NOT_ASSESSED,
    ClinicalDraft.INTERACTION_UNKNOWN,
    ClinicalDraft.INTERACTION_INCOMPLETE_EVIDENCE,
})
REFERENCE_FIELDS = ('reference_title', 'reference_url', 'reference_location', 'reference_author',
                    'reference_version', 'reference_published_on', 'reference_accessed_on')
FIELDS = ('subject', 'audience', 'title', 'statement') + REFERENCE_FIELDS
LIMITS = {'subject': 200, 'title': 200, 'statement': 4000, 'reference_title': 300, 'reference_location': 300,
          'reference_author': 200, 'reference_version': 200}
OPTIONAL = {'reference_author', 'reference_version'}
HASH = re.compile(r'^[0-9a-f]{64}$')
MAX_PK = 9_223_372_036_854_775_807


class DraftError(ValueError):
    pass


class DraftConflict(ValueError):
    pass


def require_staff(user, *perms):
    if not user or not user.is_authenticated or not user.is_active or not user.is_staff or any(not user.has_perm(p) for p in perms):
        raise PermissionDenied


def _validate_text(field, value):
    if (not isinstance(value, str) or value != value.strip() or len(value) > LIMITS[field]
            or (has_forbidden_multiline_control(value) if field == 'statement' else has_control_or_surrogate(value))
            or (field not in OPTIONAL and not normalize_search(value))):
        raise DraftError('متن یا مشخصات ارجاع معتبر نیست.')


def validate_reference_data(data):
    if not isinstance(data, dict) or set(data) != set(REFERENCE_FIELDS):
        raise DraftError('ساختار ارجاع معتبر نیست.')
    for field in ('reference_title', 'reference_location', 'reference_author', 'reference_version'):
        _validate_text(field, data[field])
    if not valid_private_source_url(data['reference_url']):
        raise DraftError('نشانی ارجاع باید HTTPS معتبر و بدون اطلاعات محرمانه باشد.')
    for field in ('reference_published_on', 'reference_accessed_on'):
        if data[field] is not None and type(data[field]) is not date:
            raise DraftError('تاریخ ارجاع معتبر نیست.')


def validate_data(data):
    if not isinstance(data, dict) or set(data) not in (set(FIELDS), set(FIELDS) | {'interaction_status'}):
        raise DraftError('ساختار پیش‌نویس معتبر نیست.')
    if not isinstance(data['audience'], str) or data['audience'] not in dict(ClinicalDraft.AUDIENCES):
        raise DraftError('مخاطب معتبر نیست.')
    interaction_status = data.get('interaction_status', ClinicalDraft.INTERACTION_NOT_ASSESSED)
    if not isinstance(interaction_status, str) or interaction_status not in INTERACTION_STATUSES:
        raise DraftError('وضعیت تداخل دارویی معتبر نیست.')
    for field in ('subject', 'title', 'statement'):
        _validate_text(field, data[field])
    validate_reference_data({key: data[key] for key in REFERENCE_FIELDS})


def draft_data(draft):
    data = {key: getattr(draft, key) for key in FIELDS}
    data['interaction_status'] = getattr(draft, 'interaction_status', ClinicalDraft.INTERACTION_NOT_ASSESSED)
    return data


def snapshot(data, parent_id, parent_hash, change_reason):
    values = {
        key: value.isoformat() if isinstance(value, date) else value
        for key, value in data.items()
        if key in FIELDS
    }
    interaction_status = data.get('interaction_status', ClinicalDraft.INTERACTION_NOT_ASSESSED)
    if interaction_status != ClinicalDraft.INTERACTION_NOT_ASSESSED:
        values['interaction_status'] = interaction_status
    return {**values, 'parent_id': parent_id, 'parent_payload_sha256': parent_hash, 'change_reason': change_reason}


def fingerprint(data, parent_id, parent_hash, change_reason):
    payload = json.dumps(snapshot(data, parent_id, parent_hash, change_reason), ensure_ascii=False,
                         sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(payload.encode('utf-8')).hexdigest()


def valid_payload(draft):
    if getattr(draft, 'bounded_text_oversized', False):
        return False
    try:
        data = draft_data(draft)
        validate_data(data)
        if draft.parent_id is None:
            if draft.parent_payload_sha256 != '' or draft.change_reason != '':
                return False
        elif (not draft.pk or not 1 <= draft.parent_id < draft.pk or not HASH.fullmatch(draft.parent_payload_sha256)
              or not valid_review_reason(draft.change_reason)):
            return False
        return bool(HASH.fullmatch(draft.payload_sha256)) and fingerprint(data, draft.parent_id,
            draft.parent_payload_sha256, draft.change_reason) == draft.payload_sha256
    except (DraftError, TypeError, ValueError, AttributeError, OverflowError):
        return False


def valid_draft(draft):
    """Check this version and immediate parent, not full lineage or authenticity."""
    if not valid_payload(draft):
        return False
    if not draft.parent_id:
        return True
    try:
        parent = draft.parent
        return (valid_payload(parent) and parent.payload_sha256 == draft.parent_payload_sha256
                and parent.subject == draft.subject and parent.audience == draft.audience)
    except (ClinicalDraft.DoesNotExist, AttributeError):
        return False


def _valid_draft_for_update(draft):
    """Re-read and lock only the immediate parent of a locked draft, then validate.

    Call only inside the writer's transaction after locking the draft. A joined
    parent read before obtaining the row lock would be a potentially stale copy.
    Check only current existence of the subject's author, without locking it.
    """
    if not transaction.get_connection(draft._state.db).in_atomic_block:
        raise TransactionManagementError('Immediate-parent locking requires an atomic writer transaction.')
    draft.writer_text_uninspected = getattr(draft, 'bounded_text_oversized', False)
    if draft.writer_text_uninspected or not valid_payload(draft):
        return False
    if draft.parent_id:
        try:
            parent = bounded_draft_own_text(ClinicalDraft.objects.using(draft._state.db)
                                             .select_for_update()).get(pk=draft.parent_id)
        except ClinicalDraft.DoesNotExist:
            return False
        materialize_draft_own_text(parent)
        draft.parent = parent
        if parent.bounded_text_oversized:
            draft.writer_text_uninspected = True
            return False
    return valid_draft(draft) and current_account_exists(draft.author_id, using=draft._state.db)


def create_draft(*, actor, data, parent_id=None, expected_parent_hash='', change_reason='',
                 carry_statement_ids=(), session_auth_hash=None):
    require_staff(actor, VIEW, ADD)
    validate_data(data)
    if (not isinstance(carry_statement_ids, (list, tuple))
            or any(type(pk) is not int or not 1 <= pk <= MAX_PK for pk in carry_statement_ids)):
        raise DraftError('فهرست گزاره‌های انتقالی معتبر نیست.')
    if parent_id is None:
        if expected_parent_hash != '' or change_reason != '' or carry_statement_ids:
            raise DraftError('نسخه اولیه نباید والد یا دلیل اصلاح داشته باشد.')
    elif (type(parent_id) is not int or not 1 <= parent_id <= 9_223_372_036_854_775_807
          or not isinstance(expected_parent_hash, str) or not HASH.fullmatch(expected_parent_hash)
          or not valid_review_reason(change_reason)):
        raise DraftError('اطلاعات نسخه پیشین یا دلیل اصلاح معتبر نیست.')
    else:
        # Validate raw controls before trimming. New revisions store and hash the
        # canonical value, just as review reasons do; historical values and
        # their fingerprints are never rewritten.
        change_reason = change_reason.strip()
    with write_conflict_boundary(DraftConflict):
        parent = None
        if parent_id is not None:
            try:
                parent = bounded_draft_own_text(ClinicalDraft.objects.select_for_update(of=('self',))).get(pk=parent_id)
            except ClinicalDraft.DoesNotExist as exc:
                raise DraftConflict('نسخه پیشین در دسترس نیست.') from exc
            materialize_draft_own_text(parent)
            valid = _valid_draft_for_update(parent)
            if parent.writer_text_uninspected:
                raise DraftConflict('نسخه یا والد بیش از حد بازرسی است؛ سازگاری بررسی نشد و عملیات متوقف شد.')
            if not valid or parent.payload_sha256 != expected_parent_hash:
                raise DraftConflict('نسخه پیشین تغییر کرده یا ناسازگار است؛ عملیات متوقف شد.')
            if data['subject'] != parent.subject or data['audience'] != parent.audience:
                raise DraftError('برای موضوع یا مخاطب متفاوت پیش‌نویس جدید بسازید.')
        # Re-verify the writer after the parent lock and before any row write. The read is
        # deliberately unlocked to keep one lock order across services, so it is a point-in-time
        # check and a credential change committed afterwards still races. ADR 0197.
        recheck_actor(actor, (VIEW, ADD), session_auth_hash=session_auth_hash)
        payload_data = {**data, 'interaction_status': data.get('interaction_status', ClinicalDraft.INTERACTION_NOT_ASSESSED)}
        digest = fingerprint(payload_data, parent_id, expected_parent_hash, change_reason)
        draft = ClinicalDraft.objects.create(**payload_data, author=actor, parent=parent, parent_payload_sha256=expected_parent_hash,
                                            change_reason=change_reason, payload_sha256=digest)
        if carry_statement_ids:
            from .statements import carry_statements
            carry_statements(actor=actor, parent=parent, child=draft, statement_ids=carry_statement_ids)
        return draft


def _lock_latest_review(draft):
    """Lock the latest existing review ID; absent and future rows remain unlocked."""
    using = draft._state.db
    if not transaction.get_connection(using).in_atomic_block:
        raise TransactionManagementError('Latest-review locking requires an atomic writer transaction.')
    return (ClinicalDraftReview.objects.using(using).filter(draft_id=draft.pk)
            .order_by('-pk').select_for_update().only('pk').first())


def review_draft(*, actor, draft_id, decision, reason, expected_review, expected_hash,
                 expected_evidence_hash=None, session_auth_hash=None):
    require_staff(actor, VIEW, REVIEW)
    if (type(draft_id) is not int or not 1 <= draft_id <= MAX_PK
            or not isinstance(decision, str) or decision not in dict(ClinicalDraftReview.DECISIONS)
            or not valid_review_reason(reason) or type(expected_review) is not int or not 0 <= expected_review <= MAX_PK
            or not isinstance(expected_hash, str) or not HASH.fullmatch(expected_hash)
            or (expected_evidence_hash is not None and (not isinstance(expected_evidence_hash, str)
                or not HASH.fullmatch(expected_evidence_hash)))):
        raise DraftConflict('اطلاعات بازبینی معتبر نیست.')
    with write_conflict_boundary(DraftConflict):
        draft = bounded_draft_own_text(ClinicalDraft.objects.select_for_update(of=('self',))).get(pk=draft_id)
        materialize_draft_own_text(draft)
        if draft.author_id == actor.pk:
            raise PermissionDenied
        valid = _valid_draft_for_update(draft)
        if draft.writer_text_uninspected:
            raise DraftConflict('نسخه یا والد بیش از حد بازرسی است؛ سازگاری بررسی نشد و عملیات متوقف شد.')
        if not valid or draft.payload_sha256 != expected_hash:
            raise DraftConflict('پیش‌نویس یا نسخه پیشین تغییر کرده یا ناسازگار است.')
        from .evidence import evidence_state
        evidence = evidence_state(draft, lock=True)
        if evidence['status'] != 'available':
            raise DraftConflict('ارجاع‌های تکمیلی ناسازگارند یا از سقف مجاز بیشترند.')
        if actor.pk in evidence['contributor_ids']:
            raise PermissionDenied
        if ((expected_evidence_hash is None and (evidence['items'] or evidence['statement_items']))
                or (expected_evidence_hash is not None and expected_evidence_hash != evidence['fingerprint'])):
            raise DraftConflict('ارجاع‌های تکمیلی تغییر کرده‌اند؛ صفحه را تازه کنید.')
        if (decision == ClinicalDraftReview.APPROVE
                and draft.interaction_status == ClinicalDraft.INTERACTION_VERIFIED_NONE
                and not any(item.relation == 'supports' for item in evidence['items'])):
            raise DraftConflict('تأیید وضعیت «عدم تداخل دارویی تأییدشده با منبع» نیازمند حداقل یک ارجاع تکمیلی پشتیبان است.')
        from .qualifications import hold_entries, require_qualification
        from .statements import checker_ids, checker_problem, publication_problem
        if decision == ClinicalDraftReview.APPROVE:
            hold_entries({actor.pk} | checker_ids(evidence['statement_entries']))
        # Re-verify the reviewer after the last lock this review can wait for. The read is
        # deliberately unlocked to keep one lock order across services, so it is a
        # point-in-time check and a later credential change still races. ADR 0195.
        recheck_actor(actor, (VIEW, REVIEW), session_auth_hash=session_auth_hash)
        qualification = None
        if decision == ClinicalDraftReview.APPROVE:
            qualification = require_qualification(actor)
            problem = (publication_problem(evidence['statement_entries'], draft.interaction_status)
                       or checker_problem(evidence['statement_entries']))
            if problem:
                raise DraftConflict(problem)
        latest = _lock_latest_review(draft)
        if (latest.pk if latest else 0) != expected_review:
            raise DraftConflict('بازبینی جدیدی ثبت شده؛ صفحه را تازه کنید.')
        return ClinicalDraftReview.objects.create(draft=draft, reviewer=actor, decision=decision, reason=reason.strip(),
            draft_payload_sha256=draft.payload_sha256, qualification=qualification,
            review_snapshot={**snapshot(draft_data(draft), draft.parent_id, draft.parent_payload_sha256, draft.change_reason),
                             'author_id': draft.author_id, 'evidence_version': 1,
                             'evidence_fingerprint': evidence['fingerprint'],
                             'evidence_snapshot': evidence['snapshot'],
                             **({'statement_snapshot': evidence['statement_compact']}
                                if evidence['statement_compact'] else {})})
