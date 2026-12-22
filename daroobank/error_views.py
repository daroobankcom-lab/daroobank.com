"""Persian error pages that never depend on the request, the account or the database.

A denial must stay byte-identical for every account and whether or not the row
exists (ADR 0201 and `test_staff_denial_parity.py`), so these pages are rendered
without a request: no current navigation item, no account state, no echoed path,
no exception text and no reason.
"""
from django.conf import settings
from django.http import HttpResponse
from django.template.loader import render_to_string
from django.views import csrf

PAGES = {
    'bad_request': (400, 'درخواست قابل پردازش نیست',
                    'نشانی یا داده ارسال‌شده معتبر نیست. نشانی را بررسی کنید یا از صفحه اصلی دوباره شروع کنید.'),
    'forbidden': (403, 'به این بخش دسترسی ندارید',
                  'این حساب مجوز مشاهده این بخش یا انجام این کار را ندارد. اگر به آن نیاز دارید، '
                  'از مسئول سامانه بخواهید دسترسی حساب را بررسی کند.'),
    'csrf': (403, 'فرم دیگر معتبر نیست',
             'برای حفظ امنیت، این درخواست انجام نشد و چیزی ثبت نشد. صفحه قبل را دوباره بارگذاری کنید '
             'و فرم را بفرستید. فعال بودن کوکی‌های مرورگر لازم است.'),
    'not_found': (404, 'صفحه پیدا نشد',
                  'نشانی اشتباه است یا صفحه دیگر در دسترس نیست. نبود صفحه به معنی نبود، ایمنی یا '
                  'وضعیت تأیید یک دارو نیست.'),
    'server_error': (500, 'خطایی در سامانه رخ داد',
                     'درخواست کامل نشد. اگر در حال ثبت اطلاعات بودید، پیش از تکرار بررسی کنید که ثبت شده است یا نه.'),
}


def _page(name):
    status, heading, message = PAGES[name]
    return HttpResponse(render_to_string('error_page.html', {
        'page_title': f'{heading} | داروبانک', 'description': 'این صفحه در دسترس نیست.', 'noindex': True,
        'error_code': name, 'heading': heading, 'message': message,
    }), status=status)


def bad_request(request, exception=None):
    return _page('bad_request')


def permission_denied(request, exception=None):
    return _page('forbidden')


def page_not_found(request, exception=None):
    return _page('not_found')


def server_error(request):
    try:
        return _page('server_error')
    except Exception:
        # The page itself is what failed. A handler that raises would leave the
        # visitor with the server's own untranslated message.
        return HttpResponse('<!doctype html><html lang="fa" dir="rtl"><meta charset="utf-8">'
                            '<title>خطا</title><h1>خطایی در سامانه رخ داد</h1></html>', status=500)


def csrf_failure(request, reason=''):
    if settings.DEBUG:
        return csrf.csrf_failure(request, reason)  # Developers keep Django's diagnosis.
    return _page('csrf')
