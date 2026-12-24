/* Checks the running local review build over real HTTP and in Chromium.
   It only reads: safe to run against a stack that is in use. Expects demo data. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { launch } = require('./launch.cjs');

const base = 'http://127.0.0.1:8000';
const shots = process.env.LOCAL_REVIEW_SCREENSHOTS;
const BANNER = 'نسخهٔ نمایشی محلی';
const query = encodeURIComponent('ساختگی');

async function get(url, status = 200, ...types) {
  const response = await fetch(base + url, {redirect: 'manual'});
  const body = await response.text();
  assert.equal(response.status, status, `${url} status`);
  if (types.length) assert(types.includes(response.headers.get('content-type').split(';')[0]), `${url} content type`);
  return {response, body};
}

async function checkHttp() {
  const found = JSON.parse((await get(`/api/v1/search/?q=${query}`, 200, 'application/json')).body).data;
  assert(found.length > 0, 'search API found no demo product');
  const product = `/products/${found[0].id}/`;
  for (const url of ['/', '/about/', '/search/', `/search/?q=${query}`, product, '/prices/', '/staff/login/']) {
    assert((await get(url)).body.includes(BANNER), `${url} lacks the demo label`);
  }
  const record = JSON.parse((await get(`/api/v1${product}`, 200, 'application/json')).body);
  assert(JSON.stringify(record).includes('demo.example'), 'product API lacks the fabricated source');
  assert(JSON.parse((await get('/api/v1/openapi.json', 200, 'application/json')).body).openapi, 'OpenAPI document');
  await get('/static/css/site.css', 200, 'text/css');
  await get('/static/js/site.js', 200, 'text/javascript', 'application/javascript');
  await get('/static/fonts/Vazirmatn.woff2');
  // In debug this is Django's own page, not the site's; only the status matters here.
  await get('/no-such-page/', 404);
  await get('/products/999999999/', 404);
  const staff = (await get('/staff/', 302)).response.headers.get('location');
  assert(staff.startsWith('/staff/login/'), 'the staff portal must ask for a login');
  return product;
}

async function checkBrowser(browser, product) {
  const pages = {home: '/', about: '/about/', search: `/search/?q=${query}`, product, prices: '/prices/',
                 login: '/staff/login/'};
  for (const width of [390, 1280]) {
    const context = await browser.newContext({viewport: {width, height: 900}, locale: 'fa-IR'});
    for (const [name, url] of Object.entries(pages)) {
      const page = await context.newPage();
      const problems = [];
      page.on('pageerror', error => problems.push(error.message));
      page.on('requestfailed', request => problems.push(`failed ${request.url()}`));
      page.on('response', response => {
        if (response.status() >= 400) problems.push(`${response.status()} ${response.url()}`);
      });
      page.on('request', request => {
        if (!request.url().startsWith(base)) problems.push(`left the local host: ${request.url()}`);
      });
      const response = await page.goto(base + url, {waitUntil: 'networkidle'});
      assert.equal(response.status(), 200, `${name} ${width}`);
      assert(await page.locator('.demo-banner').isVisible(), `${name} ${width} demo label`);
      assert(await page.evaluate(() => [...document.fonts].some(font => font.status === 'loaded')), `${name} ${width} font`);
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      assert(overflow <= 0, `${name} ${width} scrolls sideways by ${overflow}px`);
      if (shots) await page.screenshot({path: path.join(shots, `${name}-${width}.png`)});
      assert.deepEqual(problems, [], `${name} ${width}`);
      await page.close();
    }
    await context.close();
  }
  const page = await browser.newPage();
  await page.goto(base + '/');
  await page.locator('#drug-search').fill('ساختگی ۰۱');
  await Promise.all([page.waitForURL(/\/search\//), page.locator('#drug-search').press('Enter')]);
  await Promise.all([page.waitForURL(/\/products\/\d+\//), page.locator('.result-title-link').first().click()]);
  assert((await page.locator('h1').innerText()).includes('ساختگی 01'), 'searching with Persian digits opens the right product');
  await page.goto(base + '/prices/');
  assert.equal(await page.locator('.price-observation:not(.demo-price-sample)').count(), 0, 'no demo price may look approved');
  assert(await page.locator('.demo-price-sample').isVisible(), 'the unverified price sample');
}

async function run() {
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'daroobank-review-'));
  let browser;
  try {
    const product = await checkHttp();
    browser = await launch(temp);
    await checkBrowser(browser, product);
    console.log('Local review checks passed.');
  } finally {
    if (browser) await browser.close();
    fs.rmSync(temp, {recursive: true, force: true});
  }
}

run().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
