"""Staff editorial triage, clinical review, publication lifecycle, and periodic re-review."""
from datetime import timedelta

from django.contrib.auth import HASH_SESSION_KEY
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import OuterRef, Subquery
from django.http import Http404, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from catalog.normalization import normalize_search
from daroobank.account_checks import current_account_exists, current_account_ids, current_accounts
from daroobank.scan_input import parse_scan_after
from daroobank.scan_responses import invalid_scan_response
from daroobank.review_history import recent_reviews_with_reviewers
from sources.services import related_claims
from .draft_reads import bounded_draft_text, draft_text_uninspected, materialize_draft_text
from .evidence import ASSERTION_FIELDS, add_reference, evidence_state, reviewed_evidence
from .forms import DraftForm, PeriodicReviewForm, PublishForm, ReferenceForm, RevisionForm, ReviewForm, WithdrawForm
from .inspection import CATEGORIES, MAX_PK, inspect_drafts
from .lineage import InvalidLineageCursor, LineageNotFound, inspect_lineage
from .models import (ClinicalCitationCheck, ClinicalDraft, ClinicalDraftReview, ClinicalPeriodicReview,
                     ClinicalPublication, ClinicalPublicationWithdrawal)
from .notices import with_effective_due
from .publications import (CHANGE_KIND_LABELS_FA, INTERACTION_LABELS_FA, RELATION_LABELS_FA,
                           REVIEW_EXPIRY_GRACE_DAYS, REVIEW_NOTICE_DAYS, source_outcomes,
                           bounded_publication_text, effective_review_state, load_periodic_reviews,
                           materialize_publication_text, publish_draft, recent_periodic_reviews,
                           record_periodic_review, shown_to_public,
                           valid_periodic_review, valid_publication, valid_withdrawal,
                           withdraw_publication)
from .qualifications import PROFESSION_LABELS_FA, current_qualification
from .review_inspection import CATEGORIES as REVIEW_CATEGORIES, ReviewInspectionNotFound, classify_review, inspect_reviews
from .services import (ADD, FIELDS, PUBLISH, REVIEW, VIEW, DraftConflict, DraftError, create_draft, draft_data,
                       require_staff, review_draft, valid_draft)
from .statements import (checker_ids, checker_problem, contributor_ids, grouped_sections, lineage_contributor_ids,
                         publication_problem)


def form_data(form):
    """FIELDS excludes the interaction status for hash compatibility; leaving it out would drop the choice."""
    return {key: form.cleaned_data[key] for key in (*FIELDS, 'interaction_status')}


def get_draft(pk):
    if not 1 <= pk <= 9_223_372_036_854_775_807:
        raise Http404('Draft not found')
    draft = get_object_or_404(bounded_draft_text(ClinicalDraft.objects.select_related('parent')), pk=pk)
    materialize_draft_text(draft)
    return draft


def get_publication(pk):
    if not 1 <= pk <= MAX_PK:
        raise Http404('Publication not found')
    publication = get_object_or_404(
        bounded_publication_text(
            ClinicalPublication.objects.select_related(
                'draft', 'approving_review', 'supersedes', 'superseded_by', 'withdrawal',
            )
        ),
        pk=pk,
    )
    materialize_publication_text(publication)
    return publication


@login_required(login_url='staff_login')
@require_safe
def drafts(request):
    require_staff(request.user, VIEW)
    status, audience = request.GET.get('status', ''), request.GET.get('audience', '')
    if (status not in ('', 'pending', 'approve', 'further_review', 'reject', 'defer')
            or audience not in ('', 'patient', 'professional')):
        return HttpResponseBadRequest('Invalid filter.')
    latest = ClinicalDraftReview.objects.filter(draft_id=OuterRef('pk')).order_by('-pk').values('decision')[:1]
    rows = ClinicalDraft.objects.select_related('parent').annotate(latest_decision=Subquery(latest)).order_by('-pk')
    if status == 'pending': rows = rows.filter(latest_decision__isnull=True)
    elif status: rows = rows.filter(latest_decision=status)
    if audience: rows = rows.filter(audience=audience)
    page = Paginator(bounded_draft_text(rows), 20).get_page(request.GET.get('page', 1))
    authors = current_account_ids([item.author_id for item in page.object_list], using=rows.db)
    for item in page.object_list:
        materialize_draft_text(item)
        item.text_uninspected = draft_text_uninspected(item)
        item.is_valid = not item.text_uninspected and item.author_id in authors and valid_draft(item)
        item.interaction_label = INTERACTION_LABELS_FA.get(item.interaction_status, 'نامشخص')
    return render(request, 'staff/clinical_drafts.html', {
        'page_title': 'پیش‌نویس‌های علمی | داروبانک', 'description': 'صف داخلی گزاره‌های علمی.',
        'noindex': True, 'private_staff': True, 'page': page, 'status': status, 'audience': audience,
        'can_add': request.user.has_perm(ADD), 'can_products': request.user.has_perm('catalog.view_productcandidate'),
        'can_prices': request.user.has_perm('pricing.view_pricecandidate'), 'can_sources': request.user.has_perm('sources.view_sourceclaim'),
    })


