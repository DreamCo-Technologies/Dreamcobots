import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const source = readFileSync(new URL('../website/beat-worker.js', import.meta.url), 'utf8');

function startWorker(render) {
  const sent = [];
  const loaded = [];
  const self = {
    DreamBeats: { PARTS: ['drums', 'bass'], render },
    postMessage: (message, transfer) => sent.push({ message, transfer }),
  };
  vm.runInNewContext(source, { self, importScripts: (file) => loaded.push(file) });
  return { self, sent, loaded };
}

test('the beat worker reports progress and hands over every sound buffer', () => {
  const side = () => new Float32Array(4);
  const beat = { left: side(), right: side(), stems: { drums: [side(), side()], bass: [side(), side()] } };
  const { self, sent, loaded } = startWorker((recipe, options) => {
    assert.equal(recipe.tempo, 90);
    assert.deepEqual([...options.mute], ['bass']);
    options.progress(0.5);
    return beat;
  });
  self.onmessage({ data: { id: 7, recipe: { tempo: 90 }, mute: ['bass'] } });
  assert.deepEqual(loaded, ['beat-engine.js']);
  assert.equal(sent[0].message.id, 7);
  assert.equal(sent[0].message.progress, 0.5);
  assert.equal(sent[1].message.beat, beat);
  assert.equal(sent[1].transfer.length, 6);
  assert.equal(new Set(sent[1].transfer).size, 6);
});

test('the beat worker sends an error back instead of going silent', () => {
  const { self, sent } = startWorker(() => { throw new Error('bad recipe'); });
  self.onmessage({ data: { id: 8, recipe: {} } });
  assert.equal(sent.length, 1);
  assert.equal(sent[0].message.id, 8);
  assert.equal(sent[0].message.error, 'bad recipe');
});
