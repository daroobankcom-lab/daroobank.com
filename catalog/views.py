import json
from pathlib import Path

from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_safe
from pricing.models import PriceObservation
from .services import (MAX_QUERY_LENGTH, MAX_RESULTS, MAX_SEARCH_CANDIDATES, InvalidSearchCursor, InvalidSearchQuery,
                       get_public_presentation, is_public_presentation, public_candidates,
                       search_clinical_publications, search_product_page, serialize_presentation)

SITE_URL = 'https://daroobank.com'
MAX_PUBLISHED_PRICES = 100
MAX_PRODUCT_PRICES = 5

def render_page(request, template, *, title, description, canonical=None, noindex=False, **context):
    response = render(request, template, {'page_title': title, 'description': description, 'canonical': canonical, 'noindex': noindex, **context})
    if noindex:
        response['X-Robots-Tag'] = 'noindex, follow'
    return response

@require_safe
def home(request):
    return render_page(request, 'home.html', title='داروبانک | مرجع اطلاعات دارویی', description='داروبانک، بستری در حال توسعه برای اطلاعات دارویی و داده‌های قابل پیگیری بازار دارو.', canonical=SITE_URL + '/')

@require_safe
def search(request):
    from clinical.models import ClinicalDraft
    from clinical.publications import INTERACTION_LABELS_FA
    from clinical.services import UNCERTAIN_INTERACTION_STATUSES

    query = request.GET.get('q', '').strip()[:MAX_QUERY_LENGTH]
    cursor = request.GET.get('cursor', '')
    try:
        results, next_cursor = search_product_page(query, cursor)
        clinical_results = [] if cursor else search_clinical_publications(query)[0]
        for pub in clinical_results:
            pub.interaction_label = INTERACTION_LABELS_FA[pub.interaction_status]
            pub.interaction_uncertain = pub.interaction_status in UNCERTAIN_INTERACTION_STATUSES
            pub.interaction_verified_none = pub.interaction_status == ClinicalDraft.INTERACTION_VERIFIED_NONE
        response = render_page(
            request, 'search.html', title='جست‌وجوی دارو | داروبانک',
            description='جست‌وجو در اطلاعات دارویی منتشرشده داروبانک.', noindex=True,
            query=query, results=results, next_cursor=next_cursor, clinical_results=clinical_results,
        )
    except InvalidSearchQuery:
        response = render(request, 'search_query_error.html', {
            'page_title': 'عبارت نامعتبر | داروبانک', 'description': 'عبارت جست‌وجو قابل پردازش نیست.',
            'noindex': True,
        }, status=400)
        response['X-Robots-Tag'] = 'noindex, follow'
    except InvalidSearchCursor:
        response = render(request, 'search_cursor_error.html', {
            'page_title': 'ادامه جست‌وجو | داروبانک', 'description': 'ادامه جست‌وجو در دسترس نیست.',
            'noindex': True, 'query': query,
        }, status=400)
        response['X-Robots-Tag'] = 'noindex, follow'
    response['Cache-Control'] = 'no-store'
    response['Referrer-Policy'] = 'no-referrer'
    return response

@require_safe
def prices(request):
    # A published observation is public only while its package also passes the
    # current public-catalog predicate. The SQL prefilter avoids fetching rows
    # for obviously ineligible packages; the Python predicate is the final
    # fail-closed check for malformed fields that SQL cannot represent.
    published = PriceObservation.objects.filter(
        status=PriceObservation.STATUS_PUBLISHED,
        package_id__in=public_candidates().values('pk'),
    ).select_related('package').order_by('-published_at', '-pk')
    observations = []
    total = 0
    # Stream in chunks rather than materializing an unbounded result list.
    # Count and limit only after eligibility is known, so ineligible rows cannot
    # consume the display slots or inflate the public total.
    for observation in published.iterator(chunk_size=MAX_PUBLISHED_PRICES):
        if not is_public_presentation(observation.package):
            continue
        total += 1
        if len(observations) < MAX_PUBLISHED_PRICES:
            observations.append(observation)
    return render_page(request, 'prices.html', title='قیمت دارو | داروبانک', description='وضعیت توسعه و انتشار قیمت دارو در داروبانک.', noindex=True, observations=observations, observation_total=total, observation_limit=MAX_PUBLISHED_PRICES)

