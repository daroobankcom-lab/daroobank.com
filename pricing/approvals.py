"""Turn a staged candidate into an approved, published price observation.

Approval and publication are separate append-only decisions: this module is the
only path that moves a ``PriceObservation`` out of draft, and it refuses an
author reviewing their own submission. The comparable predecessor — and with it
the previous amount and percentage change — is computed only against an already
approved observation for the same package, category, unit and currency with a
strictly earlier effective date; without one the three columns stay NULL, which
is what the page renders as "no comparable observation".

Every transition is serialized on the observation row (``SELECT ... FOR
UPDATE``) inside one transaction that also writes the decision row, and the
actor is re-verified against the database after the lock is taken, so two
concurrent decisions on the same observation cannot both succeed and a
decision cannot commit for an account revoked while it was in flight. The
same lock discipline applies when a candidate becomes a draft: the candidate
row is locked, its exact match is recomputed, and the duplicate check is
re-run inside the lock, so a safe retry creates one draft and a package
identity that has drifted since staging is refused instead of being bound.
"""
from decimal import ROUND_HALF_UP, Decimal
import hashlib
import json
import re
import unicodedata

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone

from daroobank.actor_recheck import recheck_actor
from daroobank.candidate_content_bounds import bounded_candidates, materialize_candidate
from daroobank.validation import valid_meaningful_reason, valid_review_reason
from daroobank.write_conflict_boundary import write_conflict_boundary

from .anomalies import detect_anomalies, latest_approved_for_package
from .importer import AMOUNT_DIGITS, CATEGORIES, UNITS, amount_to_rial, suggest_product
from .models import PriceCandidate, PriceObservation, PriceObservationDecision
from .reviews import ReviewConflict, ensure_candidate_integrity, product_fingerprint, product_snapshot

# The presentation rounding rule for a percentage change: half-up to two
# decimal places, stored exactly as calculated before display.
PERCENT_QUANTUM = Decimal('0.01')
CURRENCIES = frozenset({'RIAL', 'TOMAN'})
# Read again under the row lock; the same permissions the action route requires for a review decision.
REVIEW_PERMISSIONS = ('pricing.view_pricecandidate', 'pricing.review_pricecandidate')


class ObservationConflict(ValueError):
    """A workflow or consistency refusal that stops the write."""


def _account(actor, permission=None):
    if (not actor or not actor.is_authenticated or not actor.is_active
            or not getattr(actor, 'is_staff', False)):
        raise PermissionDenied
    if permission and not actor.has_perm(permission):
        raise PermissionDenied


def _original_decimal(text):
    """The original source figure as an exact decimal, without rounding."""
    normalized = unicodedata.normalize('NFKC', text)
    number = normalized.translate(AMOUNT_DIGITS).replace('٫', '.').strip()
    return Decimal(number)


def _says_something(reason):
    """False for text made only of spaces and invisible characters.

    This is the pre-existing rejection/withdrawal rule.  Flagged publication and
    fresh-review requests use the stronger meaningful-text check separately.
    """
    return isinstance(reason, str) and any(unicodedata.category(char)[0] in 'LNPS' for char in reason)


def _meaningful_reason(reason):
    return valid_meaningful_reason(reason)


def _clean_reason(reason, message):
    if not _meaningful_reason(reason):
        raise ObservationConflict(message)
    return reason.strip()


def _optional_reason(reason):
    if reason is None:
        return ''
    if not isinstance(reason, str):
        raise ObservationConflict('توضیح تصمیم باید متن باشد؛ تصمیم ثبت نشد.')
    return reason.strip()


def _adopt(passed, locked):
    """Copy the locked row's values onto the caller's instance, then return it."""
    for field in PriceObservation._meta.concrete_fields:
        setattr(passed, field.attname, getattr(locked, field.attname))
    return passed