@login_required(login_url='staff_login')
@require_safe
def inspection(request):
    require_staff(request.user, VIEW)
    category = request.GET.get('category', '')
    try:
        after = parse_scan_after(request.GET.get('after', '0'), maximum=MAX_PK)
    except ValueError:
        return invalid_scan_response(request, restart_route='staff_clinical_inspection')
    if category not in ('', *CATEGORIES):
        return invalid_scan_response(request, restart_route='staff_clinical_inspection')
    report = inspect_drafts(after=after, category=category)
    return render(request, 'staff/clinical_inspection.html', {
        'page_title': 'بازرسی فنی پیش‌نویس‌ها | داروبانک',
        'description': 'بازرسی محدود پیش‌نویس‌های ساختگی.',
        'noindex': True, 'private_staff': True, 'report': report,
    })


@login_required(login_url='staff_login')
@require_http_methods(['GET', 'POST'])
def create(request):
    require_staff(request.user, VIEW, ADD)
    form = DraftForm(request.POST if request.method == 'POST' else None)
    status = 200
    if request.method == 'POST' and form.is_valid():
        try:
            draft = create_draft(actor=request.user, data=form_data(form),
                                 session_auth_hash=request.session.get(HASH_SESSION_KEY))
            return redirect('staff_clinical_detail', pk=draft.pk)
        except DraftError as exc:
            form.add_error(None, str(exc))
        except DraftConflict as exc:
            form.add_error(None, str(exc)); status = 409
    return render(request, 'staff/clinical_form.html', {
        'page_title': 'ثبت پیش‌نویس | داروبانک', 'description': 'ثبت پیش‌نویس ساختگی.',
        'noindex': True, 'private_staff': True, 'form': form, 'parent': None,
    }, status=status)


@login_required(login_url='staff_login')
@require_http_methods(['GET', 'POST'])
def revise(request, pk):
    require_staff(request.user, VIEW, ADD)
    parent = get_draft(pk)
    if not valid_draft(parent) or not current_account_exists(parent.author_id, using=parent._state.db):
        return detail_response(request, parent, status=409)
    initial = {**draft_data(parent), 'expected_parent_hash': parent.payload_sha256}
    evidence = evidence_state(parent)
    if evidence['status'] != 'available':
        return detail_response(request, parent, status=409)
    form = RevisionForm(request.POST if request.method == 'POST' else None, initial=initial,
                        statements=evidence['statement_items'])
    status = 200
    if request.method == 'POST' and form.is_valid():
        try:
            draft = create_draft(actor=request.user, data=form_data(form),
                parent_id=parent.pk, expected_parent_hash=form.cleaned_data['expected_parent_hash'],
                change_reason=form.cleaned_data['change_reason'],
                carry_statement_ids=form.cleaned_data['carry_statement_ids'],
                session_auth_hash=request.session.get(HASH_SESSION_KEY))
            return redirect('staff_clinical_detail', pk=draft.pk)
        except DraftError as exc:
            form.add_error(None, str(exc))
        except DraftConflict as exc:
            form.add_error(None, str(exc)); status = 409
    return render(request, 'staff/clinical_form.html', {
        'page_title': 'اصلاح پیش‌نویس | داروبانک', 'description': 'نسخه جدید از پیش‌نویس.',
        'noindex': True, 'private_staff': True, 'form': form, 'parent': parent,
    }, status=status)


