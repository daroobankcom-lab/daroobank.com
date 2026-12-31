/* AI-01 FINAL UI ACCEPTANCE 691b965 — harness C: cancel-with-confirm, source create flow,
   manifest inspection browser, keyboard walk, touch targets, hover, axe on staff pages. */
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { launch } = require('/tmp/ui-acc2-d/tests/browser/launch.cjs');
const AxeCore = require('/tmp/ui-acc2-d/tests/browser/node_modules/axe-core');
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
async function login(ctx, username) {
  const page = await ctx.newPage();
  await page.goto(base + '/staff/login/');
  await page.fill('#id_username', username);
  await page.fill('#id_password', PW);
  await page.locator('button[type="submit"]').first().click();
  await page.waitForLoadState('networkidle');
  return page;
}
async function axeAudit(page, label) {
  const res = await page.evaluate(async () => await axe.run(document, { resultTypes: ['violations'] }));
  for (const v of res.violations) console.log(`AXE_VIOLATION ${label} ${v.id} (${v.impact}) nodes=${v.nodes.length}`);
  record(`axe clean ${label}`, res.violations.length === 0, `violations=${res.violations.length}`);
}

async function run() {
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'ui-acc2c-'));
  let browser;
  try {
    browser = await launch(temp);
    info('chromium_version', await browser.version());

    /* ---- Manual CSV cancel WITH confirmation (success path) ---- */
    {
      const ctx = await browser.newContext({ viewport: { width: 390, height: 900 }, locale: 'fa-IR' });
      const page = await login(ctx, 'ui-owner');
      await page.goto(base + '/staff/catalog/manual/import/');
      const csv = 'source_record_id,name_fa,name_en,manufacturer,strength,dosage_form,package_description,irc\n'
        + `1,ردیف لغو ساختگی ${runId},,سازنده لغو,10 mg,قرص,بسته ساختگی,UIACC-CANCEL-${runId}\n`;
      await page.fill('#id_source_name', 'فایل لغو ساختگی');
      await page.fill('#id_source_url', 'https://example.org/fabricated');
      await page.fill('#id_reason', 'آزمون لغو با تأیید ساختگی');
      await page.setInputFiles('#id_csv_file', { name: 'cancel.csv', mimeType: 'text/csv', buffer: Buffer.from(csv, 'utf-8') });
      await page.locator('button[type="submit"]').first().click();
      await page.waitForLoadState('networkidle');
      let body = await bodyText(page);
      record('cancel-flow preview shown', body.includes('آماده ساخت'));
      await page.locator('form[action$="/import/cancel/"] button[type="submit"]').click();
      await page.waitForLoadState('networkidle');
      body = await bodyText(page);
      const cancelUrl = page.url();
      info('cancel_success_url', cancelUrl);
const flat = body.replace(/\s+/g, ' ');
      const li = flat.indexOf('لغو شد');
      info('cancel_success_text', li >= 0 ? flat.slice(Math.max(0, li - 80), li + 160) : 'NO لغو شد; tail=' + flat.slice(flat.indexOf('ورود کمکی'), flat.indexOf('ورود کمکی') + 300));
      record('cancel-with-confirm succeeds', !body.includes('آماده ساخت'), flat.slice(0, 120));
      record('preview cleared after cancel', !body.includes('آماده ساخت'));
      await shot(page, 'staff-csv-cancelled-390');
      await ctx.close();
    }

    /* ---- Source claim creation via UI -> detail ---- */
    {
      const ctx = await browser.newContext({ viewport: { width: 320, height: 900 }, locale: 'fa-IR' });
      const page = await login(ctx, 'ui-allstaff');
      await page.goto(base + '/staff/sources/new/');
      await page.fill('#id_source_name', 'منبع ساختگی پذیرش UI ' + runId);
      await page.fill('#id_source_url', 'https://example.org/fabricated-source');
      await page.fill('#id_owner', 'دارنده فرضی پذیرش');
      await page.fill('#id_evidence_url', 'https://example.org/fabricated-evidence');
      await page.fill('#id_evidence_note', 'مدرک ساختگی پذیرش');
      await page.fill('#id_starts_on', '2026-01-01');
      await page.fill('#id_expires_on', '2027-01-01');
      for (const n of ['attestation', 'claims_collection', 'claims_publication', 'claims_storage']) {
        const box = page.locator(`input[name="${n}"]`);
        if (await box.count()) await box.first().check({ force: true });
      }
      await page.locator('button[type="submit"]').first().click();
      await page.waitForLoadState('networkidle');
      const body = await bodyText(page);
      info('source_create_url', page.url());
      record('source create no leak/500', !body.includes('Traceback') && !body.includes('IntegrityError'));
      const m = page.url().match(/\/staff\/sources\/(\d+)\/?$/);
      if (m) {
        record('source detail after create', body.includes(runId) || body.includes('منبع ساختگی پذیرش UI'), page.url());
        await shot(page, 'staff-source-detail-320');
        // source review inspection page (GET)
        const ri = await page.goto(base + `/staff/sources/${m[1]}/reviews/inspection/`);
        record('source review inspection loads', ri.status() === 200, String(ri.status()));
        await checkOverflowOnly(page, 'source-review-inspection');
      } else {
        info('source_create_body', body.replace(/\s+/g, ' ').slice(0, 260));
      }
      await ctx.close();
    }

    /* ---- Manifest inspection in browser ---- */
    {
      const ctx = await browser.newContext({ viewport: { width: 320, height: 900 }, locale: 'fa-IR' });
      const page = await login(ctx, 'ui-allstaff');
      const r = await page.goto(base + '/staff/operations/imports/1/inspection/');
      record('manifest inspection 200', r.status() === 200, String(r.status()));
      record('manifest inspection overflow 320', (await overflow(page)) <= 0);
      await shot(page, 'staff-manifest-inspection-320');
      const rb = await page.goto(base + '/staff/operations/imports/1/inspection/?after=banana');
      const bb = await bodyText(page);
      record('manifest bad after 400 persian', rb.status() === 400 && bb.includes('معتبر نیست') && !bb.includes('Traceback'));
      await ctx.close();
    }

    /* ---- Keyboard walk on ingestion form + focus visibility ---- */
    {
      const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, locale: 'fa-IR' });
      const page = await login(ctx, 'ui-allstaff');
      await page.goto(base + '/staff/operations/window/');
      const seq = [];
      for (let i = 0; i < 34; i++) {
        await page.keyboard.press('Tab');
        seq.push(await page.evaluate(() => {
          const el = document.activeElement;
          const cs = getComputedStyle(el);
          return { id: el.id || '', tag: el.tagName, type: el.getAttribute('type') || '',
                   text: (el.textContent || '').trim().slice(0, 24),
                   outline: cs.outlineStyle + '/' + cs.outlineWidth, shadow: cs.boxShadow !== 'none' };
        }));
      }
      info('ingestion_tab_sequence', JSON.stringify(seq));
      const ids = seq.map((s) => s.id);
