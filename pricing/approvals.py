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
import unicodedata

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone

from daroobank.actor_recheck import recheck_actor
from daroobank.candidate_content_bounds import bounded_candidates, materialize_candidate
from daroobank.validation import valid_review_reason
from daroobank.write_conflict_boundary import write_conflict_boundary

from .anomalies import detect_anomalies, latest_approved_for_package
from .importer import AMOUNT_DIGITS, CATEGORIES, UNITS, amount_to_rial, suggest_product
from .models import PriceCandidate, PriceObservation, PriceObservationDecision
from .reviews import ReviewConflict, ensure_candidate_integrity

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

    A blank explanation is refused; how long or detailed one must be is not
    decided here.
    """
    return isinstance(reason, str) and any(unicodedata.category(char)[0] in 'LNPS' for char in reason)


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
    """Refuse a decision whose source evidence or package is no longer the reviewed one.

    The stored evidence is locked, so it cannot change before the decision
    commits, and read within the usual size limit. It must still carry its
    rights attestation and agree with every value the observation copied from
    it, the price included. The match is then recomputed with the package rows
    locked, as it is when the draft is created: an identity edited since then,
    or no longer unique, must not carry a price that was reviewed for something
    else. Lock order everywhere is observation, candidate, package. The
    observation lock is ``no_key`` because approving a newer price refers to
    this row while it holds the package this decision may be waiting for.
    """
    candidate = bounded_candidates(
        PriceCandidate.objects.select_for_update().filter(pk=locked.candidate_id)).get()
    materialize_candidate(candidate)
    try:
        ensure_candidate_integrity(candidate)
    except ReviewConflict as exc:
        raise ObservationConflict(str(exc)) from exc
    if not candidate.staged_by_id or not candidate.source_rights_attested:
        raise ObservationConflict('این رکورد فاقد ثبت‌کننده یا اظهار مجوز است؛ ثبت متوقف شد.')
    if any(getattr(locked, name) != value for name, value in _source_values(candidate).items()):
        raise ObservationConflict('اطلاعات این مشاهده با شواهد منبع آن یکسان نیست؛ ثبت متوقف شد.')
    status, product = suggest_product(candidate.source_fields, lock=True)
    if (status != PriceCandidate.MATCH_SUGGESTED or product is None
            or product.pk != locked.package_id):
        raise ObservationConflict('تطبیق فعلی بسته‌بندی یکتا نیست؛ ثبت متوقف شد.')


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
    """Approve a submitted observation and measure it against its predecessor."""
    _account(reviewer, 'pricing.review_pricecandidate')
    if reviewer.pk == observation.author_id:
        raise PermissionDenied
    with write_conflict_boundary(ObservationConflict):
        locked = PriceObservation.objects.select_for_update(no_key=True).get(pk=observation.pk)
        recheck_actor(reviewer, REVIEW_PERMISSIONS, session_auth_hash=session_auth_hash)
        if reviewer.pk == locked.author_id:
            raise PermissionDenied
        _require_latest_decision(locked, expected_decision)
        if locked.status != PriceObservation.STATUS_SUBMITTED:
            raise ObservationConflict('فقط نامزد ارسال‌شده قابل تأیید است؛ تأیید متوقف شد.')
        problems = verification_problems(locked)
        if problems:
            raise ObservationConflict('اعتبارسنجی ارز/واحد/زمان شکست خورد: ' + '; '.join(problems))
        _require_current_package(locked)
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
        locked.save(update_fields=['status', 'previous_observation', 'previous_amount',
                                   'change_percent', 'anomaly_flagged', 'anomaly_reasons',
                                   'verified_at'])
        PriceObservationDecision.objects.create(
            observation=locked, actor=reviewer,
            action=PriceObservationDecision.APPROVE, reason=(reason or '').strip(),
        )
        return _adopt(observation, locked)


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
        locked.status = PriceObservation.STATUS_DRAFT
        locked.save(update_fields=['status'])
        PriceObservationDecision.objects.create(
            observation=locked, actor=reviewer,
            action=PriceObservationDecision.REJECT, reason=reason.strip(),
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
        PriceObservationDecision.objects.create(
            observation=locked, actor=actor,
            action=PriceObservationDecision.SUBMIT,
        )
        return _adopt(observation, locked)


def publish(observation, *, actor, reason='', session_auth_hash=None, expected_decision=None):
    """The approving reviewer publishes an approved observation.

    Having approved it is not enough: the review permission and the account
    status are read again after the row lock is held, so a revocation made
    since the approval, or while this call waited for the lock, refuses it.
    """
    _account(actor, 'pricing.review_pricecandidate')
    with write_conflict_boundary(ObservationConflict):
        locked = PriceObservation.objects.select_for_update(no_key=True).get(pk=observation.pk)
        recheck_actor(actor, REVIEW_PERMISSIONS, session_auth_hash=session_auth_hash)
        _require_latest_decision(locked, expected_decision)
        if locked.status != PriceObservation.STATUS_APPROVED:
            raise ObservationConflict('فقط نامزد تأییدشده قابل انتشار است؛ انتشار متوقف شد.')
        approver = (locked.decisions
                    .filter(action=PriceObservationDecision.APPROVE)
                    .order_by('-pk').first())
        if approver is None or approver.actor_id != actor.pk:
            raise PermissionDenied
        # A recorded or unreadable flag list counts as flagged whatever the marker says.
        if (locked.anomaly_flagged or locked.anomaly_reasons != []) and not _says_something(reason):
            raise ObservationConflict('تغییر آستانه‌ای علامت‌خورده برای انتشار به دلیل نیاز دارد.')
        _require_current_package(locked)
        locked.status = PriceObservation.STATUS_PUBLISHED
        locked.published_at = timezone.now()
        locked.save(update_fields=['status', 'published_at'])
        PriceObservationDecision.objects.create(
            observation=locked, actor=actor,
            action=PriceObservationDecision.PUBLISH, reason=(reason or '').strip(),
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
        PriceObservationDecision.objects.create(
            observation=locked, actor=actor,
            action=PriceObservationDecision.WITHDRAW, reason=reason.strip(),
        )
        return _adopt(observation, locked)
