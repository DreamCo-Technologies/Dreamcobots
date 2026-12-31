import { evaluate, format } from './industry-engine.js';

const app = document.getElementById('industry-app');

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}

function list(entries, ordered = false) {
  return el(ordered ? 'ol' : 'ul', { className: 'industry-list' }, ...entries.map((entry) => el('li', {}, entry)));
}

const pageFor = (sector) => (sector.id === 'real-estate' ? 'real-estate.html' : `industries.html?industry=${sector.id}`);

function calculator(inputs, calculations, prefix) {
  const values = Object.fromEntries(inputs.map((input) => [input.id, input.value]));
  const results = el('dl', { className: 'industry-results' });
  const update = () => results.replaceChildren(...calculations.map((item) =>
    el('div', {}, el('dt', {}, item.label), el('dd', {}, format(evaluate(item.formula, values), item.unit)))));
  const fields = inputs.map((input) => {
    const box = el('input', { type: 'number', step: 'any', min: '0', inputMode: 'decimal', id: `${prefix}-${input.id}`, value: String(input.value) });
    box.addEventListener('input', () => { values[input.id] = box.value === '' ? NaN : Number(box.value); update(); });
    return el('label', { htmlFor: box.id }, input.label, box);
  });
  update();
  return [el('div', { className: 'industry-inputs' }, ...fields), results];
}

function showDirectory(data) {
  const grid = el('div', { className: 'industry-grid' });
  const status = el('p', { className: 'industry-note' });
  status.setAttribute('aria-live', 'polite');
  const search = el('input', { type: 'search', placeholder: 'Try bakery, plumber or dentist' });
  const draw = () => {
    const query = search.value.trim().toLowerCase();
    const found = data.sectors.map((sector) => {
      const types = query ? sector.types.filter((type) => type.toLowerCase().includes(query)) : [];
      return { sector, types, hit: !query || types.length > 0 || sector.name.toLowerCase().includes(query) };
    }).filter((row) => row.hit);
    grid.replaceChildren(...found.map(({ sector, types }) => el('a', { className: 'industry-card', href: pageFor(sector) },
      el('strong', {}, `${sector.icon} ${sector.name}`),
      el('span', {}, types.length ? `Matches: ${types.slice(0, 4).join(', ')}` : sector.aim))));
    status.textContent = found.length ? `${found.length} of ${data.sectors.length} industries` : 'No match. Try a broader word, such as repair or store.';
  };
  search.addEventListener('input', draw);
  draw();
  app.replaceChildren(
    el('h1', {}, 'Industries'),
    el('p', {}, 'Find your business, then open its steps, calculators, bots and approval points.'),
    el('label', { className: 'industry-search' }, 'Find a business', search), status, grid,
    el('p', {}, el('a', { href: 'industry-packs.html' }, 'See the division packs with grant, loan and contract sources')));
}

function showSector(data, sector) {
  document.title = `${sector.name} | DreamCo`;
  const steps = sector.sharedSteps ? data.sharedSteps : [];
  const gates = [...sector.gates, ...(sector.sharedGates ? data.sharedGates : [])];
  const sections = [
    ...(sector.tools ? [['tools', 'Tools and guides', [el('div', { className: 'industry-grid' }, ...sector.tools.map((tool) =>
      el('a', { className: 'industry-card', href: tool.href }, el('strong', {}, tool.label), el('span', {}, tool.note))))]]] : []),
    ['calculators', 'Calculators', [
      el('p', { className: 'industry-note' }, 'These are example numbers. Replace them with your own. Results are estimates, not professional advice.'),
      ...calculator(sector.inputs, sector.calculations, 'sector'),
      el('h3', {}, 'Any business'), ...calculator(data.sharedInputs, data.sharedCalculations, 'shared')]],
    ['types', sector.id === 'real-estate' ? 'Property types' : 'Business types', [list(sector.types)]],
    ['steps', 'Steps', [list(sector.steps, true), ...(steps.length ? [el('h3', {}, 'Steps every business needs'), list(steps, true)] : [])]],
    ['bots', 'Bots', [
      el('p', { className: 'industry-note' }, 'These are bot profiles from the closest DreamCo divisions. None is proven live yet.'),
      ...sector.divisions.map((division) => {
        const bots = sector.bots.filter((bot) => bot.division === division);
        return el('details', { open: sector.divisions.length === 1 }, el('summary', {}, `${division} (${bots.length})`), list(bots.map((bot) => bot.name)),
          el('a', { href: `bots.html?div=${encodeURIComponent(division)}` }, `Open ${division} bots`));
      }).filter((group, index) => sector.bots.some((bot) => bot.division === sector.divisions[index])),
      ...(sector.targetTeam ? [el('h3', {}, 'Planned specialist team'), list(sector.targetTeam)] : [])]],
    ['approvals', 'Needs your approval', [list(gates)]],
    ['rules', 'Safety rules', [list(sector.rules)]],
  ];
  app.replaceChildren(
    el('p', {}, el('a', { href: 'industries.html' }, '← All industries')),
    el('h1', {}, `${sector.icon} ${sector.name}`), el('p', {}, sector.aim),
    el('div', { className: 'industry-jump' }, ...sections.map(([id, title]) => el('a', { href: `#${id}` }, title))),
    ...sections.flatMap(([id, title, content]) => [el('h2', { id }, title), ...content]));
  if (location.hash) document.getElementById(location.hash.slice(1))?.scrollIntoView();
}

try {
  const response = await fetch('data/industry-playbooks.json');
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  const data = await response.json();
  const wanted = app.dataset.industry || new URLSearchParams(location.search).get('industry');
  const sector = data.sectors.find((item) => item.id === wanted);
  if (sector) showSector(data, sector); else showDirectory(data);
} catch (error) {
  console.error(error);
  app.querySelector('[role="status"]').textContent = 'This page could not load its data. Refresh to try again.';
}
