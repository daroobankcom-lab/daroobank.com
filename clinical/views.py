"""Public read-only clinical monograph views and JSON API endpoints."""
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_safe

from catalog.services import (MAX_QUERY_LENGTH, MAX_RESULTS, MAX_SEARCH_CANDIDATES, InvalidClinicalAudience,
                              InvalidSearchCursor, InvalidSearchQuery, search_clinical_publications)
from .models import ClinicalDraft
from .publications import (INTERACTION_LABELS_FA, INTERACTION_NOTICES_FA, RELATION_LABELS_FA,
                           effective_review_state, get_active_publication_for_public)
from .services import UNCERTAIN_INTERACTION_STATUSES

REVIEW_STATUS_LABELS_FA = {
    'current': 'معتبر تا سررسید بازنگری دوره‌ای',
    'overdue': 'سررسید بازنگری دوره‌ای گذشته و نیازمند بازبینی مجدد است',
    'revision_needed': 'نیازمند بازنگری و تهیه نسخه جدید اعلام شده است',
    'withdraw_recommended': 'توصیه به بازبینی فوری یا لغو انتشار ثبت شده است',
}


def serialize_monograph(publication, *, review_state=None):
    state = review_state or getattr(publication, 'effective_review_state', None) or effective_review_state(publication)
    return {
        'id': publication.pk,
        'version': publication.version_number,
        'supersedes_id': publication.supersedes_id,
        'subject': publication.subject,
        'audience': publication.audience,
        'title': publication.title,
        'statement': publication.statement,
        'interaction_status': publication.interaction_status,
        'interaction_verified': publication.interaction_status not in UNCERTAIN_INTERACTION_STATUSES,
        'interaction_notice': INTERACTION_NOTICES_FA[publication.interaction_status],
        'scope_notice': publication.scope_notice,
        'reference': {
            'title': publication.reference_title,
            'url': publication.reference_url,
            'location': publication.reference_location,
            'author': publication.reference_author,
            'version': publication.reference_version,
            'published_on': publication.reference_published_on.isoformat() if publication.reference_published_on else None,
            'accessed_on': publication.reference_accessed_on.isoformat() if publication.reference_accessed_on else None,
        },
        'citations': [
            {
                'title': entry['reference']['reference_title'],
                'url': entry['reference']['reference_url'],
                'location': entry['reference']['reference_location'],
                'author': entry['reference']['reference_author'],
                'version': entry['reference']['reference_version'],
                'published_on': entry['reference']['reference_published_on'],
                'accessed_on': entry['reference']['reference_accessed_on'],
                'relation': entry['reference']['relation'],
            }
            for entry in publication.citations_snapshot
        ],
        'reviewed_at': publication.reviewed_at.isoformat(),
        'published_at': publication.published_at.isoformat(),
        'next_review_due_on': state['due_on'].isoformat(),
        'review_status': state['status'],
        'review_overdue': state['overdue'],
    }


def _apply_privacy_headers(response):
    response['X-Robots-Tag'] = 'noindex, follow'
    response['Cache-Control'] = 'no-store'
    response['Referrer-Policy'] = 'no-referrer'
    return response


@require_safe
def monograph_detail(request, pk):
    publication, review_state = get_active_publication_for_public(pk)
    if publication is None:
        return _apply_privacy_headers(render(request, 'clinical_monograph_not_found.html', {
            'page_title': 'مطلب علمی یافت نشد | داروبانک',
            'description': 'مطلب علمی در دسترس نیست.',
            'noindex': True,
        }, status=404))
    citations = [
        {**entry['reference'], 'relation_label': RELATION_LABELS_FA.get(entry['reference']['relation'], 'رابطه نامشخص')}
        for entry in publication.citations_snapshot
    ]
    return _apply_privacy_headers(render(request, 'clinical_monograph_detail.html', {
        'page_title': f'{publication.title} | داروبانک',
        'description': f'مطلب علمی بررسی‌شده برای «{publication.subject}» با منبع و وضعیت بازنگری در داروبانک.',
        'noindex': True,
        'publication': publication,
        'review_state': review_state,
        'review_status_label': REVIEW_STATUS_LABELS_FA[review_state['status']],
        'interaction_label': INTERACTION_LABELS_FA[publication.interaction_status],
        'interaction_notice': INTERACTION_NOTICES_FA[publication.interaction_status],
        'interaction_uncertain': publication.interaction_status in UNCERTAIN_INTERACTION_STATUSES,
        'interaction_verified_none': publication.interaction_status == ClinicalDraft.INTERACTION_VERIFIED_NONE,
        'citations': citations,
    }))


@require_safe
def monograph_search_api(request):
    query = request.GET.get('q', '').strip()[:MAX_QUERY_LENGTH]
    audience = request.GET.get('audience', '')
    cursor = request.GET.get('cursor', '')
    try:
        results, next_cursor = search_clinical_publications(query, audience=audience, cursor=cursor)
        data = [serialize_monograph(pub) for pub in results]
        response = JsonResponse({
            'data': data,
            'meta': {
                'limit': MAX_RESULTS,
                'candidate_scan_limit': MAX_SEARCH_CANDIDATES,
                'pagination_available': True,
                'next_cursor': next_cursor,
            },
        })
    except InvalidClinicalAudience:
        response = JsonResponse({'error': {'code': 'invalid_audience', 'message': 'Audience filter must be patient or professional.'}}, status=400)
    except InvalidSearchQuery:
        response = JsonResponse({'error': {'code': 'invalid_query', 'message': 'Search query contains unsupported characters.'}}, status=400)
    except InvalidSearchCursor:
        response = JsonResponse({'error': {'code': 'invalid_cursor', 'message': 'Search cursor is invalid or expired; restart the search.'}}, status=400)
    return _apply_privacy_headers(response)


@require_safe
def monograph_detail_api(request, pk):
    publication, review_state = get_active_publication_for_public(pk)
    if publication is None:
        return _apply_privacy_headers(JsonResponse(
            {'error': {'code': 'not_found', 'message': 'Clinical monograph not found.'}},
            status=404,
        ))
    return _apply_privacy_headers(JsonResponse({'data': serialize_monograph(publication, review_state=review_state)}))
