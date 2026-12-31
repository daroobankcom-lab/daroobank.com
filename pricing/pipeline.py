"""Controlled price-update pipeline: authorized staging to draft only.

This module is the only bridge from a staged candidate to a draft price
observation. It never publishes, never approves, never adds a medicine to
the catalog and never changes clinical or identity data: promotion requires
a preliminary review whose latest decision accepted the exact suggestion,
and the result is a draft that still needs submit, independent approval
and publication through :mod:`pricing.approvals`.

Retries are safe by construction. Importing the same authorized file again
creates no duplicate candidate (the importer's unique source revision), and
promoting an already-promoted candidate is refused instead of creating a
second observation. A failed or partial import leaves
previously staged candidates and every existing observation untouched,
because the importer validates the whole file before writing anything.
"""
from django.core.exceptions import PermissionDenied
from django.db.models import Exists, OuterRef, Subquery

from daroobank.actor_recheck import recheck_actor
from daroobank.candidate_content_bounds import bounded_candidates, materialize_candidate
from daroobank.write_conflict_boundary import write_conflict_boundary

from .approvals import ObservationConflict, create_draft
from .importer import stage_csv, suggest_product
from .models import PriceCandidate, PriceCandidateReview, PriceObservation
from .reviews import product_fingerprint


MAX_PK = 9_223_372_036_854_775_807


def run_authorized_price_import(*, path, source_name, source_url, staged_by,
                                rights_attested):
    """Stage one authorized CSV file; nothing is published or deleted.

    ``rights_attested`` must be exactly ``True`` and ``staged_by`` must be
    a permitted staff account, as in the web upload path. The whole file
    is validated before any row is written, so a file with one bad row
    stages nothing at all.
    """
    if rights_attested is not True:
        raise PermissionDenied
    return stage_csv(path, source_name, source_url, commit=True,
                     rights_attested=True, staged_by=staged_by)


def _latest_review_decision():
    return (PriceCandidateReview.objects.filter(candidate_id=OuterRef('pk'))
            .order_by('-pk').values('decision')[:1])


def promote_accepted_candidate(*, candidate_id, actor, session_auth_hash=None):
    """Create the one draft observation of an accepted candidate.

    A second promotion is refused, so a candidate never gets a second draft
    and the caller learns that one exists. Refuses a candidate whose latest
    preliminary review is anything other than ``accept_suggestion`` for the
    package as it stands now, a candidate without a stager or rights
    attestation, and any account that does not currently hold the permissions
    its route requires.
    """
    if type(candidate_id) is not int or not 1 <= candidate_id <= MAX_PK:
        raise ObservationConflict('شناسه نامزد قیمت معتبر نیست؛ ثبت متوقف شد.')
    if not actor or not actor.is_authenticated or not actor.is_active or not actor.is_staff:
        raise PermissionDenied
    with write_conflict_boundary(ObservationConflict):
        # The review service takes this same row lock, so the latest review read
        # below cannot be withdrawn before the draft is written, and a second
        # promotion waits here and is then refused.
        candidate = bounded_candidates(
            PriceCandidate.objects.select_for_update().filter(pk=candidate_id)).get()
        recheck_actor(actor, ('pricing.view_pricecandidate', 'pricing.add_pricecandidate'),
                      session_auth_hash=session_auth_hash)
        if PriceObservation.objects.filter(candidate_id=candidate_id).exists():
            raise ObservationConflict('این نامزد پیش‌تر به مشاهده تبدیل شده است؛ مشاهده تازه‌ای ساخته نشد.')
        materialize_candidate(candidate)
        if candidate.content_oversized:
            raise ObservationConflict('داده نامزد بیش از حد بررسی است؛ ثبت متوقف شد.')
        if not candidate.staged_by_id or not candidate.source_rights_attested:
            raise ObservationConflict('این رکورد فاقد ثبت‌کننده یا اظهار مجوز است؛ ثبت متوقف شد.')
        # The stored snapshot is not needed here, and an undecodable one must not raise.
        latest = (PriceCandidateReview.objects.filter(candidate_id=candidate_id)
                  .defer('review_snapshot').order_by('-pk').first())
        if latest is None or latest.decision != PriceCandidateReview.ACCEPT_SUGGESTION:
            raise ObservationConflict(
                'فقط نامزدی با آخرین بازبینی «پذیرش پیشنهاد» قابل تبدیل به پیش‌نویس است.')
        # The acceptance names one exact package description, not just a row number.
        product = suggest_product(candidate.source_fields, lock=True)[1]
        if (product is None or product.pk != latest.reviewed_product_id
                or product_fingerprint(product) != latest.product_identity_sha256):
            raise ObservationConflict(
                'مشخصات بسته‌بندی پس از بازبینی اولیه تغییر کرده است؛ بازبینی تازه لازم است.')
        return create_draft(candidate=candidate, author=actor,
                            session_auth_hash=session_auth_hash)


def pending_price_updates():
    """Draft and submitted observations awaiting a decision, newest first."""
    return (PriceObservation.objects
            .filter(status__in=[PriceObservation.STATUS_DRAFT,
                                PriceObservation.STATUS_SUBMITTED])
            .select_related('package', 'author')
            .order_by('-created_at', '-pk'))


def anomaly_approved_updates():
    """Approved but unpublished observations carrying an exception flag."""
    return (PriceObservation.objects
            .filter(status=PriceObservation.STATUS_APPROVED, anomaly_flagged=True)
            .select_related('package', 'author')
            .order_by('-verified_at', '-pk'))


def accepted_awaiting_draft():
    """Candidates accepted in preliminary review with no draft yet."""
    return (bounded_candidates(PriceCandidate.objects.annotate(
                latest_decision=Subquery(_latest_review_decision())))
            .filter(latest_decision=PriceCandidateReview.ACCEPT_SUGGESTION)
            .exclude(Exists(PriceObservation.objects.filter(candidate_id=OuterRef('pk'))))
            .order_by('-collected_at', '-pk'))


def rejected_matches():
    """Candidates whose latest preliminary review rejected the match."""
    return (bounded_candidates(PriceCandidate.objects.annotate(
                latest_decision=Subquery(_latest_review_decision())))
            .filter(latest_decision=PriceCandidateReview.REJECT)
            .order_by('-collected_at', '-pk'))


def unmatched_candidates():
    """Staged candidates with no exact match, for the exception queue."""
    return (bounded_candidates(PriceCandidate.objects.filter(
                match_status__in=[PriceCandidate.MATCH_AMBIGUOUS,
                                  PriceCandidate.MATCH_UNMATCHED]))
            .order_by('-collected_at', '-pk'))
