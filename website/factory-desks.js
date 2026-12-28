(function (root) {
  'use strict';
  const SESSION_LIMIT = 10000, PAGE = 36, MAX_LEASES = 8;
  function desks(contract, start=0) {
    if (contract?.schema !== 'dreamco.factory_desk_public.v1' || !Number.isSafeInteger(contract.slot_count) || contract.slot_count < 1 ||
        contract.id_pattern !== 'buddy-model-{slot:03d}' || !Array.isArray(contract.roles) ||
        contract.roles.length !== 10 || new Set(contract.roles).size !== 10 ||
        !contract.roles.every(v => typeof v === 'string' && /^[a-z_]+$/.test(v)) ||
        !Number.isInteger(contract.inventory_records) || contract.inventory_records < 0 ||
        !Array.isArray(contract.repositories) || !contract.repositories.includes('Dreamcobots') ||
        new Set(contract.repositories).size !== contract.repositories.length ||
        !contract.repositories.every(v => typeof v === 'string' && /^[A-Za-z0-9_-]{1,100}$/.test(v)) ||
        contract.live_execution_verified !== false || contract.assignment_status !== 'not_published') {
      throw Error('Invalid published desk contract');
    }
    /* Bounded client inventory window; larger registries remain represented in total. */
    if (!Number.isSafeInteger(start) || start < 0 || start >= contract.slot_count) throw Error('Invalid window');
    return Array.from({length: Math.min(contract.slot_count-start, SESSION_LIMIT)}, (_, i) => ({
      id: 'buddy-model-' + String(start+i + 1).padStart(3, '0'),
      role: contract.roles[(start+i) % contract.roles.length], extra: false, plan: null,
    }));
  }
  function match(d, query, role, state) {
    return (role === 'all' || d.role === role) &&
      (state === 'all' || state === (d.plan ? 'planned' : 'vacant')) &&
      [d.id, d.role, d.plan?.name, d.plan?.provider, d.plan?.repository, d.plan?.category].filter(Boolean).join(' ').toLowerCase().includes(query.trim().toLowerCase());
  }
  function claim(rows, id, target, limit, repository, allowedRepositories) {
    if (!Number.isInteger(limit) || limit < 1 || limit > MAX_LEASES ||
        rows.filter(d => d.plan).length >= limit || !target || !Number.isInteger(target.id) ||
        !Array.isArray(allowedRepositories) || !allowedRepositories.includes(repository) || typeof target.name !== 'string' || typeof target.provider !== 'string') return false;
    const desk = rows.find(d => d.id === id);
    if (!desk || desk.plan) return false;
    desk.plan = {targetId: target.id, name: target.name, provider: target.provider, repository, category: typeof target.category === 'string' ? target.category : 'Not catalogued'};
    return true;
  }
  if (typeof module === 'object' && module.exports) module.exports = {desks, match, claim, SESSION_LIMIT, PAGE, MAX_LEASES};
  if (!root.document) return;
  const $ = id => document.getElementById(id);
  function element(tag, content, cls) {
    const n = document.createElement(tag);
    if (content != null) n.textContent = content;
    if (cls) n.className = cls;
    return n;
  }
  function option(value, label) { const n = element('option', label); n.value = value; return n; }
  function link(href, label) { const a = element('a', label); a.href = href; return a; }
  async function mount() {
    const error = message => { $('factory-status').textContent = message; for (const n of $('factory-controls').querySelectorAll('input,select,button')) n.disabled = true; };
    try {
      const response = await fetch('data/buddy-factory-desks.json');
      if (!response.ok) throw Error('Unavailable');
      const contract = await response.json();
      let windowStart = 0, rows = desks(contract), extras = [];
      const reservations = new Map();
      function loadWindow(start) { windowStart=start; rows=desks(contract,start).map(d=>({...d,plan:reservations.get(d.id)||null})).concat(extras); offset=0; render(); }
      const catalog = root.BUDDY_MODEL_BENCHMARKS?.targets;
      if (!Array.isArray(catalog) || catalog.length < 1 || new Set(catalog.map(x => x.id)).size !== catalog.length) throw Error('Missing catalog');
      const targetMap = new Map(catalog.map(x => [String(x.id), x]));
      let offset = 0, extra = 0;
      const categories = [...new Set(catalog.map(t=>t.category).filter(v=>typeof v==='string'))].sort();
      for (const category of categories) $('factory-category').append(option(category, category));
      function populateTargets() {
        const picker = $('factory-target'); picker.replaceChildren(option('', 'Choose a model target'));
        const q = $('factory-model-query').value.trim().toLowerCase(); const c = $('factory-category').value;
        const matches = catalog.filter(t => (c==='all'||t.category===c) && [t.name,t.provider,t.category].join(' ').toLowerCase().includes(q));
        for (const t of matches.slice(0,200)) picker.append(option(String(t.id), t.name+' · '+t.provider+' · '+t.category));
        $('factory-candidate-status').textContent=matches.length+' matching catalog candidates; first '+Math.min(200,matches.length)+' shown. Narrow the filter to find others. No quality ranking without comparable benchmark receipts.';
      }
      for (const repository of contract.repositories) $('factory-repository').append(option(repository, repository));
      for (const role of contract.roles) $('factory-role').append(option(role, role.replaceAll('_', ' ')));
      populateTargets();
      $('factory-note').textContent = contract.slot_count+' total canonical slots; '+rows.length+' loaded in this browser window. '+contract.inventory_records + ' published verified inventory records; actual worker health, repository leases, branches and test receipts are not published. Roles shown are suggested rotation only.';
      function render() {
        const leaseCount = reservations.size;
        $('factory-window').textContent = 'Canonical '+(windowStart+1)+'–'+Math.min(contract.slot_count,windowStart+SESSION_LIMIT)+' of '+contract.slot_count;
        $('factory-window-prev').disabled = windowStart===0;
        $('factory-window-next').disabled = windowStart+SESSION_LIMIT>=contract.slot_count;
        const shown = rows.filter(d => match(d, $('factory-query').value, $('factory-role').value, $('factory-state').value));
        offset = Math.min(offset, Math.max(0, Math.floor((shown.length - 1) / PAGE) * PAGE));
        $('factory-status').textContent = shown.length + ' matching · ' + (contract.slot_count+extras.length) + ' desks · ' + leaseCount + ' local planning reservations · no workers started';
        $('factory-page').textContent = shown.length ? (offset + 1) + '–' + Math.min(shown.length, offset + PAGE) + ' of ' + shown.length : 'No matching desks';
        $('factory-prev').disabled = offset === 0;
        $('factory-next').disabled = offset + PAGE >= shown.length;
        $('factory-add').disabled = extras.length >= Number($('factory-extra-limit').value||10000);
        const grid = $('factory-grid'); grid.replaceChildren();
        for (const d of shown.slice(offset, offset + PAGE)) {
          const card = element('article', null, 'factory-desk');
          const art = element('div', null, 'factory-illustration');
          art.setAttribute('aria-hidden', 'true');
          art.append(element('span', null, 'factory-person'), element('span', null, 'factory-screen'), element('span', null, 'factory-table'));
          card.append(art, element('strong', d.id), element('span', d.role.replaceAll('_', ' '), 'mc-tag'));
          card.append(element('p', d.plan ? 'Planning reservation: ' + d.plan.name + ' · ' + d.plan.provider + ' · ' + d.plan.category : 'Vacant · no model bound'));
          if (d.plan) card.append(link('https://github.com/DreamCo-Technologies/' + d.plan.repository, 'Planned repository: ' + d.plan.repository));
          card.append(element('p', 'Actual task/branch lease: not verified. Exact model revision: not verified. Computer: unprovisioned. Tests: no verified execution receipt.'));
          const action = element('button', d.plan ? 'Release planning reservation' : 'Reserve selected model', 'mc-secondary');
          action.type = 'button';
          action.disabled = !d.plan && (leaseCount >= Number($('factory-limit').value) || !$('factory-target').value || !$('factory-repository').value);
          action.addEventListener('click', () => {
            if (d.plan) {d.plan = null; reservations.delete(d.id);}
            else if (reservations.size<Number($('factory-limit').value) && claim(rows, d.id, targetMap.get($('factory-target').value), Number($('factory-limit').value), $('factory-repository').value, contract.repositories)) reservations.set(d.id,d.plan);
            render();
          });
          card.append(action);
          if (d.extra && !d.plan) {
            const remove = element('button', 'Remove local desk', 'mc-secondary'); remove.type = 'button';
            remove.addEventListener('click', () => { rows.splice(rows.indexOf(d), 1); extras=extras.filter(x=>x.id!==d.id); render(); }); card.append(remove);
          }
          card.append(link('models.html', 'Model capability catalog'), document.createTextNode(' · '), link('benchmark-tracker.html', 'Benchmark evidence'), document.createTextNode(' · '), link('resource-connection-center.html', 'Connection setup'));
          grid.append(card);
        }
      }
      for (const id of ['factory-query','factory-role','factory-state']) $(id).addEventListener('input', () => {offset=0; render();});
      for (const id of ['factory-category','factory-model-query']) $(id).addEventListener('input', () => {populateTargets(); render();});
      for (const id of ['factory-target','factory-limit','factory-repository','factory-extra-limit']) $(id).addEventListener('change', render);
      $('factory-prev').addEventListener('click', () => {offset -= PAGE; render();});
      $('factory-next').addEventListener('click', () => {offset += PAGE; render();});
      $('factory-add').addEventListener('click', () => {
        if (extras.length < Number($('factory-extra-limit').value||10000)) { extra++; const row={id:'local-desk-'+extra, role:contract.roles[0], extra:true, plan:null}; extras.push(row); rows.push(row); $('factory-query').value='local-desk-'; $('factory-role').value='all'; $('factory-state').value='all'; offset=0; render(); }
      });
      $('factory-window-prev').addEventListener('click',()=>loadWindow(Math.max(0,windowStart-SESSION_LIMIT)));
      $('factory-window-next').addEventListener('click',()=>loadWindow(windowStart+SESSION_LIMIT));
      render();
    } catch (_) { error('Published desk registry or model catalog unavailable; no assumptions made.'); }
  }
  async function mountProviders() {
    try {
      const response=await fetch('data/factory-cloud-providers.json');
      if (!response.ok) throw Error('Unavailable');
      const data=await response.json();
      if (data.schema!=='dreamco.factory_provider_directory.v1'||!Array.isArray(data.providers)) throw Error('Invalid directory');
      function safeSource(value) {
        if (typeof value!=='string') return false;
        if (['buddy.html','resource-connection-center.html'].includes(value)) return true;
        try {const u=new URL(value);return u.protocol==='https:'&&!u.username&&!u.password&&!u.port&&!u.search&&!u.hash;}catch(_){return false;}
      }
      const rows=data.providers.filter(p=>['inference','training','storage'].includes(p.category)&&typeof p.label==='string'&&safeSource(p.source_url)&&p.live_verified===false&&p.automatic_spend===false&&p.automatic_download===false&&p.connection_status==='unavailable_without_authorized_backend');
      if(rows.length!==data.providers.length) throw Error('Invalid provider row');
      function renderProviders() {
        const q=$('factory-provider-query').value.trim().toLowerCase(), category=$('factory-provider-category').value;
        const shown=rows.filter(p=>(category==='all'||p.category===category)&&[p.label,p.category,p.environment].join(' ').toLowerCase().includes(q)).sort((a,b)=>Number(b.environment==='local')-Number(a.environment==='local')||a.label.localeCompare(b.label));
        $('factory-provider-status').textContent=shown.length+' of '+rows.length+' directory entries · no live accounts or usage verified';
        const list=$('factory-provider-list');list.replaceChildren();
        for(const p of shown) {
          const item=element('article',null,'factory-desk');
          item.append(element('strong',p.label),element('p',p.category+' · '+p.environment+' · '+p.adapter_status),element('p','Connection/usage: unavailable until authorized backend verification.'),link(p.source_url,'Official source'),link('resource-connection-center.html','Connection setup'));
          list.append(item);
        }
      }
      for(const id of ['factory-provider-query','factory-provider-category']) $(id).addEventListener('input',renderProviders);
      renderProviders();
    } catch (_) {$('factory-provider-status').textContent='Provider directory unavailable; no connection assumed.';}
  }
  mount();
  mountProviders();
})(typeof window === 'undefined' ? globalThis : window);
