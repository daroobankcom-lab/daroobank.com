# گزارش نهایی یکپارچه‌سازی UI — پذیرش مرورگر محلی

## A) مبنای مشترک دقیق (SHA/tree)

- برنچ یکپارچه‌سازی: `arena/81b003b2-daroobank-com`
- HEAD فعلی remote (راستی‌آزمایی‌شده در 2026-12-31T18:50Z با `ls-remote`):
  `691b965b608b323a37ea6715bc5cf45e348f7606`
- Tree: `70fcf2efc5e198215c31d91e21992f0d31183f6b`
- درخت پیشنهادی یکپارچه‌شده UI: `arena/ai01-ui-hardening` =
  همان مبنای بالا + پچ UI (HEAD کد `bca3257…`، tree نهایی مستندات
  در بند L). هیچ تغییر اجباری در نام برنچ نشست پلتفرم ایجاد نشد؛
  تاریخچه دست‌نخورده، بدون force-push و بدون دست‌کاری `main`.

## B) وضعیت یکپارچه‌شدن کامیت‌های قبلی

- `bca32576754a58ab4b5b406dbc806d880579a348` (کد سخت‌سازی UI) و
  `d398bb35e9295392ef1331cd9eb755fc61617e3a` (گزارش/شواهد):
  **هنوز در `arena/81b003b2-daroobank-com` ادغام نشده‌اند**
  (`git merge-base --is-ancestor` = NO؛ برنچ یکپارچه‌سازی بدون تغییر
  روی `691b965` مانده است).
- برنچ hardening دقیقاً **۲ کامیت جلو و ۰ کامیت عقب** نسبت به مبنا
  است؛ هیچ تغییر تکراری ایجاد نشد. اقدام لازم AI-00: cherry-pick یا
  merge همین دو کامیت روی مبنای فعلی فریز (بند K).

## C) فایل‌های تغییریافته در این مأموریت

- **هیچ تغییر کدی لازم نبود** و هیچ فایل برنامه‌ای دست نخورد
  (بازبینی کامل روی درخت hardening نقص UI معناداری نیافت؛ ساختن
  تغییر بی‌دلیل خلاف بند ۱۰ مأموریت است).
- فقط کامیت مستندات/شواهد این گزارش اضافه شد (بند L).

## D) فهرست کامل routeها و پوشش

URLconf روی درخت نهایی با پذیرش قبلی مقایسه شد: **۷۴ route،
کاملاً یکسان** (۱۵ عمومی، ۵۹ staff). جدول وضعیت هر route برای
پنج نقش (anon/allstaff/reviewer/owner/viewer) در شواهد قبلی
ثبت شده و URLconf اکنون یکسان تأیید شد؛ صفحات کلیدی امروز در
مرورگر دوباره پوشش داده شدند (بند G).

عمومی: خانه `''`، جست‌وجو `search/`، جزئیات فرآورده
`products/<pk>/`، فهرست قیمت `prices/`، درباره `about/`، جزئیات
بالینی `clinical/<pk>/`،search API و clinical API، healthهای
opt-in (پیش‌فرض 404 fail-closed)، robots/sitemap.

Staff: login/logout، workspace، پنجره ingestion، رسیدهای import و
بازرسی manifest، صفحات بالینی (پیش‌نویس/انتشار/بازبینی/lineage —
فقط بارگذاری؛ هیچ محتوای بالینی ساخته یا فعال نشد)، منابع و
ادعاهای حقوقی، هویت کاتالوگ، کیفیت کاتالوگ، ورود دستی و CSV و swap،
صف فرآورده و بازبینی، صف قیمت و بازبینی، مشاهده‌های قیمت و اکشن،
promote.

یافته: **صفحه عمومی پشتیبانی/درخواست اصلاح وجود ندارد** (در
URLconf نیست)؛ دکمه ساختگی اضافه نشد. اگر مالک چنین صفحه‌ای
می‌خواهد، route و backend آن متعلق به دامنه‌های دیگر است (بند K).

## E) نتایج responsive (320/360/390/768/1024/1440)

در هر ۶ عرض × دو حالت ورودی (coarse و fine): هیچ overflow افقی در
سطح سند و سطح عنصر (اسکن element-level، به‌جز عناصر absolute ثابت)
روی home/search/detail/prices/manual-list/ingestion یافت نشد.
برگشت hero در 360 (با لود کامل فونت Vazirmatn) تمیز و منطبق با
baseline است.

## F) رفتار coarse-pointer در عرض‌های بزرگ (جدید در این مأموریت)

با `pointer: coarse` واقعی در Chromium در 1024 و 1440:

- فونت اینپوت جست‌وجو: **16px** (هر دو عرض)
- ارتفاع لینک‌های ناوبری: 91px؛ CTA: 47px
- فیلتر دستی staff: اینپوت/select ‏**16px با ارتفاع 48px**
- هیچ overflow عنصری در 1024/1440

یعنی تبلت landscape و لپ‌تاپ لمسی هم از همان safeguardها بهره می‌برند،
بدون تغییر رندر دسکتاپ غیرلمسی (13px/12px فقط در fine-pointer باقی ماند).

## G) نتایج مرورگر و گردش‌کارها

- harness بازبینی نهایی (امروز، روی درخت hardening): **155 PASS / 0 FAIL**
  — شامل پایش console error و failed request در همه صفحات (هیچ‌کدام یافت نشد).
- سوییت canonical پروژه (`daroobank.test_browser` + `smoke.cjs`):
  **Ran 1 test — OK** روی درخت نهایی (با `browser_test_settings`).
- تست‌های manual UI کاتالوگ: **۲۲ تست — OK**.
- گردش‌های دستی مرورگر: جست‌وجو و نتایج، جزئیات فرآورده، قیمت‌ها
  (F-03: مشاهده منتشرشده روی بسته پیش‌نویس در عمومی دیده نمی‌شود)،
  ورود/خروج، ساخت/ویرایش دستی، فیلترها، پیش‌نمایش و لغو CSV (F-1)،
  صف قیمت و رد با دلیل (تأیید در DB)، ساخت ادعای منبع از UI،
  پنجره ingestion با شش `staff-break`. مسیرهای POST-only در برابر
  GET به‌درستی 405 می‌دهند.

## H) دسترس‌پذیری و axe

- axe-core 4.14.1: بازاجرا روی درخت نهایی — **۴۶ ترکیب صفحه×عرض،
  ۰ violation** (همان مبنای قبلی قوی حفظ شد).
- موارد manual-review قبلی بررسی شدند: span تزئینی `aria-hidden`
  در `.header-cta` پیکان «←» است؛ رنگ محاسبه‌شده `#11685d` روی سفید
  = **6.64:1** (AA) — axe آن را incomplete گذاشته بود، نه violation؛
  به‌عنوان pass قطعی axe ادعا نمی‌شود، اما محاسبه دستی ارائه شد.
- screen-reader در این محیط در دسترس نیست (هیچ ابزار SR یافت نشد)
  و Firefox/WebKit نیز نصب نیستند (فقط Chromium پروژه) — صریحاً
  «انجام‌نشده» ثبت می‌شود، نه pass ادعایی. تست واقعی iOS انجام نشد.

## I) بازبینی مرورگر محلی Docker

**اجرا نشد — محدودیت دقیق محیط:** در این sandbox هیچ Docker CLI یا
daemonای وجود ندارد (`docker: command not found`) و runtime پذیرفته‌شده
AI-06 هنوز در برنچ یکپارچه‌سازی ادغام نشده است (برنچ روی `691b965`
مانده). فایل‌های `compose.yaml`/`Dockerfile` در درخت هست
(db پستگرس 16 + web با `DAROOBANK_DEMO_DATA`) اما بدون daemon قابل
اجرا نیست. پورت 8000 در اختیار یک runserver قدیمی synthetic است
(دست نخورد). بنابراین `tests/browser/local_review.cjs` روی استک واقعی
Docker اجرا نشد و به‌جای آن — طبق دستور — نتیجه به‌عنوان
«ناموجود» مستند می‌شود؛ اجرای آن روی سرور synthetic به‌عنوان
Docker review جا زده نمی‌شود.

## J) اسکرین‌شات‌ها و شواهد

`ui-hardening-evidence/` (لاگ‌های measure قبل/بعد، smoke نهایی،
axe، اسکرین‌شات‌های before/after و این بازبینی نهایی در
`final-review.log`) و گزارش قبلی `UI_HARDENING_REPORT.md`.
نسخه مرورگرها: Chromium 153.0.8010.0، Node v22.22.3، Django 5.2.20.

## K) وابستگی‌های باقی‌مانده برای AI-00

1. ادغام دو کامیت hardening (`bca3257` + مستندات) روی مبنای فریز
   فعلی `arena/81b003b2-daroobank-com` — بدون بازنویسی تاریخچه.
2. یکپارچه‌سازی runtime محلی AI-06 و سپس اجرای
   `tests/browser/local_review.cjs` روی استک Docker واقعی مالک
   (در این محیط ممکن نبود — بند I).