def verification_problems(observation):
    """Currency, unit and timestamp consistency of one incoming observation."""
    problems = []
    if observation.declared_currency not in CURRENCIES:
        problems.append('declared currency is not RIAL or TOMAN')
    else:
        try:
            converted = amount_to_rial(str(observation.original_amount),
                                       observation.declared_currency)
        except ValueError:
            converted = None
        if converted != observation.amount_rial:
            problems.append('original amount and canonical Rial amount disagree')
    if observation.price_category not in CATEGORIES:
        problems.append('price category is outside the controlled list')
    if observation.unit not in UNITS:
        problems.append('declared unit is outside the controlled list')
    if observation.source_published_date > timezone.localdate(observation.collected_at):
        problems.append('collection precedes the source publication date')
    if observation.verified_at is not None and observation.verified_at < observation.collected_at:
        problems.append('verification precedes collection')
    if observation.published_at is not None:
        if observation.verified_at is None:
            problems.append('publication without verification')
        elif observation.published_at < observation.verified_at:
            problems.append('publication precedes verification')
    return problems


def _source_values(candidate):
    """What a draft copies from its evidence, and every later decision must still find."""
    return {
        'source_name': candidate.source_name,
        'source_url': candidate.source_url,
        'source_record_id': candidate.source_record_id,
        'source_revision': candidate.payload_sha256,
        'original_amount': _original_decimal(candidate.original_amount),
        'declared_currency': candidate.original_currency,
        'amount_rial': candidate.amount_rial,
        'price_category': candidate.price_category,
        'unit': candidate.unit,
        'source_effective_date': candidate.effective_date,
        'source_published_date': candidate.source_published_date,
    }


def _candidate_snapshot(candidate):
    """JSON-safe identity and provenance copied from one exact candidate row."""
    return {
        'source_name': candidate.source_name,
        'source_url': candidate.source_url,
        'source_record_id': candidate.source_record_id,
        'payload_sha256': candidate.payload_sha256,
        'source_fields': candidate.source_fields,
        'original_amount': candidate.original_amount,
        'original_currency': candidate.original_currency,
        'amount_rial': candidate.amount_rial,
        'price_category': candidate.price_category,
        'unit': candidate.unit,
        'effective_date': (candidate.effective_date.isoformat()
                           if candidate.effective_date is not None else None),
        'source_published_date': (candidate.source_published_date.isoformat()
                                  if candidate.source_published_date is not None else None),
        'suggested_product_id': candidate.suggested_product_id,
        'match_status': candidate.match_status,
    }


def _digest(value):
    encoded = json.dumps(value, sort_keys=True, ensure_ascii=False,
                         separators=(',', ':')).encode('utf-8')
    return hashlib.sha256(encoded).hexdigest()


def _approval_snapshot(candidate, product):
    """The exact evidence and package identity validated by one approval."""
    candidate_data = _candidate_snapshot(candidate)
    return {
        'candidate_sha256': _digest(candidate_data),
        'package_sha256': product_fingerprint(product),
        'candidate': candidate_data,
        'package': product_snapshot(product),
    }


def _decision_snapshot(locked, *, cycle=None, **values):
    snapshot = {'review_cycle': locked.review_cycle if cycle is None else cycle}
    snapshot.update(values)
    return snapshot


def _snapshot_hashes(snapshot):
    if not isinstance(snapshot, dict):
        return None, None
    candidate_hash = snapshot.get('candidate_sha256')
    package_hash = snapshot.get('package_sha256')
    if not (isinstance(candidate_hash, str) and re.fullmatch(r'[0-9a-f]{64}', candidate_hash)
            and isinstance(package_hash, str) and re.fullmatch(r'[0-9a-f]{64}', package_hash)):
        return None, None
    return candidate_hash, package_hash


def _latest_decision(locked):
    return locked.decisions.order_by('-pk').first()


def _latest_approval(locked):
    return (locked.decisions.filter(action=PriceObservationDecision.APPROVE)
            .order_by('-pk').first())


