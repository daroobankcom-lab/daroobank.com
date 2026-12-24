"""Staff pages for typed statements, source checks, reviewer qualifications and re-review notices."""
from django.contrib.auth import HASH_SESSION_KEY, get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Exists, OuterRef, Q
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_safe

from daroobank.account_checks import current_account_exists, current_accounts

from .evidence import ASSERTION_FIELDS, evidence_state
from .governance_forms import CitationCheckForm, CitationForm, QualificationForm, StatementForm
from .models import ClinicalReviewerQualification, ClinicalReviewNotice, ClinicalStatement, ClinicalStatementCitation
from .notices import KIND_LABELS_FA, open_notices
from .publications import RELATION_LABELS_FA, REVIEW_EXPIRY_GRACE_DAYS
from .qualifications import MANAGE, PROFESSION_LABELS_FA, current_qualification, is_current, record_qualification
from .services import ADD, MAX_PK, REVIEW, VIEW, DraftConflict, DraftError, require_staff, valid_draft
from .staff_views import detail_response, get_draft
from .statements import STATEMENT_FIELDS, add_citation, add_statement, record_citation_check

QUALIFICATION_HISTORY_LIMIT = 25


def _available_evidence(draft):
    if not valid_draft(draft) or not current_account_exists(draft.author_id, using=draft._state.db):
        return None
    state = evidence_state(draft)
    return state if state['status'] == 'available' else None


def _bounded_pk(pk):
    if not 1 <= pk <= MAX_PK:
        raise Http404('Not found')
    return pk


def _submit(request, form, write):
    """Run one service call; return (saved, status) with service errors on the form."""
    if request.method != 'POST':
        return False, 200
    if not form.is_valid():
        return False, 200
    try:
        write()
        return True, 302
    except DraftError as exc:
        form.add_error(None, str(exc))
        return False, 200
    except DraftConflict as exc:
        form.add_error(None, str(exc))
        return False, 409


def _render_form(request, form, status, **context):
    return render(request, 'staff/clinical_governance_form.html', {
        'noindex': True, 'private_staff': True, 'form': form, **context}, status=status)


@login_required(login_url='staff_login')
@require_http_methods(['GET', 'POST'])
def statement_create(request, pk):
    require_staff(request.user, VIEW, ADD)
    draft = get_draft(pk)
    state = _available_evidence(draft)
    if state is None:
        return detail_response(request, draft, status=409)
    form = StatementForm(request.POST if request.method == 'POST' else None, initial={
        'expected_draft_hash': draft.payload_sha256, 'expected_evidence_hash': state['fingerprint']})
    saved, status = _submit(request, form, lambda: add_statement(
        actor=request.user, draft_id=draft.pk, data={key: form.cleaned_data[key] for key in STATEMENT_FIELDS},
        expected_draft_hash=form.cleaned_data['expected_draft_hash'],
        expected_evidence_hash=form.cleaned_data['expected_evidence_hash'],
        session_auth_hash=request.session.get(HASH_SESSION_KEY)))
    if saved:
        return redirect('staff_clinical_detail', pk=draft.pk)
    return _render_form(request, form, status, page_title='گزاره بالینی | داروبانک',
                        description='ثبت گزاره ساختاریافته برای نسخه داخلی.', draft_id=draft.pk,
                        heading='ثبت گزاره بالینی', submit_label='ثبت گزاره',
                        intro='هر گزاره یک ادعا یا یک خلأ اعلام‌شده است. ارزیابی‌نشده و نامشخص هرگز به معنی ایمن بودن نیستند. '
                              'یافته مستند پیش از تأیید به ارجاع پشتیبان و بررسی مستقل منبع نیاز دارد.')