3. اگر صفحه عمومی پشتیبانی/درخواست اصلاح خواسته شود: route و
   backend جدید لازم است (دامنه backend)؛ UI به‌تنهایی نمی‌سازد.
4. فعال‌سازی محتوای بالینی و داده نمایشی واقعی استک مالک به‌ترتیب
   دامنه‌های AI-03 و AI-06/AI-07؛ UI آن‌ها را جعل نکرده است.

## L) برنچ و کامیت نهایی

- برنچ: `arena/ai01-ui-hardening` (پوش‌شده)
- کامیت کد: `bca32576754a58ab4b5b406dbc806d880579a348`
- کامیت مستندات این گزارش: روی همین برنچ اضافه شد (SHA در پیام تحویل)
- گزارش روی برنچ نشست هم mirror شد.

## M) حکم نهایی پذیرش UI

**پذیرفته با محدودیت‌های مستند.** روی درخت پیشنهادی یکپارچه
(`691b965` + سخت‌سازی UI)، رابط برای بازبینی کامل محلی مالک در
مرورگر آماده است: همه routeهای پیاده‌سازی‌شده بازبینی شدند،
مجوزها در UI رعایت شده‌اند، بازخورد گردش‌کارها روشن است، هر ۶ عرض
و حالت coarse در 1024/1440 پاس شدند، axe بدون violation جدید
مانده و تست‌های مرورگر پروژه سبز هستند.

این حکم **تأیید تولید نیست** و ادعا نمی‌کند کل وب‌سایت کامل است؛
قابلیت‌های پیاده‌نشده (مثل صفحه پشتیبانی عمومی) غایب‌اند و
بازبینی Docker مالک پس از یکپارچه‌سازی AI-06 هنوز باید انجام شود.

## پیوست — جدول وضعیت routeها (مبنای sweep قبلی روی URLconf یکسان)

