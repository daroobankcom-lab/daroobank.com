"""In-app re-review notices. Recording is an operator command; nothing here sends a message."""
from datetime import timedelta

from django.db.models import F, OuterRef, Subquery
from django.db.models.functions import Coalesce
from django.utils import timezone

from .models import ClinicalPeriodicReview, ClinicalPublication, ClinicalReviewNotice
from .publications import (REVIEW_NOTICE_DAYS, bounded_publication_text, effective_review_state,
                           materialize_publication_text, valid_publication)

KIND_LABELS_FA = {
    ClinicalReviewNotice.DUE_SOON: 'سررسید بازنگری نزدیک است',
    ClinicalReviewNotice.OVERDUE: 'سررسید بازنگری گذشته است',
    ClinicalReviewNotice.EXPIRED: 'منقضی شده و از دید عموم خارج است',
}


def with_effective_due(queryset, *, publication_ref='pk', fallback='next_review_due_on'):
    """Annotate the due date from the newest reaffirmation, else the one set at publication."""
    reaffirmed = (ClinicalPeriodicReview.objects
                  .filter(publication_id=OuterRef(publication_ref), decision=ClinicalPeriodicReview.REAFFIRMED)
                  .order_by('-pk').values('next_review_due_on')[:1])
    return queryset.annotate(effective_due=Coalesce(Subquery(reaffirmed), F(fallback)))


def notice_kind(state, today):
    if state['expired']:
        return ClinicalReviewNotice.EXPIRED
    if state['overdue']:
        return ClinicalReviewNotice.OVERDUE
    return ClinicalReviewNotice.DUE_SOON if today >= state['due_on'] - timedelta(days=REVIEW_NOTICE_DAYS) else None


def record_review_notices(*, today=None):
    """Append the current stage of each due active publication once; safe to repeat."""
    today = today or timezone.localdate()
    active = with_effective_due(ClinicalPublication.objects.filter(withdrawal__isnull=True, superseded_by__isnull=True))
    counts = {'recorded': 0, 'already_recorded': 0, 'unverifiable': 0}
    due = active.filter(effective_due__lte=today + timedelta(days=REVIEW_NOTICE_DAYS)).select_related(
        'draft', 'approving_review__qualification').order_by('pk')
    for publication in bounded_publication_text(due).iterator(chunk_size=50):
        materialize_publication_text(publication)
        # The command runs with staff-side access, so it checks what the public pages cannot.
        state = (effective_review_state(publication, today=today, check_editorial_chain=True)
                 if valid_publication(publication, check_editorial_chain=True) else None)
        kind = None if state is None or state['corrupt'] else notice_kind(state, today)
        if kind is None:
            counts['unverifiable'] += 1
            continue
        _notice, created = ClinicalReviewNotice.objects.get_or_create(
            publication_id=publication.pk, kind=kind, due_on=state['due_on'])
        counts['recorded' if created else 'already_recorded'] += 1
    return counts


def open_notices():
    """Newest notice per publication that is still active and still has the due date it was raised for."""
    current = with_effective_due(
        ClinicalReviewNotice.objects.filter(publication__withdrawal__isnull=True,
                                            publication__superseded_by__isnull=True),
        publication_ref='publication_id', fallback='publication__next_review_due_on',
    ).filter(due_on=F('effective_due')).order_by('publication_id', '-pk').distinct('publication_id').values('pk')
    return (ClinicalReviewNotice.objects.filter(pk__in=current)
            .select_related('publication').defer('publication__statement', 'publication__search_text',
                                                 'publication__statements_snapshot', 'publication__citations_snapshot')
            .order_by('due_on', 'pk'))
