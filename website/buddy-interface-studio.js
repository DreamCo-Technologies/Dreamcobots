(function () {
  'use strict';

  const STORAGE_KEY = 'buddy-ui-interface-v1';
  const MANIFEST_URL = 'data/buddy-ui-interface-manifest.json';
  const openButton = document.getElementById('buddy-interface-open');
  const dialog = document.getElementById('buddy-interface-dialog');
  const closeButton = document.getElementById('buddy-interface-close');
  const searchInput = document.getElementById('buddy-interface-search');
  const categoryFilter = document.getElementById('buddy-interface-category');
  const sensoryFilter = document.getElementById('buddy-interface-sensory');
  const personaFilter = document.getElementById('buddy-interface-persona');
  const contextFilter = document.getElementById('buddy-interface-context');
  const grid = document.getElementById('buddy-interface-grid');
  const activeLabel = document.getElementById('buddy-interface-active');
  const provenanceBadge = document.getElementById('buddy-interface-provenance');
  const status = document.getElementById('buddy-interface-status');
  const resetButton = document.getElementById('buddy-interface-reset');
  let manifest = null;
  let activeId = 'buddy-ui-001';

  function setTheme(theme) {
    const root = document.documentElement;
    root.style.setProperty('--buddy-ui-background', theme.background);
    root.style.setProperty('--buddy-ui-surface', theme.surface);
    root.style.setProperty('--buddy-ui-text', theme.text);
    root.style.setProperty('--buddy-ui-muted', theme.muted);
    root.style.setProperty('--buddy-ui-accent', theme.accent);
    root.style.setProperty('--buddy-ui-border', theme.border);
    root.style.setProperty('--buddy-ui-font', theme.font);
  }

  function applyInterface(item, persist) {
    if (!item) return;
    activeId = item.id;
    document.body.dataset.buddyInterface = item.id;
    document.body.dataset.buddyShell = item.shell;
    document.body.dataset.buddyPersona = item.persona;
    document.body.dataset.buddyIo = item.inputOutput;
    document.body.dataset.buddyCollection = item.collection;
    setTheme(item.theme);
    if (activeLabel) activeLabel.textContent = item.name;
    if (provenanceBadge) {
      provenanceBadge.hidden = !item.consentRequired;
      provenanceBadge.textContent = item.consentRequired ? 'AI Voice / Likeness Simulation · locked pending consent' : '';
    }
    if (status) {
      status.textContent = item.consentRequired
        ? 'Visual preview only. This style requires signed consent or estate/next-of-kin authorization if deceased, an approved profile, a visible provenance badge, and a connected media runtime before likeness features can be enabled.'
        : item.requiredAdapters.length
          ? 'Visual preview only. ' + item.requiredAdapters.join(', ') + ' must be connected and permissioned before those inputs can run.'
          : 'View applied. Your current conversation remains in place. This preset changes presentation only; it does not claim unavailable tools or model connections.';
    }
    if (persist) {
      try { localStorage.setItem(STORAGE_KEY, item.id); } catch (_) {}
    }
    render();
  }

  function addOptions(select, values, firstLabel) {
    if (!select) return;
    const first = document.createElement('option');
    first.value = '';
    first.textContent = firstLabel;
    select.replaceChildren(first);
    values.forEach((value) => {
      const option = document.createElement('option');
      option.value = value;
      option.textContent = value;
      select.append(option);
    });
  }

  function makeCard(item) {
    const card = document.createElement('article');
    card.className = 'buddy-interface-card';
    card.dataset.interfaceId = item.id;
    card.dataset.selected = String(item.id === activeId);
    const swatch = document.createElement('div');
    swatch.className = 'buddy-interface-swatch';
    swatch.style.background = item.theme.background;
    swatch.style.color = item.theme.text;
    swatch.style.borderColor = item.theme.border;
    swatch.style.fontFamily = item.theme.font;
    const orb = document.createElement('span');
    orb.className = 'buddy-interface-orb';
    orb.style.background = item.theme.accent;
    swatch.append(orb);
    const mini = document.createElement('span');
    mini.textContent = item.shell.replaceAll('_', ' ');
    swatch.append(mini);
    const meta = document.createElement('div');
    meta.className = 'buddy-interface-card-meta';
    const number = document.createElement('span');
    number.textContent = String(item.number).padStart(2, '0');
    const title = document.createElement('strong');
    title.textContent = item.name;
    const category = document.createElement('small');
    category.textContent = item.category;
    const flags = document.createElement('p');
    flags.textContent = item.consentRequired ? 'Consent-gated media · preview' : item.requiredAdapters.length ? 'Adapter required · preview' : 'Layout preview';
    const choose = document.createElement('button');
    choose.type = 'button';
    choose.className = 'buddy-interface-apply';
    choose.textContent = item.id === activeId ? 'Current view' : 'Use this view';
    choose.disabled = item.id === activeId;
    choose.addEventListener('click', () => applyInterface(item, true));
    meta.append(number, title, category, flags, choose);
    card.append(swatch, meta);
    return card;
  }

  function render() {
    if (!manifest || !grid) return;
    const query = (searchInput?.value || '').trim().toLowerCase();
    const category = categoryFilter?.value || '';
    const sensory = sensoryFilter?.value || '';
    const persona = personaFilter?.value || '';
    const context = contextFilter?.value || '';
    const matches = manifest.interfaces.filter((item) => {
      const haystack = [item.name, item.category, item.collection, item.shell, item.description, ...item.tags, item.categoryId === 'personal_companion' || /companion/i.test(item.category) ? 'emma companion persona' : '', /jarvis/i.test(item.category) ? 'jarvis hud' : ''].join(' ').toLowerCase();
      return (!query || haystack.includes(query))
        && (!category || item.categoryId === category)
        && (!sensory || item.sensoryMode === sensory)
        && (!persona || item.personaSupport === persona)
        && (!context || item.workContext === context);
    });
    grid.replaceChildren(...matches.map(makeCard));
    const count = document.getElementById('buddy-interface-count');
    if (count) count.textContent = matches.length + ' of ' + manifest.interfaces.length + ' views';
  }

  async function init() {
    if (!openButton || !dialog || !grid) return;
    try {
      const response = await fetch(MANIFEST_URL, { cache: 'no-cache' });
      if (!response.ok) throw new Error('Interface manifest returned HTTP ' + response.status);
      manifest = await response.json();
      if (manifest.schema !== 'dreamco.buddy_ui_interface_manifest.v1' || !Array.isArray(manifest.interfaces) || manifest.interfaces.length !== 100) {
        throw new Error('The interface manifest did not pass its 100-preset contract.');
      }
      addOptions(categoryFilter, [...new Map(manifest.interfaces.map((item) => [item.categoryId, item.category])).entries()].map(([id, label]) => ({id,label})).map((x)=>x.id), 'All categories');
      if (categoryFilter) {
        const labels = new Map(manifest.interfaces.map((item) => [item.categoryId, item.category]));
        Array.from(categoryFilter.options).forEach((option) => { if (option.value) option.textContent = labels.get(option.value) || option.value; });
      }
      addOptions(sensoryFilter, manifest.filters.sensoryMode, 'All sensory modes');
      addOptions(personaFilter, manifest.filters.personaSupport, 'All persona modes');
      addOptions(contextFilter, manifest.filters.workContext, 'All work contexts');
      try {
        const saved = localStorage.getItem(STORAGE_KEY);
        if (saved && manifest.interfaces.some((item) => item.id === saved)) activeId = saved;
      } catch (_) {}
      const initial = manifest.interfaces.find((item) => item.id === activeId) || manifest.interfaces[0];
      applyInterface(initial, false);
      [searchInput, categoryFilter, sensoryFilter, personaFilter, contextFilter].forEach((control) => control?.addEventListener('input', render));
      openButton.addEventListener('click', () => {
        if (typeof dialog.showModal === 'function') dialog.showModal();
        else dialog.setAttribute('open', '');
        searchInput?.focus();
      });
      closeButton?.addEventListener('click', () => dialog.close());
      dialog.addEventListener('click', (event) => { if (event.target === dialog) dialog.close(); });
      resetButton?.addEventListener('click', () => {
        [searchInput, categoryFilter, sensoryFilter, personaFilter, contextFilter].forEach((control) => { if (control) control.value = ''; });
        const classic = manifest.interfaces.find((item) => item.id === 'buddy-ui-001');
        applyInterface(classic, true);
      });
      render();
    } catch (error) {
      openButton.disabled = true;
      openButton.title = error.message;
      if (status) status.textContent = 'Interface gallery unavailable: ' + error.message;
    }
  }

  window.BuddyInterfaceStudio = {
    getManifest: () => manifest,
    getActiveInterface: () => manifest?.interfaces.find((item) => item.id === activeId) || null,
    apply: (id) => {
      const item = manifest?.interfaces.find((candidate) => candidate.id === id);
      if (!item) return false;
      applyInterface(item, true);
      return true;
    },
  };


  // The studio page (buddy-interface-studio.html) is a catalog, not the picker
  // dialog on buddy.html. Wire its bis-* controls to the same manifest.
  async function initStudio() {
    const gridEl = document.getElementById('bis-grid');
    if (!gridEl) return;
    const countEl = document.getElementById('bis-count');
    const detailEl = document.getElementById('bis-detail');
    const searchEl = document.getElementById('bis-search');
    const collectionEl = document.getElementById('bis-collection');
    const categoryEl = document.getElementById('bis-category');
    try {
      const response = await fetch(MANIFEST_URL, { cache: 'no-cache' });
      if (!response.ok) throw new Error('Interface manifest returned HTTP ' + response.status);
      manifest = await response.json();
      if (manifest.schema !== 'dreamco.buddy_ui_interface_manifest.v1' || !Array.isArray(manifest.interfaces) || manifest.interfaces.length !== 100) {
        throw new Error('The interface manifest did not pass its 100-preset contract.');
      }
      try {
        const saved = localStorage.getItem(STORAGE_KEY);
        if (saved && manifest.interfaces.some((item) => item.id === saved)) activeId = saved;
      } catch (_) {}
      const byCollection = (name) => manifest.interfaces.filter((item) => item.collection === name).length;
      document.getElementById('bis-total').textContent = String(manifest.interfaces.length);
      document.getElementById('bis-business').textContent = String(byCollection('Core Interfaces'));
      document.getElementById('bis-nextgen').textContent = String(byCollection('Atmosphere & Alternate Styles'));
      addOptions(categoryEl, [...new Set(manifest.interfaces.map((item) => item.category))], 'All categories');
      if (categoryEl) categoryEl.options[0].value = 'all';
      const detail = (item) => {
        if (!detailEl) return;
        const title = document.createElement('h2');
        title.textContent = item.name;
        const lines = [
          item.description,
          'Category: ' + item.category + ' · Collection: ' + item.collection,
          'Layout: ' + item.shell.replaceAll('_', ' ') + ' · Persona: ' + item.personaSupport + ' · Sensory: ' + item.sensoryMode,
          item.consentRequired
            ? 'Consent-gated: likeness features stay locked pending signed consent and a connected media runtime.'
            : item.requiredAdapters.length
              ? 'Preview only until connected: ' + item.requiredAdapters.join(', ') + '.'
              : 'Layout preview: applying it changes presentation only.',
        ].map((text) => { const p = document.createElement('p'); p.textContent = text; return p; });
        const use = document.createElement('button');
        use.type = 'button';
        use.className = 'buddy-interface-apply';
        use.textContent = item.id === activeId ? 'Current view' : 'Use this view';
        use.disabled = item.id === activeId;
        use.addEventListener('click', () => { applyInterface(item, true); detail(item); draw(); });
        const open = document.createElement('a');
        open.href = 'buddy.html';
        open.textContent = 'Open Buddy with this view';
        detailEl.replaceChildren(title, ...lines, use, document.createElement('br'), open);
      };
      const draw = () => {
        const query = (searchEl?.value || '').trim().toLowerCase();
        const collection = collectionEl?.value || 'all';
        const category = categoryEl?.value || 'all';
        const matches = manifest.interfaces.filter((item) =>
          (!query || [item.name, item.category, item.collection, item.shell, item.description, ...item.tags, /companion/i.test(item.category) ? 'emma companion persona' : '', /jarvis/i.test(item.category) ? 'jarvis hud' : ''].join(' ').toLowerCase().includes(query))
          && (collection === 'all' || item.collection === collection)
          && (category === 'all' || item.category === category));
        gridEl.replaceChildren(...matches.map((item) => {
          const card = makeCard(item);
          card.addEventListener('click', () => detail(item));
          return card;
        }));
        if (countEl) countEl.textContent = matches.length + ' of ' + manifest.interfaces.length + ' views';
      };
      [searchEl, collectionEl, categoryEl].forEach((control) => control?.addEventListener('input', draw));
      const initial = manifest.interfaces.find((item) => item.id === activeId) || manifest.interfaces[0];
      applyInterface(initial, false);
      detail(initial);
      draw();
    } catch (error) {
      if (countEl) countEl.textContent = 'Interface catalog unavailable: ' + error.message;
      if (detailEl) detailEl.textContent = 'The view catalog could not load. Reload to try again.';
    }
  }

  init();
  initStudio();
})();
