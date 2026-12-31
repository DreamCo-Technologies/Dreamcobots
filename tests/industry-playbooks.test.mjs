import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import test from 'node:test';
import { evaluate, irrOf } from '../website/industry-engine.js';

const read = (path) => readFileSync(new URL(`../${path}`, import.meta.url), 'utf8');
const data = JSON.parse(read('website/data/industry-playbooks.json'));
const sector = (id) => data.sectors.find((item) => item.id === id);
const run = (id, label, changes = {}) => {
  const item = sector(id);
  const values = { ...Object.fromEntries(item.inputs.map((input) => [input.id, input.value])), ...changes };
  return evaluate(item.calculations.find((row) => row.label === label).formula, values);
};
const near = (actual, expected, tolerance = 0.01) => assert.ok(Math.abs(actual - expected) <= tolerance, `${actual} is not ${expected}`);

test('the generated file matches its source', () => {
  execFileSync('python3', ['tools/build_industry_playbooks.py', '--check'], { cwd: new URL('..', import.meta.url) });
});

test('every NAICS sector is covered as deeply as real estate', () => {
  const codes = data.sectors.map((item) => item.naics);
  for (const code of ['11', '21', '22', '23', '31-33', '42', '44-45', '48-49', '51', '52', '531', '532-533', '54', '55', '56', '61', '62', '71', '72', '81', '92']) assert.ok(codes.includes(code), code);
  const base = sector('real-estate');
  for (const item of data.sectors) {
    assert.equal(new Set(item.types).size, item.types.length, item.id);
    assert.ok(item.types.length >= base.types.length, item.id);
    assert.ok(item.steps.length + (item.sharedSteps ? data.sharedSteps.length : 0) >= base.steps.length, item.id);
    assert.ok(item.gates.length + (item.sharedGates ? data.sharedGates.length : 0) >= base.gates.length, item.id);
    assert.ok(item.calculations.length + data.sharedCalculations.length >= 19, item.id);
    assert.ok(item.bots.length > 0 && item.rules.length >= 3, item.id);
  }
});

test('every formula gives a number and every input is used', () => {
  for (const item of [...data.sectors, { id: 'shared', inputs: data.sharedInputs, calculations: data.sharedCalculations }]) {
    const values = Object.fromEntries(item.inputs.map((input) => [input.id, input.value]));
    for (const row of item.calculations) assert.ok(Number.isFinite(evaluate(row.formula, values)), `${item.id}: ${row.label}`);
    for (const input of item.inputs) assert.ok(item.calculations.some((row) => new RegExp(`\\b${input.id}\\b`).test(row.formula)), `${item.id}: unused ${input.id}`);
  }
});

test('real estate returns match hand-checked answers', () => {
  near(run('real-estate', 'Net operating income'), 70000);
  near(run('real-estate', 'Cap rate'), 7);
  near(run('real-estate', 'Yearly debt service'), 53959.55);
  near(run('real-estate', 'Debt coverage (DSCR)'), 1.2973, 0.0001);
  near(run('real-estate', 'Cash-on-cash return'), 4.5830, 0.0001);
  near(irrOf([-100, 10, 110]), 0.10, 1e-9);
  // Independent rebuild of the five-year hold: sale on year-six income, less costs and loan owed.
  let owed = 750000;
  const payment = 53959.55 / 12;
  for (let month = 0; month < 60; month += 1) owed = owed * 1.005 - payment;
  const flows = [-350000];
  for (let year = 0; year < 5; year += 1) flows.push(70000 * 1.02 ** year - 53959.55);
  flows[5] += (70000 * 1.02 ** 5 / 0.07) * 0.95 - owed;
  const rate = run('real-estate', 'Internal rate of return') / 100;
  near(flows.reduce((sum, flow, year) => sum + flow / (1 + rate) ** year, 0), 0, 1);
  assert.ok(Number.isNaN(run('real-estate', 'Internal rate of return', { hold: 2.5 })));
});

test('one hand-checked answer in every other industry', () => {
  const answers = [
    ['agriculture', 'Net return per acre', 125], ['mining', 'Gross revenue', 9000000], ['utilities', 'Capacity factor', 20],
    ['construction', 'Expected profit', 21562.5], ['manufacturing', 'Overall equipment effectiveness', 79.17], ['wholesale', 'Landed cost per unit', 11.5],
    ['retail', 'Markup', 150], ['transportation', 'Cost per mile', 1.8], ['information', 'Customer lifetime value', 600],
    ['finance', 'Monthly payment', 1199.10], ['rental-leasing', 'Yearly profit per item', 11300], ['professional', 'Effective hourly rate', 121.5],
    ['holding-companies', 'Economic profit', 300000], ['business-services', 'Contract profit', 3000], ['education', 'Break-even enrollment', 60],
    ['healthcare', 'Monthly surplus', 7500], ['arts-recreation', 'Event profit', 66400], ['hospitality-food', 'Break-even sales', 39473.68],
    ['personal-services', 'Monthly profit', 1120], ['government', 'Year-end spending forecast', 4800000],
  ];
  assert.equal(new Set(answers.map(([id]) => id)).size, data.sectors.length - 1);
  for (const [id, label, expected] of answers) near(run(id, label), expected);
});

test('formulas cannot run code', () => {
  for (const bad of ['constructor', 'alert(1)', 'a.b', '1 2', '(1', 'constructor(1)']) assert.throws(() => evaluate(bad, { a: 1 }));
});

test('both pages are in the menu, the phone menu exists and local tool links work', () => {
  const nav = read('website/nav.js');
  for (const page of ['real-estate.html', 'industries.html']) assert.match(nav, new RegExp(`href: '${page}'`));
  assert.match(nav, /id="nav-mobile-menu" hidden/);
  assert.match(nav, /aria-expanded/);
  for (const tool of sector('real-estate').tools) {
    const path = tool.href.startsWith('https:') ? tool.href.split('/blob/main/')[1] : `website/${tool.href.split('#')[0]}`;
    assert.ok(existsSync(new URL(`../${path}`, import.meta.url)), path);
  }
});
