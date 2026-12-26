import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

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
  const start = script.indexOf('function renderSafeMarkdown');
  const end = script.indexOf('function addAssistantMarkdownMessage', start);
  assert.ok(start >= 0 && end > start);
  const renderer = script.slice(start, end);
  const inlineStart = script.indexOf('function appendInlineMarkdown');
  const highlightStart = script.indexOf('function highlightBuddyCode', inlineStart);
  const inlineRenderer = script.slice(inlineStart, highlightStart);
  const highlighter = script.slice(highlightStart, start);
  assert.match(inlineRenderer, /document\.createTextNode/);
  assert.match(highlighter, /document\.createTextNode/);
  assert.match(renderer, /highlightBuddyCode\(code, codeLines\.join/);
  assert.match(script, /buddy-code-token-\x27 \+ kind/);
  assert.doesNotMatch(inlineRenderer + highlighter + renderer, /innerHTML/);
  assert.match(script, /finish\(\) \{ renderSafeMarkdown/);
});
