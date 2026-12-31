import assert from 'node:assert/strict';
import fs from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const script = fs.readFileSync('media_studio/web/app.js', 'utf8');
const html = fs.readFileSync('media_studio/web/index.html', 'utf8');

function consentConsole({ status = 200, body = {}, confirm = true } = {}) {
  const nodes = new Map();
  for (const [, id] of html.matchAll(/id="([^"]+)"/g)) {
    nodes.set(id, {
      value: '', textContent: '', disabled: false, handlers: {},
      addEventListener(name, handler) { this.handlers[name] = handler; },
    });
  }
  const calls = [];
  const context = vm.createContext({
    document: { getElementById: id => nodes.get(id) },
    window: { confirm: () => confirm },
    navigator: {},
    fetch: async (path, options) => {
      calls.push({ path, options });
      return {
        ok: status < 400, status,
        headers: { get: () => 'application/json' },
        json: async () => body,
      };
    },
  });
  vm.runInContext(script, context, { filename: 'media_studio/web/app.js' });
  const click = id => nodes.get(id).handlers.click();
  return { nodes, calls, click };
}

test('an invite is validated before it is sent and never claims consent', async () => {
  const { nodes, calls, click } = consentConsole({
    body: {
      invite_token: 'one-time', project_id: 'project-1', expires_in_hours: 48,
      invite_type: 'project_access_request', consent_granted: false, delivery: 'caller_managed', note: 'n',
    },
  });
  nodes.get('accessToken').value = 'short-lived';
  nodes.get('projectId').value = 'project-1';
  nodes.get('ttlHours').value = '169';
  await click('createInvite');
  assert.equal(calls.length, 0);
  assert.match(nodes.get('inviteResult').textContent, /1 to 168 hours/);

  nodes.get('ttlHours').value = '48';
  await click('createInvite');
  assert.equal(calls.length, 1);
  assert.equal(calls[0].path, '/v1/projects/invites');
  assert.equal(calls[0].options.credentials, 'omit');
  assert.match(nodes.get('inviteResult').textContent, /Consent granted: no/);
  assert.equal(nodes.get('copyInvite').disabled, false);

  click('clearSession');
  assert.equal(nodes.get('accessToken').value, '');
  assert.equal(nodes.get('copyInvite').disabled, true);
});

test('revocation needs a confirmation and reports a refusal', async () => {
  const cancelled = consentConsole({ confirm: false });
  await cancelled.click('revokeConsent');
  assert.equal(cancelled.calls.length, 0);

  const refused = consentConsole({ status: 403, body: { detail: 'project_access_denied' } });
  refused.nodes.get('accessToken').value = 'short-lived';
  refused.nodes.get('projectId').value = 'project-1';
  refused.nodes.get('identityId').value = 'id_1';
  await refused.click('revokeConsent');
  assert.equal(refused.calls[0].path, '/v1/consent/revoke');
  assert.match(refused.nodes.get('revokeResult').textContent, /403: project_access_denied/);
  assert.equal(refused.nodes.get('revokeConsent').disabled, false);
});

test('every console button has a handler', () => {
  const { nodes } = consentConsole();
  for (const [, id] of html.matchAll(/<button id="([^"]+)"/g)) {
    assert.equal(typeof nodes.get(id).handlers.click, 'function', id);
  }
});
