"""Development-only staff views for owner manual catalog entry (AI-02).

These views never publish automatically: records created here start
unpublished, and the CSV aid creates only unpublished records while skipping
exact duplicates. External-source candidates remain a separate workflow.
"""
from django.contrib.auth import HASH_SESSION_KEY
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import IntegrityError, connection, transaction
from django.http import Http404, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from .duplicates import IDENTITY_FIELDS, blocking_duplicates, find_duplicates
from .intake import IntakeError, parse_product_csv
from .manual_entry import (ADD, CHANGE, VIEW, DuplicateAcknowledgementRequired, ManualEntryError,
                           create_presentation, import_rows, swap_irc, update_presentation, validate_entry_data)
from .intake import require_staff
from .irc_guard import is_duplicate_violation
from .manual_forms import LABELS, ManualCsvImportForm, PresentationEntryForm
from .models import PRESENTATION_EDITABLE_FIELDS, ProductPresentation
from .normalization import normalize_search

SESSION_KEY = 'manual_csv_preview'
STATUS_OPTIONS = (
    ('all', 'همه وضعیت‌ها'),
    ('published', 'منتشرشده'),
    ('unpublished', 'منتشرنشده'),
    ('verified', 'راستی‌آزمایی‌شده'),
    ('unverified', 'راستی‌آزمایی‌نشده'),
)
KIND_LABELS = {'irc': 'کد IRC یکسان', 'identity': 'هویت بسته یکسان', 'possible': 'شباهت احتمالی'}
IDENTITY_COMPARISON_FIELDS = ('name_fa', 'manufacturer', 'strength', 'dosage_form',
                              'package_description', 'irc')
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
    status = request.GET.get('status') or 'all'
    if status not in {value for value, _label in STATUS_OPTIONS}:
        status = 'all'
    if status == 'published':
        rows = rows.filter(published=True)
    elif status == 'unpublished':
        rows = rows.filter(published=False)
    elif status == 'verified':
        rows = rows.filter(verified_at__isnull=False)
    elif status == 'unverified':
        rows = rows.filter(verified_at__isnull=True)
    page = Paginator(rows, 20).get_page(request.GET.get('page', 1))
    return render(request, 'staff/manual_list.html', {
        **BASE_CONTEXT, 'page': page, 'q': query, 'status': status,
        'status_options': STATUS_OPTIONS,
        'can_add': request.user.has_perm(ADD),
        'has_filter': bool(normalize_search(query)) or status != 'all'})


def _display_value(value):
    return '' if value is None else str(value)


def _identity_comparison(presentation, form=None):
    """Current stored identity beside the form's values, for safe correction."""
    rows = []
    cleaned = getattr(form, 'cleaned_data', {}) if form is not None else {}
    for field in IDENTITY_COMPARISON_FIELDS:
        current = getattr(presentation, field)
        if form is not None and form.is_bound:
            new = cleaned[field] if field in cleaned else form.data.get(field, '')
        else:
            new = current
        rows.append({'field': field, 'label': LABELS[field],
                     'old': _display_value(current), 'new': _display_value(new),
                     'changed': _display_value(current) != _display_value(new)})
    current_synonyms = '\n'.join(presentation.synonyms.values_list('term', flat=True))
    if form is not None and form.is_bound:
        new_synonyms = cleaned.get('synonyms', form.data.get('synonyms', ''))
    else:
        new_synonyms = current_synonyms
    rows.append({'field': 'synonyms', 'label': 'مترادف‌ها',
                 'old': current_synonyms, 'new': _display_value(new_synonyms),
                 'changed': current_synonyms != _display_value(new_synonyms)})
    return rows


def _changed_value_display(value):
    if value is None:
        return '—'
    if isinstance(value, (list, tuple)):
        return '، '.join(str(item) for item in value) or '—'
    text = str(value)
    return text or '—'


def _revision_display(revision):
    """Render a revision JSON diff as labelled old → new rows, never raw Python."""
    changes = []
    for field, change in (revision.changes or {}).items():
        if not isinstance(change, dict):
            continue
        if field == 'duplicates_acknowledged':
            label = 'موارد تکراری تأییدشده'
        elif field == 'synonyms':
            label = 'مترادف‌ها'
        else:
            label = LABELS.get(field, field)
        changes.append({'field': field, 'label': label,
                        'old': _changed_value_display(change.get('old')),
                        'new': _changed_value_display(change.get('new'))})
    return {'revision': revision, 'changes': changes}