def detail_response(request, draft, *, form=None, publish_form=None, status=200):
    draft.display_author = current_accounts([draft.author_id], using=draft._state.db).get(draft.author_id)
    valid = draft.display_author is not None and valid_draft(draft)
    reviews = recent_reviews_with_reviewers(draft.reviews.all())
    evidence = evidence_state(draft) if valid else {'status': 'invalid'}
    contributor = evidence['status'] == 'available' and request.user.pk in evidence['contributor_ids']
    can_review = (valid and evidence['status'] == 'available' and request.user.has_perm(REVIEW)
                  and draft.author_id != request.user.pk and not contributor)
    if can_review and form is None:
        form = ReviewForm(initial={'expected_review': reviews[0].pk if reviews else 0, 'expected_hash': draft.payload_sha256,
                                   'expected_evidence_hash': evidence['fingerprint']})
    for review in reviews:
        if review.content_oversized:
            review.technical_status, review.draft_comparison = 'oversized', 'unknown'
        elif review.display_reviewer is None:
            review.technical_status, review.draft_comparison = 'missing_reviewer', 'unknown'
        elif valid:
            review.technical_status, review.draft_comparison = classify_review(review, draft, True)
        else:
            review.technical_status, review.draft_comparison = 'unavailable', 'unknown'
        # Expose historical assertions only after the complete supported record
        # and reviewer/contributor separation pass the bounded technical check.
        review.evidence_history = {'status': 'unavailable'}
        if review.technical_status == 'consistent':
            review.evidence_history = reviewed_evidence(review)
            if evidence['status'] != 'available':
                review.evidence_status = 'unknown'
            elif review.evidence_history['fingerprint'] == evidence['fingerprint']:
                review.evidence_status = 'same'
            else:
                review.evidence_status = 'different'
        elif review.technical_status == 'legacy':
            review.evidence_status = 'legacy'
        elif review.technical_status == 'invalid_evidence':
            review.evidence_status = 'invalid'
        else:
            review.evidence_status = 'unknown'

    existing_publication = ClinicalPublication.objects.filter(draft_id=draft.pk).first()
    latest_review = reviews[0] if reviews else None
    statement_problem = ((publication_problem(evidence['statement_entries'], draft.interaction_status)
                          or checker_problem(evidence['statement_entries']))
                         if evidence['status'] == 'available' else None)
    reviewer_qualified = (latest_review is not None and getattr(latest_review, 'qualification_id', None) is not None
                          and current_qualification(latest_review.reviewer_id) is not None)
    has_support_assertion = (evidence['status'] == 'available'
                             and any(item.relation == 'supports' for item in evidence['items']))
    approved_for_publish = (
        valid and evidence['status'] == 'available' and latest_review is not None
        and latest_review.decision == ClinicalDraftReview.APPROVE
        and latest_review.technical_status == 'consistent'
        and latest_review.draft_comparison == 'same'
        and latest_review.evidence_status == 'same'
        and reviewer_qualified and statement_problem is None
        and not (draft.interaction_status == ClinicalDraft.INTERACTION_VERIFIED_NONE and not has_support_assertion)
    )
    can_publish = (
        approved_for_publish and existing_publication is None
        and request.user.has_perm(PUBLISH)
        and draft.author_id != request.user.pk
        and not contributor
        and latest_review.reviewer_id != request.user.pk
        and request.user.pk not in checker_ids(evidence['statement_entries'])
    )
    active_prior = None
    if valid:
        subject_norm = normalize_search(draft.subject)
        if subject_norm:
            active_prior = ClinicalPublication.objects.filter(
                subject_normalized=subject_norm,
                audience=draft.audience,
                withdrawal__isnull=True,
                superseded_by__isnull=True,
            ).order_by('-pk').only('pk', 'version_number').first()
    if can_publish and publish_form is None:
        publish_form = PublishForm(initial={
            'expected_draft_hash': draft.payload_sha256,
            'expected_evidence_hash': evidence['fingerprint'],
            'expected_review_id': latest_review.pk,
            'expected_supersedes_id': active_prior.pk if active_prior else 0,
        })
    error_form = publish_form if (publish_form and publish_form.errors) else form

    children = list(bounded_draft_text(draft.revisions.select_related('parent').order_by('-pk'))[:11]) if valid else []
    visible_children = children[:10]
    for child in visible_children:
        materialize_draft_text(child)
        child.text_uninspected = draft_text_uninspected(child)
        child.is_valid = not child.text_uninspected and valid_draft(child)
    valid_children = [child for child in visible_children if child.is_valid]
    child_authors = current_account_ids([child.author_id for child in valid_children], using=draft._state.db) if valid_children else set()
    for child in visible_children:
        child.preview_status = ('oversized' if child.text_uninspected else 'invalid' if not child.is_valid
                                else 'author_missing' if child.author_id not in child_authors else 'available')
    return render(request, 'staff/clinical_detail.html', {
        'page_title': 'پیش‌نویس علمی | داروبانک', 'description': 'جزئیات داخلی پیش‌نویس.',
        'noindex': True, 'private_staff': True, 'draft': draft, 'valid': valid, 'reviews': reviews,
        'text_uninspected': draft_text_uninspected(draft),
        'interaction_label': INTERACTION_LABELS_FA.get(draft.interaction_status, 'نامشخص'),
        'review_form': form, 'publish_form': publish_form, 'error_form': error_form,
        'can_review': can_review, 'can_publish': can_publish,
        'approved_for_publish': approved_for_publish,
        'existing_publication': existing_publication,
        'active_prior': active_prior,
        'latest_review': latest_review,
        'has_support_assertion': has_support_assertion,
        'can_add': valid and request.user.has_perm(ADD),
        'statement_problem': statement_problem,
        'reviewer_unqualified': can_review and current_qualification(request.user.pk) is None,
        'evidence': evidence, 'reviewer_is_contributor': contributor,
        'children': children[:10], 'children_limited': len(children) > 10,
        'source_claims': related_claims(request.user, draft.reference_url) if valid else None,
    }, status=status)