def _read_current(locked):
    """Lock and validate the current candidate and its unique package match.

    Unlike ``_require_current_package``, this does not require the observation's
    copied values to be unchanged.  A fresh re-review uses it to validate and
    explicitly adopt the current identity; ordinary approval/publication uses
    the stricter wrapper below.
    """
    candidate = bounded_candidates(
        PriceCandidate.objects.select_for_update().filter(pk=locked.candidate_id)).get()
    materialize_candidate(candidate)
    if candidate.content_oversized:
        raise ObservationConflict('داده نامزد بیش از حد بررسی است؛ ثبت متوقف شد.')
    try:
        ensure_candidate_integrity(candidate)
    except ReviewConflict as exc:
        raise ObservationConflict(str(exc)) from exc
    if not candidate.staged_by_id or not candidate.source_rights_attested:
        raise ObservationConflict('این رکورد فاقد ثبت‌کننده یا اظهار مجوز است؛ ثبت متوقف شد.')
    if candidate.source_published_date is None:
        raise ObservationConflict('منبع تاریخ انتشار اعلام نکرده است؛ مشاهده قابل ثبت نیست.')
    status, product = suggest_product(candidate.source_fields, lock=True)
    if status != PriceCandidate.MATCH_SUGGESTED or product is None:
        raise ObservationConflict('تطبیق فعلی بسته‌بندی یکتا نیست؛ ثبت متوقف شد.')
    return candidate, product, _approval_snapshot(candidate, product)


def _safe_current_snapshot(locked):
    """Best-effort current snapshot for the re-review audit reason.

    Invalid evidence must not prevent a reviewer from opening a fresh cycle;
    the subsequent fresh approval performs the strict validation again.
    """
    try:
        _candidate, _product, snapshot = _read_current(locked)
    except (ObservationConflict, PriceCandidate.DoesNotExist, ReviewConflict,
            ValueError, TypeError, AttributeError):
        return None
    return snapshot


def _apply_current_identity(locked, candidate, product):
    """Explicitly refresh copied provenance during a fresh review only."""
    locked.package = product
    for name, value in _source_values(candidate).items():
        setattr(locked, name, value)
    return {'package', *_source_values(candidate)}


def _approver_problem(approver):
    account = get_user_model().objects.filter(pk=approver.actor_id).first()
    if account is None or not account.is_active or not account.is_staff:
        return 'approver_inactive'
    if any(not account.has_perm(permission) for permission in REVIEW_PERMISSIONS):
        return 'approver_permission_revoked'
    return None


def _re_review_reasons(approver, current_snapshot, *, reviewer=None):
    reasons = []
    problem = _approver_problem(approver)
    if problem:
        reasons.append(problem)
    old_candidate, old_package = _snapshot_hashes(approver.review_snapshot)
    if old_candidate is None or old_package is None:
        reasons.append('approval_snapshot_missing')
    if current_snapshot is None:
        reasons.append('current_identity_unverified')
    else:
        new_candidate, new_package = _snapshot_hashes(current_snapshot)
        if old_candidate is not None and old_candidate != new_candidate:
            reasons.append('evidence_changed')
        if old_package is not None and old_package != new_package:
            reasons.append('package_identity_changed')
    if not reasons:
        reasons.append('independent_re_review_requested'
                       if reviewer is not None and reviewer.pk != approver.actor_id
                       else 'fresh_review_requested')
    return reasons


def _require_latest_decision(locked, expected_decision):
    """Refuse a decision made from a page that predates the latest recorded one.

    The status alone cannot show this: a rejected observation that was sent
    again is ``submitted`` once more. ``0`` means no decision had been seen.
    """
    if expected_decision is None:
        return
    latest = locked.decisions.order_by('-pk').values_list('pk', flat=True).first() or 0
    if latest != expected_decision:
        raise ObservationConflict('پس از بازشدن این صفحه تصمیم دیگری ثبت شده است؛ هیچ تصمیمی ثبت نشد.')


