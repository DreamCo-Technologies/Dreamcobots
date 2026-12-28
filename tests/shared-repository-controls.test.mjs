import assert from 'node:assert/strict';
import fs from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

// Execute both complete shared scripts with only their DOM boundary replaced.
// Relative URLs must remain inside the GitHub Pages repository prefix.
function browserDocument() {
  const appended = [];
  const document = {
    currentScript: null,
    scripts: appended,
    baseURI: 'https://example.github.io/Dreamcobots/',
    readyState: 'complete',
    getElementById: () => null,
    addEventListener() {},
    createElement: tagName => ({
      tagName,
      dataset: {},
      children: [],
      setAttribute() {},
      appendChild(node) { this.children.push(node); },
      classList: { toggle() {}, remove() {} },
    }),
    querySelector(selector) {
      if (selector === 'script[data-repository-actions]') {
        return appended.find(node => node.dataset.repositoryActions);
      }
      if (selector === 'script[data-dreamco-page-actions]') {
        return appended.find(node => node.dataset.dreamcoPageActions);
      }
      return null;
    },
    head: { appendChild: node => appended.push(node) },
    body: { prepend() {} },
  };
  return { document, appended };
}

for (const order of [['nav.js', 'desk-chrome.js'], ['desk-chrome.js', 'nav.js']]) {
  test(`repository controls load exactly once through ${order.join(' then ')}`, () => {
    const { document, appended } = browserDocument();
    const context = vm.createContext({
      document, URL, navigator: {}, window: { addEventListener() {} },
      location: { pathname: '/Dreamcobots/nested/page.html', protocol: 'https:' },
    });
    for (const name of [...order, ...order]) {
      document.currentScript = { src: `https://example.github.io/Dreamcobots/${name}?v=3` };
      vm.runInContext(fs.readFileSync(`website/${name}`, 'utf8'), context, { filename: name });
    }
    const loaders = appended.filter(node => node.dataset.repositoryActions);
    assert.equal(loaders.length, 1, 'loading either navigation twice must not duplicate controls');
    assert.equal(loaders[0].src, 'https://example.github.io/Dreamcobots/repository-actions.js');
    assert.equal(loaders[0].tagName, 'script');
  });
}

test('shared nav links the Buddy Control Panel and the page loads shared controls', () => {
  const nav = fs.readFileSync('website/nav.js', 'utf8');
  assert.match(nav, /href: 'buddy-control\.html'/);
  const page = fs.readFileSync('website/buddy-control.html', 'utf8');
  assert.match(page, /<script src="buddy-control\.js"><\/script>/);
  assert.match(page, /data-repository-actions="true"/);
  assert.match(page, /Runs require an authorized operator/);
});
