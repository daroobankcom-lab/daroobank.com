"""Persian wording for stored codes. An unlisted code is shown as unknown, never as success."""
UNKNOWN = 'نامشخص'
KINDS = {
    'baseline': 'خط مبنای نخستین مقایسه', 'new_entry': 'ورودی احتمالاً جدید', 'registration_changed': 'تغییر شناسه ثبت',
    'brand_changed': 'تغییر نام یا برند', 'manufacturer_changed': 'تغییر سازنده یا صاحب پروانه',
    'details_changed': 'تغییر شکل، قدرت یا بسته', 'status_changed': 'تغییر وضعیت در منبع',
    'removed': 'دیگر در منبع فهرست نشده', 'reappeared': 'دوباره در منبع فهرست شده',
    'catalog_conflict': 'اختلاف با کاتالوگ داخلی', 'duplicate_key': 'ردیف‌های تکراری ناسازگار',
    'schema_changed': 'تغییر ساختار منبع', 'check_failed': 'بررسی ناموفق یا ناقص',
    'check_held': 'بررسی در انتظار تصمیم', 'access_blocked': 'دسترسی مجاز نیست',
}
LEVELS = {'high': 'زیاد', 'medium': 'متوسط', 'low': 'کم'}
ACTIONS = {
    'review_unmatched': 'ورودی‌های بدون تطبیق را با کاتالوگ دستی مقایسه کنید.',
    'consider_manual_entry': 'منبع را بررسی کنید؛ در صورت تأیید، دارو فقط به‌صورت دستی ثبت شود.',
    'verify_identifier': 'شناسه را در منبع رسمی و کاتالوگ بررسی کنید؛ هیچ مقداری خودکار تغییر نکرده است.',
    'verify_record': 'مقدار منبع را با رکورد دستی مقایسه کنید و در صورت لزوم دستی اصلاح کنید.',
    'verify_status': 'وضعیت را از مرجع رسمی استعلام کنید؛ نبودن در فهرست به معنی ممنوعیت یا ناامنی دارو نیست.',
    'ask_source': 'ناسازگاری را از ارائه‌دهنده منبع پیگیری کنید.',
    'review_mapping': 'ساختار جدید و نگاشت ستون‌ها را پیش از بررسی بعدی بازبینی کنید.',
    'retry_or_contact': 'علت خطا را بررسی و در زمان مجاز دوباره تلاش کنید یا با منبع تماس بگیرید.',
    'decide_held': 'جزئیات بررسی را ببینید و آن را آزاد یا کنار بگذارید.',
    'renew_access': 'مدرک و مجوز دسترسی را بازبینی کنید؛ تا آن زمان بررسی انجام نمی‌شود.',
}
CODES = {
    'access_undetermined': 'روش دسترسی مجاز مشخص نشده', 'source_disabled': 'منبع غیرفعال است',
    'authorization_missing': 'مجوزی ثبت نشده', 'authorization_withdrawn': 'مجوز لغو شده',
    'authorization_not_started': 'مجوز هنوز شروع نشده', 'authorization_expired': 'مجوز پایان یافته',
    'authorization_scope_changed': 'مسیر یا فیلدهای مجاز تغییر کرده؛ مجوز جدید لازم است',
    'claim_invalid': 'ادعای حقوقی پشتیبان ناسازگار است', 'claim_scope_missing': 'ادعا دامنه جمع‌آوری و ذخیره ندارد',
    'claim_dates': 'امروز خارج از بازه ادعاست', 'claim_unreviewed': 'ادعا بازبینی نشده',
    'claim_not_supported': 'آخرین بازبینی، ادعا را پشتیبانی نمی‌کند', 'interrupted': 'اجرا نیمه‌کاره قطع شد',
    'authorization_changed': 'مجوز هنگام بررسی با مجوز دیگری جایگزین شد',
    'configuration_changed': 'پیکربندی هنگام بررسی تغییر کرد', 'incomplete_delivery': 'داده دریافتی کامل نیست',
    'empty_result': 'پاسخ یا فایل خالی', 'no_usable_rows': 'هیچ ردیف قابل استفاده‌ای نبود',
    'missing_columns': 'ستون موردنیاز وجود ندارد', 'invalid_columns': 'ستون‌ها نامعتبر یا تکراری‌اند',
    'too_many_rows': 'تعداد ردیف بیش از حد', 'file_too_large': 'حجم بیش از حد', 'unreadable_file': 'فایل خوانده نشد',
    'invalid_encoding_or_csv': 'CSV یا کدگذاری نامعتبر', 'invalid_json': 'JSON نامعتبر',
    'unexpected_structure': 'ساختار پاسخ مطابق قرارداد نیست', 'source_changed_during_read': 'منبع هنگام خواندن تغییر کرد',
    'pagination_loop': 'صفحه‌بندی پایان نیافت', 'rate_limited': 'محدودیت تعداد درخواست', 'source_error': 'خطای سرویس منبع',
    'access_denied': 'منبع دسترسی را رد کرد', 'redirect_refused': 'تغییر مسیر پذیرفته نشد',
    'unexpected_response': 'پاسخ غیرمنتظره', 'unexpected_content_type': 'نوع محتوای غیرمنتظره',
    'truncated_response': 'پاسخ ناقص', 'certificate_invalid': 'گواهی TLS نامعتبر', 'timeout': 'پایان مهلت پاسخ',
    'connection_failed': 'اتصال برقرار نشد', 'address_not_public': 'نشانی عمومی نیست', 'internal_error': 'خطای داخلی',
    'too_many_rejected_rows': 'ردیف‌های نامعتبر بیش از حد', 'unexpected_drop': 'کاهش ناگهانی ورودی‌ها',
    'mass_change': 'تغییر هم‌زمان بخش بزرگی از ورودی‌ها', 'older_content': 'محتوای یک فایل قدیمی‌تر',
    'superseded': 'با بررسی جدیدتر جایگزین شد',
}
STATES = {
    'running': 'در حال اجرا', 'applied': 'مقایسه شد', 'duplicate': 'همان محتوای قبلی', 'partial': 'ناقص؛ مقایسه نشد',
    'held': 'در انتظار تصمیم', 'discarded': 'کنار گذاشته شد', 'failed': 'ناموفق', 'refused': 'رد شد؛ دسترسی مجاز نیست',
}
HEALTH = {
    'blocked': 'مسدود', 'held': 'در انتظار تصمیم', 'never_checked': 'هنوز بررسی نشده', 'failing': 'آخرین بررسی ناموفق',
    'overdue': 'دیرتر از برنامه', 'healthy': 'به‌روز',
}
METHODS = {'undetermined': 'نامشخص؛ بدون دسترسی', 'file_csv': 'فایل CSV مجاز', 'file_json': 'فایل JSON مجاز',
           'api_json': 'API مجاز (HTTPS/JSON)'}
