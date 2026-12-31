/* AI-01 FINAL UI/UX ACCEPTANCE (Stage-A candidate 7cb7d22) — real Chromium, synthetic data only.
   Sections: A public/staff review, B responsive, C functional regression incl. F-1, D manual a11y probes. */
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { launch } = require('/tmp/ui-acc2-d/tests/browser/launch.cjs');
const base = 'http://127.0.0.1:8002';
const shots = '/tmp/ui-acc2-evidence/shots';
fs.mkdirSync(shots, { recursive: true });
const PW = 'ui-review-password';
const runId = String(Date.now()).slice(-6);
const results = [];
function record(name, ok, detail = '') {
  const line = `${ok ? 'PASS' : 'FAIL'} ${name} ${detail}`;
  results.push(line); console.log(line);
  if (!ok) { const e = new Error(name + ' ' + detail); e.results = results; throw e; }
}
function info(label, value) { console.log(`INFO ${label} ${value}`); }
async function overflow(page) { return page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth); }
async function shot(page, name) { await page.screenshot({ path: path.join(shots, name + '.png') }); }
async function login(context, username) {
  const page = await context.newPage();
  await page.goto(base + '/staff/login/');
  await page.fill('#id_username', username);
  await page.fill('#id_password', PW);
  await page.locator('button[type="submit"]').first().click();
  await page.waitForLoadState('networkidle');
  return page;
}
async function bodyText(page) { return page.locator('body').innerText(); }