@login_required(login_url='staff_login')
@require_safe
def detail(request, pk):
    require_staff(request.user, VIEW)
    return detail_response(request, get_draft(pk))


@login_required(login_url='staff_login')
@require_safe
def lineage(request, pk):
    try:
        report = inspect_lineage(actor=request.user, anchor_id=pk, cursor=request.GET.get('cursor', ''))
    except LineageNotFound:
        raise Http404('Draft not found')
    except InvalidLineageCursor:
        return render(request, 'staff/clinical_lineage_error.html', {
            'page_title': 'ادامه بازرسی نامعتبر | داروبانک', 'description': 'درخواست بازرسی معتبر نیست.',
            'noindex': True, 'private_staff': True, 'anchor_id': pk,
        }, status=400)
    return render(request, 'staff/clinical_lineage.html', {
        'page_title': 'بازرسی نسخه‌های پیشین | داروبانک', 'description': 'مسیر نسخه‌های پیشین ساختگی.',
        'noindex': True, 'private_staff': True, 'report': report,
    })


@login_required(login_url='staff_login')
@require_safe
def review_inspection(request, pk):
    require_staff(request.user, VIEW)
    category = request.GET.get('category', '')
    try:
        after = parse_scan_after(request.GET.get('after', '0'), maximum=MAX_PK)
    except ValueError:
        after = None
    if after is None or category not in ('', *REVIEW_CATEGORIES):
        # Only render a restart link after confirming the anchor exists and is accessible.
        if not 1 <= pk <= MAX_PK or not ClinicalDraft.objects.filter(pk=pk).exists():
            raise Http404('Draft not found')
        return render(request, 'staff/clinical_review_inspection_error.html', {
            'page_title': 'ورودی بازرسی نامعتبر | داروبانک', 'description': 'ورودی نامعتبر.',
            'noindex': True, 'private_staff': True, 'draft_id': pk,
        }, status=400)
    try:
        report = inspect_reviews(actor=request.user, draft_id=pk, after=after, category=category)
    except ReviewInspectionNotFound:
        raise Http404('Draft not found')
    return render(request, 'staff/clinical_review_inspection.html', {
        'page_title': 'بازرسی بازبینی‌های پیش‌نویس | داروبانک', 'description': 'بازرسی محدود بازبینی‌های ساختگی.',
        'noindex': True, 'private_staff': True, 'report': report,
    })


@login_required(login_url='staff_login')
@require_POST
def review(request, pk):
    require_staff(request.user, VIEW, REVIEW)
    draft = get_draft(pk)
    form = ReviewForm(request.POST)
    if not form.is_valid():
        return detail_response(request, draft, form=form, status=400)
    try:
        review_draft(actor=request.user, draft_id=pk, session_auth_hash=request.session.get(HASH_SESSION_KEY),
                     **form.cleaned_data)
    except DraftConflict as exc:
        form.add_error(None, str(exc))
        draft = get_draft(pk)
        return detail_response(request, draft, form=form, status=409)
    except ClinicalDraft.DoesNotExist:
        return HttpResponseBadRequest('Draft no longer exists.')
    return redirect('staff_clinical_detail', pk=pk)