def _require_current_package(locked):
    """Validate the exact current evidence/package and return its snapshot.

    Lock order remains observation, candidate, package.  The observation lock
    is ``no_key`` because approving a newer price refers to this row while it
    holds the package this decision may be waiting for.
    """
    candidate, product, snapshot = _read_current(locked)
    if product.pk != locked.package_id:
        raise ObservationConflict('تطبیق فعلی بسته‌بندی یکتا نیست؛ ثبت متوقف شد.')
    if any(getattr(locked, name) != value for name, value in _source_values(candidate).items()):
        raise ObservationConflict('اطلاعات این مشاهده با شواهد منبع آن یکسان نیست؛ ثبت متوقف شد.')
    return snapshot


def create_draft(*, candidate, author, session_auth_hash=None):
    """Stage a reviewed candidate as a draft observation of its package."""
    _account(author)
    if not isinstance(candidate, PriceCandidate):
        raise ObservationConflict('این رکورد یک نامزد قیمت نیست؛ ثبت متوقف شد.')
    if (candidate.suggested_product_id is None
            or candidate.match_status != PriceCandidate.MATCH_SUGGESTED):
        raise ObservationConflict('این نامزد به بسته‌بندی شواهد-شده‌ای متصل نیست؛ ثبت متوقف شد.')
    if not candidate.staged_by_id or not candidate.source_rights_attested:
        raise ObservationConflict('این رکورد فاقد ثبت‌کننده یا اظهار مجوز است؛ ثبت متوقف شد.')
    if candidate.source_published_date is None:
        raise ObservationConflict('منبع تاریخ انتشار اعلام نکرده است؛ مشاهده قابل ثبت نیست.')
    with write_conflict_boundary(ObservationConflict):
        # Lock the candidate row first: concurrent drafts of the same
        # candidate serialize here, and the duplicate check below is then
        # authoritative. The bounded reload materializes source_fields.
        candidate = bounded_candidates(
            PriceCandidate.objects.select_for_update().filter(pk=candidate.pk)).get()
        materialize_candidate(candidate)
        if candidate.content_oversized:
            raise ObservationConflict('داده نامزد بیش از حد بررسی است؛ ثبت متوقف شد.')
        recheck_actor(author, (), session_auth_hash=session_auth_hash)
        try:
            ensure_candidate_integrity(candidate)
            converted = amount_to_rial(candidate.original_amount, candidate.original_currency)
        except ValueError as exc:
            raise ObservationConflict('اطلاعات منبع قابل اعتبارسنجی نیست؛ ثبت متوقف شد.') from exc
        if converted != candidate.amount_rial:
            raise ObservationConflict('مبلغ ذخیره‌شده با نرخ تبدیل منبع نمی‌خواند؛ ثبت متوقف شد.')
        if candidate.price_category not in CATEGORIES or candidate.unit not in UNITS:
            raise ObservationConflict('دسته یا واحد قیمت خارج از فهرست کنترل‌شده است؛ ثبت متوقف شد.')
        # Recompute the exact match under lock: a package whose identity
        # drifted since staging must not be bound to this candidate.
        status, product = suggest_product(candidate.source_fields, lock=True)
        if (status != PriceCandidate.MATCH_SUGGESTED or product is None
                or product.pk != candidate.suggested_product_id):
            raise ObservationConflict('تطبیق فعلی بسته‌بندی یکتا نیست؛ ثبت متوقف شد.')
        duplicate = PriceObservation.objects.filter(
            package_id=candidate.suggested_product_id,
            source_record_id=candidate.source_record_id,
            source_revision=candidate.payload_sha256,
        ).exists()
        if duplicate:
            raise ObservationConflict('این روایت منبع پیش‌تر به مشاهده تبدیل شده است؛ ثبت متوقف شد.')
        # Draft only: the author still has to submit it, so every observation
        # passes through an explicit submit decision before any reviewer sees it.
        return PriceObservation.objects.create(
            package_id=candidate.suggested_product_id,
            candidate=candidate,
            author=author,
            **_source_values(candidate),
        )