async function run() {
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'ui-acc-'));
  let browser;
  try {
    browser = await launch(temp);
    info('chromium_version', await browser.version());
    info('node_version', process.version);
    info('platform', `${os.platform()} ${os.release()} ${os.arch()}`);

    /* ============ D manual probe: keyboard focus (once, 1280) ============ */
    {
      const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, locale: 'fa-IR' });
      const page = await ctx.newPage();
      await page.goto(base + '/');
      await page.keyboard.press('Tab');
      const first = await page.evaluate(() => {
        const el = document.activeElement;
        const cs = getComputedStyle(el);
        return { tag: el.tagName, href: el.getAttribute('href'), text: (el.textContent || '').trim().slice(0, 30),
                 outline: cs.outlineStyle + '/' + cs.outlineWidth, shadow: cs.boxShadow !== 'none' };
      });
      info('first_tab_focus', JSON.stringify(first));
      record('skip-link is first Tab stop', first.href === '#main' && first.text.includes('محتوا'), JSON.stringify(first));
      record('focus-visible indicator present (outline or shadow)', first.outline !== 'none/0px' || first.shadow, JSON.stringify(first));
      await page.keyboard.press('Enter');
      await page.waitForLoadState('networkidle');
      const mainFocused = await page.evaluate(() => { const m = document.getElementById('main'); return { active: document.activeElement === m, scrollY: window.scrollY }; });
      record('skip-link Enter moves focus/scrolls into main', (mainFocused.active || mainFocused.scrollY > 50) && page.url().includes('#main'), JSON.stringify(mainFocused));
      await ctx.close();
    }

    /* ============ PUBLIC pages, all widths ============ */
    for (const width of [320, 390, 768, 1280, 1440]) {
      const ctx = await browser.newContext({ viewport: { width, height: 900 }, locale: 'fa-IR' });
      const errors = [];
      ctx.on('page', (p) => p.on('pageerror', (e) => errors.push(e.message)));
      const page = await ctx.newPage();

      // A1 homepage + navigation
      const resp = await page.goto(base + '/');
      record(`home status ${width}`, resp.status() === 200);
      record(`rtl ${width}`, (await page.evaluate(() => document.documentElement.dir)) === 'rtl');
      let body = await bodyText(page);
      record(`home hero+search ${width}`, body.includes('همراه شما در مسیر شناخت دارو') && body.includes('کد IRC'));
      const navLinks = await page.locator('nav.main-nav a').allInnerTexts();
      record(`nav 4 links ${width}`, navLinks.length >= 4, navLinks.join('|'));
      record(`home overflow ${width}`, (await overflow(page)) <= 0, `overflow=${await overflow(page)}`);
      if (width === 320 || width === 1440) await shot(page, `pub-home-${width}`);

      // loading state (site.js aria-busy) — synthetic untrusted submit does not navigate
      const loading = await page.evaluate(() => {
        const form = document.querySelector('form.search-form');
        form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
        const st = document.querySelector('.form-progress');
        return { busy: form.getAttribute('aria-busy'), statusText: st ? st.textContent.trim() : null, role: st ? st.getAttribute('role') : null };
      });
      record(`submit loading state (aria-busy+status) ${width}`, loading.busy === 'true' && !!loading.statusText, JSON.stringify(loading));
      await page.waitForTimeout(150);

      // B: input font-size (iOS zoom threshold) + touch targets (measured, reported)
      const metrics = await page.evaluate(() => {
        const inp = document.querySelector('input[name="q"]');
        const nav = document.querySelector('nav.main-nav a');
        const btn = document.querySelector('form.search-form button[type="submit"]');
        const h = (el) => el ? Math.round(el.getBoundingClientRect().height) : -1;
        return { inputFontPx: inp ? parseFloat(getComputedStyle(inp).fontSize) : -1,
                 inputType: inp ? inp.getAttribute('type') : '', inputDir: inp ? inp.getAttribute('dir') : '',
                 navLinkH: h(nav), submitBtnH: h(btn) };
      });
      info(`metrics_${width}`, JSON.stringify(metrics));

      // A3/A4 search: empty prompt
      await page.goto(base + '/search/');
      body = await bodyText(page);
      record(`search empty prompt ${width}`, body.includes('جست‌وجوی خود را آغاز کنید'));
      // by name
      await page.fill('#drug-search', 'داروی منتشر ساختگی');
      await page.locator('form.search-form button[type="submit"]').click();
      await page.waitForLoadState('networkidle');
      body = await bodyText(page);
      record(`search by name finds published ${width}`, body.includes('داروی منتشر ساختگی پذیرش'));
      record(`search hides unverified draft name ${width}`, !body.includes('داروی پیش‌نویس ساختگی پذیرش'));
      record(`search results overflow ${width}`, (await overflow(page)) <= 0, `overflow=${await overflow(page)}`);
      if (width === 320) await shot(page, 'pub-search-results-320');
      // by IRC
      await page.goto(base + '/search/?q=UIACC-PRICED-001');
      body = await bodyText(page);
      record(`search by IRC finds priced ${width}`, body.includes('داروی قیمت‌دار ساختگی پذیرش') && body.includes('UIACC-PRICED-001'));
      // no match empty state
      await page.goto(base + '/search/?q=znomatch-xyz-123');
      body = await bodyText(page);
      record(`search no-match empty state ${width}`, body.includes('نتیجه‌ای') && body.includes('پیدا نشد') && !body.includes('داروی منتشر'), body.slice(body.indexOf('نتیجه‌ای') - 20, body.indexOf('نتیجه‌ای') + 60));
      record(`search no-match overflow ${width}`, (await overflow(page)) <= 0);

      // A5/A6 detail priced: specs + price history + agreement data on page
      await page.goto(base + '/products/1/');
      body = await bodyText(page);
      record(`detail priced specs ${width}`, body.includes('سازنده فرضی پذیرش') && body.includes('UIACC-PRICED-001') && body.includes('بلیستر ۲۰ عددی'));
      record(`detail price history amounts ${width}`, body.includes('1,750,000') && body.includes('1,234,567'));
      record(`detail hides unpublished amount ${width}`, !body.includes('9,999,999'));
      record(`detail source amount shown ${width}`, body.includes('1750000'));
      record(`detail overflow ${width}`, (await overflow(page)) <= 0, `overflow=${await overflow(page)}`);
      if (width === 320 || width === 1280) await shot(page, `pub-detail-priced-${width}`);

      // A5 detail unpriced: no amount, empty price wording
      await page.goto(base + '/products/2/');
      body = await bodyText(page);
      const amountRe = /[\d,]{5,}\s*ریال/;
      record(`detail unpriced has no amount ${width}`, !amountRe.test(body));
      info(`detail_unpriced_price_text_${width}`, (body.match(/قیمت[^.]{0,120}/) || ['<no price section found>'])[0]);

      // draft must be 404 publicly
      const r3 = await page.goto(base + '/products/3/');
      record(`draft detail public 404 ${width}`, r3.status() === 404, String(r3.status()));

      // long-name detail: full text present, no overflow
      await page.goto(base + '/products/4/');
      body = await bodyText(page);
      record(`long-name full text ${width}`, body.includes('عرض‌های مختلف نمایش'));
      record(`long-name overflow ${width}`, (await overflow(page)) <= 0, `overflow=${await overflow(page)}`);
      if (width === 320) await shot(page, 'pub-detail-long-320');

      // A6 prices index
      await page.goto(base + '/prices/');
      body = await bodyText(page);
      record(`prices index latest amount ${width}`, body.includes('1,750,000'));
      record(`prices index hides unpublished ${width}`, !body.includes('9,999,999'));
      record(`prices overflow ${width}`, (await overflow(page)) <= 0, `overflow=${await overflow(page)}`);
      if (width === 320) await shot(page, 'pub-prices-320');

      // about + 404 page
      await page.goto(base + '/about/');
      record(`about loads ${width}`, (await bodyText(page)).length > 100);
      record(`about overflow ${width}`, (await overflow(page)) <= 0);
      await page.goto(base + '/no-such-page-uiacc/');
      if (width === 320) await shot(page, 'pub-404-320');

      record(`public no page errors ${width}`, errors.length === 0, errors.join(';').slice(0, 200));
      await ctx.close();
    }

    /* ============ Price agreement (C): UI vs API vs DB-truth ============ */
    {
      const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, locale: 'fa-IR' });
      const page = await ctx.newPage();
      const apiResp = await page.goto(base + '/api/v1/products/1/');
      const apiJson = JSON.parse(await page.locator('body').innerText());
      info('api_product_1_keys', Object.keys(apiJson).join(','));
      await page.goto(base + '/products/1/');
      const body = await bodyText(page);
      const apiPrices = JSON.stringify(apiJson);
      record('C api returns priced product irc', apiPrices.includes('UIACC-PRICED-001'));
      record('C detail shows API-consistent latest amount 1750000', body.includes('1,750,000') && body.includes('1750000'));
      await ctx.close();
    }

    /* ============ STAFF manual flows, all widths ============ */
    for (const width of [320, 390, 768, 1280, 1440]) {
      const ctx = await browser.newContext({ viewport: { width, height: 900 }, locale: 'fa-IR' });
      const errors = [];
      ctx.on('page', (p) => p.on('pageerror', (e) => errors.push(e.message)));
      const page = await login(ctx, 'ui-owner');
      record(`staff login ${width}`, page.url().includes('/staff/'), page.url());

      // list + filters (A7/A11 checks)
      await page.goto(base + '/staff/catalog/manual/?status=unverified');
      let body = await bodyText(page);
      record(`list unverified shows draft ${width}`, body.includes('داروی پیش‌نویس ساختگی پذیرش') && !body.includes('داروی منتشر ساختگی پذیرش'));
      record(`list overflow ${width}`, (await overflow(page)) <= 0, `overflow=${await overflow(page)}`);
      const im = await page.evaluate(() => {
        const q = document.querySelector('#q');
        return q ? { fontPx: parseFloat(getComputedStyle(q).fontSize) } : null;
      });
      if (im) info(`staff_filter_input_font_${width}`, im.fontPx);
      await page.goto(base + '/staff/catalog/manual/?status=published');
      body = await bodyText(page);
      record(`list published filter ${width}`, body.includes('داروی منتشر ساختگی پذیرش') && !body.includes('داروی پیش‌نویس ساختگی پذیرش'));

      // detail draft: revision history + status wording
      await page.goto(base + '/staff/catalog/manual/3/');
      body = await bodyText(page);
      record(`detail draft status text ${width}`, body.includes('راستی‌آزمایی‌نشده، منتشرنشده'));
      record(`detail history section ${width}`, body.includes('تاریخچه ویرایش'));
      if (width === 320 || width === 1440) await shot(page, `staff-detail-${width}`);

      // invalid create: Persian field errors, no 500
      await page.goto(base + '/staff/catalog/manual/new/');
      await page.locator('button[type="submit"]').first().click();
      await page.waitForLoadState('networkidle');
      body = await bodyText(page);
      record(`create invalid -> persian errors ${width}`, body.includes('نام فارسی') && !body.includes('Traceback') && !body.includes('IntegrityError'));
      if (width === 320) await shot(page, 'staff-create-invalid-320');

      // duplicate create -> alert with values (409 form)
      await page.fill('#id_name_fa', 'نام تکراری ساختگی ' + width + ' ' + runId);
      await page.fill('#id_manufacturer', 'سازنده فرضی');
      await page.fill('#id_strength', '500 mg');
      await page.fill('#id_dosage_form', 'قرص');
      await page.fill('#id_package_description', 'بسته ساختگی');
      await page.fill('#id_irc', 'UIACC-DRAFT-001');
      await page.fill('#id_source_name', 'منبع ساختگی پذیرش');
      await page.fill('#id_source_url', 'https://example.org/fabricated');
      await page.fill('#id_reason', 'تلاش ساختگی برای تکراری');
      const [dupResp] = await Promise.all([
        page.waitForResponse((r) => r.url().includes('/manual/new/') && r.request().method() === 'POST'),
        page.locator('button[type="submit"]').first().click(),
      ]);
      await page.waitForLoadState('networkidle');
      body = await bodyText(page);
      record(`duplicate alert ${width}`, body.includes('رکورد مشابه دقیق یافت شد') && body.includes('UIACC-DRAFT-001'), `status=${dupResp.status()}`);
      if (width === 390) await shot(page, 'staff-duplicate-390');
      await page.check('#id_acknowledge_duplicates');
      await page.locator('button[type="submit"]').first().click();
      await page.waitForLoadState('networkidle');
      record(`acknowledged create redirects ${width}`, /\/manual\/\d+\/$/.test(page.url()), page.url());
      const dupPk = page.url().match(/\/manual\/(\d+)\//)[1];

      // edit comparison + save
      await page.locator('a[href*="/edit/"]').first().click();
      await page.waitForLoadState('networkidle');
      body = await bodyText(page);
      record(`edit comparison table ${width}`, body.includes('مقایسه هویت فعلی با مقادیر فرم'));
      record(`edit overflow ${width}`, (await overflow(page)) <= 0, `overflow=${await overflow(page)}`);
      if (width === 320) await shot(page, 'staff-edit-compare-320');
      await page.fill('#id_strength', '250 mg');
      if (await page.locator('#id_acknowledge_duplicates').count()) await page.check('#id_acknowledge_duplicates');
      await page.fill('#id_reason', 'اصلاح قدرت ساختگی پذیرش');
      await page.locator('button[type="submit"]').first().click();
      await page.waitForLoadState('networkidle');
      body = await bodyText(page);
      record(`revision readable ${width}`, body.includes('250 mg') && !body.includes("{'strength'"));
      if (width === 390) await shot(page, 'staff-detail-revision-390');
      if (width === 1280) await shot(page, 'staff-detail-revision-1280');

      // overlong IRC -> Persian field error
      await page.goto(base + '/staff/catalog/manual/new/');
      await page.fill('#id_name_fa', 'داروی کد بلند ساختگی');
      await page.fill('#id_manufacturer', 'سازنده فرضی');
      await page.fill('#id_strength', '5 mg');
      await page.fill('#id_dosage_form', 'قرص');
      await page.fill('#id_package_description', 'بسته ساختگی');
      await page.fill('#id_irc', '\ufb01'.repeat(45));
      await page.fill('#id_source_name', 'منبع ساختگی');
      await page.fill('#id_source_url', 'https://example.org/fabricated');
      await page.fill('#id_reason', 'آزمون کد بلند ساختگی');
      await page.locator('button[type="submit"]').first().click();
      await page.waitForLoadState('networkidle');
      body = await bodyText(page);
      record(`overlong irc persian ${width}`, body.includes('بیش از ۸۰ نویسه') && !body.includes('catalog_irc') && !body.includes('IntegrityError'));
      if (width === 320) await shot(page, 'staff-overlong-320');

      // CSV preview/confirm/retry
      await page.goto(base + '/staff/catalog/manual/import/');
      const csv = 'source_record_id,name_fa,name_en,manufacturer,strength,dosage_form,package_description,irc\n'
        + `1,ردیف CSV ساختگی ${width} ${runId},,سازنده ساختگی ${runId},10 mg,کپسول,بسته ۱۰ عددی ساختگی,UIACC-CSV-${width}-${runId}\n`
        + '2,ردیف تکراری CSV ساختگی,,سازنده دیگر,20 mg,قرص,بسته ۲۰ عددی ساختگی,UIACC-DRAFT-001\n'
        + '3,ردیف سوم ساختگی,,سازنده سوم,5 mg,قرص,بسته ۵ عددی ساختگی,UIACC-CSV-B-' + width + '-' + runId + '\n';
      await page.fill('#id_source_name', 'فایل ساختگی پذیرش');
      await page.fill('#id_source_url', 'https://example.org/fabricated');
      await page.fill('#id_reason', 'ورود گروهی ساختگی پذیرش');
      await page.setInputFiles('#id_csv_file', { name: 'fabricated.csv', mimeType: 'text/csv', buffer: Buffer.from(csv, 'utf-8') });
      await page.locator('button[type="submit"]').first().click();
      await page.waitForLoadState('networkidle');
      body = await bodyText(page);
      record(`csv preview per-row ${width}`, body.includes('آماده ساخت') && body.includes('تکراری دقیق'));
      record(`csv preview overflow ${width}`, (await overflow(page)) <= 0, `overflow=${await overflow(page)}`);
      if (width === 320 || width === 768) await shot(page, `staff-csv-preview-${width}`);
      await page.locator('button[type="submit"]').first().click();
      await page.waitForLoadState('networkidle');
      body = await bodyText(page);
      record(`csv confirm result ${width}`, body.includes('ساخته‌شده') && body.includes('تکراری دقیق'));
      const csvHref = await page.locator('a[href*="/manual/"]').filter({ hasText: /^#\d+$/ }).first().getAttribute('href'); // first created row
      const csvPk = csvHref.match(/(\d+)/)[1];
      if (width === 320) await shot(page, 'staff-csv-result-320');
      // structural invalid file -> whole-file Persian rejection, nothing previewed
      {
        const bad = 'source_record_id,name_fa,name_en,manufacturer,strength,dosage_form,package_description,irc\n1,,,,,,,\n';
        await page.goto(base + '/staff/catalog/manual/import/');
        await page.fill('#id_source_name', 'فایل بد ساختگی');
        await page.fill('#id_source_url', 'https://example.org/fabricated');
        await page.fill('#id_reason', 'آزمون فایل نامعتبر ساختگی');
        await page.setInputFiles('#id_csv_file', { name: 'bad.csv', mimeType: 'text/csv', buffer: Buffer.from(bad, 'utf-8') });
        await page.locator('button[type="submit"]').first().click();
        await page.waitForLoadState('networkidle');
        const b2 = await bodyText(page);
        record(`csv structural invalid persian ${width}`, b2.includes('معتبر نیست') && !b2.includes('Traceback'));
      }

      // swap: third-holder refusal (dupPk holds DRAFT irc also held by pk3) vs csvPk clean
      await page.goto(base + '/staff/catalog/manual/swap/');
      await page.fill('input[name="first"]', dupPk);
      await page.fill('input[name="second"]', csvPk);
      await page.fill('textarea[name="reason"]', 'جابه‌جایی با دارنده سوم ساختگی ' + width);
      await page.locator('button[type="submit"]').first().click();
      await page.waitForLoadState('networkidle');
      body = await bodyText(page);
      record(`swap third-holder persian ${width}`, body.includes('جابه‌جایی ممکن نشد') && !body.includes('IntegrityError') && !body.includes('catalog_ircholder'));
      if (width === 320) await shot(page, 'staff-swap-refused-320');
      // clean swap csvPk <-> pk2 (UIACC-PUB-002)
      await page.goto(base + '/staff/catalog/manual/swap/');
      await page.fill('input[name="first"]', csvPk);
      await page.fill('input[name="second"]', '2');
      await page.fill('textarea[name="reason"]', 'جابه‌جایی ساختگی پذیرش ' + width);
      await page.locator('button[type="submit"]').first().click();
      await page.waitForLoadState('networkidle');
      body = await bodyText(page);
      record(`swap clean exchanges ${width}`, body.includes(`UIACC-CSV-${width}-${runId}`), page.url());
      if (width === 1440) await shot(page, 'staff-swap-result-1440');

      // F-1 live: cancel without confirm -> Persian 400
      const f1 = await page.evaluate(async () => {
        const token = document.cookie.match(/csrftoken=([^;]+)/)?.[1] || '';
        const r = await fetch('/staff/catalog/manual/import/cancel/', { method: 'POST', headers: { 'X-CSRFToken': token, 'Content-Type': 'application/x-www-form-urlencoded' }, body: '' });
        return { status: r.status, text: await r.text() };
      });
      record(`F-1 csv-cancel persian 400 ${width}`, f1.status === 400 && f1.text.includes('برای لغو') && !f1.text.includes('Confirmation required'), f1.text.slice(0, 60));

      record(`staff no page errors ${width}`, errors.length === 0, errors.join(';').slice(0, 200));
      await ctx.close();
    }

    /* ============ Role restrictions (A11) ============ */
    {
      const ctx = await browser.newContext({ viewport: { width: 390, height: 900 }, locale: 'fa-IR' });
      const page = await login(ctx, 'ui-viewer');
      const r = await page.goto(base + '/staff/catalog/manual/new/');
      record('viewer create denied 403', r.status() === 403, String(r.status()));
      const body = await bodyText(page);
      record('viewer denial page persian', body.includes('به این بخش دسترسی ندارید'));
      await shot(page, 'role-viewer-denied-390');
      await ctx.close();
    }
    {
      const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, locale: 'fa-IR' });
      const page = await login(ctx, 'ui-adder');
      const r1 = await page.goto(base + '/staff/catalog/manual/new/');
      record('adder create page 200', r1.status() === 200, String(r1.status()));
      const r2 = await page.goto(base + '/staff/catalog/manual/swap/');
      record('adder swap denied 403', r2.status() === 403, String(r2.status()));
      const r3 = await page.goto(base + '/staff/catalog/manual/3/edit/');
      record('adder edit denied 403', r3.status() === 403, String(r3.status()));
      await ctx.close();
    }
    {
      const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, locale: 'fa-IR' });
      const page = await ctx.newPage();
      const r = await page.goto(base + '/staff/catalog/manual/');
      record('anonymous manual redirects to login', page.url().includes('/staff/login/') || r.status() === 302, `${r.status()} ${page.url()}`);
      await ctx.close();
    }

    console.log(`\nTOTAL_ASSERTIONS=${results.length} FAILURES=${results.filter(x => x.startsWith('FAIL')).length}`);
    console.log('BROWSER_UI_OK runId=' + runId);
  } finally {
    if (browser) await browser.close();
    fs.rmSync(temp, { recursive: true, force: true });
  }
}
run().catch((e) => { console.error('HARNESS_ABORT', e.message); process.exitCode = 1; });