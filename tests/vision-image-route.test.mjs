import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const routes=readFileSync(new URL("../server/routes.ts",import.meta.url),"utf8");
const index=readFileSync(new URL("../server/index.ts",import.meta.url),"utf8");
const start=routes.indexOf('app.post("/api/buddy/analyze-image"');
const end=routes.indexOf('app.post("/api/buddy/agent-run"',start);
const block=routes.slice(start,end);

test("image analysis authenticates same-origin user before parsing upload body",()=>{
  assert.ok(start>=0 && end>start);
  assert.match(block,/isSameOriginRequest\(req\)/);
  assert.match(block,/getAuthenticatedOAuthIdentity\(req\)/);
  assert.ok(block.indexOf("getAuthenticatedOAuthIdentity(req)")<block.indexOf('express.json({ limit: "9mb" })'));
  assert.match(block,/rateLimit\(/);
});

test("global parser defers image route to its auth-first bounded parser",()=>{
  assert.match(index,/req\.path === "\/api\/buddy\/analyze-image"/);
  assert.match(index,/bounded parsers only after their own auth middleware/);\n  assert.match(index,/standardUrlEncodedBodyParser/);\n  assert.match(index,/req\.path === "\\/api\\/buddy\\/analyze-image"\) return next\(\)/);
});

test("image route rejects remote URLs and validates bytes, MIME and prompt",()=>{
  assert.match(block,/"imageUrl" in body/);
  assert.match(block,/validateVisionImageBase64\(body\.base64Image, body\.mimeType \?\?/);
  assert.match(block,/prompt\.length > 1200/);
  assert.match(block,/sourceSha256/);
  assert.match(block,/retention: "not_stored_by_image_analysis_route"/);
  assert.doesNotMatch(block,/fetch\s*\(/);
});

test("provider failures do not leak upstream error messages",()=>{
  assert.match(block,/status\(502\)\.json\(\{ error: "Image analysis provider is temporarily unavailable\." \}\)/);
  assert.doesNotMatch(block,/res\.status\(500\)\.json\(\{ error: e\.message/);
});
