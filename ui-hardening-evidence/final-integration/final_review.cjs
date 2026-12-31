/* AI-01 FINAL integration review on hardening tip (691b965 + UI patch).
   Widths x input modes incl. coarse-pointer at 1024/1440. Console/network watch. */
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { launch } = require('/tmp/ui-hard-d/tests/browser/launch.cjs');
const AxeCore = require('/tmp/ui-hard-d/tests/browser/node_modules/axe-core');
const base = 'http://127.0.0.1:8003';
const shotDir = '/tmp/ui-hard-evidence/shots-final';
fs.mkdirSync(shotDir, { recursive: true });
const PW = 'ui-review-password';
const results = [];
function record(name, ok, detail = '') {
  const line = `${ok ? 'PASS' : 'FAIL'} ${name} ${detail}`;
  results.push(line); console.log(line);
}
function info(label, value) { console.log(`INFO ${label} ${value}`); }
async function overflow(page) { return page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth); }
async function elemOverflow(page) {
  return page.evaluate(() => {
    const vw = window.innerWidth; const bad = [];
    for (const el of document.querySelectorAll('body *')) {
      const r = el.getBoundingClientRect();
      if (r.width === 0 && r.height === 0) continue;
      if (r.right > vw + 1 || r.left < -1) {
        const cs = getComputedStyle(el);
        if (cs.position === 'absolute' || cs.position === 'fixed') continue;
        bad.push(`${el.tagName}.${String(el.className).split(' ')[0]} right=${Math.round(r.right)} left=${Math.round(r.left)}`);
        if (bad.length >= 4) break;
      }
    }
    return bad;
  });
}
async function shot(page, name) { await page.evaluate(async () => { await document.fonts.ready; }).catch(() => {}); await page.screenshot({ path: path.join(shotDir, name + '.png') }); }
function watch(ctx, bag) {
  ctx.on('page', (p) => {
    p.on('pageerror', (e) => bag.errors.push(e.message));
    p.on('console', (m) => { if (m.type() === 'error') bag.consoleErrors.push(m.text().slice(0, 160)); });
    p.on('requestfailed', (r) => bag.failed.push(r.url().slice(0, 120) + ' :: ' + (r.failure()?.errorText || '')));
  });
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
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'ui-final-'));
  let browser;
  try {
    browser = await launch(temp);
    info('chromium_version', await browser.version());
    info('node_version', process.version);
    const WIDTHS = [320, 360, 390, 768, 1024, 1440];
    const MODES = [
      { name: 'coarse', opts: (w) => ({ hasTouch: true, isMobile: w <= 768 }) },
      { name: 'fine', opts: () => ({ hasTouch: false, isMobile: false }) },
    ];

    /* PUBLIC: home/search/detail/prices at every width x mode */
    for (const width of WIDTHS) {
      for (const mode of MODES) {
        const bag = { errors: [], consoleErrors: [], failed: [] };
        const ctx = await browser.newContext({ viewport: { width, height: 900 }, locale: 'fa-IR', ...mode.opts(width) });
        watch(ctx, bag);
        const page = await ctx.newPage();
        await page.goto(base + '/');
        await page.evaluate(async () => { await document.fonts.ready; }).catch(() => {});
        const m = await page.evaluate(() => {
          const inp = document.querySelector('input[name="q"]');
          const navs = Array.from(document.querySelectorAll('nav.main-nav a')).map((a) => Math.round(a.getBoundingClientRect().height));
          const cta = document.querySelector('.header-cta');
          const lead = document.querySelector('.hero-lead');
          const grid = document.querySelector('.hero-grid');
          return { inputFont: inp ? parseFloat(getComputedStyle(inp).fontSize) : -1, navs,
                   ctaH: cta ? Math.round(cta.getBoundingClientRect().height) : -1,
                   leadW: lead ? Math.round(lead.getBoundingClientRect().width) : -1,
                   gridW: grid ? Math.round(grid.getBoundingClientRect().width) : -1,
                   pointerCoarse: matchMedia('(pointer: coarse)').matches };
        });
        const L = `${width}/${mode.name}`;
        info(`home_${L}`, JSON.stringify(m));
        record(`home overflow doc ${L}`, (await overflow(page)) <= 0, `overflow=${await overflow(page)}`);
        record(`home overflow elem ${L}`, (await elemOverflow(page)).length === 0, (await elemOverflow(page)).join('|'));
        if (mode.name === 'coarse') {
          record(`search font>=16 coarse ${L}`, m.inputFont >= 16, `font=${m.inputFont} coarse=${m.pointerCoarse}`);
          record(`nav targets>=44 coarse ${L}`, m.navs.every((h) => h >= 44), m.navs.join(','));
          record(`cta>=44 coarse ${L}`, m.ctaH >= 44, `cta=${m.ctaH}`);
        }
        if (width <= 768) record(`hero lead within grid ${L}`, m.leadW <= m.gridW + 1, `lead=${m.leadW} grid=${m.gridW}`);
        await page.goto(base + '/search/?q=داروی');
        record(`search overflow ${L}`, (await overflow(page)) <= 0);
        await page.goto(base + '/products/1/');
        const det = await page.locator('body').innerText();
        record(`detail overflow ${L}`, (await overflow(page)) <= 0);
        record(`detail amount ${L}`, det.includes('1,750,000') && !det.includes('9,999,999'));
        await page.goto(base + '/prices/');
        const pr = await page.locator('body').innerText();
        record(`prices overflow+F03 ${L}`, (await overflow(page)) <= 0 && pr.includes('1,750,000') && !pr.includes('555,000,111') && !pr.includes('9,999,999'));
        record(`console clean ${L}`, bag.errors.length === 0 && bag.consoleErrors.length === 0, [...bag.errors, ...bag.consoleErrors].join(';').slice(0, 160));
        record(`network clean ${L}`, bag.failed.length === 0, bag.failed.join(';').slice(0, 200));
        if (mode.name === 'coarse' && (width === 360 || width === 1024)) await shot(page, `prices-${width}-coarse`);
        await ctx.close();
      }
    }

    /* STAFF: manual filter fonts (owner) coarse at ALL widths incl 1024/1440 */
    for (const width of WIDTHS) {
      const bag = { errors: [], consoleErrors: [], failed: [] };
      const ctx = await browser.newContext({ viewport: { width, height: 900 }, locale: 'fa-IR', hasTouch: true, isMobile: width <= 768 });
      watch(ctx, bag);
      const page = await login(ctx, 'ui-owner');
      await page.goto(base + '/staff/catalog/manual/?status=unverified');
      const mf = await page.evaluate(() => {
        const q = document.querySelector('#q'); const sel = document.querySelector('.manual-filter-form select');
        return { qFont: q ? parseFloat(getComputedStyle(q).fontSize) : -1, qH: q ? Math.round(q.getBoundingClientRect().height) : -1,
                 selFont: sel ? parseFloat(getComputedStyle(sel).fontSize) : -1, coarse: matchMedia('(pointer: coarse)').matches };
      });
      info(`manual_filter_coarse_${width}`, JSON.stringify(mf));
      record(`manual filter coarse>=16 @${width}`, mf.coarse && mf.qFont >= 16 && mf.selFont >= 16, JSON.stringify(mf));
      record(`manual filter h>=44 coarse @${width}`, mf.qH >= 44, `h=${mf.qH}`);
      record(`manual overflow elem @${width}`, (await elemOverflow(page)).length === 0, (await elemOverflow(page)).join('|'));
      record(`manual console clean @${width}`, bag.errors.length === 0 && bag.consoleErrors.length === 0, [...bag.errors, ...bag.consoleErrors].join(';').slice(0, 140));
      record(`manual network clean @${width}`, bag.failed.length === 0, bag.failed.join(';').slice(0, 160));
      await ctx.close();
    }

    /* Ingestion regression (staff-break x6) coarse 1024 */
    {
      const ctx = await browser.newContext({ viewport: { width: 1024, height: 900 }, locale: 'fa-IR', hasTouch: true, isMobile: false });
      const page = await login(ctx, 'ui-allstaff');
      await page.goto(base + '/staff/operations/window/?start=23:00&end=01:00&zone=America/Argentina/Buenos_Aires');
      const n = await page.locator('dl.staff-definition dd.staff-break').count();
      record('ingestion six staff-break retained @1024 coarse', n === 6, `n=${n}`);
      record('ingestion overflow elem @1024', (await elemOverflow(page)).length === 0);
      await shot(page, 'ingestion-1024-coarse');
      await ctx.close();
    }

    /* header-cta manual-review item investigation */
    {
      const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, locale: 'fa-IR' });
      const page = await ctx.newPage();
      await page.goto(base + '/');
      const det = await page.evaluate(() => {
        const cta = document.querySelector('.header-cta');
        const span = cta.querySelector('span[aria-hidden="true"]');
        const cs = span ? getComputedStyle(span) : null;
        const csCta = getComputedStyle(cta);
        return { spanText: span ? span.textContent.trim() : null, spanColor: cs?.color, spanFont: cs?.fontSize,
                 ctaColor: csCta.color, ctaBg: csCta.backgroundColor, ctaFont: csCta.fontSize };
      });
      info('header_cta_manual_review', JSON.stringify(det));
      await ctx.close();
    }

    /* axe rerun: public 7x6 + staff sample */
    let viol = 0, checked = 0;
    const pub = ['/', '/search/', '/products/1/', '/products/4/', '/prices/', '/about/', '/staff/login/'];
    for (const width of WIDTHS) {
      const ctx = await browser.newContext({ viewport: { width, height: 900 }, locale: 'fa-IR' });
      const page = await ctx.newPage();
      const cdp = await ctx.newCDPSession(page);
      await cdp.send('Page.enable');
      await cdp.send('Page.addScriptToEvaluateOnNewDocument', { source: AxeCore.source });
      for (const u of pub) {
        await page.goto(base + u);
        const r = await page.evaluate(async () => await axe.run(document, { resultTypes: ['violations'] }));
        checked++;
        for (const v of r.violations) { console.log(`AXE_VIOLATION pub ${width} ${u} ${v.id} (${v.impact}) n=${v.nodes.length}`); viol++; }
      }
      await ctx.close();
    }
    for (const width of [320, 1440]) {
      const ctx = await browser.newContext({ viewport: { width, height: 900 }, locale: 'fa-IR' });
      const page = await login(ctx, 'ui-owner');
      const cdp = await ctx.newCDPSession(page);
      await cdp.send('Page.enable');
      await cdp.send('Page.addScriptToEvaluateOnNewDocument', { source: AxeCore.source });
      for (const u of ['/staff/catalog/manual/', '/staff/operations/window/']) {
        await page.goto(base + u);
        const r = await page.evaluate(async () => await axe.run(document, { resultTypes: ['violations'] }));
        checked++;
        for (const v of r.violations) { console.log(`AXE_VIOLATION staff ${width} ${u} ${v.id} (${v.impact}) n=${v.nodes.length}`); viol++; }
      }
      await ctx.close();
    }
    record('axe final zero violations', viol === 0, `checked=${checked} violations=${viol}`);

    console.log(`\nFINAL_REVIEW TOTAL=${results.length} FAIL=${results.filter(x => x.startsWith('FAIL')).length}`);
    console.log('FINAL_REVIEW_DONE');
  } finally {
    if (browser) await browser.close();
    fs.rmSync(temp, { recursive: true, force: true });
  }
}
run().catch((e) => { console.error('FINAL_ABORT', e.message); process.exitCode = 1; });