@login_required(login_url='staff_login')
@require_http_methods(['GET', 'POST'])
def reference_create(request, pk):
    require_staff(request.user, VIEW, ADD)
    draft = get_draft(pk)
    if not valid_draft(draft) or not current_account_exists(draft.author_id, using=draft._state.db):
        return detail_response(request, draft, status=409)
    state = evidence_state(draft)
    if state['status'] != 'available':
        return detail_response(request, draft, status=409)
    form = ReferenceForm(request.POST if request.method == 'POST' else None, initial={'expected_draft_hash': draft.payload_sha256,
                                                        'expected_evidence_hash': state['fingerprint']})
    status = 200
    if request.method == 'POST' and form.is_valid():
        try:
            add_reference(actor=request.user, draft_id=draft.pk,
                data={key: form.cleaned_data[key] for key in ASSERTION_FIELDS},
                expected_draft_hash=form.cleaned_data['expected_draft_hash'],
                expected_evidence_hash=form.cleaned_data['expected_evidence_hash'],
                session_auth_hash=request.session.get(HASH_SESSION_KEY))
            return redirect('staff_clinical_detail', pk=draft.pk)
        except DraftError as exc:
            form.add_error(None, str(exc))
        except DraftConflict as exc:
            form.add_error(None, str(exc)); status = 409
    return render(request, 'staff/clinical_reference_form.html', {
        'page_title': 'ارجاع تکمیلی | داروبانک', 'description': 'ثبت ارجاع ساختگی برای نسخه داخلی.',
        'noindex': True, 'private_staff': True, 'form': form, 'draft': draft,
    }, status=status)


@login_required(login_url='staff_login')
@require_POST
def publish(request, pk):
    require_staff(request.user, VIEW, PUBLISH)
    draft = get_draft(pk)
    form = PublishForm(request.POST)
    if not form.is_valid():
        return detail_response(request, draft, publish_form=form, status=400)
    try:
        publication = publish_draft(
            actor=request.user,
            draft_id=pk,
            expected_draft_hash=form.cleaned_data['expected_draft_hash'],
            expected_evidence_hash=form.cleaned_data['expected_evidence_hash'],
            expected_review_id=form.cleaned_data['expected_review_id'],
            expected_supersedes_id=form.cleaned_data['expected_supersedes_id'],
            scope_notice=form.cleaned_data['scope_notice'],
            change_kind=form.cleaned_data['change_kind'],
            change_note=form.cleaned_data['change_note'],
            next_review_due_on=form.cleaned_data['next_review_due_on'],
            session_auth_hash=request.session.get(HASH_SESSION_KEY),
        )
    except DraftError as exc:
        form.add_error(None, str(exc))
        return detail_response(request, get_draft(pk), publish_form=form, status=400)
    except DraftConflict as exc:
        form.add_error(None, str(exc))
        return detail_response(request, get_draft(pk), publish_form=form, status=409)
    return redirect('staff_clinical_publication_detail', pk=publication.pk)


