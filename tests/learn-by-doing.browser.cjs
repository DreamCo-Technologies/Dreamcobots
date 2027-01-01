// Learn-by-doing page: keyboard focus survives redraws, and a failed job list is reported where people can see it.
const { chromium } = require(process.env.DREAMCO_PLAYWRIGHT_MODULE || 'playwright');
const assert = require('node:assert/strict');
(async () => {
  const browser = await chromium.launch({ executablePath: process.env.PLAYWRIGHT_EXECUTABLE_PATH });
  const base = process.env.DREAMCO_TEST_BASE || 'http://127.0.0.1:8766/';
  const page = await browser.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto(base + 'learn-by-doing.html?job=change-flat-tire');
  await page.locator('#choices button').first().waitFor();

  // A tool pick leaves focus on a button, not on <body>.
  await page.locator('#tools button').first().focus();
  await page.keyboard.press('Enter');
  assert.equal(await page.evaluate(() => document.activeElement.tagName), 'BUTTON');

  // After a move, focus stays on that choice (wrong move) or goes to the next step's heading.
  const step = await page.evaluate(() => document.getElementById('stepTitle').textContent);
  const text = (await page.locator('#choices button').allInnerTexts())[0];
  await page.locator('#choices button').first().focus();
  await page.keyboard.press('Enter');
  const now = await page.evaluate(() => document.getElementById('stepTitle').textContent);
  const active = await page.evaluate(() => ({ id: document.activeElement.id, text: document.activeElement.textContent }));
  if (now === step) assert.equal(active.text, text);
  else assert.equal(active.id, 'stepTitle');

  // If the job files fail to load, the message is visible.
  const broken = await browser.newPage();
  await broken.route('**/data/division-jobs.json', (route) => route.fulfill({ status: 500, body: 'no' }));
  await broken.goto(base + 'learn-by-doing.html');
  await broken.locator('#loadError').waitFor({ state: 'visible' });
  assert.match(await broken.locator('#loadError').innerText(), /couldn't load/);

  assert.deepEqual(errors, []);
  await browser.close();
  console.log('Learn-by-doing focus and load-error checks passed.');
})().catch((e) => { console.error(e); process.exit(1); });
