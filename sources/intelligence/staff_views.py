"""Development-only administrator pages for source intelligence; none writes the catalog."""
from django.contrib.auth import HASH_SESSION_KEY
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count
from django.http import Http404, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from daroobank.account_checks import current_accounts

from . import labels
from .catalog_match import describe_presentations
from .checks import CheckConflict, decide_held
from .findings import CLOSED, FindingConflict, FindingError, open_findings, review_finding, with_decisions
from .forms import (AuthorizationForm, CheckUploadForm, FindingFilterForm, FindingReviewForm, HoldDecisionForm,
                    SourceConfigForm)
from .health import source_health
from .labels import label
from .models import MonitoredSource, SourceCheck, SourceFinding
from .registry import (AUTHORIZE, MANAGE, MAX_PK, REVIEW, RUN, VIEW, RegistryConflict, RegistryError,
                       configure_source, decide_authorization, latest_authorization, register_source, require_staff)
from .runner import run_file_check

HISTORY = 20
CATALOG_VIEW = 'catalog.view_productpresentation'
WARNING_HEALTH = ('blocked', 'held', 'failing', 'overdue')


def _page(request, template, title, context, status=200):
    return render(request, f'staff/{template}', {
        'page_title': f'{title} | داروبانک', 'description': 'پایش داخلی منابع رسمی؛ بدون انتشار.',
        'noindex': True, 'private_staff': True, **context}, status=status)


def _get(model, pk):
    if not 1 <= pk <= MAX_PK:
        raise Http404('Not found')
    return get_object_or_404(model, pk=pk)


def _session(request):
    return request.session.get(HASH_SESSION_KEY)


def _with_actor(rows, field):
    accounts = current_accounts([getattr(row, field) for row in rows if getattr(row, field)],
                                using=rows[0]._state.db) if rows else {}
    for row in rows:
        row.display_actor = accounts.get(getattr(row, field))
    return rows


def _describe_source(source):
    source.health = source_health(source)
    source.health_label = label(labels.HEALTH, source.health['status'])
    source.blocked_label = label(labels.CODES, source.health['blocked_code']) if source.health['blocked_code'] else ''
    source.needs_attention = source.health['status'] in WARNING_HEALTH
    source.method_label = label(labels.METHODS, source.access_method)
    source.coverage_label = label(labels.COVERAGE, source.coverage)
    return source


def _describe_finding(finding):
    finding.kind_label = label(labels.KINDS, finding.kind)
    finding.severity_label = label(labels.LEVELS, finding.severity)
    finding.confidence_label = label(labels.LEVELS, finding.confidence)
    finding.action_label = label(labels.ACTIONS, finding.suggested_action)
    record = finding.evidence.get('record') or finding.evidence.get('before') or {}
    finding.subject = record.get('name_fa') or record.get('name_en') or finding.record_key
    decision = getattr(finding, 'latest_decision', None)
    finding.decision_label = label(labels.REVIEWS, decision) if decision else 'بدون بازبینی'
    return finding


def _describe_check(check):
    check.state_label = label(labels.STATES, check.state)
    check.code_label = label(labels.CODES, check.failure_code) if check.failure_code else ''
    return check


@login_required(login_url='staff_login')
@require_safe
def dashboard(request):
    require_staff(request.user, VIEW)
    form = FindingFilterForm(request.GET)
    if not form.is_valid():
        return HttpResponseBadRequest('Invalid filter.')
    chosen = form.cleaned_data
    findings = {'': open_findings, 'all': with_decisions,
                'closed': lambda: with_decisions().filter(latest_decision__in=CLOSED)}[chosen['state']]()
    for name in ('kind', 'severity', 'source'):
        if chosen[name]:
            findings = findings.filter(**{name: chosen[name]})
    page = Paginator(findings.select_related('source').order_by('-pk'), 20).get_page(request.GET.get('page', 1))
    page.object_list = [_describe_finding(finding) for finding in page.object_list]
    counts = dict(open_findings().order_by().values_list('severity').annotate(total=Count('pk')))
    query = request.GET.copy()
    query.pop('page', None)
    return _page(request, 'intelligence_dashboard.html', 'پایش منابع رسمی', {
        'sources': [_describe_source(source) for source in MonitoredSource.objects.order_by('code')],
        'page': page, 'filter_form': form, 'query': query.urlencode(),
        'counts': [(text, counts.get(level, 0)) for level, text in labels.LEVELS.items()],
        'can_manage': request.user.has_perm(MANAGE),
    })


