"""Development-only, permission-gated price staging and preliminary review."""
import unicodedata
from django.conf import settings
from django.contrib.auth import HASH_SESSION_KEY
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count, OuterRef, Subquery
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from daroobank.account_checks import current_accounts
from daroobank.candidate_content_bounds import bounded_candidates, materialize_candidate
from daroobank.candidate_review_scan_views import scan_response
from daroobank.error_views import bad_request
from daroobank.review_history import recent_reviews_with_reviewers
from daroobank.sample_downloads import synthetic_sample_response
from sources.services import related_claims
from ingestion.exceptions import StagingConflict
from ingestion.receipts import related_receipts, stage_price_with_receipt
from daroobank.forms import StaffAuthenticationForm
from daroobank.review_content_bounds import bounded_review_fields, materialize_review_fields

from .approvals import ObservationConflict, approve, publish, reject, re_review, submit_for_review, withdraw
from .comparisons import price_revision_context, valid_candidate
from .forms import (PriceObservationActionForm, PricePromoteForm, PriceReReviewForm,
                    PriceReviewForm, PriceUploadForm)
from .importer import ImportValidationError, match_fields_valid, stage_csv, suggest_product
from .models import (CATEGORY_LABELS, UNIT_LABELS, PriceCandidate, PriceCandidateReview,
                     PriceObservation, PriceObservationDecision)
from .pipeline import (accepted_awaiting_draft, anomaly_approved_updates,
                       pending_price_updates, promote_accepted_candidate,
                       rejected_matches, unmatched_candidates)
from .review_inspection import classify_review
from .reviews import ReviewConflict, ensure_candidate_integrity, product_fingerprint, record_preliminary_review

STATUS_LABELS = {
    'suggested': 'پیشنهاد تطبیق', 'ambiguous': 'تطبیق مبهم یا بیش از سقف بررسی',
    'unmatched': 'بدون تطبیق', 'invalid': 'اطلاعات نامعتبر', 'oversized': 'بررسی‌نشده به دلیل اندازه',
}
DECISION_LABELS = {'accept_suggestion': 'پذیرش اولیه پیشنهاد تطبیق', 'reject': 'رد نامزد', 'defer': 'نیاز به بررسی بیشتر'}


class StaffLoginView(LoginView):
    authentication_form = StaffAuthenticationForm
    template_name = 'staff/login.html'
    extra_context = {'page_title': 'ورود همکاران | داروبانک', 'description': 'ورود به بخش داخلی داروبانک.', 'noindex': True, 'private_staff': True}

    def post(self, request, *args, **kwargs):
        if settings.STAFF_LOGIN_THROTTLE_ENABLED:
            from staff_security.throttle import consume_attempt
            outcome = consume_attempt(request.META.get('REMOTE_ADDR'))
            if outcome != 'allowed':
                if outcome == 'limited':
                    return HttpResponse('تعداد درخواست ورود بیش از حد است؛ بعداً تلاش کنید.\n', status=429,
                                        content_type='text/plain; charset=utf-8')
                return HttpResponse('ورود موقتاً در دسترس نیست.\n', status=503,
                                    content_type='text/plain; charset=utf-8')
        return super().post(request, *args, **kwargs)

    def get_default_redirect_url(self):
        # Django's safe explicit `next` is resolved before this default.
        if self.request.user.is_active and self.request.user.is_staff:
            return reverse('staff_workspace')
        return super().get_default_redirect_url()


class StaffLogoutView(LogoutView):
    next_page = 'home'


def _require_permission(user, extra=None):
    if (not user.is_active or not user.is_staff or not user.has_perm('pricing.view_pricecandidate')
            or (extra and not user.has_perm(extra))):
        raise PermissionDenied


def _display_source_fields(fields):
    """Do not render malformed JSON values or invalid Unicode from bypassed writes."""
    if not isinstance(fields, dict):
        return {}
    keys = ('irc', 'manufacturer', 'strength', 'dosage_form', 'package_description')
    return {key: value for key in keys if isinstance((value := fields.get(key)), str)
            and not any(unicodedata.category(c) in ('Cc', 'Cs') for c in value)}


def _current_suggestion(candidate):
    if getattr(candidate, 'content_oversized', False):
        return 'oversized', None
    try:
        ensure_candidate_integrity(candidate)
    except ReviewConflict:
        return 'invalid', None
    fields = candidate.source_fields
    if not match_fields_valid(fields):
        return 'invalid', None
    return suggest_product(fields)


