(function () {
  'use strict';
  const byId = (id) => document.getElementById(id);
  const query = byId('mc-pages-query');
  const verdict = byId('mc-pages-verdict');
  const status = byId('mc-pages-status');
  const list = byId('mc-pages-list');
  const more = byId('mc-pages-more');
  const labels = { working: 'Working (static wiring)', partial: 'Partial', stub: 'Stub', broken: 'Broken' };
  const verdicts = Object.keys(labels);
  let rows = [];
  let limit = 24;

  function element(tag, value) {
    const el = document.createElement(tag);
    if (value !== undefined) el.textContent = value;
    return el;
  }

  function validate(payload) {
    if (!payload || payload.schema !== 'dreamco.pages_feature_audit.v1' ||
        !Array.isArray(payload.rows) || payload.rows.length !== payload.pages ||
        payload.rows.length > 5000 || !payload.summary) throw new Error('Invalid report');
    const counts = Object.fromEntries(verdicts.map((key) => [key, 0]));
    const seen = new Set();
    for (const row of payload.rows) {
      if (!row || typeof row.page !== 'string' ||
          !/^(?:[A-Za-z0-9_.-]+\/)*[A-Za-z0-9_.-]+\.html$/.test(row.page) ||
          row.page.split('/').some((part) => part === '.' || part === '..') ||
          seen.has(row.page) || !verdicts.includes(row.verdict) ||
          !Array.isArray(row.issues) || row.issues.length > 500 ||
          row.issues.some((issue) => !issue || typeof issue.kind !== 'string' ||
            typeof issue.target !== 'string' || typeof issue.status !== 'string')) throw new Error('Invalid page row');
      seen.add(row.page);
      counts[row.verdict]++;
      if (row.verdict === 'working' && row.issues.length) throw new Error('Invalid working row');
      if (row.verdict !== 'working' && !row.issues.length) throw new Error('Missing issues');
    }
    if (verdicts.some((key) => payload.summary[key] !== counts[key])) throw new Error('Invalid report counts');
    return counts;
  }

  function render() {
    const term = query.value.trim().slice(0, 160).toLowerCase();
    const match = rows.filter((row) => (
      verdict.value === 'all' || (verdict.value === 'attention' ? row.verdict !== 'working' : row.verdict === verdict.value)
    ) && (!term || [row.page, row.verdict, ...row.issues.flatMap((i) => [i.kind, i.target, i.status])]
      .join(' ').toLowerCase().includes(term)));
    list.replaceChildren();
    for (const row of match.slice(0, limit)) {
      const card = element('article');
      card.className = 'mc-card';
      const title = element('h3');
      const link = element('a', row.page);
      link.href = row.page;
      title.appendChild(link);
      card.appendChild(title);
      card.appendChild(element('p', labels[row.verdict]));
      if (row.issues.length) {
        const issues = element('ul');
        for (const issue of row.issues) {
          const detail = issue.status === 'server-only' ? 'requires backend; unavailable on static Pages' : issue.status;
          issues.appendChild(element('li', issue.kind + ' ' + issue.target + ' — ' + detail));
        }
        card.appendChild(issues);
      } else card.appendChild(element('p', 'Static wiring only; no behavioral certification.'));
      list.appendChild(card);
    }
    status.textContent = `${match.length} matching of ${rows.length} published pages. Showing ${Math.min(limit, match.length)}.`;
    more.hidden = match.length <= limit;
  }

  async function load() {
    query.disabled = verdict.disabled = true;
    try {
      const response = await fetch('data/pages-feature-audit.json', { credentials: 'omit' });
      if (!response.ok) throw new Error('Report unavailable');
      const payload = await response.json();
      validate(payload);
      rows = payload.rows;
      query.disabled = verdict.disabled = false;
      render();
    } catch (_) {
      rows = [];
      list.replaceChildren();
      more.hidden = true;
      status.textContent = 'Published audit unavailable or invalid. No page status has been inferred.';
    }
  }

  function reset() { limit = 24; render(); }
  query.addEventListener('input', reset);
  verdict.addEventListener('change', reset);
  more.addEventListener('click', () => { limit += 24; render(); });
  load();
}());
