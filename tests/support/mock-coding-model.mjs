// A stand-in model server for tests. It speaks the real streaming formats of
// OpenAI-style services (including OpenRouter) and Ollama, but writes canned code.
// Run it alone with: node tests/support/mock-coding-model.mjs 8768
import http from "node:http";
import { pathToFileURL } from "node:url";

const file = (name, body) => `=== FILE: ${name} ===\n${body}\n=== END FILE ===\n`;
const page = (body, head = "") => `<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Counter</title><link rel="stylesheet" href="style.css">${head}</head>\n<body>${body}\n<script src="app.js" defer></script></body></html>`;
const style = "body{font:20px system-ui;text-align:center;padding:40px 16px;background:#fff7e6;color:#2b1d0e}button{min-height:48px;padding:12px 24px;font:inherit;border:0;border-radius:12px;background:#b4400f;color:#fff}";
const body = `<h1>Café counter ☕</h1><p id="count">0</p><button onclick="add()">Add one</button>`;
const script = (step) => `let count = Number(localStorage.getItem("count") || 0);\nfunction show() { document.getElementById("count").textContent = count; }\nfunction add() { count += ${step}; localStorage.setItem("count", count); show(); }\nshow();`;
const good = `I made a counter that remembers its number.\n${file("index.html", page(body))}${file("style.css", style)}${file("app.js", script(1))}`;
const broken = good.replace("show();\n===", "show();\nstartConfetti();\n===");

/** What the pretend model says next: { text, reason } or { status, error }. */
function reply(messages) {
  const last = messages.at(-1).content;
  const first = messages[1].content;
  if (/limitplease/.test(last)) return { status: 429, error: "Rate limit exceeded: free-models-per-day" };
  if (/midway/.test(last)) return { text: good.slice(0, 300), broken: "Provider returned error" };
  if (/You were cut off/.test(last)) return { text: good.slice(messages.at(-2).content.length), reason: "stop" };
  if (/longanswer/.test(last)) return { text: good.slice(0, 700), reason: "length" };
  if (/That can't be used/.test(last)) return { text: good, reason: "stop" };
  if (/badreply/.test(last)) return { text: "Sure! Here is a plan for your app: first, think about users.", reason: "stop" };
  if (/Fix these problems/.test(last)) return { text: /startConfetti is not defined/.test(last) ? `Removed the missing function.\n${file("app.js", script(1))}` : "No idea.", reason: "stop" };
  if (/Change: .*(two|2)/.test(last)) return { text: `It now adds two.\n${file("app.js", script(2))}`, reason: "stop" };
  if (/brokenapp/.test(first)) return { text: broken, reason: "stop" };
  return { text: good, reason: "stop" };
}

export function startMockModel(port = 0) {
  const seen = [];
  const server = http.createServer(async (request, response) => {
    const headers = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "*" };
    if (request.method === "OPTIONS") { response.writeHead(204, headers).end(); return; }
    let raw = "";
    for await (const part of request) raw += part;
    const sent = JSON.parse(raw || "{}");
    seen.push({ path: request.url, key: request.headers.authorization || null, body: sent });
    const ollama = request.url.endsWith("/api/chat");
    const answer = reply(sent.messages);
    if (answer.status) { response.writeHead(answer.status, { ...headers, "Content-Type": "application/json" }).end(JSON.stringify({ error: { code: answer.status, message: answer.error } })); return; }
    response.writeHead(200, { ...headers, "Content-Type": ollama ? "application/x-ndjson" : "text/event-stream" });
    // Odd-sized byte chunks, so events and even single letters are split across packets.
    let wire = "";
    const pieces = answer.text.match(/[\s\S]{1,23}/g);
    if (!ollama) wire += ": OPENROUTER PROCESSING\n\n";
    for (const content of pieces) wire += ollama ? JSON.stringify({ model: sent.model, message: { role: "assistant", content }, done: false }) + "\n" : `data: ${JSON.stringify({ id: "gen-1", model: sent.model, choices: [{ index: 0, delta: { role: "assistant", content }, finish_reason: null }] })}\n\n`;
    if (answer.broken) wire += `data: ${JSON.stringify({ error: { code: 502, message: answer.broken }, choices: [{ delta: { content: "" }, finish_reason: "error" }] })}\n\n`;
    else if (ollama) wire += JSON.stringify({ model: sent.model, message: { role: "assistant", content: "" }, done: true, done_reason: answer.reason }) + "\n";
    else wire += `data: ${JSON.stringify({ choices: [{ index: 0, delta: {}, finish_reason: answer.reason }] })}\n\ndata: [DONE]\n\n`;
    const bytes = Buffer.from(wire);
    for (let at = 0; at < bytes.length; at += 701) { response.write(bytes.subarray(at, at + 701)); await new Promise((next) => setTimeout(next, 2)); }
    response.end();
  });
  return new Promise((done) => server.listen(port, "127.0.0.1", () => done({ seen, server, address: `http://127.0.0.1:${server.address().port}` })));
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) startMockModel(Number(process.argv[2])).then(({ address }) => console.log(address));