def _detail_response(request, candidate, *, form=None, status=200, promote_error=''):
    current_status, current_product = _current_suggestion(candidate)
    reviews = recent_reviews_with_reviewers(candidate.reviews.all())
    candidate.display_stager = current_accounts([candidate.staged_by_id], using=candidate._state.db).get(candidate.staged_by_id)
    for review in reviews:
        if review.content_oversized:
            review.technical_status, review.candidate_comparison = 'oversized', 'unknown'
            continue
        review.technical_status, review.candidate_comparison = classify_review(
            review, candidate, current_status not in ('invalid', 'oversized') and candidate.display_stager is not None)
    can_review = bool(current_status not in ('invalid', 'oversized') and request.user.has_perm('pricing.review_pricecandidate')
                      and candidate.display_stager is not None and candidate.source_rights_attested
                      and candidate.staged_by_id != request.user.pk)
    if form is None and can_review:
        form = PriceReviewForm(initial={
            'expected_review': reviews[0].pk if reviews else 0,
            'expected_product': current_product.pk if current_product else 0,
            'expected_product_hash': product_fingerprint(current_product) if current_product else '',
        })
    latest_decision = (PriceCandidateReview.objects.filter(candidate_id=candidate.pk)
                       .order_by('-pk').values('decision').first() or {}).get('decision')
    existing_observation = (PriceObservation.objects.filter(candidate_id=candidate.pk)
                            .order_by('-pk').values('pk').first() or {}).get('pk')
    can_promote = bool(latest_decision == PriceCandidateReview.ACCEPT_SUGGESTION
                       and not existing_observation
                       and request.user.has_perm('pricing.add_pricecandidate')
                       and not getattr(candidate, 'content_oversized', False))
    return render(request, 'staff/price_detail.html', {
        'page_title': 'جزئیات نامزد قیمت | داروبانک', 'description': 'جزئیات داده قیمت برای بررسی داخلی.',
        'noindex': True, 'private_staff': True, 'candidate': candidate, 'source_fields': _display_source_fields(candidate.source_fields), 'current_product': current_product,
        'current_label': STATUS_LABELS[current_status], 'payload_invalid': current_status == 'invalid',
        'payload_unavailable': current_status in ('invalid', 'oversized'),
        'snapshot_label': STATUS_LABELS.get(candidate.match_status, STATUS_LABELS['invalid']),
        'category_label': CATEGORY_LABELS.get(candidate.price_category, 'نامشخص'),
        'unit_label': UNIT_LABELS.get(candidate.unit, 'نامشخص'), 'reviews': reviews,
        'review_form': form, 'can_review': can_review, 'comparison': price_revision_context(candidate),
        'source_claims': related_claims(request.user, candidate.source_url),
        'receipt_refs': related_receipts(request.user, candidate, 'price'),
        'can_promote': can_promote, 'existing_observation_id': existing_observation,
        'promote_error': promote_error,
        'promote_form': PricePromoteForm(initial={'intent': 'promote'}) if can_promote else None,
    }, status=status)


@login_required(login_url='staff_login')
@require_safe
def price_candidates(request):
    _require_permission(request.user)
    status = request.GET.get('status', '')
    review_status = request.GET.get('review', '')
    if (status and status not in dict(PriceCandidate.MATCH_CHOICES)) or review_status not in ('', 'pending', 'accept_suggestion', 'reject', 'defer'):
        return bad_request(request)
    stats = {item['match_status']: item['count'] for item in PriceCandidate.objects.values('match_status').annotate(count=Count('id'))}
    latest = PriceCandidateReview.objects.filter(candidate_id=OuterRef('pk')).order_by('-pk').values('decision')[:1]
    rows = PriceCandidate.objects.annotate(latest_decision=Subquery(latest)).order_by('-collected_at', '-pk')
    if status:
        rows = rows.filter(match_status=status)
    if review_status == 'pending':
        rows = rows.filter(latest_decision__isnull=True)
    elif review_status:
        rows = rows.filter(latest_decision=review_status)
    page = Paginator(bounded_candidates(rows), 20).get_page(request.GET.get('page', 1))
    for item in page.object_list:
        materialize_candidate(item)
        item.display_consistent = not item.content_oversized and valid_candidate(item)
        item.display_fields = _display_source_fields(item.source_fields) if item.display_consistent else {}
    return render(request, 'staff/prices.html', {
        'page_title': 'نامزدهای قیمت | داروبانک', 'description': 'بخش داخلی بررسی داده‌های قیمت.',
        'noindex': True, 'private_staff': True, 'page': page, 'status': status, 'review_status': review_status, 'stats': stats,
        'total': sum(stats.values()), 'can_import': request.user.has_perm('pricing.add_pricecandidate'),
        'can_products': request.user.has_perm('catalog.view_productcandidate'),
        'can_sources': request.user.has_perm('sources.view_sourceclaim'),
        'can_clinical': request.user.has_perm('clinical.view_clinicaldraft'),
    })


