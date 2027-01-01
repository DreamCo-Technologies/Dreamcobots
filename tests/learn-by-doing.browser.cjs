// Learn-by-doing page: keyboard focus survives every redraw, and a failed job list is reported where people can see it.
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
  const sim = await page.evaluate(() => fetch('data/skill-sims.json').then((r) => r.json()).then((d) => d.sims.find((s) => s.id === 'change-flat-tire')));
  const active = () => page.evaluate(() => ({ id: document.activeElement.id, text: document.activeElement.textContent, tag: document.activeElement.tagName }));
  const press = async (locator) => { await locator.focus(); await page.keyboard.press('Enter'); };

  // Tool pick: focus moves to the next tool in the row, not back to the first one.
  const tools = await page.locator('#tools button').allInnerTexts();
  await press(page.locator('#tools button').nth(1));
  assert.equal((await active()).text, tools[2], 'focus goes to the tool after the one picked');
  // Picking the last tool moves focus back to the nearest one still available.
  await press(page.locator('#tools button').nth(tools.length - 1));
  assert.equal((await active()).text, tools[tools.length - 2]);

  // Pick every needed tool, so each move below is judged on the move alone.
  for (const item of sim.tools.concat(sim.parts || [])) {
    const button = page.locator('#tools').getByRole('button', { name: item, exact: true });
    if (!(await button.isDisabled())) await press(button);
  }

  for (let i = 0; i < sim.steps.length; i += 1) {
    const step = sim.steps[i];
    // A wrong move leaves the step unchanged, and focus stays on that same button.
    await press(page.locator('#choices').getByRole('button', { name: step.wrong[0].do, exact: true }));
    assert.match(await page.locator('#stepTitle').innerText(), new RegExp('^Step ' + (i + 1) + ' '));
    assert.equal((await active()).text, step.wrong[0].do, 'focus stays on the wrong move');
    // A right move advances, and focus goes to the new step's heading (or "Job done").
    await press(page.locator('#choices').getByRole('button', { name: step.do, exact: true }));
    const now = await active();
    assert.equal(now.id, 'stepTitle');
    if (i + 1 < sim.steps.length) assert.match(now.text, new RegExp('^Step ' + (i + 2) + ' '));
    else assert.equal(now.text, 'Job done');
  }

  // If the job files fail to load, the message is visible outside the hidden player.
  const broken = await browser.newPage();
  await broken.route('**/data/division-jobs.json', (route) => route.fulfill({ status: 500, body: 'no' }));
  await broken.goto(base + 'learn-by-doing.html');
  await broken.locator('#loadError').waitFor({ state: 'visible' });
  assert.match(await broken.locator('#loadError').innerText(), /couldn't load/);
  assert.equal(await broken.locator('#play').isHidden(), true);
  assert.equal(await broken.locator('#make').isVisible(), true, 'custom jobs stay available');

  assert.deepEqual(errors, []);
  await browser.close();
  console.log('Learn-by-doing focus and load-error checks passed.');
})().catch((e) => { console.error(e); process.exit(1); });