def _source_response(request, source, *, form=None, status=200):
    _describe_source(source)
    user = request.user
    can_upload = (user.has_perm(RUN) and not source.health['blocked_code']
                  and source.access_method in (MonitoredSource.FILE_CSV, MonitoredSource.FILE_JSON))
    authorizations = _with_actor(list(source.authorizations.all()[:HISTORY]), 'decided_by_id')
    for item in authorizations:
        item.decision_label = label(labels.AUTHORIZATIONS, item.decision)
    changes = _with_actor(list(source.changes.all()[:HISTORY]), 'changed_by_id')
    for item in changes:
        item.action_label = label(labels.CHANGES, item.action)
    return _page(request, 'intelligence_source.html', 'منبع رسمی', {
        'source': source, 'authorizations': authorizations, 'changes': changes, 'form': form or CheckUploadForm(),
        'checks': [_describe_check(check) for check in source.checks.all()[:HISTORY]],
        'columns': [(labels.FIELDS[name], column) for name, column in source.field_map.items()],
        'statuses': [(text, label(labels.STATUS_VALUES, value)) for text, value in source.status_map.items()],
        'can_upload': can_upload, 'can_manage': user.has_perm(MANAGE), 'can_authorize': user.has_perm(AUTHORIZE),
        'is_api': source.access_method == MonitoredSource.API_JSON,
    }, status=status)


@login_required(login_url='staff_login')
@require_safe
def source_detail(request, pk):
    require_staff(request.user, VIEW)
    return _source_response(request, _get(MonitoredSource, pk))


def _config_response(request, form, *, source=None, status=200):
    title = 'ویرایش منبع رسمی' if source else 'ثبت منبع رسمی'
    return _page(request, 'intelligence_source_form.html', title, {'form': form, 'source': source, 'heading': title},
                 status=status)


@login_required(login_url='staff_login')
@require_http_methods(['GET', 'POST'])
def register(request):
    require_staff(request.user, VIEW, MANAGE)
    form = SourceConfigForm(request.POST if request.method == 'POST' else None)
    if request.method != 'POST':
        return _config_response(request, form)
    status = 400
    if form.is_valid():
        try:
            source = register_source(actor=request.user, code=form.cleaned_data['code'], data=form.cleaned_data['config'],
                                     reason=form.cleaned_data['reason'], session_auth_hash=_session(request))
            return redirect('staff_intelligence_source', pk=source.pk)
        except RegistryConflict as exc:
            form.add_error(None, str(exc))
            status = 409
        except RegistryError as exc:
            form.add_error(None, str(exc))
    return _config_response(request, form, status=status)


@login_required(login_url='staff_login')
@require_http_methods(['GET', 'POST'])
def configure(request, pk):
    require_staff(request.user, VIEW, MANAGE)
    source = _get(MonitoredSource, pk)
    form = SourceConfigForm(request.POST if request.method == 'POST' else None, source=source)
    if request.method != 'POST':
        return _config_response(request, form, source=source)
    status = 400
    if form.is_valid():
        try:
            configure_source(actor=request.user, source_id=pk, data=form.cleaned_data['config'],
                             reason=form.cleaned_data['reason'], expected_version=form.cleaned_data['expected_version'],
                             session_auth_hash=_session(request))
            return redirect('staff_intelligence_source', pk=pk)
        except RegistryConflict as exc:
            form.add_error(None, str(exc))
            status = 409
        except RegistryError as exc:
            form.add_error(None, str(exc))
    return _config_response(request, form, source=source, status=status)


@login_required(login_url='staff_login')
@require_http_methods(['GET', 'POST'])
def authorize(request, pk):
    require_staff(request.user, VIEW, AUTHORIZE)
    source = _get(MonitoredSource, pk)
    status = 200
    if request.method == 'POST':
        form, status = AuthorizationForm(request.POST), 400
        if form.is_valid():
            data = {key: value for key, value in form.cleaned_data.items() if key != 'attestation'}
            try:
                decide_authorization(actor=request.user, source_id=pk, session_auth_hash=_session(request), **data)
                return redirect('staff_intelligence_source', pk=pk)
            except RegistryConflict as exc:
                form.add_error(None, str(exc))
                status = 409
            except RegistryError as exc:
                form.add_error(None, str(exc))
    else:
        latest = latest_authorization(source)
        initial = {'expected_authorization': latest.pk if latest else 0, 'expected_version': source.config_version}
        if latest:
            initial.update(claim_id=latest.claim_id, starts_on=latest.starts_on, expires_on=latest.expires_on,
                           min_interval_minutes=latest.min_interval_minutes)
        form = AuthorizationForm(initial=initial)
    return _page(request, 'intelligence_authorize.html', 'مجوز بررسی منبع',
                 {'form': form, 'source': _describe_source(source)}, status=status)


@login_required(login_url='staff_login')
@require_POST
def run_check(request, pk):
    require_staff(request.user, VIEW, RUN)
    source = _get(MonitoredSource, pk)
    form = CheckUploadForm(request.POST, request.FILES)
    if not form.is_valid():
        return _source_response(request, source, form=form, status=400)
    try:
        check = run_file_check(actor=request.user, source_id=pk, file=form.cleaned_data['file'],
                               expected_total=form.cleaned_data['expected_total'], session_auth_hash=_session(request))
    except CheckConflict as exc:
        form.add_error(None, str(exc))
        return _source_response(request, _get(MonitoredSource, pk), form=form, status=409)
    return redirect('staff_intelligence_check', pk=check.pk)


