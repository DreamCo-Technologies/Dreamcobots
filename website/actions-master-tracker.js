(() => {
  'use strict';

  const root = document.querySelector('.actions-shell');
  if (!root || document.getElementById('master-goals-tracker')) return;

  const section = document.createElement('section');
  section.id = 'master-goals-tracker';
  section.className = 'actions-evidence';
  section.setAttribute('aria-labelledby', 'master-goals-heading');
  section.innerHTML = `
    <div class="actions-workspace-heading">
      <div><p class="actions-kicker">Permanent requirements tracker</p><h2 id="master-goals-heading">Buddy goals &amp; capabilities</h2></div>
      <div><p id="master-goals-refresh" aria-live="polite">Loading master directive evidence…</p><button class="btn btn-outline" id="master-goals-reload" type="button">Refresh snapshot</button></div>
    </div>
    <p>Tracks every numbered section in the canonical Buddy master directive and indexes the repository's Markdown planning sources. A listed requirement is not automatically implemented or verified.</p>
    <div class="actions-metrics" id="master-goals-metrics">
      <div><span>Directive requirements</span><strong>—</strong></div>
      <div><span>Markdown sources</span><strong>—</strong></div>
      <div><span>Goal signals indexed</span><strong>—</strong></div>
      <div><span>Critical requirements</span><strong>—</strong></div>
      <div><span>Production verified</span><strong>—</strong></div>
    </div>
    <div class="actions-toolbar">
      <label for="master-goals-search">Search requirements<input id="master-goals-search" type="search" placeholder="Learning, revenue, security, memory, integrations…"></label>
      <label for="master-goals-status">Evidence stage<select id="master-goals-status"><option value="">All stages</option></select></label>
      <label for="master-goals-priority">Priority<select id="master-goals-priority"><option value="">All priorities</option><option value="critical">Critical</option><option value="high">High</option><option value="normal">Normal</option></select></label>
      <label for="master-goals-lane">Workstream<select id="master-goals-lane"><option value="">All workstreams</option></select></label>
    </div>
    <p id="master-goals-count" class="workflow-result-count"></p>
    <div id="master-goals-list" class="workflow-list" aria-live="polite"></div>
    <details class="actions-source-list"><summary>Indexed Markdown source files</summary><p id="master-goals-source-summary"></p><div id="master-goals-sources"></div></details>
    <p><a class="btn btn-primary" href="master-build.html">Open full Master Build tracker</a> <a class="btn btn-outline" href="https://github.com/DreamCo-Technologies/Dreamcobots/blob/main/docs/DREAMCO_BUDDY_MASTER_CODEX_DIRECTIVE.md" target="_blank" rel="noopener">Open canonical 311-section directive</a></p>
    <p class="actions-proof-note">Truth rule: catalogued ≠ implemented; implemented ≠ tested; a successful test ≠ production verification. Only current, source-linked evidence can advance a requirement.</p>
  `;
  const header = root.querySelector('.actions-header');
  if (header) header.insertAdjacentElement('afterend', section);
  else root.insertBefore(section, root.firstChild);

  const byId = (id) => document.getElementById(id);
  const statuses = ['catalogued', 'implemented', 'sandbox_verified', 'benchmark_verified', 'regression_verified', 'production_verified'];
  const label = (value) => String(value || 'unknown').replaceAll('_', ' ');
  let payload = null;

  function addOptions(id, values) {
    const select = byId(id);
    values.forEach((value) => {
      const option = document.createElement('option');
      option.value = value;
      option.textContent = label(value);
      select.append(option);
    });
  }

  function metric(labelText, value) {
    const card = document.createElement('div');
    const caption = document.createElement('span');
    caption.textContent = labelText;
    const strong = document.createElement('strong');
    strong.textContent = Number(value || 0).toLocaleString();
    card.append(caption, strong);
    return card;
  }

  function renderMetrics() {
    const summary = payload.summary || {};
    const counts = summary.status_counts || {};
    const host = byId('master-goals-metrics');
    host.replaceChildren(
      metric('Directive requirements', summary.directive_sections),
      metric('Markdown sources', payload.unified_plan?.source_count),
      metric('Goal signals indexed', payload.unified_plan?.goal_signal_count),
      metric('Critical requirements', summary.critical_items),
      metric('Production verified', counts.production_verified)
    );
  }

  function renderItems() {
    const query = byId('master-goals-search').value.trim().toLowerCase();
    const status = byId('master-goals-status').value;
    const priority = byId('master-goals-priority').value;
    const lane = byId('master-goals-lane').value;
    const items = (payload.items || []).filter((item) => {
      const haystack = [item.section, item.title, item.acceptance_excerpt, item.lane, ...(item.evidence_refs || [])].join(' ').toLowerCase();
      return (!query || haystack.includes(query)) &&
        (!status || item.status === status) &&
        (!priority || item.priority === priority) &&
        (!lane || item.lane === lane);
    });

    byId('master-goals-count').textContent = `${items.length.toLocaleString()} of ${(payload.items || []).length.toLocaleString()} requirements shown`;
    const host = byId('master-goals-list');
    host.replaceChildren();
    items.forEach((item) => {
      const card = document.createElement('article');
      card.className = 'workflow-item';
      const top = document.createElement('div');
      top.className = 'workflow-row';
      const identity = document.createElement('div');
      identity.className = 'workflow-name';
      const heading = document.createElement('strong');
      heading.textContent = `${item.section}. ${item.title}`;
      const excerpt = document.createElement('p');
      excerpt.textContent = item.acceptance_excerpt || 'No acceptance excerpt recorded; inspect the canonical directive.';
      identity.append(heading, excerpt);
      top.append(identity);

      const addCell = (name, value) => {
        const cell = document.createElement('div');
        cell.className = 'workflow-cell';
        const caption = document.createElement('span');
        caption.textContent = name;
        const strong = document.createElement('strong');
        strong.textContent = label(value);
        cell.append(caption, strong);
        top.append(cell);
      };
      addCell('Priority', item.priority);
      addCell('Evidence stage', item.status);
      addCell('Workstream', item.lane);

      const evidence = document.createElement('p');
      evidence.className = 'actions-proof-note';
      evidence.textContent = item.evidence_refs?.length
        ? `Repository references: ${item.evidence_refs.join(' · ')}`
        : `Next evidence gate: ${label(item.next_status)}. No mapped implementation evidence is recorded.`;
      card.append(top, evidence);
      host.append(card);
    });
    if (!items.length) {
      const empty = document.createElement('p');
      empty.textContent = 'No requirements match these filters.';
      host.append(empty);
    }
  }

  function renderSources() {
    const plan = payload.unified_plan || {};
    const sources = plan.sources || [];
    byId('master-goals-source-summary').textContent =
      `${sources.length.toLocaleString()} Markdown planning sources indexed across ${(plan.lanes || []).length} workstreams. The full source index is available in Master Build.`;
    const host = byId('master-goals-sources');
    host.replaceChildren();
    sources.slice(0, 100).forEach((source) => {
      const row = document.createElement('p');
      const path = document.createElement('code');
      path.textContent = source.path;
      const details = document.createElement('span');
      details.textContent = ` — ${source.title} · ${label(source.lane)} · ${source.goal_signal_count} goal signals`;
      row.append(path, details);
      host.append(row);
    });
    if (sources.length > 100) {
      const note = document.createElement('p');
      note.textContent = `Showing the first 100 of ${sources.length.toLocaleString()} sources. Use the full Master Build tracker to search the complete index.`;
      host.append(note);
    }
  }

  async function refresh() {
    const status = byId('master-goals-refresh');
    status.textContent = 'Refreshing repository snapshot…';
    try {
      const response = await fetch(`data/master-directive-status.json?refresh=${Date.now()}`, { cache: 'no-store' });
      if (!response.ok) throw new Error(`Master directive snapshot returned HTTP ${response.status}`);
      payload = await response.json();
      if (!Array.isArray(payload.items) || !payload.summary) throw new Error('Master directive snapshot has an invalid schema');
      byId('master-goals-status').replaceChildren(new Option('All stages', ''));
      byId('master-goals-lane').replaceChildren(new Option('All workstreams', ''));
      addOptions('master-goals-status', statuses.filter((value) => payload.items.some((item) => item.status === value)));
      addOptions('master-goals-lane', [...new Set(payload.items.map((item) => item.lane).filter(Boolean))].sort());
      renderMetrics();
      renderItems();
      renderSources();
      status.textContent = `Snapshot loaded · source SHA ${String(payload.source_sha256 || 'unavailable').slice(0, 12)} · checked ${new Date().toLocaleTimeString()}`;
    } catch (error) {
      status.textContent = `Tracker unavailable: ${error.message}. Existing evidence has not been changed.`;
      byId('master-goals-count').textContent = 'No current master directive snapshot is available.';
    }
  }

  ['master-goals-search', 'master-goals-status', 'master-goals-priority', 'master-goals-lane'].forEach((id) => {
    byId(id).addEventListener('input', () => { if (payload) renderItems(); });
  });
  byId('master-goals-reload').addEventListener('click', refresh);
  refresh();
  window.setInterval(refresh, 60000);
})();
