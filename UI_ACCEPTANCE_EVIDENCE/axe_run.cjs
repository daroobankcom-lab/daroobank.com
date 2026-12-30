const fs = require('node:fs'); const os = require('node:os'); const path = require('node:path');
const { launch } = require('/tmp/ui-acc-d/tests/browser/launch.cjs');
const AxeCore = require('/tmp/ui-acc-d/tests/browser/node_modules/axe-core');
const base = 'http://127.0.0.1:8001';
const pages = ['/', '/search/', '/products/1/', '/products/4/', '/prices/', '/about/', '/staff/login/'];
(async () => {
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'ui-axe-'));
  let browser;
  try {
    browser = await launch(temp);
    let total = 0, checked = 0;
    for (const width of [320, 390, 768, 1280, 1440]) {
      const ctx = await browser.newContext({ viewport: { width, height: 900 }, locale: 'fa-IR' });
      const page = await ctx.newPage();
      const cdp = await ctx.newCDPSession(page);
      await cdp.send('Page.enable');
      await cdp.send('Page.addScriptToEvaluateOnNewDocument', { source: AxeCore.source });
      await cdp.send('Runtime.enable');
      for (const p of pages) {
        await page.goto(base + p);
        const res = await page.evaluate(async () => await axe.run(document, { resultTypes: ['violations'] }));
        checked++;
        for (const v of res.violations) console.log(`AXE_VIOLATION ${width} ${p} ${v.id} (${v.impact}) nodes=${v.nodes.length}`);
      }
      await ctx.close();
    }
    console.log(`AXE_DONE pages=${checked} violations=${total}`);
  } finally {
    if (browser) await browser.close();
    fs.rmSync(temp, { recursive: true, force: true });
  }
})().catch((e) => { console.error('AXE_FAIL', e.message); process.exitCode = 1; });