@login_required(login_url='staff_login')
@require_safe
def publications(request):
    require_staff(request.user, VIEW)
    status = request.GET.get('status', '')
    audience = request.GET.get('audience', '')
    if (status not in ('', 'active', 'due', 'overdue', 'expired', 'withdrawn', 'superseded')
            or audience not in ('', 'patient', 'professional')):
        return HttpResponseBadRequest('Invalid filter.')
    today = timezone.localdate()
    rows = with_effective_due(bounded_publication_text(
        ClinicalPublication.objects.select_related('draft', 'approving_review__qualification', 'withdrawal',
                                                   'superseded_by')
    )).order_by('-pk')
    if status == 'active':
        rows = rows.filter(withdrawal__isnull=True, superseded_by__isnull=True)
    elif status == 'due':
        rows = rows.filter(
            withdrawal__isnull=True,
            superseded_by__isnull=True,
            effective_due__lte=today + timedelta(days=REVIEW_NOTICE_DAYS),
        )
    elif status == 'overdue':
        rows = rows.filter(withdrawal__isnull=True, superseded_by__isnull=True, effective_due__lt=today)
    elif status == 'expired':
        rows = rows.filter(withdrawal__isnull=True, superseded_by__isnull=True,
                           effective_due__lt=today - timedelta(days=REVIEW_EXPIRY_GRACE_DAYS))
    elif status == 'withdrawn':
        rows = rows.filter(withdrawal__isnull=False)
    elif status == 'superseded':
        rows = rows.filter(superseded_by__isnull=False)
    if audience:
        rows = rows.filter(audience=audience)

    page = Paginator(rows, 20).get_page(request.GET.get('page', 1))
    ids = [item.pk for item in page.object_list]
    periodic_by_pub = {}
    if ids:
        for rev in (ClinicalPeriodicReview.objects.filter(publication_id__in=ids).select_related('qualification')
                    .order_by('publication_id', '-pk')):
            periodic_by_pub.setdefault(rev.publication_id, []).append(rev)
    for item in page.object_list:
        materialize_publication_text(item)
        item.is_valid = valid_publication(item, check_editorial_chain=True)
        reviews = recent_periodic_reviews(periodic_by_pub.get(item.pk, ()))
        item.review_state = effective_review_state(item, periodic_reviews=reviews, today=today,
                                                   check_editorial_chain=True)
        item.interaction_label = INTERACTION_LABELS_FA.get(item.interaction_status, 'نامشخص')
        item.is_withdrawn = hasattr(item, 'withdrawal')
        item.is_superseded = hasattr(item, 'superseded_by')
        item.is_active = not item.is_withdrawn and not item.is_superseded
        item.is_public = item.is_active and shown_to_public(item, reviews, today=today)
    return render(request, 'staff/clinical_publications.html', {
        'page_title': 'محتوای علمی منتشرشده | داروبانک',
        'description': 'فهرست داخلی نسخه‌های منتشرشده و وضعیت بازنگری دوره‌ای.',
        'noindex': True,
        'private_staff': True,
        'page': page,
        'status': status,
        'audience': audience,
        'today': today,
    })


def publication_detail_response(request, publication, *, rereview_form=None, withdraw_form=None, status=200):
    valid = valid_publication(publication, check_editorial_chain=True)
    periodic_reviews = load_periodic_reviews(publication.periodic_reviews.select_related('qualification'))
    review_state = effective_review_state(publication, periodic_reviews=periodic_reviews, check_editorial_chain=True)
    withdrawal = getattr(publication, 'withdrawal', None)
    superseded_by = getattr(publication, 'superseded_by', None)
    is_active = withdrawal is None and superseded_by is None
    user_ids = [publication.published_by_id, publication.draft.author_id, publication.approving_review.reviewer_id]
    user_ids.extend(rev.reviewer_id for rev in periodic_reviews)
    if withdrawal is not None:
        user_ids.append(withdrawal.withdrawn_by_id)
    accounts = current_accounts(user_ids, using=publication._state.db)
    publication.display_publisher = accounts.get(publication.published_by_id)
    publication.display_author = accounts.get(publication.draft.author_id)
    publication.display_reviewer = accounts.get(publication.approving_review.reviewer_id)
    for rev in periodic_reviews:
        rev.display_reviewer = accounts.get(rev.reviewer_id)
        rev.is_valid = valid_periodic_review(rev, publication, check_editorial_chain=True)
    if withdrawal is not None:
        withdrawal.display_actor = accounts.get(withdrawal.withdrawn_by_id)
        withdrawal.is_valid = valid_withdrawal(withdrawal)

    is_contributor = (publication.draft.additional_references.filter(recorded_by_id=request.user.pk).exists()
                      or (valid and request.user.pk in contributor_ids(publication.statements_snapshot)))
    can_rereview = (
        valid and is_active and request.user.has_perm(REVIEW)
        and request.user.pk != publication.published_by_id
        and request.user.pk != publication.draft.author_id
        and not is_contributor
    )
    if can_rereview and publication.statements_snapshot:
        # Same rule as the service: writers of an earlier version may not reaffirm this one.
        earlier = lineage_contributor_ids(publication.draft)
        can_rereview = earlier is not None and request.user.pk not in earlier
    can_withdraw = is_active and request.user.has_perm(PUBLISH)
    if can_rereview and rereview_form is None:
        rereview_form = PeriodicReviewForm(initial={
            'expected_publication_hash': publication.publication_sha256,
            'expected_periodic_review_id': periodic_reviews[0].pk if periodic_reviews else 0,
        })
    if can_withdraw and withdraw_form is None:
        withdraw_form = WithdrawForm(initial={'expected_publication_hash': publication.publication_sha256})
    error_form = (rereview_form if (rereview_form and rereview_form.errors)
                  else withdraw_form if (withdraw_form and withdraw_form.errors) else None)
    citations = [
        {**entry['reference'], 'relation_label': RELATION_LABELS_FA.get(entry['reference']['relation'], 'رابطه نامشخص')}
        for entry in (publication.citations_snapshot if valid else ())
    ]
    outcomes = source_outcomes(publication) if valid and is_active else set()
    return render(request, 'staff/clinical_publication_detail.html', {
        'page_title': f'نسخه منتشرشده {publication.pk} | داروبانک',
        'description': 'جزئیات نسخه منتشرشده و بازنگری دوره‌ای.',
        'noindex': True,
        'private_staff': True,
        'publication': publication,
        'valid': valid,
        'text_uninspected': getattr(publication, 'bounded_text_oversized', False),
        'is_active': is_active,
        'is_public': is_active and shown_to_public(publication, periodic_reviews),
        'withdrawal': withdrawal,
        'superseded_by': superseded_by,
        'review_state': review_state,
        'periodic_reviews': periodic_reviews,
        'citations': citations,
        'sections': grouped_sections(publication.statements_snapshot) if valid and publication.statements_snapshot else [],
        'source_mismatch': outcomes is None or ClinicalCitationCheck.MISMATCH in outcomes,
        'source_inaccessible': outcomes is not None and ClinicalCitationCheck.INACCESSIBLE in outcomes,
        'change_label': CHANGE_KIND_LABELS_FA.get(publication.change_kind, ''),
        'profession_label': PROFESSION_LABELS_FA.get(publication.reviewer_profession, ''),
        'reviewer_unqualified': can_rereview and current_qualification(request.user.pk) is None,
        'interaction_label': INTERACTION_LABELS_FA.get(publication.interaction_status, 'نامشخص'),
        'can_rereview': can_rereview,
        'can_withdraw': can_withdraw,
        'rereview_form': rereview_form,
        'withdraw_form': withdraw_form,
        'error_form': error_form,
    }, status=status)