def comparable_predecessor(observation):
    """The approved observation a change would be measured against, if any.

    Same package, category, unit and currency, a strictly earlier effective
    date, already approved or published. An unknown effective date on either
    side, or an equal one, yields no predecessor instead of an arbitrary order.
    """
    if observation.source_effective_date is None:
        return None
    return (PriceObservation.objects
            .filter(package_id=observation.package_id,
                    price_category=observation.price_category,
                    unit=observation.unit,
                    declared_currency=observation.declared_currency,
                    source_effective_date__lt=observation.source_effective_date,
                    status__in=[PriceObservation.STATUS_APPROVED,
                                PriceObservation.STATUS_PUBLISHED])
            .exclude(pk=observation.pk)
            .order_by('-source_effective_date', '-pk')
            .first())


def _anomaly_threshold():
    return getattr(settings, 'PRICE_ANOMALY_THRESHOLD', None)


def approve(observation, *, reviewer, reason='', session_auth_hash=None, expected_decision=None):
    """Approve a submitted observation, including an explicit fresh cycle.

    Ordinary approval validates the copied observation against its current
    evidence.  A re-review cycle instead validates the current candidate and
    package afresh and explicitly refreshes the copied provenance before the
    new approval is written.  The previous approval remains untouched.
    """
    _account(reviewer, 'pricing.review_pricecandidate')
    if reviewer.pk == observation.author_id:
        raise PermissionDenied
    clean_reason = _optional_reason(reason)
    with write_conflict_boundary(ObservationConflict):
        locked = PriceObservation.objects.select_for_update(no_key=True).get(pk=observation.pk)
        reviewer = recheck_actor(reviewer, REVIEW_PERMISSIONS,
                                 session_auth_hash=session_auth_hash)
        if reviewer.pk == locked.author_id:
            raise PermissionDenied
        _require_latest_decision(locked, expected_decision)
        if locked.status != PriceObservation.STATUS_SUBMITTED:
            raise ObservationConflict('فقط نامزد ارسال‌شده قابل تأیید است؛ تأیید متوقف شد.')
        latest = _latest_decision(locked)
        fresh_cycle = bool(latest is not None and latest.re_review_request)
        previous_approval = None
        identity_fields = set()
        if fresh_cycle:
            # A fresh cycle must follow a re-review submission and must have an
            # older approval to replace.  The new decision is explicit even when
            # the eligible reviewer is the same account as before.
            if latest is None or latest.action != PriceObservationDecision.SUBMIT:
                raise ObservationConflict('دورهٔ بازبینی تازه کامل نیست؛ تأیید متوقف شد.')
            previous_approval = _latest_approval(locked)
            if (previous_approval is None
                    or previous_approval.review_cycle >= locked.review_cycle):
                raise ObservationConflict('تأییدیهٔ قبلی برای این دوره یافت نشد؛ بازبینی متوقف شد.')
            candidate, product, current_snapshot = _read_current(locked)
            identity_fields = _apply_current_identity(locked, candidate, product)
        else:
            current_snapshot = _require_current_package(locked)
        problems = verification_problems(locked)
        if problems:
            raise ObservationConflict('اعتبارسنجی ارز/واحد/زمان شکست خورد: ' + '; '.join(problems))
        predecessor = comparable_predecessor(locked)
        if predecessor is None:
            locked.previous_observation = None
            locked.previous_amount = None
            locked.change_percent = None
            percent = None
        else:
            difference = locked.amount_rial - predecessor.amount_rial
            percent = (Decimal(100) * Decimal(difference)
                       / Decimal(predecessor.amount_rial)).quantize(PERCENT_QUANTUM,
                                                                    rounding=ROUND_HALF_UP)
            locked.previous_observation = predecessor
            locked.previous_amount = predecessor.amount_rial
            locked.change_percent = percent
        reasons = detect_anomalies(
            locked, comparable_predecessor=predecessor,
            latest_package_predecessor=latest_approved_for_package(locked),
            change_percent=percent, threshold=_anomaly_threshold())
        locked.anomaly_reasons = reasons
        locked.anomaly_flagged = bool(reasons)
        locked.status = PriceObservation.STATUS_APPROVED
        locked.verified_at = timezone.now()
        update_fields = {'status', 'previous_observation', 'previous_amount',
                         'change_percent', 'anomaly_flagged', 'anomaly_reasons',
                         'verified_at'} | identity_fields
        locked.save(update_fields=update_fields)
        snapshot = dict(current_snapshot)
        snapshot['review_cycle'] = locked.review_cycle
        snapshot['re_review_request'] = False
        snapshot['previous_decision_id'] = latest.pk if latest is not None else None
        if previous_approval is not None:
            snapshot['re_review_of'] = previous_approval.pk
        PriceObservationDecision.objects.create(
            observation=locked, actor=reviewer,
            action=PriceObservationDecision.APPROVE, reason=clean_reason,
            review_snapshot=snapshot,
        )
        return _adopt(observation, locked)