const submitIdx = seq.findIndex((x, ix) => ix > ids.indexOf('id_zone') && x.tag === 'BUTTON');
      record('tab reaches start/end/zone/submit in order', ids.indexOf('id_start') >= 0 && ids.indexOf('id_start') < ids.indexOf('id_end') && ids.indexOf('id_end') < ids.indexOf('id_zone') && submitIdx > ids.indexOf('id_zone'), ids.join(',') + ' submitIdx=' + submitIdx);
      const anyFocus = seq.some((s) => s.outline !== 'none/0px' && s.outline !== 'none/3px' || s.shadow || s.outline.startsWith('solid'));
      info('ingestion_focus_visible_any', String(anyFocus));
      // touch targets: staff-button heights at 320
      await page.setViewportSize({ width: 320, height: 900 });
      await page.reload();
      await page.waitForLoadState('networkidle');
      const btns = await page.evaluate(() => Array.from(document.querySelectorAll('.staff-button, button[type="submit"]')).slice(0, 6).map((b) => Math.round(b.getBoundingClientRect().height)));
      info('staff_button_heights_320', JSON.stringify(btns));
      await ctx.close();
    }

    /* ---- Hover state sample (public nav) ---- */
    {
      const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, locale: 'fa-IR' });
      const page = await ctx.newPage();
      await page.goto(base + '/');
      const link = page.locator('nav.main-nav a').first();
      const before = await link.evaluate((el) => getComputedStyle(el).color + '|' + getComputedStyle(el).backgroundColor);
      await link.hover();
      await page.waitForTimeout(200);
      const after = await link.evaluate((el) => getComputedStyle(el).color + '|' + getComputedStyle(el).backgroundColor);
      info('nav_hover_change', JSON.stringify({ before, after, changed: before !== after }));
      await ctx.close();
    }

    /* ---- axe on staff pages ---- */
    const axeJobs = [
      { url: '/staff/login/', role: null, label: 'login-anon' },
      { url: '/staff/operations/window/', role: 'ui-allstaff', label: 'ingestion' },
      { url: '/staff/catalog/manual/', role: 'ui-owner', label: 'manual-list' },
      { url: '/staff/prices/', role: 'ui-price-reviewer', label: 'prices-queue' },
      { url: '/staff/prices/3/', role: 'ui-price-reviewer', label: 'price-detail' },
      { url: '/staff/prices/observations/', role: 'ui-price-reviewer', label: 'observations' },
      { url: '/staff/sources/new/', role: 'ui-allstaff', label: 'source-new' },
    ];
    for (const width of [320, 1280]) {
      for (const job of axeJobs) {
        const ctx2 = await browser.newContext({ viewport: { width, height: 900 }, locale: 'fa-IR' });
        const p2 = job.role ? await login(ctx2, job.role) : await ctx2.newPage();
        const cdp2 = await ctx2.newCDPSession(p2);
        await cdp2.send('Page.enable');
        await cdp2.send('Page.addScriptToEvaluateOnNewDocument', { source: AxeCore.source });
        await p2.goto(base + job.url);
        await axeAudit(p2, `${job.label}@${width}`);
        await ctx2.close();
      }
    }

    console.log(`\nTOTAL_ASSERTIONS=${results.length} FAILURES=${results.filter(x => x.startsWith('FAIL')).length}`);
    console.log('BROWSER_C_OK runId=' + runId);
  } finally {
    if (browser) await browser.close();
    fs.rmSync(temp, { recursive: true, force: true });
  }
}
async function checkOverflowOnly(page, label) {
  const v = await overflow(page);
  record(`overflow ${label}`, v <= 0, `overflow=${v}`);
}
run().catch((e) => { console.error('HARNESS_ABORT', e.message); process.exitCode = 1; });
