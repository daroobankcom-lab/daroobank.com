"""Triage of findings. Reviewing one records a decision and changes nothing else."""
from django.db.models import OuterRef, Q, Subquery

from daroobank.actor_recheck import recheck_actor
from daroobank.validation import valid_review_reason
from daroobank.write_conflict_boundary import write_conflict_boundary

from .models import SourceFinding, SourceFindingReview
from .registry import REVIEW, VIEW, digest, require_staff

CLOSED = (SourceFindingReview.FALSE_POSITIVE, SourceFindingReview.RESOLVE)


class FindingError(ValueError):
    """Submitted review data is not acceptable."""


class FindingConflict(ValueError):
    """The finding was reviewed meanwhile, or a concurrent writer won."""


def with_decisions(findings=None):
    latest = SourceFindingReview.objects.filter(finding_id=OuterRef('pk')).order_by('-pk').values('decision')[:1]
    findings = SourceFinding.objects.all() if findings is None else findings
    return findings.annotate(latest_decision=Subquery(latest))


def open_findings(findings=None):
    # A NULL decision is open; a bare NOT IN would drop it.
    return with_decisions(findings).filter(Q(latest_decision__isnull=True) | ~Q(latest_decision__in=CLOSED))


def review_finding(*, actor, finding_id, decision, reason, expected_review, expected_hash, session_auth_hash=None):
    require_staff(actor, VIEW, REVIEW)
    if decision not in dict(SourceFindingReview.DECISIONS) or not valid_review_reason(reason):
        raise FindingError('تصمیم یا دلیل معتبر نیست.')
    with write_conflict_boundary(FindingConflict):
        recheck_actor(actor, (VIEW, REVIEW), session_auth_hash=session_auth_hash, lock=True)
        finding = SourceFinding.objects.select_for_update().get(pk=finding_id)
        latest = finding.reviews.order_by('-pk').values_list('pk', flat=True).first() or 0
        if latest != expected_review or finding.evidence_sha256 != expected_hash:
            raise FindingConflict('این یافته پس از باز شدن صفحه بازبینی شده است؛ صفحه را تازه کنید.')
        if digest(finding.evidence) != finding.evidence_sha256:
            raise FindingError('شواهد این یافته با اثر انگشت آن سازگار نیست؛ بازبینی متوقف شد.')
        return SourceFindingReview.objects.create(finding=finding, reviewer=actor, decision=decision,
                                                  reason=reason.strip(), evidence_sha256=finding.evidence_sha256)