@login_required(login_url='staff_login')
@require_safe
def sample_download(request):
    _require_permission(request.user, 'pricing.add_pricecandidate')
    return synthetic_sample_response('price')


@login_required(login_url='staff_login')
@require_http_methods(['GET', 'POST'])
def price_upload(request):
    _require_permission(request.user, 'pricing.add_pricecandidate')
    form = PriceUploadForm(request.POST if request.method == 'POST' else None,
                           request.FILES if request.method == 'POST' else None)
    result = None
    status = 200
    if request.method == 'POST' and form.is_valid():
        data = form.cleaned_data
        try:
            if data['action'] == 'stage':
                result, receipt = stage_price_with_receipt(data['csv_file'], data['source_name'], data['source_url'],
                                                          actor=request.user, rights_attested=data['rights_attested'],
                                                          session_auth_hash=request.session.get(HASH_SESSION_KEY))
                result['receipt_id'] = receipt.pk
            else:
                result = stage_csv(data['csv_file'], data['source_name'], data['source_url'], staged_by=request.user)
            result['mode'] = data['action']
        except ImportValidationError as exc:
            form.add_error(None, 'فایل معتبر نیست؛ هیچ داده‌ای ثبت نشد. ' + str(exc))
        except StagingConflict:
            form.add_error(None, 'ثبت به دلیل تداخل هم‌زمان یا ناسازگاری رکورد قبلی متوقف شد؛ وضعیت داده را بررسی و برای تلاش دوباره فایل را دوباره انتخاب کنید.')
            status = 409
    return render(request, 'staff/upload.html', {
        'page_title': 'ورود فایل قیمت | داروبانک', 'description': 'ورود مرحله‌ای فایل قیمت.',
        'noindex': True, 'private_staff': True, 'form': form, 'result': result,
    }, status=status)


def _get_candidate(pk):
    if not 1 <= pk <= 9_223_372_036_854_775_807:
        raise Http404('Candidate not found')
    candidate = get_object_or_404(bounded_candidates(PriceCandidate.objects.all()), pk=pk)
    materialize_candidate(candidate)
    return candidate


@login_required(login_url='staff_login')
@require_safe
def review_inspection(request, pk):
    return scan_response(request, pk, 'price')


@login_required(login_url='staff_login')
@require_safe
def price_candidate_detail(request, pk):
    _require_permission(request.user)
    candidate = _get_candidate(pk)
    return _detail_response(request, candidate)


@login_required(login_url='staff_login')
@require_POST
def price_review(request, pk):
    _require_permission(request.user, 'pricing.review_pricecandidate')
    candidate = _get_candidate(pk)
    form = PriceReviewForm(request.POST)
    if not form.is_valid():
        return _detail_response(request, candidate, form=form, status=400)
    try:
        record_preliminary_review(candidate_id=pk, actor=request.user,
                                  session_auth_hash=request.session.get(HASH_SESSION_KEY), **form.cleaned_data)
    except ReviewConflict as exc:
        form.add_error(None, str(exc))
        candidate = _get_candidate(pk)
        return _detail_response(request, candidate, form=form, status=409)
    except PriceCandidate.DoesNotExist:
        return bad_request(request)
    return redirect('staff_price_detail', pk=pk)


OBSERVATION_STATUS_LABELS = {
    'draft': 'پیش‌نویس', 'submitted': 'ارسال‌شده برای بررسی',
    'approved': 'تأییدشده، منتشرنشده', 'published': 'منتشرشده',
    'withdrawn': 'لغوشده از انتشار',
}
ANOMALY_LABELS = {
    'missing_effective_date': 'تاریخ مؤثر نامشخص', 'currency_change': 'تغییر ارز',
    'category_change': 'تغییر دسته قیمت', 'unit_change': 'تغییر واحد قیمت',
    'backdated': 'تاریخ مؤثر قدیمی‌تر از مشاهده قبلی', 'change_above_threshold': 'تغییر فراتر از آستانه',
}
REVIEW_ACTIONS = frozenset({'approve', 'reject', 'publish', 'withdraw'})
OBSERVATION_FILTERS = ('', 'pending', 'draft', 'submitted', 'approved', 'published', 'withdrawn', 'anomaly')


