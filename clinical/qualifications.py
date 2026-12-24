"""Append-only reviewer qualification entries; a recorded check, not proof of a licence."""
import hashlib
import json
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone

from daroobank.actor_recheck import recheck_actor
from daroobank.validation import valid_review_reason
from daroobank.write_conflict_boundary import write_conflict_boundary

from .models import ClinicalReviewerQualification
from .services import HASH, MAX_PK, VIEW, DraftConflict, DraftError, require_staff

MANAGE = 'clinical.manage_clinicalqualification'
MAX_QUALIFICATION_DAYS = 730
PROFESSION_LABELS_FA = {
    ClinicalReviewerQualification.PHARMACIST: 'داروساز',
    ClinicalReviewerQualification.PHYSICIAN: 'پزشک',
}


def qualification_fingerprint(entry):
    payload = json.dumps({
        'reviewer_id': entry.reviewer_id,
        'profession': entry.profession,
        'decision': entry.decision,
        'basis': entry.basis,
        'valid_until': entry.valid_until.isoformat() if isinstance(entry.valid_until, date) else entry.valid_until,
        'recorded_by_id': entry.recorded_by_id,
    }, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(payload.encode('utf-8')).hexdigest()


def _entries(reviewer_ids):
    return ClinicalReviewerQualification.objects.filter(reviewer_id__in=reviewer_ids).order_by('pk')


def hold_entries(reviewer_ids):
    """Keep these people's entries as they are until the caller commits, so no decision outlives its basis.

    The writer below takes the same row locks and therefore waits. It locks every entry, not just the newest:
    a caller that waited for one writer would otherwise hold a row the next writer no longer asks for.
    Every caller takes locks in one order: draft and its evidence, entries by PK, subject, publication.
    Accounts are not locked, so a sign-in, password change or deactivation never waits for a clinical write.
    """
    list(_entries(reviewer_ids).select_for_update(no_key=True).values_list('pk', flat=True))


def latest_entry(reviewer_id):
    if type(reviewer_id) is not int or not 1 <= reviewer_id <= MAX_PK:
        return None
    return _entries([reviewer_id]).last()


def is_recognition_of(entry, reviewer_id):
    """An unaltered recognition of this person, whether or not it still runs."""
    return (entry is not None and entry.reviewer_id == reviewer_id
            and entry.decision == ClinicalReviewerQualification.RECOGNIZED
            and entry.profession in PROFESSION_LABELS_FA
            and isinstance(entry.valid_until, date) and entry.recorded_by_id != entry.reviewer_id
            and isinstance(entry.qualification_sha256, str) and bool(HASH.fullmatch(entry.qualification_sha256))
            and qualification_fingerprint(entry) == entry.qualification_sha256)


def is_current(entry, *, today=None):
    """Only the newest entry counts, so callers must pass `latest_entry` rows."""
    return (entry is not None and is_recognition_of(entry, entry.reviewer_id)
            and entry.valid_until >= (today or timezone.localdate()))


def current_qualification(reviewer_id, *, today=None):
    """Return the reviewer's newest entry when it is granted, unexpired and intact, else None."""
    entry = latest_entry(reviewer_id)
    return entry if is_current(entry, today=today) else None


def require_qualification(actor):
    entry = current_qualification(actor.pk)
    if entry is None:
        raise DraftConflict('صلاحیت حرفه‌ای معتبر و منقضی‌نشده‌ای برای این حساب ثبت نشده است؛ این تصمیم نیازمند بازبین واجد شرایط است.')
    return entry


def validate_qualification_inputs(profession, decision, basis, valid_until, *, today=None):
    current_day = today or timezone.localdate()
    if not isinstance(profession, str) or profession not in PROFESSION_LABELS_FA:
        raise DraftError('حرفه انتخاب‌شده معتبر نیست.')
    if not isinstance(decision, str) or decision not in dict(ClinicalReviewerQualification.DECISIONS):
        raise DraftError('تصمیم صلاحیت معتبر نیست.')
    if not valid_review_reason(basis):
        raise DraftError('مبنای بررسی صلاحیت باید بین ۱۲ تا ۱۰۰۰ نویسه معتبر باشد.')
    if decision == ClinicalReviewerQualification.RECOGNIZED:
        if type(valid_until) is not date or not (
                current_day < valid_until <= current_day + timedelta(days=MAX_QUALIFICATION_DAYS)):
            raise DraftError('پایان اعتبار صلاحیت باید در آینده و حداکثر تا ۷۳۰ روز آینده باشد.')
    elif valid_until is not None:
        raise DraftError('برای لغو صلاحیت، تاریخ پایان اعتبار مجاز نیست.')
    return basis.strip()


def record_qualification(*, actor, reviewer_id, profession, decision, basis, valid_until=None,
                         expected_entry_id=0, session_auth_hash=None):
    """Grant or revoke; the person recorded can never be the person recording."""
    require_staff(actor, VIEW, MANAGE)
    if (type(reviewer_id) is not int or not 1 <= reviewer_id <= MAX_PK
            or type(expected_entry_id) is not int or not 0 <= expected_entry_id <= MAX_PK):
        raise DraftConflict('اطلاعات صلاحیت معتبر نیست.')
    clean_basis = validate_qualification_inputs(profession, decision, basis, valid_until)
    if reviewer_id == actor.pk:
        raise DraftError('هیچ‌کس نمی‌تواند صلاحیت حساب خود را ثبت یا لغو کند.')
    with write_conflict_boundary(DraftConflict):
        # The reviewer's account row serializes concurrent entries about the same person.
        reviewer = get_user_model().objects.select_for_update(no_key=True).filter(pk=reviewer_id).first()
        # A withdrawal must stay possible for someone who left, or their entry would run on unnoticed.
        if reviewer is None or (decision == ClinicalReviewerQualification.RECOGNIZED
                                and not (reviewer.is_active and reviewer.is_staff)):
            raise DraftError('حساب بازبین فعال در دسترس نیست.')
        hold_entries([reviewer_id])
        recheck_actor(actor, (VIEW, MANAGE), session_auth_hash=session_auth_hash)
        latest = latest_entry(reviewer_id)
        if (latest.pk if latest else 0) != expected_entry_id:
            raise DraftConflict('سابقه صلاحیت این حساب تغییر کرده است؛ صفحه را تازه کنید.')
        if decision == ClinicalReviewerQualification.WITHDRAWN and (
                latest is None or latest.decision == ClinicalReviewerQualification.WITHDRAWN):
            raise DraftConflict('صلاحیت فعالی برای لغو وجود ندارد.')
        fields = dict(reviewer=reviewer, profession=profession, decision=decision, basis=clean_basis,
                      valid_until=valid_until, recorded_by=actor)
        digest = qualification_fingerprint(ClinicalReviewerQualification(**fields))
        return ClinicalReviewerQualification.objects.create(**fields, qualification_sha256=digest)
