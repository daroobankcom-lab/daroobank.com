/* AI-01 UI hardening measurement harness. Usage: node measure.cjs <before|after> */
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { launch } = require('/tmp/ui-hard-d/tests/browser/launch.cjs');
const base = 'http://127.0.0.1:8003';
const phase = process.argv[2] || 'before';
const shots = `/tmp/ui-hard-evidence/shots-${phase}`;
fs.mkdirSync(shots, { recursive: true });
const PW = 'ui-review-password';
const results = [];
function record(name, ok, detail = '') {
  const line = `${ok ? 'PASS' : 'FAIL'} ${name} ${detail}`;
  results.push(line); console.log(line);
}
function info(label, value) { console.log(`INFO ${label} ${value}`); }
async function overflow(page) { return page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth); }
async function shot(page, name) { await page.evaluate(async () => { await document.fonts.ready; }).catch(() => {}); await page.screenshot({ path: path.join(shots, name + '.png') }); }
async function login(ctx, username) {
  const page = await ctx.newPage();
  await page.goto(base + '/staff/login/');
  await page.fill('#id_username', username);
  await page.fill('#id_password', PW);
  await page.locator('button[type="submit"]').first().click();
  await page.waitForLoadState('networkidle');
  return page;
}
const WIDTHS = [320, 360, 390, 768, 1024, 1440];

async function run() {
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'ui-hard-'));
  let browser;
  try {
    browser = await launch(temp);
    info('chromium_version', await browser.version());
    info('phase', phase);

    /* PUBLIC pages at all widths */
    for (const width of WIDTHS) {
      const ctx = await browser.newContext({ viewport: { width, height: 900 }, locale: 'fa-IR', hasTouch: width <= 768, isMobile: width <= 768 });
      const page = await ctx.newPage();
      const r = await page.goto(base + '/');
      const m = await page.evaluate(() => {
        const inp = document.querySelector('input[name="q"]');
        const navs = Array.from(document.querySelectorAll('nav.main-nav a')).map((a) => Math.round(a.getBoundingClientRect().height));
        const cta = document.querySelector('.header-cta');
        const mut = getComputedStyle(document.documentElement).getPropertyValue('--muted').trim();
        return { inputFont: inp ? parseFloat(getComputedStyle(inp).fontSize) : -1, navs,
                 ctaH: cta ? Math.round(cta.getBoundingClientRect().height) : -1, mutedVar: mut };
      });
      info(`home_${width}`, JSON.stringify(m));
      record(`home status ${width}`, r.status() === 200);
      record(`home overflow ${width}`, (await overflow(page)) <= 0, `overflow=${await overflow(page)}`);
      record(`search input font>=16 coarse ${width}`, width > 768 || m.inputFont >= 16, `font=${m.inputFont}`);
      record(`nav targets>=44 mobile ${width}`, width > 768 || width > 900 ? true : m.navs.every((h) => h >= 44), `navs=${m.navs.join(',')}`);
      if (width === 360 || width === 1024) await shot(page, `home-${width}`);

      await page.goto(base + '/search/?q=داروی');
      record(`search results overflow ${width}`, (await overflow(page)) <= 0, `overflow=${await overflow(page)}`);
      if (width === 360) await shot(page, `search-results-${width}`);

      await page.goto(base + '/products/1/');
      const det = await page.locator('body').innerText();
      record(`detail overflow ${width}`, (await overflow(page)) <= 0, `overflow=${await overflow(page)}`);
      record(`detail amount ${width}`, det.includes('1,750,000'));
      if (width === 360) await shot(page, `detail-${width}`);

      await page.goto(base + '/prices/');
      record(`prices overflow ${width}`, (await overflow(page)) <= 0, `overflow=${await overflow(page)}`);
      await ctx.close();
    }

    /* STAFF pages */
    for (const width of [320, 360, 390, 768, 1024, 1440]) {
      const ctx = await browser.newContext({ viewport: { width, height: 900 }, locale: 'fa-IR', hasTouch: width <= 768, isMobile: width <= 768 });
      const page = await login(ctx, 'ui-owner');
      await page.goto(base + '/staff/catalog/manual/?status=unverified');
      const mf = await page.evaluate(() => {
        const q = document.querySelector('#q');
        const sel = document.querySelector('.manual-filter-form select');
        return { qFont: q ? parseFloat(getComputedStyle(q).fontSize) : -1, selFont: sel ? parseFloat(getComputedStyle(sel).fontSize) : -1 };
      });
      info(`manual_filter_${width}`, JSON.stringify(mf));
      record(`manual list overflow ${width}`, (await overflow(page)) <= 0, `overflow=${await overflow(page)}`);
      record(`manual filter fonts>=16 coarse ${width}`, width > 768 || (mf.qFont >= 16 && mf.selFont >= 16), JSON.stringify(mf));
      if (width === 360) await shot(page, `manual-list-${width}`);

      // create form input fonts
      await page.goto(base + '/staff/catalog/manual/new/');
      const cf = await page.evaluate(() => {
        const ids = ['#id_name_fa', '#id_irc', '#id_reason', '#id_source_url'];
        return Object.fromEntries(ids.map((s) => { const el = document.querySelector(s); return [s, el ? parseFloat(getComputedStyle(el).fontSize) : -1]; }));
      });
      info(`manual_create_fonts_${width}`, JSON.stringify(cf));
      record(`create overflow ${width}`, (await overflow(page)) <= 0, `overflow=${await overflow(page)}`);
      await ctx.close();
    }
    {
      const ctx = await browser.newContext({ viewport: { width: 360, height: 900 }, locale: 'fa-IR', hasTouch: true, isMobile: true });
      const page = await login(ctx, 'ui-allstaff');
      await page.goto(base + '/staff/operations/window/');
      const inf = await page.evaluate(() => {
        const f = (s) => { const el = document.querySelector(s); return el ? parseFloat(getComputedStyle(el).fontSize) : -1; };
        const btn = document.querySelector('.staff-button');
        return { start: f('#id_start'), end: f('#id_end'), zone: f('#id_zone'), btnH: btn ? Math.round(btn.getBoundingClientRect().height) : -1 };
      });
      info('ingestion_fonts_360', JSON.stringify(inf));
      record('ingestion inputs font (informational>=16 expected)', inf.start >= 16 && inf.zone >= 16, JSON.stringify(inf));
      if (phase === 'before') await shot(page, 'ingestion-360');
      await ctx.close();
    }
    {
      const ctx = await browser.newContext({ viewport: { width: 360, height: 900 }, locale: 'fa-IR', hasTouch: true, isMobile: true });
      const page = await ctx.newPage();
      await page.goto(base + '/staff/login/');
      const lf = await page.evaluate(() => {
        const f = (s) => { const el = document.querySelector(s); return el ? { font: parseFloat(getComputedStyle(el).fontSize), h: Math.round(el.getBoundingClientRect().height) } : null; };
        return { user: f('#id_username'), pass: f('#id_password') };
      });
      info('login_fonts_360', JSON.stringify(lf));
      await ctx.close();
    }

    console.log(`\nMEASURE_${phase.toUpperCase()} TOTAL=${results.length} FAIL=${results.filter(x => x.startsWith('FAIL')).length}`);
  } finally {
    if (browser) await browser.close();
    fs.rmSync(temp, { recursive: true, force: true });
  }
}
run().catch((e) => { console.error('MEASURE_ABORT', e.message); process.exitCode = 1; });
