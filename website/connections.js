(function () {
  'use strict';

  const CATALOG_URL = 'data/buddy-connection-catalog.json?v=2';
  const AUDIT_KEY = 'dreamco.buddy.connection.audit.v1';
  const LOCK_KEY = 'dreamco.buddy.connection.locked.v1';
  const RESOURCE_QUEUE_KEY = 'dreamco.buddy.resource.onboarding.queue.v1';
  const LOCAL_TOKEN_KEY = 'buddy-local-token';
  const SECRET_NAME = /^[A-Za-z][A-Za-z0-9_.:/-]{2,127}$/;
  const TOKEN_LIKE = /(?:github_pat_|gh[pousr]_|ghs_|(?:sk|rk)[-_](?:live|test)?|AIza[0-9A-Za-z_-]+|xox[baprs]-|Bearer\s+|BEGIN .*PRIVATE KEY)/i;
  const state = {
    catalog: null,
    audit: loadAudit(),
    locked: localStorage.getItem(LOCK_KEY) === 'true',
    backendConnections: [],
    backendReachable: false,
    modelProgress: window.BUDDY_MODEL_PROGRESS_CENTER || { summary: {}, taskCategories: [], providerOnboarding: [] },
    resourceQueue: loadResourceQueue(),
  };

  const byId = (id) => document.getElementById(id);

  function isLocalBridgeOrigin() {
    const hostname = String(location.hostname || '').toLowerCase();
    return ['localhost', '127.0.0.1', '::1', '[::1]'].includes(hostname)
      && ['http:', 'https:'].includes(location.protocol);
  }

  function captureLocalBridgeToken() {
    const hash = new URLSearchParams(location.hash.replace(/^#/, ''));
    const token = String(hash.get(LOCAL_TOKEN_KEY) || '');
    if (!token) return;
    if (isLocalBridgeOrigin() && /^[A-Za-z0-9_-]{32,256}$/.test(token)) {
      sessionStorage.setItem(LOCAL_TOKEN_KEY, token);
    } else {
      sessionStorage.removeItem(LOCAL_TOKEN_KEY);
    }
    history.replaceState(null, '', `${location.pathname}${location.search}`);
  }

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function statusGroup(status) {
    if (['adapter_ready', 'connected', 'sandbox_ready', 'ready'].includes(status)) return 'ready';
    if (['planned', 'profile', 'reference_only'].includes(status)) return 'planned';
    if (['user_handoff', 'user_action_required', 'local_bridge_required'].includes(status)) return 'action';
    return 'configuration';
  }

  function statusBadgeClass(group) {
    if (group === 'ready') return 'badge badge-green';
    if (group === 'action') return 'badge badge-amber';
    return 'badge badge-gray';
  }

  function authenticationLabel(id) {
    return state.catalog?.auth_methods.find((method) => method.id === id)?.label || String(id || 'Not specified').replaceAll('_', ' ');
  }

  function accessRows() {
    if (!state.catalog) return [];
    const rows = [];
    state.catalog.platform_profiles.forEach((profile) => {
      rows.push({
        id: `profile:${profile.id}`,
        type: 'connection',
        typeLabel: 'Connection',
        name: profile.label,
        source: 'Setup profile',
        method: authenticationLabel(profile.auth_method),
        boundary: `${profile.initial_access.replaceAll('_', ' ')} · ${(profile.default_scopes || []).join(', ') || 'provider minimum'}`,
        status: 'profile',
        statusLabel: 'Setup profile',
      });
    });
    state.backendConnections.forEach((connection) => {
      rows.push({
        id: `backend:${connection.id}`,
        type: 'connection',
        typeLabel: 'Connection',
        name: connection.name || connection.platform || 'Backend connection',
        source: 'Backend record',
        method: authenticationLabel(connection.authMethod),
        boundary: `${String(connection.accessMode || 'read_only').replaceAll('_', ' ')} · ${String(connection.environment || 'staging')}`,
        status: connection.status || 'planned',
        statusLabel: String(connection.status || 'planned').replaceAll('_', ' '),
      });
    });
    const localPlans = new Set();
    state.audit.filter((event) => event.type === 'connection_plan').forEach((event) => {
      const key = `${event.app}|${event.host}|${event.method}`;
      if (localPlans.has(key)) return;
      localPlans.add(key);
      rows.push({
        id: `local:${key}`,
        type: 'connection',
        typeLabel: 'Connection',
        name: event.app || 'Local plan',
        source: 'Browser-local plan',
        method: String(event.method || 'planned').replaceAll('_', ' '),
        boundary: event.host || 'Official host required',
        status: 'planned',
        statusLabel: 'Plan only',
      });
    });
    state.catalog.auth_methods.forEach((method) => {
      rows.push({
        id: `authentication:${method.id}`,
        type: 'authentication',
        typeLabel: 'Authentication',
        name: method.label,
        source: method.user_presence ? 'User present' : 'Backend method',
        method: method.secret_reference_required ? 'Secret reference required' : 'No secret reference',
        boundary: method.description,
        status: method.status,
        statusLabel: statusLabel(method).replace('Adapter ready', 'Adapter contract ready'),
      });
    });
    const localToken = sessionStorage.getItem(LOCAL_TOKEN_KEY) || '';
    state.catalog.secret_stores.forEach((store) => {
      const referenceCount = state.audit.filter((event) => event.secretStorage === store.id && event.secretReferenceConfigured === true).length;
      const status = store.id === 'managed_vault' ? 'configuration_required' : store.id === 'os_keychain' && !localToken ? 'local_bridge_required' : 'reference_only';
      rows.push({
        id: `secret:${store.id}`,
        type: 'secret',
        typeLabel: 'Secret storage',
        name: store.label,
        source: `${referenceCount} browser-known reference${referenceCount === 1 ? '' : 's'}`,
        method: 'Reference metadata only',
        boundary: store.resolution_boundary,
        status,
        statusLabel: store.id === 'managed_vault' ? 'Backend required' : store.id === 'os_keychain' && !localToken ? 'Start local bridge' : 'Reference support ready',
      });
    });
    return rows;
  }

  function renderAccessCenter() {
    if (!state.catalog) return;
    const allRows = accessRows();
    const query = byId('access-search').value.trim().toLowerCase();
    const type = byId('access-type').value;
    const group = byId('access-status').value;
    const filtered = allRows.filter((row) => {
      const haystack = [row.typeLabel, row.name, row.source, row.method, row.boundary, row.statusLabel].join(' ').toLowerCase();
      return (!query || haystack.includes(query)) && (type === 'all' || row.type === type) && (group === 'all' || statusGroup(row.status) === group);
    });
    const body = byId('access-registry');
    body.replaceChildren();
    filtered.forEach((row) => {
      const tr = document.createElement('tr');
      const typeCell = document.createElement('td');
      typeCell.append(element('span', `access-type-tag access-type-${row.type}`, row.typeLabel));
      const nameCell = document.createElement('td');
      const nameCopy = element('div', 'access-name');
      nameCopy.append(element('strong', '', row.name), element('span', '', row.source));
      nameCell.append(nameCopy);
      const methodCell = element('td', 'access-secondary', row.method);
      const boundaryCell = element('td', 'access-secondary', row.boundary);
      const stateCell = document.createElement('td');
      stateCell.append(element('span', statusBadgeClass(statusGroup(row.status)), row.statusLabel));
      tr.append(typeCell, nameCell, methodCell, boundaryCell, stateCell);
      body.append(tr);
    });
    if (!filtered.length) {
      const row = document.createElement('tr');
      const cell = element('td', 'access-empty', 'No records match these filters.');
      cell.colSpan = 5;
      row.append(cell);
      body.append(row);
    }
    const connectionRows = allRows.filter((row) => row.type === 'connection');
    const liveConnections = state.backendConnections.filter((connection) => connection.status === 'connected').length;
    byId('access-connection-count').textContent = connectionRows.length.toLocaleString();
    byId('access-secret-location-count').textContent = state.catalog.secret_stores.length.toLocaleString();
    byId('access-live-count').textContent = liveConnections.toLocaleString();
    byId('access-row-count').textContent = `Showing ${filtered.length.toLocaleString()} of ${allRows.length.toLocaleString()} public-safe records.`;
    byId('access-data-source').textContent = state.backendReachable ? 'Backend + catalog' : 'Static catalog + local plans';
    byId('access-data-source').className = state.backendReachable ? 'badge badge-green' : 'badge badge-gray';
    byId('access-center-summary').textContent = `${connectionRows.length.toLocaleString()} connection records, ${state.catalog.auth_methods.length} authentication methods, and ${state.catalog.secret_stores.length} secret-storage classes. ${liveConnections} backend connection${liveConnections === 1 ? '' : 's'} verified live. Credential values visible: 0.`;
  }

  async function loadBackendConnections() {
    try {
      const response = await fetch('/api/platform-connections', { cache: 'no-store', headers: { Accept: 'application/json' } });
      if (!response.ok || !(response.headers.get('content-type') || '').includes('application/json')) return;
      const payload = await response.json();
      if (!Array.isArray(payload)) return;
      state.backendConnections = payload.filter((item) => item && typeof item === 'object' && item.rawCredentialsExposed === false).slice(0, 250);
      state.backendReachable = true;
    } catch (_error) {
      state.backendConnections = [];
      state.backendReachable = false;
    } finally {
      renderAccessCenter();
    }
  }

  function loadAudit() {
    try {
      const value = JSON.parse(localStorage.getItem(AUDIT_KEY) || '[]');
      return Array.isArray(value) ? value.slice(0, 40) : [];
    } catch (_error) {
      return [];
    }
  }

  function saveAudit() {
    localStorage.setItem(AUDIT_KEY, JSON.stringify(state.audit.slice(0, 40)));
  }

  function loadResourceQueue() {
    try {
      const value = JSON.parse(localStorage.getItem(RESOURCE_QUEUE_KEY) || '[]');
      return Array.isArray(value)
        ? value.filter((item) => item && typeof item.provider === 'string' && typeof item.status === 'string').slice(0, 100)
        : [];
    } catch (_error) {
      return [];
    }
  }

  function saveResourceQueue() {
    localStorage.setItem(RESOURCE_QUEUE_KEY, JSON.stringify(state.resourceQueue.slice(0, 100)));
  }

  function updateResourceQueue(provider, status) {
    const existing = state.resourceQueue.find((item) => item.provider === provider);
    const update = { provider, status, updatedAt: new Date().toISOString() };
    if (existing) Object.assign(existing, update);
    else state.resourceQueue.push(update);
    state.resourceQueue = state.resourceQueue.slice(0, 100);
    saveResourceQueue();
  }

  function resourceAccessMatches(provider, filter) {
    if (filter === 'all') return true;
    if (filter === 'no_account') return !provider.accountRequired;
    if (filter === 'account_required') return provider.accountRequired;
    if (filter === 'free_first') return !provider.accountRequired || Number(provider.access?.declaredFreeTargetCount || 0) > 0;
    if (filter === 'paid_review') return provider.accountRequired && Number(provider.access?.declaredFreeTargetCount || 0) === 0;
    return true;
  }

  function providerQueueStatus(provider) {
    const queued = state.resourceQueue.find((item) => item.provider === provider.provider);
    if (queued) return queued.status;
    if (provider.liveProviderConnection) return 'live_verified';
    return provider.accountRequired ? 'user_handoff_required' : 'sandbox_setup_ready';
  }

  function resourceStatusLabel(status) {
    return {
      queue_prepared: 'Queue prepared',
      handoff_prepared: 'Handoff prepared',
      setup_opened: 'Setup opened',
      live_verified: 'Live verified',
      user_handoff_required: 'User handoff',
      sandbox_setup_ready: 'Sandbox setup',
    }[status] || String(status).replaceAll('_', ' ');
  }

  function prepareProviderHandoff(provider) {
    if (state.locked) {
      byId('resource-queue-summary').textContent = 'Unlock the planner before preparing a provider handoff.';
      return;
    }
    try {
      const url = officialUrl(provider.officialSource);
      const purpose = `Use ${provider.provider} only for approved Buddy tasks after exact-model sandbox and benchmark checks.`;
      byId('signup-app').value = provider.provider;
      byId('signup-url').value = url.href;
      byId('signup-purpose').value = purpose;
      renderSignupPlan({ app: provider.provider, url, purpose });
      updateResourceQueue(provider.provider, 'handoff_prepared');
      addAudit({ type: 'signup_handoff', app: provider.provider, host: url.hostname, method: 'user_handoff', status: 'user_action_required' });
      byId('resource-queue-summary').textContent = `${provider.provider} is prepared. The official page opens only when you choose it; you complete protected steps and approve any fee.`;
      renderResourceOnboarding();
      byId('signup-form').scrollIntoView({ behavior: 'smooth', block: 'center' });
    } catch (error) {
      byId('resource-queue-summary').textContent = error.message || 'Unable to prepare this provider handoff.';
    }
  }

  function prepareAllResourceSetups() {
    if (state.locked) {
      byId('resource-queue-summary').textContent = 'Unlock the planner before preparing the provider queue.';
      return;
    }
    const providers = state.modelProgress.providerOnboarding || [];
    state.resourceQueue = providers.map((provider) => ({
      provider: provider.provider,
      status: 'queue_prepared',
      updatedAt: new Date().toISOString(),
    }));
    saveResourceQueue();
    addAudit({
      type: 'resource_queue',
      app: `${providers.length} provider setups`,
      host: location.hostname || 'local-file',
      method: 'plan_only',
      status: 'queue_prepared_no_accounts_created',
    });
    renderResourceOnboarding();
  }

  function renderResourceOnboarding() {
    const providers = state.modelProgress.providerOnboarding || [];
    const summary = state.modelProgress.summary || {};
    byId('resource-target-count').textContent = Number(summary.modelTargets || 0).toLocaleString();
    byId('resource-provider-count').textContent = Number(summary.providerSources || providers.length).toLocaleString();
    byId('resource-account-count').textContent = Number(summary.providerAccountMaximum || providers.filter((provider) => provider.accountRequired).length).toLocaleString();
    byId('resource-live-count').textContent = Number(summary.liveConnected || 0).toLocaleString();

    const query = byId('resource-search').value.trim().toLowerCase();
    const task = byId('resource-task').value;
    const access = byId('resource-access').value;
    const visible = providers.filter((provider) => {
      const taskValues = [...(provider.curatedTaskCategories || []), ...(provider.discoveryTaskCoverage || [])];
      const haystack = [
        provider.provider,
        provider.connectionKind,
        provider.bestUseSummary,
        ...(provider.curatedStrengths || []),
        ...taskValues,
      ].join(' ').toLowerCase();
      return (!query || haystack.includes(query))
        && (task === 'all' || taskValues.includes(task))
        && resourceAccessMatches(provider, access);
    });

    const body = byId('resource-provider-rows');
    body.replaceChildren();
    visible.forEach((provider) => {
      const row = document.createElement('tr');
      const providerCell = document.createElement('td');
      const providerName = element('strong', '', provider.provider);
      const official = element('a', '', 'Official source');
      official.href = provider.officialSource;
      official.target = provider.officialSource.startsWith('http') ? '_blank' : '_self';
      official.rel = 'noopener';
      providerCell.append(providerName, official);

      const useCell = element('td', 'resource-provider-use', provider.bestUseSummary);
      const accessCell = document.createElement('td');
      accessCell.append(element('span', provider.accountRequired ? 'badge badge-amber' : 'badge badge-green', provider.access.label));
      const targetCell = element('td', '', String(provider.targetCount));
      const actionCell = document.createElement('td');
      const actions = element('div', 'resource-provider-actions');
      const status = providerQueueStatus(provider);
      actions.append(element('span', 'resource-provider-status', resourceStatusLabel(status)));

      if (provider.accountRequired) {
        const prepare = element('button', 'btn btn-outline btn-sm', 'Prepare handoff');
        prepare.type = 'button';
        prepare.addEventListener('click', () => prepareProviderHandoff(provider));
        actions.append(prepare);
      } else {
        const setup = element('a', 'btn btn-outline btn-sm', 'Open sandbox setup');
        setup.href = provider.setupPath;
        setup.addEventListener('click', () => {
          updateResourceQueue(provider.provider, 'setup_opened');
          renderResourceOnboarding();
        });
        actions.append(setup);
      }
      const askBuddy = element('a', 'resource-ask-buddy', 'Use with Buddy');
      askBuddy.href = `buddy.html?prompt=${encodeURIComponent(`Connect ${provider.provider} efficiently for my task. Use the free or local route first, verify exact models, and pause before signup, credentials, paid use, or external changes.`)}`;
      actions.append(askBuddy);
      actionCell.append(actions);
      row.append(providerCell, useCell, accessCell, targetCell, actionCell);
      body.append(row);
    });
    if (!visible.length) {
      const row = document.createElement('tr');
      const cell = element('td', 'access-empty', 'No providers match these filters.');
      cell.colSpan = 5;
      row.append(cell);
      body.append(row);
    }
    const queued = state.resourceQueue.length;
    byId('resource-queue-summary').textContent = queued
      ? `${queued.toLocaleString()} provider setups prepared on this device. Accounts created: 0. Forms submitted: 0. Payments made: 0.`
      : `${providers.length.toLocaleString()} providers cover ${Number(summary.modelTargets || 0).toLocaleString()} targets. Prepare the queue, then complete one official provider handoff at a time.`;
    byId('resource-provider-row-count').textContent = `Showing ${visible.length.toLocaleString()} of ${providers.length.toLocaleString()} provider setups.`;
  }

  function addAudit(event) {
    state.audit.unshift({ ...event, at: new Date().toISOString() });
    state.audit = state.audit.slice(0, 40);
    saveAudit();
    renderAudit();
    renderAccessCenter();
  }

  function officialUrl(raw) {
    const url = new URL(raw);
    if (url.protocol !== 'https:' || url.username || url.password) {
      throw new Error('Use an official HTTPS URL without embedded credentials.');
    }
    return url;
  }

  function setError(id, message) {
    const target = byId(id);
    target.textContent = message || '';
    target.hidden = !message;
  }

  function validatedSecretReference(raw, provider) {
    const value = String(raw || '').trim();
    const highEntropyValue = value.length >= 32 && /^[A-Za-z0-9_-]+$/.test(value);
    const invalidEnvironmentName = provider === 'environment' && !/^[A-Z][A-Z0-9_]{2,127}$/.test(value);
    if (!SECRET_NAME.test(value) || TOKEN_LIKE.test(value) || highEntropyValue || invalidEnvironmentName) {
      throw new Error('Enter a secret reference name, not a key or token value.');
    }
    return value;
  }

  function looksLikeRawSecret(raw) {
    const value = String(raw || '').trim();
    if (TOKEN_LIKE.test(value)) return true;
    if (value.length < 24 || /[\s/:]/.test(value)) return false;
    const classes = [/[a-z]/.test(value), /[A-Z]/.test(value), /\d/.test(value), /[^A-Za-z0-9]/.test(value)].filter(Boolean).length;
    return classes >= 2;
  }

  function providerIdFromApp() {
    return String(byId('connection-app').value || 'provider').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 64) || 'provider';
  }

  function suggestedSecretName() {
    const app = String(byId('connection-app').value || 'PROVIDER').toUpperCase().replace(/[^A-Z0-9]+/g, '_').replace(/^_|_$/g, '').slice(0, 96) || 'PROVIDER';
    return `${app}_API_KEY`;
  }

  function setSecretIntakeStatus(message, success = false) {
    const target = byId('secret-intake-status');
    target.textContent = message || '';
    target.hidden = !message;
    target.style.color = success ? 'var(--green)' : '';
    target.style.borderColor = success ? 'rgba(34,197,94,.35)' : '';
    target.style.background = success ? 'rgba(34,197,94,.08)' : '';
  }

  function closeSecretIntake() {
    byId('secret-intake-value').value = '';
    byId('secret-intake-approval').checked = false;
    setSecretIntakeStatus('');
    byId('secret-intake-dialog').close();
  }

  function openSecretIntake(prefill = '') {
    setSecretIntakeStatus('');
    byId('secret-intake-account').value = byId('secret-reference').value.trim() || suggestedSecretName();
    byId('secret-intake-value').value = prefill;
    byId('secret-intake-approval').checked = false;
    const localToken = isLocalBridgeOrigin() ? (sessionStorage.getItem(LOCAL_TOKEN_KEY) || '') : '';
    byId('secret-intake-submit').disabled = !localToken;
    byId('secret-intake-boundary').textContent = localToken
      ? "The key goes directly to this Mac's Keychain through Buddy's authenticated loopback bridge. It is never written to browser storage, logs, generated files, or the connection plan."
      : 'Secure key storage is available only from the local Buddy bridge. Start the Buddy CLI locally, then reopen App Connections from that session.';
    byId('secret-intake-dialog').showModal();
    byId('secret-intake-value').focus();
  }

  async function storeSecretInKeychain(event) {
    event.preventDefault();
    setSecretIntakeStatus('');
    const localToken = isLocalBridgeOrigin() ? (sessionStorage.getItem(LOCAL_TOKEN_KEY) || '') : '';
    if (!isLocalBridgeOrigin() || !localToken) {
      setSecretIntakeStatus('Open App Connections on the local Buddy loopback bridge before storing a key. Public and file previews never accept raw credentials.');
      return;
    }
    const account = byId('secret-intake-account').value.trim();
    let secretValue = byId('secret-intake-value').value;
    try {
      validatedSecretReference(account, 'os_keychain');
      if (secretValue.length < 8 || secretValue.length > 16384 || /[\0\r\n]/.test(secretValue)) throw new Error('Enter a key between 8 and 16,384 characters without line breaks.');
      if (!byId('secret-intake-approval').checked) throw new Error('Approve this one Keychain write.');
      const requestBody = JSON.stringify({ provider: providerIdFromApp(), account, secret: secretValue, approved: true });
      byId('secret-intake-value').value = '';
      secretValue = '';
      const response = await fetch('/api/local/secrets/store', {
        method: 'POST',
        headers: { Authorization: `Bearer ${localToken}`, 'Content-Type': 'application/json' },
        body: requestBody,
        cache: 'no-store',
        credentials: 'omit',
        redirect: 'error',
        referrerPolicy: 'no-referrer',
      });
      if (!(response.headers.get('content-type') || '').includes('application/json')) {
        throw new Error('Local Keychain bridge returned an invalid response.');
      }
      const result = await response.json();
      if (!response.ok || !result.ok || !result.reference) throw new Error(result.error || 'Local Keychain storage failed safely.');
      byId('secret-provider').value = 'os_keychain';
      byId('secret-reference').value = validatedSecretReference(result.reference, 'os_keychain');
      setSecretIntakeStatus('Stored in macOS Keychain. Only the reference remains in this form.', true);
      addAudit({
        type: 'keychain_reference',
        app: byId('connection-app').value.trim() || 'Provider',
        host: 'local-keychain',
        method: 'os_keychain',
        status: 'stored',
        secretStorage: 'os_keychain',
        secretReferenceConfigured: true,
      });
      window.setTimeout(closeSecretIntake, 650);
    } catch (error) {
      byId('secret-intake-value').value = '';
      secretValue = '';
      setSecretIntakeStatus(error.message || 'Local Keychain storage failed safely.');
    }
  }

  function statusLabel(method) {
    if (method.status === 'adapter_ready') return 'Adapter ready';
    if (method.status === 'user_handoff') return 'User handoff';
    return 'Configuration required';
  }

  function statusBadge(method) {
    if (method.status === 'adapter_ready') return 'badge badge-green';
    if (method.status === 'user_handoff') return 'badge badge-amber';
    return 'badge badge-gray';
  }

  function renderCatalog() {
    const methods = state.catalog.auth_methods;
    byId('auth-method-count').textContent = String(methods.length);
    byId('gate-count').textContent = String(state.catalog.user_presence_gates.length);
    byId('catalog-status').textContent = 'Registry loaded';
    byId('catalog-status').className = 'badge badge-green';

    const methodGrid = byId('auth-method-grid');
    methodGrid.replaceChildren();
    methods.forEach((method) => {
      const card = element('article', 'auth-method-card');
      const heading = element('div', 'auth-method-heading');
      heading.append(element('strong', '', method.label));
      heading.append(element('span', statusBadge(method), statusLabel(method)));
      card.append(heading, element('p', '', method.description));
      const controls = element('div', 'auth-method-controls');
      controls.append(
        element('span', method.user_presence ? 'control-chip control-chip-user' : 'control-chip', method.user_presence ? 'User present' : 'Backend'),
        element('span', 'control-chip', method.secret_reference_required ? 'Secret reference' : 'No raw secret')
      );
      card.append(controls);
      methodGrid.append(card);
    });

    const profiles = state.catalog.platform_profiles || [];
    byId('platform-profile-count').textContent = `${profiles.length} profiles`;
    const profileGrid = byId('platform-profile-grid');
    profileGrid.replaceChildren();
    profiles.forEach((profile) => {
      const card = element('article', 'auth-method-card');
      const heading = element('div', 'auth-method-heading');
      heading.append(element('strong', '', profile.label), element('span', 'badge badge-green', profile.initial_access.replaceAll('_', ' ')));
      const use = element('button', 'btn btn-outline btn-sm', 'Prepare connection');
      use.type = 'button';
      use.addEventListener('click', () => applyPlatformProfile(profile));
      card.append(heading, element('p', '', profile.recommended_identity), element('p', '', profile.write_policy), use);
      profileGrid.append(card);
    });

    const methodSelect = byId('connection-method');
    methodSelect.replaceChildren();
    methods.forEach((method) => {
      const option = element('option', '', method.label);
      option.value = method.id;
      methodSelect.append(option);
    });
    updateSecretFields();

    const gateList = byId('gate-list');
    gateList.replaceChildren();
    state.catalog.user_presence_gates.forEach((gate) => {
      const row = element('div', 'connection-list-row');
      row.append(element('span', 'gate-mark', 'User'), element('strong', '', gate.label));
      gateList.append(row);
    });

    const contractList = byId('contract-list');
    contractList.replaceChildren();
    state.catalog.connector_contracts.forEach((contract) => {
      const row = element('div', 'connection-list-row connection-contract-row');
      const copy = element('div');
      copy.append(element('strong', '', contract.label), element('span', '', contract.minimum_scope));
      row.append(copy);
      contractList.append(row);
    });
    renderAccessCenter();
  }

  function activatePanel(panelId) {
    document.querySelectorAll('[data-panel]').forEach((tab) => tab.classList.toggle('active', tab.dataset.panel === panelId));
    document.querySelectorAll('.connection-panel').forEach((panel) => { panel.hidden = panel.id !== panelId; });
  }

  function applyPlatformProfile(profile) {
    const method = state.catalog.auth_methods.find(item => item.id === profile.auth_method);
    byId('connection-app').value = profile.label;
    byId('connection-url').value = profile.official_url;
    byId('connection-resource').value = profile.contract === 'developer' || profile.contract === 'device' ? 'application' : 'custom';
    byId('connection-environment').value = 'staging';
    byId('connection-access').value = profile.initial_access === 'read_only' ? 'read_only' : 'read_only';
    if (method) byId('connection-method').value = method.id;
    byId('connection-scopes').value = (profile.default_scopes || []).join(', ');
    updateSecretFields();
    activatePanel('connect-panel');
    byId('connection-app').focus();
  }

  function updateSecretFields() {
    if (!state.catalog) return;
    const method = state.catalog.auth_methods.find((item) => item.id === byId('connection-method').value);
    const visible = Boolean(method && method.secret_reference_required);
    byId('secret-reference-fields').hidden = !visible;
    byId('secret-reference').required = visible;
  }

  function applyQueryPrefill() {
    const params = new URLSearchParams(location.search);
    const onboarding = String(params.get('onboarding') || '').trim();
    const app = String(params.get('app') || '').trim();
    const rawUrl = String(params.get('url') || '').trim();
    const methodId = String(params.get('method') || '').trim();
    const action = String(params.get('action') || '').trim();
    if (onboarding === 'all') {
      activatePanel('signup-panel');
      byId('resource-search').focus();
    }
    if (action === 'store-secret') {
      openSecretIntake();
      return;
    }
    if (!app && !rawUrl && !methodId) return;
    if (app) byId('connection-app').value = app.slice(0, 80);
    if (rawUrl) {
      try { byId('connection-url').value = officialUrl(rawUrl).href; } catch (_error) { /* Keep invalid URL out of the form. */ }
    }
    if (state.catalog.auth_methods.some((item) => item.id === methodId)) byId('connection-method').value = methodId;
    updateSecretFields();
    activatePanel('connect-panel');
    byId('connection-app').focus();
  }

  function appendPlanHeading(target, label, status, badgeClass) {
    const heading = element('div', 'connection-section-heading');
    heading.append(element('strong', '', label), element('span', badgeClass, status));
    target.append(heading);
  }

  function appendPlanList(target, label, items) {
    target.append(element('h3', '', label));
    const list = element('ol', 'connection-plan-list');
    items.forEach((item) => list.append(element('li', '', item)));
    target.append(list);
  }

  function appendOfficialLink(target, url, label) {
    const link = element('a', 'btn btn-outline btn-sm connection-official-link', label);
    link.href = url.href;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    target.append(link);
  }

  function renderConnectionPlan({ app, url, resourceType, environment, accessMode, method, scopes, secretProvider, secretReference }) {
    const target = byId('connection-result');
    target.replaceChildren();
    appendPlanHeading(target, app, 'User approval required', 'badge badge-amber');

    const summary = element('dl', 'connection-plan-summary');
    [
      ['Official host', url.hostname],
      ['Connection type', resourceType.replaceAll('_', ' ')],
      ['Environment', environment],
      ['Initial access', accessMode.replaceAll('_', ' ')],
      ['Method', method.label],
      ['Scopes', scopes.length ? scopes.join(', ') : 'Provider minimum'],
      ['Secret handling', method.secret_reference_required ? `${secretProvider}:${secretReference}` : 'No raw credential collected'],
    ].forEach(([label, value]) => {
      summary.append(element('dt', '', label), element('dd', '', value));
    });
    target.append(summary);

    const steps = [];
    if (method.id === 'oauth_pkce') {
      steps.push('Backend loads the official authorization endpoint and public client id.');
      steps.push('User signs in and reviews the exact scopes on the provider domain.');
      steps.push('Backend validates state and exchanges the code with a session-only PKCE verifier.');
    } else if (method.id === 'oauth_device') {
      steps.push('Backend requests a short-lived device code.');
      steps.push('User verifies the code on the official provider domain.');
      steps.push('Backend stores the resulting scoped token in the approved vault.');
    } else if (method.user_presence) {
      steps.push('Buddy opens the official authentication route.');
      steps.push('User completes SSO, passkey, MFA, or session verification.');
      steps.push('Buddy receives connection status without receiving the credential.');
    } else {
      steps.push('Backend resolves the named secret reference.');
      steps.push('Connector passes its sandbox health check.');
      steps.push('User approves write, publish, account, or money-moving actions when requested.');
    }
    if (resourceType !== 'application') {
      steps.unshift('Create a restricted service identity for only the selected resources.');
      steps.push('Run schema, connectivity, query-limit, timeout, and audit-log checks in a sandbox.');
      if (accessMode === 'read_write') steps.push('Keep every write disabled until the owner approves the exact operation.');
    }
    appendPlanList(target, 'Connection path', steps);
    appendOfficialLink(target, url, 'Open official app');

    const footer = element('div', 'connection-plan-footer');
    footer.append(element('span', 'status-dot status-dot-warn'), element('span', '', 'Static preview: backend execution is not connected here.'));
    target.append(footer);
  }

  function handleConnection(event) {
    event.preventDefault();
    setError('connection-error', '');
    if (state.locked) {
      setError('connection-error', 'Unlock the planner before creating a connection plan.');
      return;
    }
    try {
      const form = new FormData(event.currentTarget);
      const app = String(form.get('app') || '').trim();
      const url = officialUrl(String(form.get('url') || ''));
      const resourceType = String(form.get('resourceType') || 'application');
      const environment = String(form.get('environment') || 'staging');
      const accessMode = String(form.get('accessMode') || 'read_only');
      const method = state.catalog.auth_methods.find((item) => item.id === form.get('method'));
      if (!method) throw new Error('Choose a supported authentication method.');
      const scopes = String(form.get('scopes') || '')
        .split(',')
        .map((value) => value.trim())
        .filter(Boolean);
      if (scopes.some((scope) => !/^[A-Za-z0-9._:/-]{1,80}$/.test(scope))) {
        throw new Error('Scopes may use letters, numbers, dots, slashes, colons, dashes, and underscores.');
      }

      const secretProvider = String(form.get('secretProvider') || '');
      const secretReference = method.secret_reference_required
        ? validatedSecretReference(String(form.get('secretReference') || ''), secretProvider)
        : '';

      renderConnectionPlan({ app, url, resourceType, environment, accessMode, method, scopes, secretProvider, secretReference });
      addAudit({
        type: 'connection_plan',
        app,
        host: url.hostname,
        method: `${resourceType}:${method.id}`,
        status: 'user_action_required',
        secretStorage: method.secret_reference_required ? secretProvider : 'not_required',
        secretReferenceConfigured: Boolean(secretReference),
      });
    } catch (error) {
      setError('connection-error', error.message || 'Unable to prepare the connection plan.');
    }
  }

  function renderTransferPlan({ connector, kind, sourceProvider, destinationProvider, audience, scopes, reason, ttl }) {
    const target = byId('transfer-result');
    target.replaceChildren();
    appendPlanHeading(target, connector, 'Backend vault required', 'badge badge-amber');

    const summary = element('dl', 'connection-plan-summary');
    [
      ['Token class', kind.replaceAll('_', ' ')],
      ['App audience', audience.origin],
      ['Scopes', scopes.length ? scopes.join(', ') : 'Provider minimum'],
      ['Source', `${sourceProvider} reference configured`],
      ['Destination', `${destinationProvider} reference configured`],
      ['Expires', `${ttl} seconds after creation`],
      ['Approval', 'Recorded for this handoff only'],
      ['Reason', reason],
    ].forEach(([label, value]) => {
      summary.append(element('dt', '', label), element('dd', '', value));
    });
    target.append(summary);
    appendPlanList(target, 'Secure transfer path', [
      'Trusted backend resolves the source reference without returning the token.',
      'Backend writes directly to the approved destination for the same app audience.',
      'The one-time plan is consumed and source memory is cleared.',
      'Only transfer metadata is retained; rotate the source token after a migration.',
    ]);

    const footer = element('div', 'connection-plan-footer');
    footer.append(element('span', 'status-dot status-dot-warn'), element('span', '', 'Static preview: a configured backend vault performs the transfer.'));
    target.append(footer);
  }

  function handleTransfer(event) {
    event.preventDefault();
    setError('transfer-error', '');
    if (state.locked) {
      setError('transfer-error', 'Unlock the planner before preparing a token handoff.');
      return;
    }
    try {
      const form = new FormData(event.currentTarget);
      const connector = String(form.get('connector') || '').trim();
      if (!/^[a-z][a-z0-9-]{2,63}$/.test(connector)) {
        throw new Error('Connector id must be a lowercase app slug.');
      }
      const kind = String(form.get('kind') || '');
      const allowedKinds = state.catalog.token_transfer.allowed_token_kinds;
      if (!allowedKinds.includes(kind)) throw new Error('Choose an approved transferable token class.');

      const sourceProvider = String(form.get('sourceProvider') || '');
      const destinationProvider = String(form.get('destinationProvider') || '');
      const sourceReference = validatedSecretReference(form.get('sourceReference'), sourceProvider);
      const destinationReference = validatedSecretReference(form.get('destinationReference'), destinationProvider);
      if (sourceProvider === destinationProvider && sourceReference === destinationReference) {
        throw new Error('Source and destination references must be different.');
      }
      if (!state.catalog.token_transfer.writable_destinations.includes(destinationProvider)) {
        throw new Error('Destination must be a writable keychain or managed vault.');
      }

      const sourceAudience = officialUrl(String(form.get('sourceAudience') || ''));
      const destinationAudience = officialUrl(String(form.get('destinationAudience') || ''));
      if (sourceAudience.origin !== destinationAudience.origin) {
        throw new Error('Tokens cannot move between apps. Authorize the destination app separately.');
      }
      const scopes = String(form.get('scopes') || '')
        .split(',')
        .map((value) => value.trim())
        .filter(Boolean);
      if (scopes.some((scope) => !/^[A-Za-z0-9._:/-]{1,80}$/.test(scope))) {
        throw new Error('Scopes may use letters, numbers, dots, slashes, colons, dashes, and underscores.');
      }
      const reason = String(form.get('reason') || '').trim();
      const ttl = Number(form.get('ttl'));
      if (reason.length < 5) throw new Error('A clear transfer reason is required.');
      if (TOKEN_LIKE.test(reason) || /[A-Za-z0-9_-]{32,}/.test(reason)) {
        throw new Error('Transfer reason must not contain a key or token value.');
      }
      if (sourceAudience.search || sourceAudience.hash || destinationAudience.search || destinationAudience.hash) {
        throw new Error('App audiences must not contain query parameters or fragments.');
      }
      if (![60, 120, 300].includes(ttl)) throw new Error('Choose an approved short plan lifetime.');
      if (form.get('approval') !== 'on') throw new Error('Explicit approval is required for this handoff.');

      renderTransferPlan({ connector, kind, sourceProvider, destinationProvider, audience: sourceAudience, scopes, reason, ttl });
      addAudit({
        type: 'token_handoff',
        app: connector,
        host: sourceAudience.hostname,
        method: kind,
        status: 'backend_vault_execution_required',
      });
    } catch (error) {
      setError('transfer-error', error.message || 'Unable to prepare the token handoff.');
    }
  }

  function renderSignupPlan({ app, url, purpose }) {
    const target = byId('signup-result');
    target.replaceChildren();
    appendPlanHeading(target, app, 'User handoff', 'badge badge-amber');

    const summary = element('dl', 'connection-plan-summary');
    [['Official host', url.hostname], ['Purpose', purpose], ['Automatic submission', 'Disabled']].forEach(([label, value]) => {
      summary.append(element('dt', '', label), element('dd', '', value));
    });
    target.append(summary);
    appendPlanList(
      target,
      'Required handoffs',
      state.catalog.user_presence_gates.map((gate) => gate.label)
    );
    appendOfficialLink(target, url, 'Open official signup');
    const footer = element('div', 'connection-plan-footer');
    footer.append(element('span', 'status-dot status-dot-warn'), element('span', '', 'Buddy may prepare fields; only the user can submit protected steps.'));
    target.append(footer);
  }

  function handleSignup(event) {
    event.preventDefault();
    setError('signup-error', '');
    if (state.locked) {
      setError('signup-error', 'Unlock the planner before creating a sign-up handoff.');
      return;
    }
    try {
      const form = new FormData(event.currentTarget);
      const app = String(form.get('app') || '').trim();
      const url = officialUrl(String(form.get('url') || ''));
      const purpose = String(form.get('purpose') || '').trim();
      if (app.length < 2 || purpose.length < 5) throw new Error('App label and account purpose are required.');
      renderSignupPlan({ app, url, purpose });
      addAudit({ type: 'signup_handoff', app, host: url.hostname, method: 'user_handoff', status: 'user_action_required' });
    } catch (error) {
      setError('signup-error', error.message || 'Unable to prepare the sign-up handoff.');
    }
  }

  function renderAudit() {
    const target = byId('connection-audit');
    target.replaceChildren();
    if (!state.audit.length) {
      target.append(element('div', 'empty-audit', 'No connection plans recorded in this browser.'));
      return;
    }
    state.audit.forEach((event) => {
      const row = element('article', 'audit-row');
      const copy = element('div');
      copy.append(element('strong', '', event.app), element('span', '', `${event.host} · ${event.method}`));
      const time = element('time', '', new Date(event.at).toLocaleString());
      time.dateTime = event.at;
      row.append(copy, time);
      target.append(row);
    });
  }

  function renderLock() {
    const button = byId('planner-lock');
    button.textContent = state.locked ? 'Unlock planner' : 'Lock planner';
    button.classList.toggle('connection-locked', state.locked);
    byId('access-store-secret').disabled = state.locked;
    byId('secret-intake-open').disabled = state.locked;
  }

  function toggleLock() {
    if (state.locked && !window.confirm('Unlock connection planning in this browser?')) return;
    state.locked = !state.locked;
    localStorage.setItem(LOCK_KEY, String(state.locked));
    addAudit({
      type: 'planner_lock',
      app: 'Buddy connection planner',
      host: location.hostname || 'local-file',
      method: 'policy',
      status: state.locked ? 'locked' : 'unlocked',
    });
    renderLock();
  }

  function wireTabs() {
    document.querySelectorAll('[data-panel]').forEach((button) => {
      button.addEventListener('click', () => activatePanel(button.dataset.panel));
    });
  }

  async function start() {
    captureLocalBridgeToken();
    wireTabs();
    renderAudit();
    renderLock();
    byId('planner-lock').addEventListener('click', toggleLock);
    byId('access-search').addEventListener('input', renderAccessCenter);
    byId('access-type').addEventListener('change', renderAccessCenter);
    byId('access-status').addEventListener('change', renderAccessCenter);
    byId('resource-search').addEventListener('input', renderResourceOnboarding);
    byId('resource-task').addEventListener('change', renderResourceOnboarding);
    byId('resource-access').addEventListener('change', renderResourceOnboarding);
    byId('resource-queue-all').addEventListener('click', prepareAllResourceSetups);
    byId('access-new-connection').addEventListener('click', () => { activatePanel('connect-panel'); byId('connection-app').focus(); });
    byId('access-store-secret').addEventListener('click', () => openSecretIntake());
    byId('access-view-auth').addEventListener('click', () => activatePanel('catalog-panel'));
    byId('connection-method').addEventListener('change', updateSecretFields);
    byId('secret-intake-open').addEventListener('click', () => openSecretIntake());
    byId('secret-reference').addEventListener('input', (event) => {
      const value = event.currentTarget.value;
      if (!looksLikeRawSecret(value)) return;
      event.currentTarget.value = '';
      openSecretIntake(value);
    });
    byId('secret-intake-form').addEventListener('submit', storeSecretInKeychain);
    byId('secret-intake-close').addEventListener('click', closeSecretIntake);
    byId('secret-intake-cancel').addEventListener('click', closeSecretIntake);
    byId('secret-intake-dialog').addEventListener('cancel', (event) => { event.preventDefault(); closeSecretIntake(); });
    byId('connection-form').addEventListener('submit', handleConnection);
    byId('transfer-form').addEventListener('submit', handleTransfer);
    byId('signup-form').addEventListener('submit', handleSignup);
    byId('clear-connection-audit').addEventListener('click', () => {
      state.audit = [];
      saveAudit();
      renderAudit();
    });

    const taskSelect = byId('resource-task');
    (state.modelProgress.taskCategories || []).forEach((task) => {
      const option = element('option', '', task);
      option.value = task;
      taskSelect.append(option);
    });
    renderResourceOnboarding();

    try {
      const response = await fetch(CATALOG_URL, { cache: 'no-store' });
      if (!response.ok) throw new Error(`Catalog request failed (${response.status}).`);
      state.catalog = await response.json();
      renderCatalog();
      applyQueryPrefill();
      await loadBackendConnections();
    } catch (error) {
      byId('catalog-status').textContent = 'Catalog unavailable';
      byId('catalog-status').className = 'badge badge-amber';
      byId('auth-method-grid').append(element('div', 'connection-error', error.message || 'Catalog unavailable.'));
    }
  }

  start();
})();