| URL | Anon | Allstaff | Reviewer | Owner | Viewer |
|---|---|---|---|---|---|
| `/health/live/` | 404 | 404 | 404 | 404 | 404 |
| `/health/ready/` | 404 | 404 | 404 | 404 | 404 |
| `/` | 200 | 200 | 200 | 200 | 200 |
| `/search/` | 200 | 200 | 200 | 200 | 200 |
| `/api/v1/search/` | 200 | 200 | 200 | 200 | 200 |
| `/api/v1/openapi.json` | 200 | 200 | 200 | 200 | 200 |
| `/products/<int:pk>/` | 200 | 200 | 200 | 200 | 200 |
| `/api/v1/products/<int:pk>/` | 200 | 200 | 200 | 200 | 200 |
| `/clinical/<int:pk>/` | 404 | 404 | 404 | 404 | 404 |
| `/api/v1/clinical/` | 200 | 200 | 200 | 200 | 200 |
| `/api/v1/clinical/<int:pk>/` | 404 | 404 | 404 | 404 | 404 |
| `/prices/` | 200 | 200 | 200 | 200 | 200 |
| `/about/` | 200 | 200 | 200 | 200 | 200 |
| `/staff/` | 302 | 200 | 200 | 200 | 200 |
| `/staff/login/` | 200 | 200 | 200 | 200 | 200 |
| `/staff/logout/` | 405 | 405 | 405 | 405 | 405 |
| `/staff/operations/window/` | 302 | 200 | 200 | 403 | 403 |
| `/staff/operations/imports/` | 302 | 200 | 200 | 403 | 403 |
| `/staff/operations/imports/<int:pk>/` | 302 | 200 | 200 | 403 | 403 |
| `/staff/operations/imports/<int:pk>/inspection/` | 302 | 200 | 200 | 403 | 403 |
| `/staff/clinical/` | 302 | 200 | 403 | 403 | 403 |
| `/staff/clinical/inspection/` | 302 | 200 | 403 | 403 | 403 |
| `/staff/clinical/publications/` | 302 | 200 | 403 | 403 | 403 |
| `/staff/clinical/publications/<int:pk>/rereview/` | 302 | 405 | 405 | 405 | 405 |
| `/staff/clinical/publications/<int:pk>/withdraw/` | 302 | 405 | 405 | 405 | 405 |
| `/staff/clinical/publications/<int:pk>/` | 302 | 404 | 403 | 403 | 403 |
| `/staff/clinical/new/` | 302 | 200 | 403 | 403 | 403 |
| `/staff/clinical/<int:pk>/lineage/` | 302 | 404 | 403 | 403 | 403 |
| `/staff/clinical/<int:pk>/revise/` | 302 | 404 | 403 | 403 | 403 |
| `/staff/clinical/<int:pk>/references/new/` | 302 | 404 | 403 | 403 | 403 |
| `/staff/clinical/<int:pk>/reviews/inspection/` | 302 | 404 | 403 | 403 | 403 |
| `/staff/clinical/<int:pk>/review/` | 302 | 405 | 405 | 405 | 405 |
| `/staff/clinical/<int:pk>/publish/` | 302 | 405 | 405 | 405 | 405 |
| `/staff/clinical/<int:pk>/` | 302 | 404 | 403 | 403 | 403 |
| `/staff/sources/` | 302 | 200 | 403 | 403 | 403 |
| `/staff/sources/dates/` | 302 | 200 | 403 | 403 | 403 |
| `/staff/sources/new/` | 302 | 200 | 403 | 403 | 403 |
| `/staff/sources/<int:pk>/reviews/inspection/` | 302 | 404 | 403 | 403 | 403 |
| `/staff/sources/<int:pk>/review/` | 302 | 405 | 405 | 405 | 405 |
| `/staff/sources/<int:pk>/` | 302 | 404 | 403 | 403 | 403 |
| `/staff/catalog/identity/` | 302 | 200 | 403 | 403 | 403 |
| `/staff/catalog/identity/new/<str:kind>/` | 302 | 200 | 403 | 403 | 403 |
| `/staff/catalog/identity/package/<int:pk>/revise/` | 302 | 404 | 403 | 403 | 403 |
| `/staff/catalog/identity/package/<int:pk>/review/` | 302 | 405 | 405 | 405 | 405 |
| `/staff/catalog/identity/<str:kind>/<int:pk>/lineage/` | 302 | 404 | 403 | 403 | 403 |
| `/staff/catalog/identity/<str:kind>/<int:pk>/correction/` | 302 | 404 | 403 | 403 | 403 |
| `/staff/catalog/identity/<str:kind>/<int:pk>/` | 302 | 404 | 403 | 403 | 403 |
| `/staff/catalog/quality/` | 302 | 200 | 403 | 200 | 200 |
| `/staff/catalog/quality/<int:pk>/irc/` | 302 | 200 | 403 | 200 | 200 |
| `/staff/catalog/manual/` | 302 | 200 | 403 | 200 | 200 |
| `/staff/catalog/manual/new/` | 302 | 200 | 403 | 200 | 403 |
| `/staff/catalog/manual/import/` | 302 | 200 | 403 | 200 | 403 |
| `/staff/catalog/manual/import/cancel/` | 302 | 405 | 405 | 405 | 405 |
| `/staff/catalog/manual/swap/` | 302 | 200 | 403 | 200 | 403 |
| `/staff/catalog/manual/<int:pk>/edit/` | 302 | 200 | 403 | 200 | 403 |
| `/staff/catalog/manual/<int:pk>/` | 302 | 200 | 403 | 200 | 200 |
| `/staff/products/` | 302 | 200 | 403 | 403 | 403 |
| `/staff/products/import/` | 302 | 200 | 403 | 403 | 403 |
| `/staff/products/import/sample/` | 302 | 200 | 403 | 403 | 403 |
| `/staff/products/<int:pk>/reviews/inspection/` | 302 | 404 | 403 | 403 | 403 |
| `/staff/products/<int:pk>/review/` | 302 | 405 | 405 | 405 | 405 |
| `/staff/products/<int:pk>/` | 302 | 404 | 403 | 403 | 403 |
| `/staff/prices/` | 302 | 200 | 200 | 403 | 403 |
| `/staff/prices/import/` | 302 | 200 | 403 | 403 | 403 |
| `/staff/prices/import/sample/` | 302 | 200 | 403 | 403 | 403 |
| `/staff/prices/<int:pk>/reviews/inspection/` | 302 | 200 | 200 | 403 | 403 |
| `/staff/prices/<int:pk>/review/` | 302 | 405 | 405 | 405 | 405 |
| `/staff/prices/<int:pk>/` | 302 | 200 | 200 | 403 | 403 |
| `/staff/prices/observations/` | 302 | 200 | 200 | 403 | 403 |
| `/staff/prices/observations/<int:pk>/` | 302 | 200 | 200 | 403 | 403 |
| `/staff/prices/observations/<int:pk>/action/` | 302 | 405 | 405 | 405 | 405 |
| `/staff/prices/<int:pk>/promote/` | 302 | 405 | 405 | 405 | 405 |
| `/robots.txt` | 200 | 200 | 200 | 200 | 200 |
| `/sitemap.xml` | 200 | 200 | 200 | 200 | 200 |