def re_review(observation, *, reviewer, reason, session_auth_hash=None, expected_decision=None):
    """Open a new review cycle without changing the previous decision.

    A currently eligible reviewer must explicitly request the fresh cycle.  The
    old approval remains in history, but the observation becomes submitted and
    its old verification no longer authorizes publication.
    """
    _account(reviewer, 'pricing.review_pricecandidate')
    if reviewer.pk == observation.author_id:
        raise PermissionDenied
    clean_reason = _clean_reason(
        reason, 'برای آغاز بازبینی تازه یک دلیل meaningful و غیرخالی لازم است.')
    with write_conflict_boundary(ObservationConflict):
        locked = PriceObservation.objects.select_for_update(no_key=True).get(pk=observation.pk)
        reviewer = recheck_actor(reviewer, REVIEW_PERMISSIONS,
                                 session_auth_hash=session_auth_hash)
        if reviewer.pk == locked.author_id:
            raise PermissionDenied
        _require_latest_decision(locked, expected_decision)
        latest = _latest_decision(locked)
        if (locked.status != PriceObservation.STATUS_APPROVED
                or (latest is not None and latest.re_review_request)):
            raise ObservationConflict('فقط مشاهدهٔ تأییدشده بدون بازبینی باز می‌تواند بازبینی تازه شود.')
        approver = _latest_approval(locked)
        if latest is None or approver is None or latest.pk != approver.pk:
            raise ObservationConflict('تأییدیهٔ فعلی برای بازبینی تازه معتبر نیست.')
        if locked.review_cycle >= 2_147_483_647:
            raise ObservationConflict('شمارهٔ دورهٔ بازبینی بیش از حد مجاز است.')
        current_snapshot = _safe_current_snapshot(locked)
        cycle_reasons = _re_review_reasons(approver, current_snapshot, reviewer=reviewer)
        new_cycle = locked.review_cycle + 1
        locked.status = PriceObservation.STATUS_SUBMITTED
        locked.verified_at = None
        locked.save(update_fields=['status', 'verified_at'])
        snapshot = _decision_snapshot(
            locked, cycle=new_cycle, re_review_request=True,
            previous_decision_id=approver.pk, previous_approval_id=approver.pk,
            re_review_reasons=cycle_reasons, current=current_snapshot,
        )
        PriceObservationDecision.objects.create(
            observation=locked, actor=reviewer,
            action=PriceObservationDecision.SUBMIT, reason=clean_reason,
            review_snapshot=snapshot,
        )
        return _adopt(observation, locked)


# Descriptive aliases for service callers; the web route uses ``re_review``.
start_re_review = re_review
request_re_review = re_review
rereview = re_review


