import test from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { solveArmTarget } from '../website/invention-kinematics.js';

const read = (name) => readFileSync(new URL(`../website/${name}`, import.meta.url), 'utf8');

test('inverse kinematics reconstructs reachable targets', () => {
  for (const [x, y, z] of [[2, 1.4, 1], [2, 0.22, 1], [-1.9, 2.2, -1.2], [-1.9, 0.35, -1.2], [0, 3.2, 0]]) {
    const pose = solveArmTarget(x, y, z);
    assert.ok(pose);
    const radius = 2 * Math.sin(pose.shoulder) + 2 * Math.sin(pose.shoulder + pose.elbow);
    const height = 0.65 + 2 * Math.cos(pose.shoulder) + 2 * Math.cos(pose.shoulder + pose.elbow);
    assert.ok(Math.abs(radius * Math.cos(pose.yaw) - x) < 1e-8);
    assert.ok(Math.abs(-radius * Math.sin(pose.yaw) - z) < 1e-8);
    assert.ok(Math.abs(height - y) < 1e-8);
  }
});

test('invalid and unreachable targets do not produce a pose', () => {
  for (const target of [[9, 9, 9], [NaN, 1, 0], [0, 0.65, 0]]) assert.equal(solveArmTarget(...target), null);
});

test('every control the studio script uses exists on the page', () => {
  const page = read('invention-studio-3d.html');
  const ids = [...read('invention-studio-3d.js').matchAll(/\$\('([a-z-]+)'\)/g)].map((match) => match[1]);
  assert.ok(ids.length > 20);
  for (const id of new Set(ids)) assert.match(page, new RegExp(`id="${id}"`), id);
  assert.match(page, /not engineering-validated|not engineering approval/);
  assert.match(page, /No robot is connected/);
});

test('local links on both pages lead to real files', () => {
  for (const name of ['invention-studio-3d.html', 'grok-buddy-playbook.html']) {
    for (const [, target] of read(name).matchAll(/(?:href|src)="(?!https?:|#)([^"?#]+)/g)) {
      assert.ok(existsSync(new URL(`../website/${target}`, import.meta.url)), `${name}: ${target}`);
    }
  }
});

test('the playbook has 180 distinct tasks and does not claim a live connection', () => {
  const { tasks } = JSON.parse(read('data/grok-buddy-playbook.json'));
  assert.equal(tasks.length, 180);
  assert.equal(new Set(tasks.map((task) => task.id)).size, 180);
  assert.match(read('grok-buddy-playbook.html'), /live Grok connection is not verified/);
});

test('the bundled 3D library loads offline and orbits a real camera', async () => {
  const three = await import('../website/vendor/three/three.module.js');
  const { OrbitControls } = await import('../website/vendor/three/OrbitControls.js');
  const camera = new three.PerspectiveCamera(50, 1, 0.1, 100);
  camera.position.set(0, 0, 5);
  const controls = new OrbitControls(camera);
  controls.maxDistance = 3;
  controls.update();
  assert.ok(Math.abs(camera.position.distanceTo(controls.target) - 3) < 1e-6);
  for (const name of ['three.module.js', 'OrbitControls.js']) {
    assert.doesNotMatch(read(`vendor/three/${name}`), /(?:from|import)\s*\(?['"]https?:/);
  }
  assert.match(read('vendor/three/LICENSE.txt'), /MIT License/);
});
