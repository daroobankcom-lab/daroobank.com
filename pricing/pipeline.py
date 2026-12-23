"""Controlled price-update pipeline: authorized staging to draft only.

This module is the only bridge from a staged candidate to a draft price
observation. It never publishes, never approves, never adds a medicine to
the catalog and never changes clinical or identity data: promotion requires
a preliminary review whose latest decision accepted the exact suggestion,
and the result is a draft that still needs submit, independent approval
and publication through :mod:`pricing.approvals`.

Retries are safe by construction. Importing the same authorized file again
creates no duplicate candidate (the importer's unique source revision), and
promoting an already-promoted candidate returns the existing observation
instead of creating a second one. A failed or partial import leaves
previously staged candidates and every existing observation untouched,
because the importer validates the whole file before writing anything.
"""
from django.core.exceptions import PermissionDenied
from django.db.models import Exists, OuterRef, Subquery

from daroobank.actor_recheck import recheck_actor
from daroobank.candidate_content_bounds import bounded_candidates, materialize_candidate

from .approvals import ObservationConflict, create_draft
from .importer import stage_csv
from .models import PriceCandidate, PriceCandidateReview, PriceObservation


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


def _observation_for_candidate(candidate_id):
    return (PriceObservation.objects.filter(candidate_id=candidate_id)
            .order_by('-pk').first())


def promote_accepted_candidate(*, candidate_id, actor, session_auth_hash=None):
    """Create (or return) the draft observation for an accepted candidate.

    Idempotent: promoting twice returns the same observation. Refuses a
    candidate whose latest preliminary review is anything other than
    ``accept_suggestion``, a candidate without a stager or rights
    attestation, and any promotion by a revoked account when a session
    hash is supplied.
    """
    if type(candidate_id) is not int or not 1 <= candidate_id <= MAX_PK:
        raise ObservationConflict('شناسه نامزد قیمت معتبر نیست؛ ثبت متوقف شد.')
    if not actor or not actor.is_authenticated or not actor.is_active or not actor.is_staff:
        raise PermissionDenied
    if session_auth_hash is not None:
        recheck_actor(actor, (), session_auth_hash=session_auth_hash)
    existing = _observation_for_candidate(candidate_id)
    if existing is not None:
        return existing
    candidate = bounded_candidates(PriceCandidate.objects.filter(pk=candidate_id)).get()
    materialize_candidate(candidate)
    if candidate.content_oversized:
        raise ObservationConflict('داده نامزد بیش از حد بررسی است؛ ثبت متوقف شد.')
    if not candidate.staged_by_id or not candidate.source_rights_attested:
        raise ObservationConflict('این رکورد فاقد ثبت‌کننده یا اظهار مجوز است؛ ثبت متوقف شد.')
    latest = (PriceCandidateReview.objects.filter(candidate_id=candidate_id)
              .order_by('-pk').first())
    if latest is None or latest.decision != PriceCandidateReview.ACCEPT_SUGGESTION:
        raise ObservationConflict(
            'فقط نامزدی با آخرین بازبینی «پذیرش پیشنهاد» قابل تبدیل به پیش‌نویس است.')
    try:
        return create_draft(candidate=candidate, author=actor,
                           session_auth_hash=session_auth_hash)
    except ObservationConflict:
        # A concurrent promotion may have won the candidate lock; a safe
        # retry returns its observation instead of failing the caller.
        existing = _observation_for_candidate(candidate_id)
        if existing is not None:
            return existing
        raise


def pending_price_updates():
    """Draft and submitted observations awaiting a decision, newest first."""
    return (PriceObservation.objects
            .filter(status__in=[PriceObservation.STATUS_DRAFT,
                                PriceObservation.STATUS_SUBMITTED])
            .select_related('package', 'candidate', 'author')
            .order_by('-created_at', '-pk'))


def anomaly_approved_updates():
    """Approved but unpublished observations carrying an exception flag."""
    return (PriceObservation.objects
            .filter(status=PriceObservation.STATUS_APPROVED, anomaly_flagged=True)
            .select_related('package', 'candidate', 'author')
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