def reject(observation, *, reviewer, reason, session_auth_hash=None, expected_decision=None):
    """Reject a submitted observation; it returns to draft, never to approved."""
    _account(reviewer, 'pricing.review_pricecandidate')
    if reviewer.pk == observation.author_id:
        raise PermissionDenied
    if not valid_review_reason(reason) or not _says_something(reason):
        raise ObservationConflict('دلیل رد باید بین ۱۲ تا ۱۰۰۰ نویسه باشد.')
    with write_conflict_boundary(ObservationConflict):
        locked = PriceObservation.objects.select_for_update(no_key=True).get(pk=observation.pk)
        recheck_actor(reviewer, REVIEW_PERMISSIONS, session_auth_hash=session_auth_hash)
        if reviewer.pk == locked.author_id:
            raise PermissionDenied
        _require_latest_decision(locked, expected_decision)
        if locked.status != PriceObservation.STATUS_SUBMITTED:
            raise ObservationConflict('فقط نامزد ارسال‌شده قابل رد است؛ رد متوقف شد.')
        latest = _latest_decision(locked)
        locked.status = PriceObservation.STATUS_DRAFT
        locked.save(update_fields=['status'])
        PriceObservationDecision.objects.create(
            observation=locked, actor=reviewer,
            action=PriceObservationDecision.REJECT, reason=reason.strip(),
            review_snapshot=_decision_snapshot(
                locked, re_review_request=False,
                previous_decision_id=latest.pk if latest is not None else None),
        )
        return _adopt(observation, locked)


def submit_for_review(observation, *, actor, session_auth_hash=None, expected_decision=None):
    """The author moves a (re)drafted observation back into review."""
    _account(actor)
    if actor.pk != observation.author_id:
        raise PermissionDenied
    with write_conflict_boundary(ObservationConflict):
        locked = PriceObservation.objects.select_for_update(no_key=True).get(pk=observation.pk)
        recheck_actor(actor, (), session_auth_hash=session_auth_hash)
        if actor.pk != locked.author_id:
            raise PermissionDenied
        _require_latest_decision(locked, expected_decision)
        if locked.status != PriceObservation.STATUS_DRAFT:
            raise ObservationConflict('فقط پیش‌نویس قابل ارسال است؛ ارسال متوقف شد.')
        locked.status = PriceObservation.STATUS_SUBMITTED
        locked.save(update_fields=['status'])
        previous = _latest_decision(locked)
        PriceObservationDecision.objects.create(
            observation=locked, actor=actor,
            action=PriceObservationDecision.SUBMIT,
            review_snapshot=_decision_snapshot(
                locked, re_review_request=False,
                previous_decision_id=previous.pk if previous is not None else None),
        )
        return _adopt(observation, locked)