@login_required(login_url='staff_login')
@require_safe
def publication_detail(request, pk):
    require_staff(request.user, VIEW)
    return publication_detail_response(request, get_publication(pk))


@login_required(login_url='staff_login')
@require_POST
def rereview(request, pk):
    require_staff(request.user, VIEW, REVIEW)
    publication = get_publication(pk)
    form = PeriodicReviewForm(request.POST)
    if not form.is_valid():
        return publication_detail_response(request, publication, rereview_form=form, status=400)
    try:
        record_periodic_review(
            actor=request.user,
            publication_id=pk,
            expected_publication_hash=form.cleaned_data['expected_publication_hash'],
            expected_periodic_review_id=form.cleaned_data['expected_periodic_review_id'],
            decision=form.cleaned_data['decision'],
            reason=form.cleaned_data['reason'],
            next_review_due_on=form.cleaned_data['next_review_due_on'],
            session_auth_hash=request.session.get(HASH_SESSION_KEY),
        )
    except DraftError as exc:
        form.add_error(None, str(exc))
        return publication_detail_response(request, get_publication(pk), rereview_form=form, status=400)
    except DraftConflict as exc:
        form.add_error(None, str(exc))
        return publication_detail_response(request, get_publication(pk), rereview_form=form, status=409)
    return redirect('staff_clinical_publication_detail', pk=pk)


@login_required(login_url='staff_login')
@require_POST
def withdraw(request, pk):
    require_staff(request.user, VIEW, PUBLISH)
    publication = get_publication(pk)
    form = WithdrawForm(request.POST)
    if not form.is_valid():
        return publication_detail_response(request, publication, withdraw_form=form, status=400)
    try:
        withdraw_publication(
            actor=request.user,
            publication_id=pk,
            expected_publication_hash=form.cleaned_data['expected_publication_hash'],
            reason=form.cleaned_data['reason'],
            session_auth_hash=request.session.get(HASH_SESSION_KEY),
        )
    except DraftError as exc:
        form.add_error(None, str(exc))
        return publication_detail_response(request, get_publication(pk), withdraw_form=form, status=400)
    except DraftConflict as exc:
        form.add_error(None, str(exc))
        return publication_detail_response(request, get_publication(pk), withdraw_form=form, status=409)
    return redirect('staff_clinical_publication_detail', pk=pk)

