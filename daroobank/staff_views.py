"""Read-only navigation and bounded queue counts for the development-only staff workspace."""
from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_safe

from catalog.models import ProductCandidate, ProductPresentation
from catalog.services import public_candidates
from ingestion.receipts import visible_kinds
from ingestion.staff_views import VIEW_PERMS as WINDOW_VIEW_PERMS
from pricing.models import PriceCandidate, PriceObservation
from sources.models import SourceClaim

COUNT_LIMIT = 1000
EXPIRY_NOTICE_DAYS = 30


def _metric(label, rows, route=None, query='', attention=False):
    """Count at most COUNT_LIMIT rows, so a long queue cannot make the workspace slow."""
    counted = rows.order_by()[:COUNT_LIMIT + 1].count()
    return {'label': label, 'value': f'{COUNT_LIMIT:,}+' if counted > COUNT_LIMIT else f'{counted:,}',
            'attention': attention and counted > 0,
            'url': reverse(route) + (f'?{query}' if query else '') if route else ''}


def workspace_summary(user):
    """Current catalog, price and source counts this account may already read."""
    sections = []
    catalog = []
    if user.has_perm('catalog.view_productcandidate'):
        catalog.append(_metric('نامزد بدون بازبینی', ProductCandidate.objects.filter(reviews__isnull=True),
                               'staff_products', 'status=pending'))
    if user.has_perm('catalog.view_productpresentation'):
        catalog.append(_metric('فرآورده منتشرشده', public_candidates()))
        catalog.append(_metric('فرآورده منتشرنشده', ProductPresentation.objects.filter(published=False)))
    if catalog:
        sections.append({'id': 'catalog', 'title': 'کاتالوگ', 'metrics': catalog})
    prices = []
    if user.has_perm('pricing.view_pricecandidate'):
        candidates = PriceCandidate.objects.all()
        prices += [
            _metric('نامزد بدون بازبینی', candidates.filter(reviews__isnull=True), 'staff_prices', 'review=pending'),
            _metric('تطبیق مبهم هنگام ورود', candidates.filter(match_status=PriceCandidate.MATCH_AMBIGUOUS),
                    'staff_prices', 'status=ambiguous', attention=True),
            _metric('بدون تطبیق هنگام ورود', candidates.filter(match_status=PriceCandidate.MATCH_UNMATCHED),
                    'staff_prices', 'status=unmatched', attention=True),
        ]
    if user.has_perm('pricing.view_priceobservation'):
        observations = PriceObservation.objects.all()
        prices += [
            _metric('قیمت در انتظار تأیید', observations.filter(status=PriceObservation.STATUS_SUBMITTED)),
            _metric('تأییدشده و منتشرنشده', observations.filter(status=PriceObservation.STATUS_APPROVED)),
            _metric('تغییر غیرعادی منتشرنشده', observations.filter(anomaly_flagged=True).exclude(
                status=PriceObservation.STATUS_PUBLISHED), attention=True),
        ]
    if prices:
        sections.append({'id': 'prices', 'title': 'قیمت‌ها', 'metrics': prices})
    if user.has_perm('sources.view_sourceclaim'):
        today = timezone.localdate()
        claims = SourceClaim.objects.all()
        sections.append({'id': 'sources', 'title': 'منابع', 'metrics': [
            _metric('ادعای بدون بازبینی', claims.filter(reviews__isnull=True), 'staff_sources', 'status=pending'),
            _metric('ادعای منقضی', claims.filter(expires_on__lt=today),
                    'staff_source_date_inspection', 'category=expired', attention=True),
            _metric(f'پایان اعتبار تا {EXPIRY_NOTICE_DAYS} روز دیگر', claims.filter(
                expires_on__gte=today, expires_on__lte=today + timedelta(days=EXPIRY_NOTICE_DAYS)), attention=True),
        ]})
    return sections


@login_required(login_url='staff_login')
@require_safe
def workspace(request):
    user = request.user
    if not user.is_active or not user.is_staff:
        raise PermissionDenied
    # Navigation is only a convenience: each destination enforces its own
    # authorization and the staff middleware independently gates all /staff/.
    destinations = [
        ('catalog.view_productcandidate', 'staff_products', 'نامزدهای فرآورده', 'داده‌های مرحله‌ای برای بررسی اولیه.'),
        ('pricing.view_pricecandidate', 'staff_prices', 'نامزدهای قیمت', 'داده‌های مرحله‌ای قیمت، بدون انتشار.'),
        ('pricing.view_pricecandidate', 'staff_price_observations', 'صف به‌روزرسانی قیمت', 'مشاهده‌های در انتظار تصمیم و تطبیق‌های ردشده.'),
        ('sources.view_sourceclaim', 'staff_sources', 'ادعاهای منبع', 'ادعاهای داخلی درباره منابع و مجوزها.'),
        ('sources.view_sourceintelligence', 'staff_intelligence', 'پایش منابع رسمی', 'یافته‌ها، بررسی‌های ناموفق و مجوز منابع؛ بدون تغییر خودکار کاتالوگ.'),
        ('clinical.view_clinicaldraft', 'staff_clinical_drafts', 'پیش‌نویس‌های علمی', 'گزاره‌های ساختگی و بررسی مقدماتی.'),
        ('catalog.view_identityworkspace', 'staff_identity_list', 'هویت ساختگی کاتالوگ', 'ساختار آزمایشی ماده، فرآورده و بسته.'),
        ('catalog.view_productpresentation', 'staff_catalog_quality', 'بازرسی کاتالوگ', 'بررسی محدود فنی رکوردهای کاتالوگ.'),
    ]
    # These are existing queue filters, not counts or a new review state.
    pending_filters = {'staff_products': 'status=pending', 'staff_prices': 'review=pending',
                       'staff_sources': 'status=pending', 'staff_clinical_drafts': 'status=pending'}
    links = [{'route': route, 'label': label, 'description': description,
              'pending_filter': pending_filters.get(route)}
             for permission, route, label, description in destinations if user.has_perm(permission)]
    if user.has_perm('clinical.view_clinicaldraft') and (
        user.has_perm('clinical.publish_clinicaldraft') or user.has_perm('clinical.review_clinicaldraft')
    ):
        links.append({'route': 'staff_clinical_publications', 'label': 'محتوای علمی منتشرشده',
                      'description': 'فهرست مطالب علمی منتشرشده، لغو انتشار و سررسید بازنگری دوره‌ای.'})
    if visible_kinds(user):
        links.append({'route': 'staff_import_receipts', 'label': 'رسیدهای ورود فایل',
                      'description': 'خلاصه ورودهای قابل مشاهده بر اساس دسترسی.'})
    if any(user.has_perm(permission) for permission in WINDOW_VIEW_PERMS):
        links.append({'route': 'staff_ingestion_window', 'label': 'پنجره جمع‌آوری',
                      'description': 'محاسبه آزمایشی زمان؛ بدون اجرای جمع‌آوری.'})
    return render(request, 'staff/workspace.html', {
        'page_title': 'فضای داخلی | داروبانک', 'description': 'راهنمای بخش‌های داخلی آزمایشی.',
        'private_staff': True, 'noindex': True, 'links': links, 'summary': workspace_summary(user),
    })