def _check_response(request, check, *, form=None, status=200):
    _with_actor([check], 'started_by_id')
    findings = [_describe_finding(finding) for finding in with_decisions(check.findings.all()).order_by('-pk')[:50]]
    held = check.state == SourceCheck.HELD
    sample = check.rows.order_by('ordinal').values_list('fields', flat=True)[:HISTORY] if held else []
    can_decide = held and request.user.has_perm(REVIEW)
    return _page(request, 'intelligence_check.html', 'بررسی منبع', {
        'check': _describe_check(check), 'source': check.source, 'findings': findings, 'sample': list(sample),
        'finding_count': check.findings.count(), 'form': form or HoldDecisionForm(), 'can_decide': can_decide,
    }, status=status)


@login_required(login_url='staff_login')
@require_safe
def check_detail(request, pk):
    require_staff(request.user, VIEW)
    return _check_response(request, _get(SourceCheck, pk))


@login_required(login_url='staff_login')
@require_POST
def decide_check(request, pk):
    require_staff(request.user, VIEW, REVIEW)
    check = _get(SourceCheck, pk)
    form = HoldDecisionForm(request.POST)
    if not form.is_valid():
        return _check_response(request, check, form=form, status=400)
    try:
        decide_held(actor=request.user, check_id=pk, session_auth_hash=_session(request), **form.cleaned_data)
    except CheckConflict as exc:
        form.add_error(None, str(exc))
        return _check_response(request, _get(SourceCheck, pk), form=form, status=409)
    return redirect('staff_intelligence_check', pk=pk)


def _value(name, value):
    return label(labels.STATUS_VALUES, value) if name == 'status' and value else value


def _finding_response(request, finding, *, form=None, status=200):
    reviews = _with_actor(list(finding.reviews.all()[:HISTORY]), 'reviewer_id')
    finding.latest_decision = reviews[0].decision if reviews else None
    _describe_finding(finding)
    for item in reviews:
        item.decision_label = label(labels.REVIEWS, item.decision)
    evidence = finding.evidence
    catalog = evidence.get('catalog') or {}
    can_catalog = request.user.has_perm(CATALOG_VIEW)
    if request.user.has_perm(REVIEW) and form is None:
        form = FindingReviewForm(initial={'expected_review': reviews[0].pk if reviews else 0,
                                          'expected_hash': finding.evidence_sha256})
    record = evidence.get('record') or evidence.get('before') or {}
    detail = {name: evidence[name] for name in (
        'failure_code', 'entries', 'count', 'record_keys', 'added_columns', 'removed_columns', 'missing_mapped_columns',
        'unmatched_sample', 'absent_checks', 'declared_total', 'rows_seen', 'listed_before', 'new', 'changed', 'missing',
        'rejected') if evidence.get(name)}
    return _page(request, 'intelligence_finding.html', 'یافته منبع', {
        'finding': finding, 'source': finding.source, 'reviews': reviews, 'form': form,
        'changes': [(label(labels.FIELDS, name), _value(name, pair[0]), _value(name, pair[1]))
                    for name, pair in (evidence.get('changes') or {}).items()],
        'record': [(text, _value(name, record[name])) for name, text in labels.FIELDS.items() if record.get(name)],
        'failure_label': label(labels.CODES, detail.pop('failure_code')) if 'failure_code' in detail else '',
        'detail': detail, 'match_label': label(labels.MATCHES, catalog['category']) if catalog else '',
        'match_counts': [(label(labels.MATCHES, name), total) for name, total in (evidence.get('matches') or {}).items()],
        'can_catalog': can_catalog, 'presentation_ids': catalog.get('presentation_ids', []),
        'presentations': describe_presentations(catalog.get('presentation_ids', [])) if can_catalog else [],
        'differences': [(label(labels.FIELDS, item['field']), item['external'], item['internal'])
                        for item in catalog.get('differences', [])] if can_catalog else [],
    }, status=status)


@login_required(login_url='staff_login')
@require_safe
def finding_detail(request, pk):
    require_staff(request.user, VIEW)
    return _finding_response(request, _get(SourceFinding, pk))


@login_required(login_url='staff_login')
@require_POST
def review(request, pk):
    require_staff(request.user, VIEW, REVIEW)
    finding = _get(SourceFinding, pk)
    form = FindingReviewForm(request.POST)
    if not form.is_valid():
        return _finding_response(request, finding, form=form, status=400)
    try:
        review_finding(actor=request.user, finding_id=pk, session_auth_hash=_session(request), **form.cleaned_data)
    except FindingConflict as exc:
        form.add_error(None, str(exc))
        return _finding_response(request, finding, form=form, status=409)
    except FindingError as exc:
        form.add_error(None, str(exc))
        return _finding_response(request, finding, form=form, status=400)
    return redirect('staff_intelligence_finding', pk=pk)