def publish(observation, *, actor, reason='', session_auth_hash=None, expected_decision=None):
    """The approving reviewer publishes an approved observation.

    Having approved it is not enough: the review permission and the account
    status are read again after the row lock is held, so a revocation made
    since the approval, or while this call waited for the lock, refuses it.
    """
    _account(actor, 'pricing.review_pricecandidate')
    clean_reason = _optional_reason(reason)
    with write_conflict_boundary(ObservationConflict):
        locked = PriceObservation.objects.select_for_update(no_key=True).get(pk=observation.pk)
        actor = recheck_actor(actor, REVIEW_PERMISSIONS, session_auth_hash=session_auth_hash)
        _require_latest_decision(locked, expected_decision)
        if locked.status != PriceObservation.STATUS_APPROVED:
            raise ObservationConflict('فقط نامزد تأییدشده قابل انتشار است؛ انتشار متوقف شد.')
        approver = _latest_approval(locked)
        if approver is None or approver.actor_id != actor.pk:
            raise PermissionDenied
        latest = _latest_decision(locked)
        if latest is None or latest.pk != approver.pk:
            raise ObservationConflict('آخرین تصمیم تأییدیهٔ فعلی نیست؛ انتشار متوقف شد.')
        if locked.re_review_required or approver.review_cycle != locked.review_cycle:
            raise ObservationConflict('تأییدیهٔ قبلی دیگر برای انتشار معتبر نیست؛ بازبینی تازه لازم است.')
        # Rows written before review snapshots existed have an empty JSON
        # object.  They retain the old, safe behavior: the current candidate,
        # every copied observation value, and the exact current package must
        # still validate at publication.  New nonempty snapshots must match
        # those hashes as well; malformed snapshots never take the legacy path.
        legacy_snapshot = approver.review_snapshot is None or approver.review_snapshot == {}
        candidate_hash, package_hash = _snapshot_hashes(approver.review_snapshot)
        if not legacy_snapshot and (candidate_hash is None or package_hash is None):
            raise ObservationConflict('تصویر تأییدشده برای انتشار وجود ندارد؛ بازبینی تازه لازم است.')
        current_snapshot = _require_current_package(locked)
        current_candidate, current_package = _snapshot_hashes(current_snapshot)
        if current_candidate is None or current_package is None:
            raise ObservationConflict('تصویر فعلی شواهد برای انتشار معتبر نیست.')
        if not legacy_snapshot and (current_candidate != candidate_hash
                                    or current_package != package_hash):
            raise ObservationConflict('شواهد یا بسته‌بندی نسبت به تأییدیه تغییر کرده است؛ بازبینی تازه لازم است.')
        if current_snapshot.get('package', {}).get('id') != locked.package_id:
            raise ObservationConflict('بسته‌بندی فعلی با مشاهده یکسان نیست؛ بازبینی تازه لازم است.')
        # A recorded or unreadable flag list counts as flagged whatever the marker says.
        if (locked.anomaly_flagged or locked.anomaly_reasons != []) and not _meaningful_reason(clean_reason):
            raise ObservationConflict('تغییر آستانه‌ای علامت‌خورده برای انتشار به دلیل نیاز دارد.')
        locked.status = PriceObservation.STATUS_PUBLISHED
        locked.published_at = timezone.now()
        locked.save(update_fields=['status', 'published_at'])
        PriceObservationDecision.objects.create(
            observation=locked, actor=actor,
            action=PriceObservationDecision.PUBLISH, reason=clean_reason,
            review_snapshot=_decision_snapshot(
                locked, re_review_request=False, previous_decision_id=approver.pk,
                approved_decision_id=approver.pk,
                candidate_sha256=current_candidate, package_sha256=current_package),
        )
        return _adopt(observation, locked)


def withdraw(observation, *, actor, reason, session_auth_hash=None, expected_decision=None):
    """Withdraw a published observation from public visibility.

    The decision row is append-only and the observation keeps its publication
    timestamps, so the history stays readable; only the public listing (which
    filters on STATUS_PUBLISHED) stops showing it. A reason between 12 and
    1000 visible characters is required, as for rejection. Unlike publish,
    this does not re-verify the current package: removing a public price must
    stay possible exactly when the package has since changed.
    """
    _account(actor, 'pricing.review_pricecandidate')
    if actor.pk == observation.author_id:
        raise PermissionDenied
    if not valid_review_reason(reason) or not _says_something(reason):
        raise ObservationConflict('دلیل لغو انتشار باید بین ۱۲ تا ۱۰۰۰ نویسه باشد.')
    with write_conflict_boundary(ObservationConflict):
        locked = PriceObservation.objects.select_for_update(no_key=True).get(pk=observation.pk)
        recheck_actor(actor, REVIEW_PERMISSIONS, session_auth_hash=session_auth_hash)
        if actor.pk == locked.author_id:
            raise PermissionDenied
        _require_latest_decision(locked, expected_decision)
        if locked.status != PriceObservation.STATUS_PUBLISHED:
            raise ObservationConflict('فقط مشاهده منتشرشده قابل لغو انتشار است؛ لغو متوقف شد.')
        locked.status = PriceObservation.STATUS_WITHDRAWN
        locked.save(update_fields=['status'])
        previous = _latest_decision(locked)
        PriceObservationDecision.objects.create(
            observation=locked, actor=actor,
            action=PriceObservationDecision.WITHDRAW, reason=reason.strip(),
            review_snapshot=_decision_snapshot(
                locked, re_review_request=False,
                previous_decision_id=previous.pk if previous is not None else None),
        )
        return _adopt(observation, locked)
