import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const page = readFileSync("client/src/pages/ConversationPage.tsx", "utf8");
const hooks = readFileSync("client/src/hooks/use-conversations.ts", "utf8");

test("ConversationPage reconciles persisted transcript after failed and cancelled streams", () => {
  const streamStart = page.indexOf("await streamAssistantReply");
  const catchStart = page.indexOf("} catch (e: any)", streamStart);
  assert.ok(streamStart >= 0 && catchStart > streamStart);
  const catchBlock = page.slice(catchStart, catchStart + 700);
  assert.match(catchBlock, /await convo\.refetch\(\)/);
  assert.match(catchBlock, /setLocalMessages\(null\)/);
  assert.match(catchBlock, /AbortError/);
});

test("conversation hooks expose typed idempotent conflict messages", () => {
  assert.match(hooks, /api\.conversations\.createMessage\.responses\[409\]/);
  assert.match(hooks, /api\.conversations\.stream\.responses\[409\]/);
});