def _add_manual_error(form, exc):
    """Attach a service refusal to the right field, in Persian, without leaks.

    The final AI-02 service already translates known database refusals into
    ``ManualEntryError`` Persian messages; this view only routes the two
    length refusals to their fields and genericizes anything that smells like
    a raw driver/constraint name, so no database exception can reach the page.
    """
    text = str(exc)
    if isinstance(exc, IntegrityError):
        form.add_error(None, 'ذخیره رکورد ممکن نشد؛ مقادیر را بررسی و دوباره تلاش کنید.')
    elif '۸۰ نویسه' in text:
        form.add_error('irc', text)
    elif '۲۰۰ نویسه' in text or text.startswith('مترادف'):
        form.add_error('synonyms', text)
    elif any(marker in text for marker in ('catalog_', 'IntegrityError', 'duplicate key', 'violates')):
        form.add_error(None, 'ذخیره رکورد ممکن نشد؛ مقادیر را بررسی و دوباره تلاش کنید.')
    else:
        form.add_error(None, text)


def _form_response(request, form, *, duplicates=(), status=200, presentation=None):
    return render(request, 'staff/manual_form.html', {
        **BASE_CONTEXT, 'form': form, 'duplicates': duplicates, 'presentation': presentation,
        'kind_labels': KIND_LABELS,
        'identity_comparison': _identity_comparison(presentation, form) if presentation else [],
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
            _add_manual_error(form, exc)
        except IntegrityError as exc:
            _add_manual_error(form, exc)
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
                _add_manual_error(form, exc)
            except IntegrityError as exc:
                _add_manual_error(form, exc)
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
        'revisions': [_revision_display(revision) for revision in
                        presentation.revisions.select_related('editor')[:50]],
        'kind_labels': KIND_LABELS,
        'possible_duplicates': find_duplicates(
            {field: getattr(presentation, field) for field in
             ('irc', 'name_fa', 'manufacturer', 'strength', 'dosage_form', 'package_description')},
            exclude_pk=presentation.pk),
        'can_change': request.user.has_perm(CHANGE)})



@login_required(login_url='staff_login')
@require_http_methods(['GET', 'POST'])
def swap(request):
    """Exchange IRC codes of two records through the AI-02 service (patch 09).

    GET shows a small form (optionally prefilled from a detail page); POST
    delegates entirely to ``swap_irc`` so locking, acknowledgement and audit
    behaviour stay in one place. Refusals are shown as Persian messages on
    the form; nothing writes partially because the service is atomic.
    """
    require_staff(request.user, VIEW, CHANGE)
    error = ''
    if request.method == 'POST':
        try:
            first_pk = int(request.POST.get('first', ''))
            second_pk = int(request.POST.get('second', ''))
        except (TypeError, ValueError):
            return HttpResponseBadRequest('دو شماره رکورد معتبر انتخاب کنید.')
        if first_pk == second_pk:
            return HttpResponseBadRequest('دو رکورد متفاوت برای جابه‌جایی انتخاب کنید.')
        first = _get(first_pk)
        second = _get(second_pk)
        try:
            exchange = swap_irc(actor=request.user, first=first, second=second,
                                reason=(request.POST.get('reason') or '').strip(),
                                session_auth_hash=request.session.get(HASH_SESSION_KEY))
        except IntegrityError as exc:
            # A third holder of one code (for example an acknowledged
            # duplicate of it) makes the exchange inadmissible; the service
            # refuses at the database guard. Show a Persian refusal, never
            # the driver error.
            error = ('جابه‌جایی ممکن نشد؛ کد یکی از رکوردها نزد رکورد دیگری نیز ثبت شده است.'
                     if is_duplicate_violation(exc) else 'جابه‌جایی ممکن نشد؛ دوباره تلاش کنید.')
        except ManualEntryError as exc:
            text = str(exc)
            if any(marker in text for marker in ('catalog_', 'IntegrityError', 'duplicate key', 'violates')):
                error = 'جابه‌جایی ممکن نشد؛ دوباره تلاش کنید.'
            else:
                error = text
        else:
            return redirect('staff_catalog_manual_detail', pk=exchange['first'])
        context = {'first_pk': request.POST.get('first', ''), 'second_pk': request.POST.get('second', ''),
                   'reason_value': request.POST.get('reason', ''), 'error': error}
        return render(request, 'staff/manual_swap.html', {**BASE_CONTEXT, **context})
    context = {'first_pk': request.GET.get('first', ''), 'second_pk': request.GET.get('second', ''),
               'reason_value': '', 'error': ''}
    return render(request, 'staff/manual_swap.html', {**BASE_CONTEXT, **context})