def _anomaly_labels(observation):
    """Words for the recorded flags; a code without a label stays visible as itself.

    A stored value of the wrong shape is named as unknown, so that one bad row
    cannot take the whole queue down.
    """
    codes = observation.anomaly_reasons
    return [ANOMALY_LABELS.get(code, code) if isinstance(code, str) else 'نامشخص'
            for code in (codes if isinstance(codes, list) else [codes])]


def _observation_queryset(status):
    if status == 'pending':
        return pending_price_updates()
    if status == 'anomaly':
        return anomaly_approved_updates()
    if status:
        return (PriceObservation.objects.filter(status=status)
                .select_related('package', 'author')
                .order_by('-created_at', '-pk'))
    return (PriceObservation.objects.select_related('package', 'author')
            .order_by('-created_at', '-pk'))


@login_required(login_url='staff_login')
@require_safe
def price_observations(request):
    _require_permission(request.user)
    status = request.GET.get('status', '')
    if status not in OBSERVATION_FILTERS:
        return bad_request(request)
    page = Paginator(_observation_queryset(status), 20).get_page(request.GET.get('page', 1))
    for item in page.object_list:
        item.status_label = OBSERVATION_STATUS_LABELS.get(item.status, 'نامشخص')
        item.anomaly_labels = _anomaly_labels(item)
    rejected = list(rejected_matches()[:20])
    for item in rejected:
        materialize_candidate(item)
    awaiting = list(accepted_awaiting_draft()[:20])
    for item in awaiting:
        materialize_candidate(item)
    unmatched = list(unmatched_candidates()[:20])
    for item in unmatched:
        materialize_candidate(item)
    return render(request, 'staff/price_observations.html', {
        'page_title': 'صف به‌روزرسانی قیمت | داروبانک',
        'description': 'مشاهده‌های در انتظار تصمیم و تطبیق‌های ردشده یا مبهم.',
        'noindex': True, 'private_staff': True, 'page': page, 'status': status,
        'pending_count': pending_price_updates().count(),
        'anomaly_count': anomaly_approved_updates().count(),
        'rejected': rejected, 'awaiting': awaiting, 'unmatched': unmatched,
        'can_promote': request.user.has_perm('pricing.add_pricecandidate'),
        'status_labels': OBSERVATION_STATUS_LABELS, 'category_labels': CATEGORY_LABELS,
        'unit_labels': UNIT_LABELS,
    })


def _get_observation(pk):
    if not 1 <= pk <= 9_223_372_036_854_775_807:
        raise Http404('Observation not found')
    return get_object_or_404(
        PriceObservation.objects.select_related('package', 'author'), pk=pk)


def _bounded_observation_decisions(queryset):
    """Read display history without transferring unbounded decision JSON."""
    rows = list(bounded_review_fields(queryset.select_related('actor')).order_by('-pk')[:50])
    for row in rows:
        materialize_review_fields(row)
        if row.content_oversized:
            row.technical_status = 'oversized'
        elif not isinstance(row.review_snapshot, dict):
            row.technical_status = 'invalid_record'
            row.review_snapshot = None
            row.reason = None
        else:
            # An empty object is the legacy snapshot retained by the migration.
            row.technical_status = 'consistent'
    return rows


def _observation_detail_response(request, observation, *, form=None, re_review_form=None, status=200):
    decisions = _bounded_observation_decisions(observation.decisions)
    if form is None:
        form = PriceObservationActionForm(initial={
            'expected_status': observation.status,
            'expected_decision': decisions[0].pk if decisions else 0})
    if re_review_form is None:
        re_review_form = PriceReReviewForm(initial={
            'intent': 're_review',
            'expected_status': observation.status,
            'expected_decision': decisions[0].pk if decisions else 0})
    if not request.user.has_perm('pricing.review_pricecandidate'):
        # Shown choices only; the route and the services decide what is allowed.
        form.fields['action'].choices = [
            choice for choice in form.fields['action'].choices if choice[0] not in REVIEW_ACTIONS]
    latest_decision = decisions[0] if decisions else None
    can_re_review = bool(
        observation.status == PriceObservation.STATUS_APPROVED
        and request.user.has_perm('pricing.review_pricecandidate')
        and latest_decision is not None
        and latest_decision.action == PriceObservationDecision.APPROVE
        and latest_decision.technical_status == 'consistent')
    return render(request, 'staff/price_observation_detail.html', {
        'page_title': 'جزئیات مشاهده قیمت | داروبانک',
        'description': 'جزئیات مشاهده قیمت برای تصمیم داخلی.',
        'noindex': True, 'private_staff': True, 'observation': observation,
        'decisions': decisions, 'form': form, 're_review_form': re_review_form,
        'can_re_review': can_re_review,
        'status_label': OBSERVATION_STATUS_LABELS.get(observation.status, 'نامشخص'),
        'category_label': CATEGORY_LABELS.get(observation.price_category, 'نامشخص'),
        'unit_label': UNIT_LABELS.get(observation.unit, 'نامشخص'),
        'anomaly_labels': _anomaly_labels(observation), 'conflict': status == 409,
    }, status=status)


