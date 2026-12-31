import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { runInNewContext } from 'node:vm';

const html = readFileSync('website/buddy.html', 'utf8');
const script = readFileSync('website/buddy.js', 'utf8');

test('Buddy backend chat uses authenticated conversation history and SSE streaming', () => {
  assert.match(script, /fetch\('\/api\/conversations'/);
  assert.match(script, /\/api\/conversations\/.*\/stream/);
  assert.match(script, /sendBuddyConversationStream/);
  assert.match(script, /credentials: 'same-origin'/);
  assert.match(script, /restoreBuddyConversation/);
  assert.match(script, /type === 'delta'/);
  assert.match(script, /type === 'done'/);
});

test('GitHub Pages remains an explicit no-model-call preview', () => {
  assert.match(script, /previewOnly: true, providerCallExecuted: false/);
  assert.match(script, /Pages preview only · no model\/provider call · no backend execution/);
  assert.match(html, /GitHub Pages interface preview/);
  assert.match(html, /Messages in this preview create local routing plans only/);
});

test('frontier selection cannot silently use the local model or a paid fallback', () => {
  assert.match(script, /if \(modelMode === 'premium'\)/);
  assert.match(script, /No paid provider was called/);
  assert.match(html, /Frontier \(not enabled\)/);
  assert.match(html, /Paid provider execution is disabled/);
});

test('assistant responses render safe Markdown and fenced code without HTML injection', () => {
  const start = script.indexOf('function appendInlineMarkdown');
  const end = script.indexOf('function addAssistantMarkdownMessage', start);
  assert.ok(start >= 0 && end > start);
  const renderer = script.slice(start, end);
  const highlighterStart = script.indexOf('function highlightBuddyCode');
  const highlighterEnd = script.indexOf('function renderSafeMarkdown', highlighterStart);
  assert.ok(highlighterStart >= 0 && highlighterEnd > highlighterStart);
  const highlighter = script.slice(highlighterStart, highlighterEnd);
  assert.match(highlighter, /document\.createTextNode/);
  const inline = script.slice(script.indexOf('function appendInlineMarkdown'), highlighterStart);
  assert.match(inline, /document\.createTextNode/);
  assert.doesNotMatch(inline + highlighter, /innerHTML/);
  assert.match(renderer, /highlightBuddyCode\(code, codeLines\.join/);
  assert.match(script, /buddy-code-token-\x27 \+ kind/);
  assert.doesNotMatch(renderer, /innerHTML/);
  assert.match(script, /finish\(\) \{ renderSafeMarkdown/);
});

test('the actual Markdown helpers render hostile markup as inert text in prose and fenced code', () => {
  class Node {
    constructor(tagName, value = '') {
      this.tagName = tagName;
      this.children = [];
      this.value = value;
    }
    append(...nodes) { this.children.push(...nodes); }
    replaceChildren(...nodes) { this.children = nodes; }
    set textContent(value) { this.value = String(value); this.children = []; }
    get textContent() { return this.value + this.children.map((node) => node.textContent).join(''); }
    set innerHTML(_) { throw new Error('Unsafe HTML assignment'); }
  }
  const document = {
    createElement: (tag) => new Node(tag.toUpperCase()),
    createTextNode: (text) => new Node('#text', text),
  };
  const start = script.indexOf('function appendInlineMarkdown');
  const end = script.indexOf('function addAssistantMarkdownMessage', start);
  assert.ok(start >= 0 && end > start);
  const root = new Node('DIV');
  const hostile = '<img src=x onerror=alert(1)>';
  const fenced = 'const payload = "<script>alert(2)</script>";';
  runInNewContext(script.slice(start, end) + '\nrenderSafeMarkdown(root, markdown);', {
    document, root, markdown: '# Heading\n\n' + hostile + '\n\n```javascript\n' + fenced + '\n```',
  });
  const walk = (node) => [node, ...node.children.flatMap(walk)];
  assert.ok(root.textContent.includes(hostile));
  assert.ok(root.textContent.includes(fenced));
  assert.ok(walk(root).every((node) => !['IMG', 'SCRIPT'].includes(node.tagName)));
  const code = walk(root).find((node) => node.tagName === 'CODE');
  assert.equal(code?.textContent, fenced);
  assert.ok(walk(code).some((node) => node.className === 'buddy-code-token-keyword'));
});