def _preview_reason_text(message):
    text = str(message)
    parts = text.split()
    if len(parts) >= 3 and parts[0] == 'مقدار' and parts[1] == 'فیلد' and parts[2] in LABELS:
        parts[2] = LABELS[parts[2]]
        text = ' '.join(parts)
    return text


def _csv_preview_rows(rows, *, source_name, source_url):
    """Per-row preview against the current database and earlier rows of this file.

    Nothing is written here. The confirm step re-checks every row through
    ``import_rows`` in one transaction, so this preview can only ever be a
    prediction; it exists so the owner sees duplicates and invalid rows
    before confirming instead of only after.
    """
    preview, accepted = [], []
    for index, row in enumerate(rows, 1):
        item = {'row': index,
                'name_fa': row.get('name_fa', ''), 'manufacturer': row.get('manufacturer', ''),
                'strength': row.get('strength', ''), 'dosage_form': row.get('dosage_form', ''),
                'package_description': row.get('package_description', ''),
                'irc': row.get('irc', ''), 'status': 'ready',
                'status_label': 'آماده ساخت (منتشرنشده)', 'detail': ''}
        data = {field: '' for field in PRESENTATION_EDITABLE_FIELDS}
        data.update({field: row.get(field, '') for field in
                     ('name_fa', 'name_en', 'manufacturer', 'strength', 'dosage_form',
                      'package_description', 'irc')})
        data.update({'source_name': source_name, 'source_url': source_url,
                     'verified_at': None, 'published': False, 'package_quantity': None})
        try:
            cleaned = validate_entry_data(data)
        except ManualEntryError as exc:
            item.update({'status': 'invalid', 'status_label': 'نامعتبر؛ ساخته نمی‌شود',
                         'detail': _preview_reason_text(exc)})
            preview.append(item)
            continue
        duplicates = blocking_duplicates(cleaned)
        if duplicates:
            first = duplicates[0]
            item.update({'status': 'duplicate', 'status_label': 'تکراری دقیق؛ ساخته نمی‌شود',
                         'detail': (f"نسبت به رکورد #{first['presentation'].pk} "
                                    f"({KIND_LABELS.get(first['kind'], first['kind'])})")})
            preview.append(item)
            continue
        irc_normalized = normalize_search(cleaned['irc'] or '')
        identity = tuple(normalize_search(cleaned[field]) for field in IDENTITY_FIELDS)
        batch_duplicate = None
        for accepted_index, accepted_data in accepted:
            if irc_normalized and normalize_search(accepted_data['irc'] or '') == irc_normalized:
                batch_duplicate = (accepted_index, 'irc')
                break
            if tuple(normalize_search(accepted_data[field]) for field in IDENTITY_FIELDS) == identity:
                batch_duplicate = (accepted_index, 'identity')
                break
        if batch_duplicate:
            item.update({'status': 'duplicate', 'status_label': 'تکراری دقیق؛ ساخته نمی‌شود',
                         'detail': (f"نسبت به ردیف قبلی {batch_duplicate[0]} "
                                    f"({KIND_LABELS.get(batch_duplicate[1], batch_duplicate[1])})")})
        else:
            accepted.append((index, cleaned))
        preview.append(item)
    return preview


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
        for skipped in result['skipped']:
            if skipped.get('reason') != 'duplicate':
                skipped['reason'] = _preview_reason_text(skipped.get('reason', ''))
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
    preview_rows = (_csv_preview_rows(preview['rows'], source_name=preview['source_name'],
                                      source_url=preview['source_url'])
                    if preview else [])
    return render(request, 'staff/manual_import.html',
                  {**BASE_CONTEXT, 'form': form, 'preview': preview, 'preview_rows': preview_rows})


@login_required(login_url='staff_login')
@require_POST
def csv_cancel(request):
    require_staff(request.user, VIEW, ADD)
    if request.POST.get('confirm') != '1':
        return HttpResponseBadRequest('برای لغو پیش‌نمایش باید تأیید کنید.')
    request.session.pop(SESSION_KEY, None)
    return redirect('staff_catalog_manual_import')