COVERAGE = {'full_snapshot': 'فهرست کامل در هر نوبت', 'incremental': 'فقط ورودی‌های تغییرکرده'}
AUTHORIZATIONS = {'allow': 'مجوز بررسی', 'withdraw': 'لغو مجوز'}
REVIEWS = {'acknowledge': 'دیده شد؛ همچنان باز', 'confirm': 'مرتبط؛ پیگیری دستی لازم است',
           'false_positive': 'هشدار نادرست', 'resolve': 'دستی رسیدگی شد'}
CHANGES = {'registered': 'ثبت منبع', 'configured': 'تغییر پیکربندی', 'hold_released': 'آزاد کردن بررسی',
           'hold_discarded': 'کنار گذاشتن بررسی'}
MATCHES = {
    'identifier': 'تطبیق با IRC', 'conflict': 'IRC یکسان با مشخصات متفاوت', 'ambiguous': 'چند رکورد با همین IRC',
    'attributes': 'تطبیق احتمالی با مشخصات', 'possible': 'فقط شباهت نام', 'none': 'رکوردی پیدا نشد',
}
FIELDS = {
    'record_id': 'شناسه رکورد در منبع', 'irc': 'کد IRC', 'name_fa': 'نام فارسی', 'name_en': 'نام انگلیسی', 'brand': 'برند',
    'manufacturer': 'سازنده', 'license_holder': 'صاحب پروانه', 'dosage_form': 'شکل دارویی', 'strength': 'قدرت',
    'package': 'بسته', 'status': 'وضعیت نگاشت‌شده', 'status_raw': 'وضعیت عیناً در منبع', 'name': 'نام',
}
STATUS_VALUES = {'active': 'فعال در منبع', 'suspended': 'تعلیق‌شده در منبع', 'withdrawn': 'لغوشده در منبع',
                 'unknown': UNKNOWN}


def label(table, code):
    return table.get(code, UNKNOWN)
