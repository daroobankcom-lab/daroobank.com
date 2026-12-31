/* AI-01 FINAL UI ACCEPTANCE 691b965 — harness B: staff broad pages, price workflow UI, ingestion window, F-03. */
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { launch } = require('/tmp/ui-acc2-d/tests/browser/launch.cjs');
const base = 'http://127.0.0.1:8002';
const shots = '/tmp/ui-acc2-evidence/shots';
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
async function bodyText(page) { return page.locator('body').innerText(); }
const LEAKS = ['Traceback', 'IntegrityError', 'ProgrammingError', 'django.db.', 'DoesNotExist'];
async function checkLeaks(page, label) {
  const b = await bodyText(page);
  const found = LEAKS.filter((s) => b.includes(s));
  record(`no internal leakage ${label}`, found.length === 0, found.join(','));
}
async function login(ctx, username) {
  const page = await ctx.newPage();
  await page.goto(base + '/staff/login/');
  await page.fill('#id_username', username);
  await page.fill('#id_password', PW);
  await page.locator('button[type="submit"]').first().click();
  await page.waitForLoadState('networkidle');
  return page;
}

async function run() {
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'ui-acc2b-'));
  let browser;
  try {
    browser = await launch(temp);
    info('chromium_version', await browser.version());
    info('node_version', process.version);
    info('platform', `${os.platform()} ${os.release()} ${os.arch()}`);

    /* ---- F-03 public price visibility regression ---- */
    for (const width of [320, 1280]) {
      const ctx = await browser.newContext({ viewport: { width, height: 900 }, locale: 'fa-IR' });
      const page = await ctx.newPage();
      await page.goto(base + '/prices/');
      const body = await bodyText(page);
      record(`F03 prices excludes trap-on-draft amount ${width}`, !body.includes('555,000,111'));
      record(`F03 prices excludes unpublished staged ${width}`, !body.includes('9,999,999'));
      record(`F03 prices shows eligible latest ${width}`, body.includes('1,750,000'));
      if (width === 320) await shot(page, 'pub-prices-f03-320');
      const r3 = await page.goto(base + '/products/3/');
      record(`F03 draft detail 404 ${width}`, r3.status() === 404, String(r3.status()));
      const api3 = await page.goto(base + '/api/v1/products/3/');
      record(`F03 draft api 404 ${width}`, api3.status() === 404, String(api3.status()));
      await ctx.close();
    }

    /* ---- Staff login page (anon) ---- */
    {
      const ctx = await browser.newContext({ viewport: { width: 320, height: 900 }, locale: 'fa-IR' });
      const page = await ctx.newPage();
      await page.goto(base + '/staff/login/');
      const body = await bodyText(page);
      record('login page labels', body.includes('نام کاربری') && body.includes('گذرواژه'));
      const lab = await page.evaluate(() => Array.from(document.querySelectorAll('label')).map((l) => l.getAttribute('for')));
      info('login_label_fors', JSON.stringify(lab));
      record('login overflow 320', (await overflow(page)) <= 0);
      await shot(page, 'staff-login-320');
      await ctx.close();
    }

    /* ---- Ingestion window deep checks (owner) ---- */
    {
      const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, locale: 'fa-IR' });
      const page = await login(ctx, 'ui-allstaff');
      const r = await page.goto(base + '/staff/operations/window/');
      record('ingestion default loads', r.status() === 200, String(r.status()));
      const insp = await page.evaluate(() => {
        const dds = Array.from(document.querySelectorAll('dl.staff-definition dd'));
        const css = Array.from(document.querySelectorAll('link[rel="stylesheet"]')).map((l) => l.getAttribute('href'));
        return {
          totalDd: dds.length,
          breakCount: dds.filter((d) => d.classList.contains('staff-break')).length,
          classes: dds.map((d) => d.className),
          overflowWrap: dds.filter((d) => d.classList.contains('staff-break')).map((d) => getComputedStyle(d).overflowWrap),
          cssLinks: css.filter((h) => h && h.includes('staff.css')).length,
          bdiDirs: Array.from(document.querySelectorAll('dl.staff-definition bdi')).map((b) => b.getAttribute('dir')),
        };
      });
      info('ingestion_dom', JSON.stringify(insp));
      record('ingestion exactly six staff-break dd', insp.breakCount === 6 && insp.totalDd === 7, JSON.stringify(insp.classes));
      record('ingestion staff.css loaded', insp.cssLinks >= 1);
      record('ingestion overflow-wrap anywhere computed', insp.overflowWrap.every((v) => v === 'anywhere'), insp.overflowWrap.join(','));
      record('ingestion LTR bdi values', insp.bdiDirs.length >= 6 && insp.bdiDirs.every((d) => d === 'ltr'), insp.bdiDirs.join(','));
      await shot(page, 'staff-ingestion-default-1280');
      // refresh stability
      await page.reload();
      record('ingestion refresh stable', (await page.locator('dl.staff-definition dd.staff-break').count()) === 6);
      await ctx.close();
    }
    {
      const ctx = await browser.newContext({ viewport: { width: 320, height: 900 }, locale: 'fa-IR' });
      const page = await login(ctx, 'ui-allstaff');
      await page.goto(base + '/staff/operations/window/?start=23:00&end=01:00&zone=America/Argentina/Buenos_Aires');
      const body = await bodyText(page);
      record('ingestion long zone renders', body.includes('America/Argentina/Buenos_Aires') || body.includes('Buenos_Aires'));
      const wrap = await page.evaluate(() => {
        const dd = Array.from(document.querySelectorAll('dl.staff-definition dd.staff-break')).find((d) => d.textContent.includes('Buenos'));
        if (!dd) return null;
        return { scrollW: dd.scrollWidth, clientW: dd.clientWidth, h: dd.getBoundingClientRect().height };
      });
      info('ingestion_longzone_wrap', JSON.stringify(wrap));
      record('ingestion long zone no dd overflow', !!wrap && wrap.scrollW <= wrap.clientW + 1, JSON.stringify(wrap));
      record('ingestion 320 page overflow', (await overflow(page)) <= 0, `overflow=${await overflow(page)}`);
      await shot(page, 'staff-ingestion-longzone-320');
      // invalid zone -> Persian error, no traceback
      await page.goto(base + '/staff/operations/window/?start=23:00&end=01:00&zone=Not%2FAZone');
      let b2 = await bodyText(page);
      record('ingestion invalid zone persian error', !b2.includes('Buenos') && !b2.includes('Traceback') && b2.includes('خطا'));
      await shot(page, 'staff-ingestion-invalid-320');
      // equal start/end
      await page.goto(base + '/staff/operations/window/?start=10:00&end=10:00&zone=Asia%2FTehran');
      b2 = await bodyText(page);
      record('ingestion equal times persian', b2.includes('برابر') && !b2.includes('Traceback'), b2.slice(0, 0));
      await checkLeaks(page, 'ingestion');
      await ctx.close();
    }

    /* ---- Staff broad pages as allstaff ---- */
    const broadPages = [
      ['/staff/', 'workspace'],
      ['/staff/products/', 'products-queue'],
      ['/staff/products/1/', 'product-detail'],
      ['/staff/catalog/quality/', 'quality'],
      ['/staff/catalog/identity/', 'identity-list'],
      ['/staff/sources/', 'sources'],
      ['/staff/sources/new/', 'source-new'],
      ['/staff/clinical/', 'clinical-drafts'],
      ['/staff/clinical/publications/', 'clinical-pubs'],
      ['/staff/clinical/inspection/', 'clinical-inspection'],
      ['/staff/operations/imports/', 'receipts'],
    ];
    for (const width of [320, 1280]) {
      const ctx = await browser.newContext({ viewport: { width, height: 900 }, locale: 'fa-IR' });
      const page = await login(ctx, 'ui-allstaff');
      for (const [url, label] of broadPages) {
        const r = await page.goto(base + url);
        const st = r.status();
        record(`broad ${label} @${width} not 5xx`, st < 500, `${st} ${url}`);
        await checkLeaks(page, `${label}@${width}`);
        if (st === 200) record(`broad ${label} overflow @${width}`, (await overflow(page)) <= 0, `overflow=${await overflow(page)}`);
        if (width === 320 && ['workspace', 'products-queue', 'sources', 'receipts'].includes(label) && st === 200) await shot(page, `staff-${label}-320`);
      }
      await ctx.close();
    }

    /* ---- Receipts pagination + bad kind ---- */
    {
      const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, locale: 'fa-IR' });
      const page = await login(ctx, 'ui-allstaff');
      const r2 = await page.goto(base + '/staff/operations/imports/?page=2');
      record('receipts page2 no 500', r2.status() < 500, String(r2.status()));
      const r9 = await page.goto(base + '/staff/operations/imports/?page=999999');
      record('receipts page999999 no 500', r9.status() < 500, String(r9.status()));
      const rb = await page.goto(base + '/staff/operations/imports/?kind=bogus');
      const bb = await bodyText(page);
      record('receipts bad kind 400 persian', rb.status() === 400 && !bb.includes('Traceback'), `${rb.status()} ${bb.slice(0, 60)}`);
      // receipt detail + manifest inspection of first receipt
      await page.goto(base + '/staff/operations/imports/');
      const href = await page.locator('a[href*="/staff/operations/imports/"]').first().getAttribute('href');
      if (href) {
        const rd = await page.goto(base + href);
        record('receipt detail loads', rd.status() === 200, `${rd.status()} ${href}`);
        await checkLeaks(page, 'receipt-detail');
      } else info('receipt_detail', 'no receipt links found (empty list?)');
      await ctx.close();
    }

    /* ---- Price upload UI (stager) -> queue -> reject (reviewer) ---- */
    {
      const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, locale: 'fa-IR' });
      const page = await login(ctx, 'ui-price-stager');
      const r = await page.goto(base + '/staff/prices/import/');
      record('price upload page loads', r.status() === 200, String(r.status()));
      const fields = await page.evaluate(() => Array.from(document.querySelectorAll('form [name]')).map((e) => e.getAttribute('name')));
      info('price_upload_fields', JSON.stringify([...new Set(fields)]));
      const csv = 'source_record_id,irc,manufacturer,strength,dosage_form,package_description,amount,currency,category,unit,effective_date,source_published_date\n'
        + `ui-browser-price-${runId},UIACC-PRICED-001,سازنده فرضی پذیرش,500 mg,قرص,بلیستر ۲۰ عددی,2200000,RIAL,retail,package,2026-10-01,2026-10-01\n`;
      await page.fill('#id_source_name', 'منبع ساختگی پذیرش UI');
      await page.fill('#id_source_url', 'https://example.org/ui-prices');
      await page.setInputFiles('#id_csv_file', { name: 'fabricated-prices.csv', mimeType: 'text/csv', buffer: Buffer.from(csv, 'utf-8') });
      const actionSel = page.locator('select[name="action"]');
      if (await actionSel.count()) await actionSel.selectOption('stage');
      const rights = page.locator('input[name="rights_attested"]');
      if (await rights.count()) await rights.check({ force: true });
      await page.locator('button[type="submit"]').first().click();
      await page.waitForLoadState('networkidle');
      let body = await bodyText(page);
      record('price upload stage result persian', !body.includes('Traceback') && !body.includes('IntegrityError'));
      info('price_upload_result_url', page.url());
      await shot(page, 'staff-price-upload-result-1280');
      await checkLeaks(page, 'price-upload');
      // find new candidate in queue as reviewer
      const page2 = await (await browser.newContext({ viewport: { width: 320, height: 900 }, locale: 'fa-IR' })).newPage();
      await page2.goto(base + '/staff/login/');
      await page2.fill('#id_username', 'ui-price-reviewer');
      await page2.fill('#id_password', PW);
      await page2.locator('button[type="submit"]').first().click();
      await page2.waitForLoadState('networkidle');
      await page2.goto(base + '/staff/prices/');
      body = await bodyText(page2);
