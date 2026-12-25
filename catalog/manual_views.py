"""Development-only staff views for owner manual catalog entry (AI-02).

These views never publish automatically: records created here start
unpublished, and the CSV aid creates only unpublished records while skipping
exact duplicates. External-source candidates remain a separate workflow.
"""
from django.contrib.auth import HASH_SESSION_KEY
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import connection, transaction
from django.http import Http404, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from .duplicates import find_duplicates
from .intake import IntakeError, parse_product_csv
from .manual_entry import (ADD, CHANGE, VIEW, DuplicateAcknowledgementRequired, ManualEntryError,
                           create_presentation, import_rows, update_presentation)
from .intake import require_staff
from .manual_forms import ManualCsvImportForm, PresentationEntryForm
from .models import ProductPresentation
from .normalization import normalize_search

SESSION_KEY = 'manual_csv_preview'
IMPORT_CONFIRM_LOCK_SCOPE = 'daroobank.manual_csv_import:'
IMPORT_CONFIRM_LOCK = 'SELECT pg_advisory_xact_lock(hashtext(%s))'
BASE_CONTEXT = {'page_title': 'ورود دستی کاتالوگ | داروبانک', 'description': 'ورود و نگهداری دستی کاتالوگ دارو.',
                'noindex': True, 'private_staff': True}


def _get(pk):
    if type(pk) is not int or not 1 <= pk <= 9_223_372_036_854_775_807:
        raise Http404('Record not found')
    return get_object_or_404(ProductPresentation, pk=pk)


def _initial(presentation):
    data = {field: getattr(presentation, field) for field in
            ('name_fa', 'name_en', 'generic_name_fa', 'generic_name_en', 'brand_name', 'active_ingredients',
             'manufacturer', 'registration_holder', 'strength', 'dosage_form', 'route', 'package_description',
             'package_quantity', 'package_unit', 'irc', 'source_name', 'source_url', 'verified_at', 'published')}
    data['synonyms'] = '\n'.join(presentation.synonyms.values_list('term', flat=True))
    return data


@login_required(login_url='staff_login')
@require_safe
def listing(request):
    require_staff(request.user, VIEW)
    rows = ProductPresentation.objects.order_by('-pk')
    query = (request.GET.get('q') or '')[:120]
    if normalize_search(query):
        rows = rows.filter(search_text__contains=normalize_search(query))
    page = Paginator(rows, 20).get_page(request.GET.get('page', 1))
    return render(request, 'staff/manual_list.html', {**BASE_CONTEXT, 'page': page, 'q': query,
                                                      'can_add': request.user.has_perm(ADD)})


def _form_response(request, form, *, duplicates=(), status=200, presentation=None):
    return render(request, 'staff/manual_form.html', {
        **BASE_CONTEXT, 'form': form, 'duplicates': duplicates, 'presentation': presentation,
        'can_change': request.user.has_perm(CHANGE)}, status=status)


@login_required(login_url='staff_login')
@require_http_methods(['GET', 'POST'])
def create(request):
    require_staff(request.user, VIEW, ADD)
    form = PresentationEntryForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        try:
            presentation = create_presentation(
                actor=request.user, data=form.entry_data(), synonyms=form.synonym_list(),
                reason=form.cleaned_data['reason'],
                acknowledge_duplicates=form.cleaned_data['acknowledge_duplicates'],
                session_auth_hash=request.session.get(HASH_SESSION_KEY))
        except DuplicateAcknowledgementRequired as exc:
            return _form_response(request, form, duplicates=exc.duplicates, status=409)
        except ManualEntryError as exc:
            form.add_error(None, str(exc))
        else:
            return redirect('staff_catalog_manual_detail', pk=presentation.pk)
    return _form_response(request, form)


@login_required(login_url='staff_login')
@require_http_methods(['GET', 'POST'])
def edit(request, pk):
    require_staff(request.user, VIEW, CHANGE)
    presentation = _get(pk)
    if request.method == 'POST':
        form = PresentationEntryForm(request.POST)
        if form.is_valid():
            try:
                update_presentation(
                    actor=request.user, presentation=presentation, data=form.entry_data(),
                    synonyms=form.synonym_list(), reason=form.cleaned_data['reason'],
                    acknowledge_duplicates=form.cleaned_data['acknowledge_duplicates'],
                    session_auth_hash=request.session.get(HASH_SESSION_KEY))
            except DuplicateAcknowledgementRequired as exc:
                return _form_response(request, form, duplicates=exc.duplicates, status=409, presentation=presentation)
            except ManualEntryError as exc:
                form.add_error(None, str(exc))
            else:
                return redirect('staff_catalog_manual_detail', pk=presentation.pk)
        return _form_response(request, form, presentation=presentation)
    return _form_response(request, PresentationEntryForm(initial=_initial(presentation)), presentation=presentation)


@login_required(login_url='staff_login')
@require_safe
def detail(request, pk):
    require_staff(request.user, VIEW)
    presentation = _get(pk)
    return render(request, 'staff/manual_detail.html', {
        **BASE_CONTEXT, 'presentation': presentation,
        'synonyms': list(presentation.synonyms.all()),
        'revisions': list(presentation.revisions.select_related('editor')[:50]),
        'possible_duplicates': find_duplicates(
            {field: getattr(presentation, field) for field in
             ('irc', 'name_fa', 'manufacturer', 'strength', 'dosage_form', 'package_description')},
            exclude_pk=presentation.pk),
        'can_change': request.user.has_perm(CHANGE)})


@login_required(login_url='staff_login')
@require_http_methods(['GET', 'POST'])
def csv_import(request):
    require_staff(request.user, VIEW, ADD)
    preview = request.session.get(SESSION_KEY)
    if request.method == 'POST' and request.POST.get('action') == 'confirm' and preview:
        with transaction.atomic():
            # Serialize confirmations of one session (double click, parallel
            # tab): a waiter then imports the first batch's rows as reported
            # duplicates instead of racing the write-time re-check. The lock is
            # released when this transaction commits or rolls back. Sessions
            # other than this one stay subject to the owner-gated IRC
            # uniqueness policy, which this view does not change.
            with connection.cursor() as cursor:
                cursor.execute(IMPORT_CONFIRM_LOCK,
                               [IMPORT_CONFIRM_LOCK_SCOPE + (request.session.session_key or '')])
            result = import_rows(actor=request.user, rows=preview['rows'], source_name=preview['source_name'],
                                 source_url=preview['source_url'], reason=preview['reason'],
                                 session_auth_hash=request.session.get(HASH_SESSION_KEY))
        del request.session[SESSION_KEY]
        return render(request, 'staff/manual_import.html', {**BASE_CONTEXT, 'result': result, 'form': None})
    form = ManualCsvImportForm(request.POST if request.method == 'POST' else None,
                               request.FILES if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        try:
            rows = parse_product_csv(form.cleaned_data['csv_file'])
        except IntakeError as exc:
            form.add_error(None, str(exc))
        else:
            preview = {'rows': rows, 'source_name': form.cleaned_data['source_name'],
                       'source_url': form.cleaned_data['source_url'], 'reason': form.cleaned_data['reason']}
            request.session[SESSION_KEY] = preview
    return render(request, 'staff/manual_import.html', {**BASE_CONTEXT, 'form': form, 'preview': preview})


@login_required(login_url='staff_login')
@require_POST
def csv_cancel(request):
    require_staff(request.user, VIEW, ADD)
    if request.POST.get('confirm') != '1':
        return HttpResponseBadRequest('Confirmation required.')
    request.session.pop(SESSION_KEY, None)
    return redirect('staff_catalog_manual_import')