@login_required(login_url='staff_login')
@require_http_methods(['GET', 'POST'])
def citation_create(request, pk):
    require_staff(request.user, VIEW, ADD)
    statement = ClinicalStatement.objects.filter(pk=_bounded_pk(pk)).only('pk', 'draft_id').first()
    if statement is None:
        raise Http404('Statement not found')
    draft = get_draft(statement.draft_id)
    state = _available_evidence(draft)
    if state is None:
        return detail_response(request, draft, status=409)
    statement = next(item for item in state['statement_items'] if item.pk == pk)
    form = CitationForm(request.POST if request.method == 'POST' else None, initial={
        'expected_statement_hash': statement.payload_sha256, 'expected_evidence_hash': state['fingerprint']})
    saved, status = _submit(request, form, lambda: add_citation(
        actor=request.user, statement_id=statement.pk, data={key: form.cleaned_data[key] for key in ASSERTION_FIELDS},
        expected_statement_hash=form.cleaned_data['expected_statement_hash'],
        expected_evidence_hash=form.cleaned_data['expected_evidence_hash'],
        session_auth_hash=request.session.get(HASH_SESSION_KEY)))
    if saved:
        return redirect('staff_clinical_detail', pk=draft.pk)
    return _render_form(request, form, status, page_title='ارجاع گزاره | داروبانک',
                        description='ثبت ارجاع برای یک گزاره داخلی.', draft_id=draft.pk, statement=statement,
                        heading=f'ثبت ارجاع برای گزاره {statement.pk}', submit_label='ثبت ارجاع گزاره',
                        intro='محل دقیق (صفحه، بخش یا جدول) باید امکان پیدا کردن همان گزاره را به بازبین بدهد. '
                              'هیچ منبعی خودکار دریافت نمی‌شود.')


@login_required(login_url='staff_login')
@require_http_methods(['GET', 'POST'])
def citation_check(request, pk):
    require_staff(request.user, VIEW, REVIEW)
    citation = (ClinicalStatementCitation.objects.filter(pk=_bounded_pk(pk))
                .values('statement_id', 'statement__draft_id').first())
    if citation is None:
        raise Http404('Citation not found')
    draft = get_draft(citation['statement__draft_id'])
    state = _available_evidence(draft)
    if state is None:
        return detail_response(request, draft, status=409)
    if request.user.pk == draft.author_id or request.user.pk in state['contributor_ids']:
        raise PermissionDenied
    statement = next(item for item in state['statement_items'] if item.pk == citation['statement_id'])
    citation = next(item for item in statement.loaded_citations if item.pk == pk)
    citation.relation_label = RELATION_LABELS_FA[citation.relation]
    form = CitationCheckForm(request.POST if request.method == 'POST' else None, initial={
        'expected_citation_hash': citation.payload_sha256,
        'expected_check_id': citation.latest_check.pk if citation.latest_check else 0})
    saved, status = _submit(request, form, lambda: record_citation_check(
        actor=request.user, citation_id=citation.pk, outcome=form.cleaned_data['outcome'],
        note=form.cleaned_data['note'], expected_citation_hash=form.cleaned_data['expected_citation_hash'],
        expected_check_id=form.cleaned_data['expected_check_id'],
        session_auth_hash=request.session.get(HASH_SESSION_KEY)))
    if saved:
        return redirect('staff_clinical_detail', pk=draft.pk)
    return _render_form(request, form, status, page_title='بررسی منبع | داروبانک',
                        description='ثبت نتیجه باز کردن منبع.', draft_id=draft.pk, statement=statement,
                        citation=citation, heading=f'بررسی منبع ارجاع {citation.pk}', submit_label='ثبت بررسی منبع',
                        intro='منبع را خودتان باز کنید و نتیجه را ثبت کنید. ثبت نتیجه جدید، بازبینی‌های تأیید پیشین این '
                              'نسخه را نیازمند تکرار می‌کند. این کار به صلاحیت حرفه‌ای ثبت‌شده و معتبر نیاز دارد.')