@login_required(login_url='staff_login')
@require_safe
def price_observation_detail(request, pk):
    _require_permission(request.user)
    return _observation_detail_response(request, _get_observation(pk))


@login_required(login_url='staff_login')
@require_POST
def price_observation_action(request, pk):
    """One route for the existing decisions and the separate re-review request.

    Anything but one plain ``submit`` needs review rights, a missing, repeated
    or unknown action included, and the check comes before the record is
    looked up, so an account that may only view gets the same refusal whatever
    it sends.
    """
    re_review_request = (request.POST.get('intent') == 're_review'
                         and not request.POST.getlist('action'))
    submitting = not re_review_request and request.POST.getlist('action') == ['submit']
    _require_permission(request.user, None if submitting else 'pricing.review_pricecandidate')
    observation = _get_observation(pk)
    if re_review_request:
        form = PriceReReviewForm(request.POST)
        if not form.is_valid():
            return _observation_detail_response(request, observation, re_review_form=form, status=400)
        if form.cleaned_data['expected_status'] != observation.status:
            form.add_error(None, 'وضعیت این مشاهده تغییر کرده است؛ هیچ تصمیمی ثبت نشد.')
            return _observation_detail_response(request, observation, re_review_form=form, status=409)
        seen = {'session_auth_hash': request.session.get(HASH_SESSION_KEY),
                'expected_decision': form.cleaned_data['expected_decision']}
        try:
            re_review(observation, reviewer=request.user,
                      reason=form.cleaned_data['reason'], **seen)
        except ObservationConflict as exc:
            form.add_error(None, str(exc))
            return _observation_detail_response(request, _get_observation(pk),
                                                re_review_form=form, status=409)
        except PriceObservation.DoesNotExist:
            return bad_request(request)
        return redirect('staff_price_observation_detail', pk=pk)
    form = PriceObservationActionForm(request.POST)
    if not form.is_valid():
        return _observation_detail_response(request, observation, form=form, status=400)
    if form.cleaned_data['expected_status'] != observation.status:
        form.add_error(None, 'وضعیت این مشاهده تغییر کرده است؛ هیچ تصمیمی ثبت نشد.')
        return _observation_detail_response(request, observation, form=form, status=409)
    action = form.cleaned_data['action']
    reason = form.cleaned_data.get('reason', '')
    seen = {'session_auth_hash': request.session.get(HASH_SESSION_KEY),
            'expected_decision': form.cleaned_data['expected_decision']}
    try:
        if action == 'submit':
            submit_for_review(observation, actor=request.user, **seen)
        elif action == 'approve':
            approve(observation, reviewer=request.user, reason=reason, **seen)
        elif action == 'reject':
            reject(observation, reviewer=request.user, reason=reason, **seen)
        elif action == 'publish':
            publish(observation, actor=request.user, reason=reason, **seen)
        elif action == 'withdraw':
            withdraw(observation, actor=request.user, reason=reason, **seen)
        else:
            return _observation_detail_response(request, observation, form=form, status=400)
    except ObservationConflict as exc:
        form.add_error(None, str(exc))
        return _observation_detail_response(request, _get_observation(pk), form=form, status=409)
    except PriceObservation.DoesNotExist:
        return bad_request(request)
    return redirect('staff_price_observation_detail', pk=pk)


@login_required(login_url='staff_login')
@require_POST
def price_promote(request, pk):
    _require_permission(request.user, 'pricing.add_pricecandidate')
    form = PricePromoteForm(request.POST)
    if not form.is_valid():
        return _detail_response(request, _get_candidate(pk), status=400,
                                promote_error='تأیید تبدیل نامعتبر است؛ چیزی ثبت نشد.')
    try:
        observation = promote_accepted_candidate(
            candidate_id=pk, actor=request.user,
            session_auth_hash=request.session.get(HASH_SESSION_KEY))
    except ObservationConflict as exc:
        return _detail_response(request, _get_candidate(pk), status=409, promote_error=str(exc))
    except PriceCandidate.DoesNotExist:
        return bad_request(request)
    return redirect('staff_price_observation_detail', pk=observation.pk)
