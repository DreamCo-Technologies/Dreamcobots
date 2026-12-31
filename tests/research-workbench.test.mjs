import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import test from 'node:test';

const page = readFileSync('website/research-workbench.html', 'utf8');
const script = readFileSync('website/research-workbench.js', 'utf8');
const commands = JSON.parse(readFileSync('website/data/workbench-commands.json', 'utf8')).commands;

test('every workbench voice command opens a page that exists', () => {
  assert.ok(commands.length > 0);
  for (const command of commands) {
    assert.equal(command.effect, 'navigation_only');
    assert.ok(existsSync(`website/${command.page}`), command.page);
  }
});

test('the workbench only calls the local bridge and every control it binds exists', () => {
  assert.match(script, /\['localhost','127\.0\.0\.1'\]\.includes\(location\.hostname\)/);
  assert.deepEqual([...script.matchAll(/fetch\('([^']+)'/g)].map((match) => match[1]), ['/api/local/workbench/']);
  for (const [, id] of script.matchAll(/\$\('([\w-]+)'\)/g)) assert.ok(page.includes(`id="${id}"`), id);
});