@login_required(login_url='staff_login')
@require_safe
def qualifications(request):
    require_staff(request.user, VIEW, MANAGE)
    accounts = get_user_model().objects
    eligible = accounts.with_perm(REVIEW, backend='django.contrib.auth.backends.ModelBackend').filter(is_staff=True)
    # Someone who lost the account or the permission stays listed while they have a record to withdraw.
    reviewers = accounts.annotate(can_review=Exists(eligible.filter(pk=OuterRef('pk')))).filter(
        Q(can_review=True) | Exists(ClinicalReviewerQualification.objects.filter(reviewer_id=OuterRef('pk')))
    ).order_by('pk')
    page = Paginator(reviewers, 20).get_page(request.GET.get('page', 1))
    latest = {entry.reviewer_id: entry for entry in ClinicalReviewerQualification.objects
              .filter(reviewer_id__in=[item.pk for item in page.object_list])
              .order_by('reviewer_id', '-pk').distinct('reviewer_id')}
    today = timezone.localdate()
    rows = [{'account': item, 'entry': latest.get(item.pk), 'current': is_current(latest.get(item.pk), today=today),
             'profession': PROFESSION_LABELS_FA.get(getattr(latest.get(item.pk), 'profession', None), '')}
            for item in page.object_list]
    return render(request, 'staff/clinical_qualifications.html', {
        'page_title': 'صلاحیت بازبینان | داروبانک', 'description': 'سابقه داخلی صلاحیت بازبینان بالینی.',
        'noindex': True, 'private_staff': True, 'page': page, 'rows': rows})


@login_required(login_url='staff_login')
@require_http_methods(['GET', 'POST'])
def qualification_detail(request, pk):
    require_staff(request.user, VIEW, MANAGE)
    reviewer = get_user_model().objects.filter(
        Q(is_staff=True) | Exists(ClinicalReviewerQualification.objects.filter(reviewer_id=OuterRef('pk'))),
        pk=_bounded_pk(pk)).first()
    if reviewer is None:
        raise Http404('Reviewer not found')
    history = list(ClinicalReviewerQualification.objects.filter(reviewer_id=reviewer.pk)
                   .order_by('-pk')[:QUALIFICATION_HISTORY_LIMIT])
    form, status = None, 200
    if reviewer.pk == request.user.pk:
        if request.method == 'POST':
            raise PermissionDenied
    else:
        form = QualificationForm(request.POST if request.method == 'POST' else None,
                                 initial={'expected_entry_id': history[0].pk if history else 0,
                                          'profession': history[0].profession if history else ''})
        saved, status = _submit(request, form, lambda: record_qualification(
            actor=request.user, reviewer_id=reviewer.pk, session_auth_hash=request.session.get(HASH_SESSION_KEY),
            **form.cleaned_data))
        if saved:
            return redirect('staff_clinical_qualification_detail', pk=reviewer.pk)
    recorders = current_accounts([entry.recorded_by_id for entry in history], using=reviewer._state.db)
    for entry in history:
        entry.profession_label = PROFESSION_LABELS_FA.get(entry.profession, 'نامشخص')
        entry.display_recorder = recorders.get(entry.recorded_by_id)
    return render(request, 'staff/clinical_qualification_detail.html', {
        'page_title': 'صلاحیت بازبین | داروبانک', 'description': 'ثبت و سابقه صلاحیت یک بازبین.',
        'noindex': True, 'private_staff': True, 'reviewer': reviewer, 'history': history, 'form': form,
        'current': current_qualification(reviewer.pk) is not None}, status=status)


@login_required(login_url='staff_login')
@require_safe
def notices(request):
    require_staff(request.user, VIEW)
    page = Paginator(open_notices(), 20).get_page(request.GET.get('page', 1))
    for item in page.object_list:
        item.kind_label = KIND_LABELS_FA.get(item.kind, 'نامشخص')
    return render(request, 'staff/clinical_notices.html', {
        'page_title': 'اعلان‌های بازنگری | داروبانک', 'description': 'اعلان‌های داخلی سررسید بازنگری بالینی.',
        'noindex': True, 'private_staff': True, 'page': page, 'grace_days': REVIEW_EXPIRY_GRACE_DAYS,
        'last_recorded': ClinicalReviewNotice.objects.order_by('-pk').values_list('created_at', flat=True).first()})