@require_safe
def about(request):
    return render_page(request, 'about.html', title='درباره داروبانک', description='درباره رویکرد داروبانک به اطلاعات دارویی و شفافیت منابع.', canonical=SITE_URL + '/about/')

@require_safe
def robots(request):
    return HttpResponse('User-agent: *\nAllow: /\nSitemap: https://daroobank.com/sitemap.xml\n', content_type='text/plain; charset=utf-8')

@require_safe
def sitemap(request):
    # Only substantive, stable pages; search and coming-soon pages are noindex.
    return HttpResponse('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://daroobank.com/</loc></url><url><loc>https://daroobank.com/about/</loc></url></urlset>', content_type='application/xml; charset=utf-8')

@require_safe
def search_api(request):
    query = request.GET.get('q', '').strip()[:MAX_QUERY_LENGTH]
    try:
        results, next_cursor = search_product_page(query, request.GET.get('cursor', ''))
        data = [serialize_presentation(product) for product in results]
        response = JsonResponse({'data': data, 'meta': {
            'limit': MAX_RESULTS, 'candidate_scan_limit': MAX_SEARCH_CANDIDATES,
            'pagination_available': True, 'next_cursor': next_cursor,
        }})
    except InvalidSearchQuery:
        response = JsonResponse({'error': {'code': 'invalid_query', 'message': 'Search query contains unsupported characters.'}}, status=400)
    except InvalidSearchCursor:
        response = JsonResponse({'error': {'code': 'invalid_cursor', 'message': 'Search cursor is invalid or expired; restart the search.'}}, status=400)
    response['X-Robots-Tag'] = 'noindex, follow'
    response['Cache-Control'] = 'no-store'
    response['Referrer-Policy'] = 'no-referrer'
    return response


@require_safe
def presentation_detail(request, pk):
    try:
        product = get_public_presentation(pk)
    except Http404:
        response = render(request, 'presentation_not_found.html', {
            'page_title': 'فرآورده یافت نشد | داروبانک', 'description': 'صفحه در دسترس نیست.', 'noindex': True,
        }, status=404)
        response['X-Robots-Tag'] = 'noindex, follow'
        response['Cache-Control'] = 'no-store'
        response['Referrer-Policy'] = 'no-referrer'
        return response
    # Published observations only, and only for this exact package.
    published_prices = PriceObservation.objects.filter(
        package_id=product.pk, status=PriceObservation.STATUS_PUBLISHED).order_by('-published_at', '-pk')[:MAX_PRODUCT_PRICES]
    response = render_page(
        request, 'presentation_detail.html', title=f'{product.name_fa} | داروبانک',
        description='مشخصات فرآورده و بسته‌بندی و منبع ثبت‌شده در داروبانک.',
        noindex=True, product=product, prices=list(published_prices),
    )
    response['Cache-Control'] = 'no-store'
    response['Referrer-Policy'] = 'no-referrer'
    return response


@require_safe
def presentation_api(request, pk):
    try:
        product = get_public_presentation(pk)
        response = JsonResponse({'data': serialize_presentation(product)})
    except Http404:
        response = JsonResponse({'error': {'code': 'not_found', 'message': 'Presentation not found.'}}, status=404)
    response['X-Robots-Tag'] = 'noindex, follow'
    response['Cache-Control'] = 'no-store'
    response['Referrer-Policy'] = 'no-referrer'
    return response


@require_safe
def openapi_document(request):
    # Bundled, static contract for implemented public endpoints only.
    path = Path(__file__).resolve().parent.parent / 'docs' / 'openapi.json'
    with path.open(encoding='utf-8') as stream:
        document = json.load(stream)
    response = JsonResponse(document)
    response['X-Robots-Tag'] = 'noindex, follow'
    response['Cache-Control'] = 'no-store'
    response['Referrer-Policy'] = 'no-referrer'
    return response