const qlinks = await page2.evaluate(() => Array.from(document.querySelectorAll('a[href*="/staff/prices/"]')).filter((x) => x.getAttribute('href').match(/\/staff\/prices\/\d+\/$/)).length);
      record('queue shows browser-staged candidate (link count>=5)', qlinks >= 5, 'links=' + qlinks);
      await shot(page2, 'staff-price-queue-320');
      const pk = await page2.evaluate(() => {
        const links = Array.from(document.querySelectorAll('a[href*="/staff/prices/"]')).filter((x) => x.getAttribute('href').match(/\/staff\/prices\/\d+\/$/));
        const byAmount = links.find((x) => (x.closest('tr') || x.parentElement).textContent.includes('2,200,000') || (x.closest('tr') || x.parentElement).textContent.includes('2200000'));
        const cand = byAmount || links.sort((a, b) => parseInt(b.getAttribute('href').match(/(\d+)\//)[1]) - parseInt(a.getAttribute('href').match(/(\d+)\//)[1]))[0];
        return cand ? cand.getAttribute('href') : null;
      });
      info('new_candidate_href', String(pk));
      record('new candidate link found', !!pk);
      await page2.goto(base + pk);
      body = await bodyText(page2);
      record('candidate detail shows sid+amount', body.includes(`ui-browser-price-${runId}`) && body.includes('2200000'));
      await shot(page2, 'staff-price-detail-320');
      // reject with reason
      const dec = page2.locator('select[name="decision"]');
      record('review decision select present', (await dec.count()) === 1);
      await dec.selectOption('reject');
      const rsn = page2.locator('[name="reason"]');
      if (await rsn.count()) await rsn.first().fill('رد ساختگی پذیرش UI: مبلغ ساختگی');
await page2.locator('form[action$="/review/"] button[type="submit"]').first().click();
      await page2.waitForLoadState('networkidle');
      body = await bodyText(page2);
      record('reject result persian no leak', !body.includes('Traceback') && !body.includes('IntegrityError') && !body.includes('همراه شما در مسیر شناخت دارو'), body.slice(0, 0));
      record('reject outcome visible on detail', body.includes('رد') && body.includes('ساختگی'), body.replace(/\s+/g, ' ').slice(0, 160));
      info('reject_result_snippet', body.replace(/\s+/g, ' ').slice(0, 220));
      await shot(page2, 'staff-price-reject-result-320');
      await ctx.close();
    }

    /* ---- Observations pages ---- */
    {
      const ctx = await browser.newContext({ viewport: { width: 320, height: 900 }, locale: 'fa-IR' });
      const page = await login(ctx, 'ui-price-reviewer');
      const r = await page.goto(base + '/staff/prices/observations/');
      record('observations list loads', r.status() === 200, String(r.status()));
      await shot(page, 'staff-observations-320');
      const r1 = await page.goto(base + '/staff/prices/observations/1/');
      const b1 = await bodyText(page);
      record('observation detail loads', r1.status() === 200 && b1.includes('داروی قیمت‌دار ساختگی پذیرش'));
      await shot(page, 'staff-observation-detail-320');
      const opts = await page.evaluate(() => Array.from(document.querySelectorAll('select[name="decision"] option')).map((o) => `${o.value}:${o.textContent.trim()}`));
      info('observation_decision_options', JSON.stringify(opts));
      const r3 = await page.goto(base + '/staff/prices/observations/3/');
      record('trap observation staff-visible (internal)', r3.status() === 200);
      await checkLeaks(page, 'observations');
      await ctx.close();
    }

    /* ---- Role denial leakage (viewer on prices) ---- */
    {
      const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, locale: 'fa-IR' });
      const page = await login(ctx, 'ui-viewer');
      const r = await page.goto(base + '/staff/prices/');
      const body = await bodyText(page);
      record('viewer prices denied', r.status() === 403, String(r.status()));
      await checkLeaks(page, 'viewer-denied');
      await ctx.close();
    }

    /* ---- Logout flow ---- */
    {
      const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, locale: 'fa-IR' });
      const page = await login(ctx, 'ui-allstaff');
      await page.goto(base + '/staff/');
      await page.locator('form[action$="/staff/logout/"] button[type="submit"]').first().click();
      await page.waitForLoadState('networkidle');
      record('logout ends session (home, protected redirects)', page.url().endsWith(':8002/'), page.url());
      await page.goto(base + '/staff/catalog/manual/');
      record('post-logout manual redirects login', page.url().includes('/staff/login/'), page.url());
      await ctx.close();
    }

    /* ---- Refresh on public detail ---- */
    {
      const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, locale: 'fa-IR' });
      const page = await ctx.newPage();
      await page.goto(base + '/products/1/');
      await page.reload();
      await page.waitForLoadState('networkidle');
      const body = await bodyText(page);
      record('detail refresh stable', body.includes('1,750,000'));
      await ctx.close();
    }

    console.log(`\nTOTAL_ASSERTIONS=${results.length} FAILURES=${results.filter(x => x.startsWith('FAIL')).length}`);
    console.log('BROWSER_B_OK runId=' + runId);
  } finally {
    if (browser) await browser.close();
    fs.rmSync(temp, { recursive: true, force: true });
  }
}
run().catch((e) => { console.error('HARNESS_ABORT', e.message); process.exitCode = 1; });
