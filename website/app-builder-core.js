// Buddy's app builder: the parts that need no page. Talks to a coding model, reads the files it writes,
// joins them into one page for the preview, and packs them for download.
(function (root) {
  const OPENROUTER = "https://openrouter.ai";
  const MAX_FILES = 30;
  const MAX_TOTAL = 400000;
  const TYPES = /\.(html|css|js|json|svg|txt|md)$/;

  const RULES = [
    "You are Buddy, an expert web developer. You build complete, working web apps and websites that run in a browser with no build step and no server.",
    "Reply with files only, in exactly this format, with no Markdown fences:",
    "=== FILE: index.html ===",
    "(the whole file)",
    "=== END FILE ===",
    "Before the first file, write one short sentence that says what you made.",
    "Rules:",
    "- index.html is required. Use style.css and app.js when they help. Other pages may be added as name.html and linked normally.",
    "- Always give every changed file in full. Never shorten code or write comments such as 'rest of the code here'.",
    "- Plain HTML, CSS and JavaScript only. Use classic scripts, not import or export between files.",
    "- It must look good and work by touch on a 390-pixel-wide phone, and also on a computer. Use labels, enough contrast and 44-pixel buttons.",
    "- Every button and form must really work. Save the user's data with localStorage.",
    "- Never fake a feature. If something needs a server, payment account or login, leave it out and say so on the page.",
    "- Never put passwords or keys in the code. Do not copy another company's name, logo or text."
  ].join("\n");

  function problem(message, kind) {
    const error = new Error(message);
    error.kind = kind || "error";
    return error;
  }

  /** A plain relative file name such as style.css or pages/about.html, or null. */
  function safeName(name) {
    const clean = String(name).trim().replace(/^["'`*]+|["'`*]+$/g, "").replace(/^\.?\//, "");
    if (clean.length > 80 || !/^[A-Za-z0-9_][A-Za-z0-9_\-./]*$/.test(clean) || clean.split("/").some(function (part) { return !part || part[0] === "."; }) || !TYPES.test(clean)) return null;
    return clean;
  }

  function trimFence(text) {
    return text.replace(/^\s*```[\w-]*[ \t]*\r?\n/, "").replace(/\r?\n```\s*$/, "").replace(/^\r?\n/, "").replace(/\s+$/, "") + "\n";
  }

  /** Read the files in a model's reply. unfinished names the file that was cut off, if any. */
  function readFiles(reply) {
    const text = String(reply).replace(/<think>[\s\S]*?(<\/think>|$)/g, "");
    const files = {};
    const skipped = [];
    let unfinished = null;
    const starts = Array.from(text.matchAll(/^[ \t]*={3,}[ \t]*FILE:[ \t]*(.+?)[ \t]*={3,}[ \t]*$/gm));
    starts.forEach(function (start, index) {
      const from = start.index + start[0].length;
      const next = index + 1 < starts.length ? starts[index + 1].index : text.length;
      const body = text.slice(from, next);
      const end = body.search(/^[ \t]*={3,}[ \t]*END(?: FILE)?[ \t]*={3,}[ \t]*$/m);
      const name = safeName(start[1]);
      if (!name) { skipped.push(start[1]); return; }
      if (end === -1 && index === starts.length - 1) unfinished = name;
      files[name] = trimFence(end === -1 ? body : body.slice(0, end));
    });
    // Some models use Markdown blocks or a bare page anyway. Those still work.
    if (!starts.length) {
      for (const block of text.matchAll(/```([\w-]*)[ \t]*([^\n`]*)\n([\s\S]*?)(?:\n```|$)/g)) {
        const kind = { html: "index.html", css: "style.css", js: "app.js", javascript: "app.js" }[block[1].toLowerCase()];
        const name = safeName(block[2].replace(/^(?:file(?:name)?|title)[:=]\s*/i, "")) || kind;
        if (name && !files[name]) files[name] = trimFence(block[3]);
      }
      const bare = text.match(/<!doctype html[\s\S]*<\/html>/i);
      if (!Object.keys(files).length && bare) files["index.html"] = bare[0] + "\n";
      if (!Object.keys(files).length && /<!doctype html/i.test(text)) unfinished = "index.html";
    }
    const first = starts.length ? starts[0].index : text.search(/```|<!doctype html/i);
    const said = (first === -1 ? text : text.slice(0, first)).replace(/\s+/g, " ").trim().slice(0, 300);
    return { files: files, unfinished: unfinished, skipped: skipped, said: said };
  }

  function links(html) {
    return Array.from(html.matchAll(/<(?:script|link|img|a)\b[^>]*?\s(?:src|href)\s*=\s*(?:"([^"]*)"|'([^']*)')/gi)).map(function (match) { return match[1] || match[2] || ""; });
  }

  /** The project file a link points to, or null when it points somewhere else. */
  function localName(target, from) {
    const plain = String(target).split(/[?#]/)[0];
    if (!plain || /^[a-z][a-z0-9+.-]*:|^\/\//i.test(plain)) return null;
    const parts = plain[0] === "/" ? [] : String(from || "").split("/").slice(0, -1);
    plain.split("/").forEach(function (part) { if (part === "..") parts.pop(); else if (part && part !== ".") parts.push(part); });
    return parts.join("/") || "index.html";
  }

  /** Reasons a set of files cannot be used. Empty means it is fine to run. */
  function check(files) {
    const found = [];
    const names = Object.keys(files);
    const total = names.reduce(function (sum, name) { return sum + files[name].length; }, 0);
    if (!files["index.html"]) found.push("There is no index.html.");
    else if (!/<\w/.test(files["index.html"])) found.push("index.html has no page in it.");
    if (names.length > MAX_FILES) found.push("There are more than " + MAX_FILES + " files.");
    if (total > MAX_TOTAL) found.push("The project is larger than " + MAX_TOTAL / 1000 + " KB.");
    names.filter(function (name) { return /\.(html|js|css)$/.test(name); }).forEach(function (name) {
      if (/(?:\/\/|\/\*|<!--)\s*(?:\.\.\.|…)?\s*(?:the )?(?:rest|remaining|existing|previous)\b[^\n]{0,30}\b(?:code|here|unchanged|same)\b/i.test(files[name])) found.push(name + " leaves out code instead of giving all of it.");
    });
    names.filter(function (name) { return /\.html$/.test(name); }).forEach(function (name) {
      links(files[name]).forEach(function (target) {
        const local = localName(target, name);
        if (local && TYPES.test(local) && !files[local]) found.push(name + " uses " + local + ", which does not exist.");
      });
    });
    return Array.from(new Set(found)).slice(0, 8);
  }

  function attribute(tag, name) {
    const match = tag.match(new RegExp("\\s" + name + "\\s*=\\s*(?:\"([^\"]*)\"|'([^']*)'|([^\\s>]+))", "i"));
    return match ? match[1] || match[2] || match[3] || "" : null;
  }

  /** Put a page's own styles, scripts and drawings inside it, so it works as a single file. */
  function join(files, page) {
    const name = page || "index.html";
    const later = [];
    const own = function (target) { const local = target && localName(target, name); return local && files[local] !== undefined ? local : null; };
    let html = files[name]
      .replace(/(<img\b[^>]*?\ssrc\s*=\s*)(?:"([^"]*)"|'([^']*)')/gi, function (all, start, a, b) {
        const local = own(a || b);
        return local && /\.svg$/.test(local) ? start + "\"data:image/svg+xml," + encodeURIComponent(files[local]) + "\"" : all;
      })
      .replace(/<link\b[^>]*>/gi, function (tag) {
        const local = /stylesheet/i.test(attribute(tag, "rel") || "") && own(attribute(tag, "href"));
        return local ? "<style>\n" + files[local].replace(/<\/style/gi, "<\\/style") + "</style>" : tag;
      })
      .replace(/<script\b[^>]*\bsrc\s*=[^>]*>\s*<\/script>/gi, function (tag) {
        const local = own(attribute(tag, "src"));
        if (!local) return tag;
        const kind = /module/i.test(attribute(tag, "type") || "") ? " type=\"module\"" : "";
        const code = "<script" + kind + ">\n" + files[local].replace(/<\/script/gi, "<\\/script").replace(/<!--/g, "<\\!--") + "</script>";
        if (kind || !/\s(?:defer|async)\b/i.test(tag)) return code;
        later.push(code);
        return "";
      });
    // A script that waited for the page still has to wait, so it goes at the end.
    if (later.length) {
      const end = html.toLowerCase().lastIndexOf("</body>");
      const at = end === -1 ? html.length : end;
      html = html.slice(0, at) + later.join("\n") + "\n" + html.slice(at);
    }
    return html;
  }

  // Runs first inside the preview. The preview has no storage of its own, so Buddy lends it one per project,
  // and it reports errors, a blank page and clicks on links to other pages.
  function helper(saved, token) {
    const tell = function (type, value) { parent.postMessage({ buddyApp: token, type: type, value: value }, "*"); };
    const text = function (value) { return value && value.stack && value.message ? value.name + ": " + value.message : String(value); };
    let reports = 0;
    const fail = function (message) { reports += 1; if (reports < 20) tell("error", String(message).slice(0, 600)); };
    addEventListener("error", function (event) {
      if (event.target && event.target !== window && event.target.tagName) fail("Could not load " + (event.target.src || event.target.href || event.target.tagName).slice(0, 200));
      else fail(event.message);
    }, true);
    addEventListener("unhandledrejection", function (event) { fail("Unhandled: " + text(event.reason)); });
    const log = console.error;
    console.error = function () { fail(Array.from(arguments).map(text).join(" ")); log.apply(console, arguments); };
    const store = function (start, keep) {
      const data = new Map(Object.entries(start));
      const save = function () { if (keep) tell("store", Object.fromEntries(data)); };
      const api = {
        getItem: function (key) { return data.has(String(key)) ? data.get(String(key)) : null; },
        setItem: function (key, value) { data.set(String(key), String(value)); save(); },
        removeItem: function (key) { data.delete(String(key)); save(); },
        clear: function () { data.clear(); save(); },
        key: function (index) { return Array.from(data.keys())[index] || null; }
      };
      return new Proxy(api, {
        get: function (target, key) { return key === "length" ? data.size : key in target ? target[key] : data.get(key); },
        set: function (target, key, value) { target.setItem(key, value); return true; },
        deleteProperty: function (target, key) { target.removeItem(key); return true; },
        ownKeys: function () { return Array.from(data.keys()); },
        getOwnPropertyDescriptor: function (target, key) { return data.has(key) ? { value: data.get(key), enumerable: true, configurable: true, writable: true } : undefined; }
      });
    };
    // The real storage throws here, so these names are replaced before the app looks at them.
    Object.defineProperty(window, "localStorage", { value: store(saved, true) });
    Object.defineProperty(window, "sessionStorage", { value: store({}, false) });
    addEventListener("click", function (event) {
      const link = event.target.closest && event.target.closest("a[href]");
      if (!link || event.defaultPrevented) return;
      const target = link.getAttribute("href");
      event.preventDefault();
      if (target[0] !== "#") { tell("open", target); return; }
      const place = target.length > 1 && document.getElementById(decodeURIComponent(target.slice(1)));
      if (place) place.scrollIntoView({ behavior: "smooth" });
    });
    addEventListener("load", function () {
      setTimeout(function () {
        const shown = document.body && (document.body.innerText.trim() || document.body.querySelector("canvas,svg,img,video,input,button"));
        if (!shown) fail("The page is blank.");
        tell("ready", reports);
      }, 400);
    });
  }

  function preview(files, page, options) {
    const set = Object.assign({ saved: {}, token: "", internet: false }, options);
    const net = set.internet ? " https:" : "";
    const policy = "default-src 'none'; script-src 'unsafe-inline' 'unsafe-eval' blob:" + net + "; style-src 'unsafe-inline'" + net + "; img-src data: blob:" + net + "; media-src data: blob:" + net + "; font-src data:" + net + "; connect-src data: blob:" + net + "; frame-src" + (net || " 'none'") + "; worker-src blob:; form-action 'none'";
    const start = "<meta http-equiv=\"Content-Security-Policy\" content=\"" + policy + "\"><script>(" + helper + ")(" + JSON.stringify(set.saved).replace(/</g, "\\u003c") + "," + JSON.stringify(set.token) + ")</script>";
    const html = join(files, page);
    // The helper goes before anything the model wrote.
    const doctype = html.match(/^\s*<!doctype[^>]*>/i);
    return doctype ? doctype[0] + start + html.slice(doctype[0].length) : "<!doctype html>" + start + html;
  }

  function show(files) {
    return Object.keys(files).map(function (name) { return "=== FILE: " + name + " ===\n" + files[name] + "=== END FILE ==="; }).join("\n");
  }

  /** What is sent to the model: the rules, the current files and the requests. Nothing else. */
  function ask(request, files, options) {
    const set = Object.assign({ internet: false, history: [] }, options);
    const rules = RULES + (set.internet ? "\n- The app may use free public HTTPS services that need no key." : "\n- The app must work offline. Do not load fonts, libraries, pictures or data from the internet; draw pictures with SVG or CSS.");
    if (!files || !Object.keys(files).length) return [{ role: "system", content: rules }, { role: "user", content: "Build this: " + request }];
    const before = set.history.slice(-6).map(function (line) { return "- " + line.slice(0, 500); }).join("\n");
    return [{ role: "system", content: rules }, {
      role: "user",
      content: "Here is the current project.\n" + show(files) + (before ? "\nEarlier requests, oldest first:\n" + before : "") + "\n\nMake this change and keep everything else working. Reply with only the files that change, each in full.\nChange: " + request
    }];
  }

  function fixRequest(errors) {
    return "Fix these problems, which were found by running the app:\n" + errors.slice(0, 8).map(function (line) { return "- " + line; }).join("\n");
  }

  /** Only addresses that keep the conversation private in transit: https, or this same computer. */
  function safeAddress(address) {
    let url;
    try { url = new URL(address); } catch (error) { throw problem("That is not a web address."); }
    const here = ["localhost", "127.0.0.1", "[::1]"].indexOf(url.hostname) !== -1;
    if (url.username || url.password || (url.protocol !== "https:" && !(url.protocol === "http:" && here))) throw problem("Use an https address, or one on this computer.");
    return url.href.replace(/\/+$/, "");
  }

  /** Buddy never picks a model that costs money. */
  function isFree(model) { return model === "openrouter/free" || /:free$/.test(model); }

  function freeModels(list) {
    return ((list && list.data) || []).filter(function (row) {
      const price = row.pricing || {};
      const kinds = row.architecture && row.architecture.output_modalities;
      return isFree(row.id) && row.id !== "openrouter/free" && Number(price.prompt) === 0 && Number(price.completion) === 0 && (!kinds || kinds.indexOf("text") !== -1) && Number(row.context_length) >= 32000;
    }).sort(function (a, b) {
      const code = function (row) { return /cod(e|er|ing)|dev/i.test(row.id + " " + row.name) ? 1 : 0; };
      return code(b) - code(a) || b.context_length - a.context_length;
    }).map(function (row) { return { id: row.id, name: row.name || row.id }; });
  }

  async function explain(response, link) {
    let detail = "";
    try { const body = JSON.parse((await response.text()).slice(0, 20000)); detail = String((body.error && (body.error.message || body.error)) || "").slice(0, 200); } catch (error) { detail = ""; }
    if (response.status === 401) return problem(link.kind === "openrouter" ? "Your OpenRouter sign-in has ended. Connect again." : "The model refused the key.", "signin");
    if (response.status === 402) return problem("The account balance is below zero, which also blocks free models.", "balance");
    if (response.status === 403) return problem(link.kind === "ollama" ? "Ollama is running but does not allow this website yet. See the setup steps." : "The model refused this request. " + detail, "blocked");
    if (response.status === 404) return problem(link.kind === "ollama" ? "Ollama does not have that model yet. Run: ollama pull " + link.model : "That model is not available now. Pick another. " + detail, "model");
    if (response.status === 413 || (response.status === 400 && /context|token/i.test(detail))) return problem("This project is too big for that model. Pick one with more memory.", "size");
    if (response.status === 429) return problem("The free limit is used up for now. Wait a minute, pick another free model, or try tomorrow. " + detail, "limit");
    return problem("The model service had a problem (" + response.status + "). Try again. " + detail, "service");
  }

  async function lines(response, use) {
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let rest = "";
    for (;;) {
      const part = await reader.read();
      rest += decoder.decode(part.value || new Uint8Array(), { stream: !part.done });
      const ready = rest.split(/\r?\n/);
      rest = part.done ? "" : ready.pop();
      ready.forEach(use);
      if (part.done) return;
    }
  }

  /** One request. link = { kind: "openrouter" | "ollama" | "other", address, model, key }. */
  async function stream(link, messages, options) {
    const set = Object.assign({ onText: function () {}, fetch: function (a, b) { return root.fetch(a, b); } }, options);
    const headers = { "Content-Type": "application/json" };
    if (link.key) headers.Authorization = "Bearer " + link.key;
    let address = link.address + "/chat/completions";
    let body = { model: link.model, messages: messages, stream: true, temperature: 0.2 };
    if (link.kind === "openrouter") {
      if (!isFree(link.model)) throw problem("That model costs money, so Buddy did not use it.", "model");
      address = OPENROUTER + "/api/v1/chat/completions";
      headers["X-Title"] = "DreamCo Buddy";
      if (link.model !== "openrouter/free") body.models = [link.model, "openrouter/free"];
    }
    // Ollama's own format is used because it can ask for enough memory to hold a whole project.
    if (link.kind === "ollama") { address = link.address + "/api/chat"; body = { model: link.model, messages: messages, stream: true, options: { num_ctx: 32768, temperature: 0.2 } }; }
    let response;
    try {
      response = await set.fetch(address, { method: "POST", headers: headers, body: JSON.stringify(body), signal: set.signal, credentials: "omit", referrerPolicy: "no-referrer" });
    } catch (error) {
      if (error.name === "AbortError") throw problem("Stopped.", "stopped");
      throw problem(link.kind === "ollama" ? "Could not reach Ollama. Check that it is running on this computer and allows this website." : "Could not reach the model. Check your internet connection.", "offline");
    }
    if (!response.ok) throw await explain(response, link);
    let text = "";
    let reason = null;
    let used = link.model;
    let failed = null;
    let dropped = false;
    try {
      await lines(response, function (line) {
        let raw = line.trim();
        if (link.kind !== "ollama") { if (raw.indexOf("data:") !== 0) return; raw = raw.slice(5).trim(); }
        if (!raw || raw === "[DONE]") return;
        let row;
        try { row = JSON.parse(raw); } catch (error) { return; }
        if (row.error) { failed = String(row.error.message || row.error).slice(0, 200); return; }
        const choice = row.choices && row.choices[0];
        const piece = link.kind === "ollama" ? row.message && row.message.content : choice && choice.delta && choice.delta.content;
        if (row.model) used = row.model;
        if (typeof piece === "string" && piece) { text += piece; set.onText(text); }
        if (choice && choice.finish_reason) reason = choice.finish_reason;
        if (link.kind === "ollama" && row.done) reason = row.done_reason || "stop";
      });
    } catch (error) {
      if (error.name === "AbortError") throw problem("Stopped.", "stopped");
      dropped = true;
    }
    if (failed) throw problem("The model stopped with a problem: " + failed, "service");
    if (!text.trim()) throw problem("The model sent nothing back. Try again or pick another model.", "empty");
    return { text: text, cut: dropped || reason === "length", model: used };
  }

  /** Ask for files, and keep going when a long answer is cut off or comes back in a shape that can't run. */
  async function build(link, request, files, options) {
    const set = Object.assign({ onText: function () {}, onStep: function () {} }, options);
    const messages = ask(request, files, set);
    let requests = 0;
    let used = link.model;
    for (let round = 0; ; round += 1) {
      let whole = "";
      for (let part = 0; ; part += 1) {
        if (part === 4) throw problem("The model couldn't finish that. Ask for something smaller, or pick another model.", "size");
        const before = whole;
        requests += 1;
        set.onStep(part ? "The answer was long. Getting the rest…" : round ? "The files weren't usable. Asking again…" : "Writing the code…");
        const more = part ? messages.concat([{ role: "assistant", content: whole }, { role: "user", content: "You were cut off. Continue from the exact next character. Do not repeat anything and do not add any introduction." }]) : messages;
        const got = await stream(link, more, Object.assign({}, set, { onText: function (text) { set.onText(before + text); } }));
        whole += got.text;
        used = got.model;
        if (!got.cut && !readFiles(whole).unfinished) break;
      }
      const read = readFiles(whole);
      const next = Object.assign({}, files, read.files);
      const wrong = Object.keys(read.files).length ? check(next) : ["No files were in the reply."];
      if (!wrong.length) return { files: next, changed: Object.keys(read.files), said: read.said, model: used, requests: requests };
      if (round) throw problem("The model's code can't be used: " + wrong.join(" ") + " Try again or pick another model.", "bad");
      messages.push({ role: "assistant", content: whole.slice(0, 60000) }, { role: "user", content: "That can't be used: " + wrong.join(" ") + " Send every file again, complete, in the exact format." });
    }
  }

  // Sign in at OpenRouter without Buddy ever seeing a password. Only a one-way code leaves the page.
  function base64url(bytes) { return btoa(String.fromCharCode.apply(null, bytes)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, ""); }

  async function signIn(callback) {
    const secret = base64url(crypto.getRandomValues(new Uint8Array(32)));
    const state = base64url(crypto.getRandomValues(new Uint8Array(16)));
    const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(secret));
    const query = new URLSearchParams({ callback_url: callback, code_challenge: base64url(new Uint8Array(digest)), code_challenge_method: "S256", state: state, key_label: "Buddy app builder" });
    return { secret: secret, state: state, address: OPENROUTER + "/auth?" + query };
  }

  async function finishSignIn(code, secret, get) {
    const response = await (get || root.fetch.bind(root))(OPENROUTER + "/api/v1/auth/keys", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ code: code, code_verifier: secret, code_challenge_method: "S256" }), credentials: "omit", referrerPolicy: "no-referrer" });
    const body = response.ok ? await response.json() : {};
    if (typeof body.key !== "string" || !body.key) throw problem("OpenRouter did not finish the sign-in. Press Connect again.", "signin");
    return body.key;
  }

  const TABLE = Array.from({ length: 256 }, function (unused, start) { let n = start; for (let k = 0; k < 8; k += 1) n = n & 1 ? 0xedb88320 ^ (n >>> 1) : n >>> 1; return n >>> 0; });
  function crc32(bytes) { let c = 0xffffffff; for (const byte of bytes) c = TABLE[(c ^ byte) & 255] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; }

  function zip(files) {
    const parts = [];
    const index = [];
    let at = 0;
    const record = function (signature, fields) {
      const view = new DataView(new ArrayBuffer(fields.reduce(function (sum, row) { return sum + row[0]; }, 4)));
      view.setUint32(0, signature, true);
      let offset = 4;
      fields.forEach(function (row) { if (row[0] === 2) view.setUint16(offset, row[1], true); else view.setUint32(offset, row[1], true); offset += row[0]; });
      return new Uint8Array(view.buffer);
    };
    Object.keys(files).forEach(function (name) {
      const label = new TextEncoder().encode(name);
      const data = new TextEncoder().encode(files[name]);
      // 0x0800 marks UTF-8 names; 0x21 is 1 January 1980, the earliest date a zip can hold.
      const shared = [[2, 20], [2, 0x0800], [2, 0], [2, 0], [2, 0x21], [4, crc32(data)], [4, data.length], [4, data.length], [2, label.length], [2, 0]];
      const head = record(0x04034b50, shared);
      index.push(record(0x02014b50, [[2, 20]].concat(shared, [[2, 0], [2, 0], [2, 0], [4, 0], [4, at]])), label);
      parts.push(head, label, data);
      at += head.length + label.length + data.length;
    });
    const size = index.reduce(function (sum, part) { return sum + part.length; }, 0);
    const count = Object.keys(files).length;
    return new Blob(parts.concat(index, [record(0x06054b50, [[2, 0], [2, 0], [2, count], [2, count], [4, size], [4, at], [2, 0]])]), { type: "application/zip" });
  }

  /** Is this a request for an app or website? Buddy chat asks before answering. */

  /** The project plus everything needed to publish it free on GitHub Pages. */
  function publishPack(files, name) {
    const title = String(name || "My Buddy app").replace(/[\r\n]+/g, " ").slice(0, 80);
    const out = Object.assign({}, files);
    if (!out["index.html"]) {
      const page = Object.keys(out).filter(function (file) { return /\.html$/.test(file); })[0];
      if (page) out["index.html"] = '<!doctype html><meta charset="utf-8"><title>' + title.replace(/</g, "") + '</title><meta http-equiv="refresh" content="0; url=' + page + '">';
    }
    out[".nojekyll"] = "";
    out[".github/workflows/pages.yml"] = [
      "name: Publish to GitHub Pages",
      "on:",
      "  push:",
      "    branches: [main]",
      "  workflow_dispatch:",
      "permissions:",
      "  contents: read",
      "  pages: write",
      "  id-token: write",
      "concurrency:",
      "  group: pages",
      "  cancel-in-progress: true",
      "jobs:",
      "  publish:",
      "    runs-on: ubuntu-latest",
      "    environment:",
      "      name: github-pages",
      "      url: ${{ steps.deployment.outputs.page_url }}",
      "    steps:",
      "      - uses: actions/checkout@v4",
      "      - uses: actions/configure-pages@v5",
      "      - uses: actions/upload-pages-artifact@v3",
      "        with:",
      "          path: .",
      "      - id: deployment",
      "        uses: actions/deploy-pages@v4",
      ""
    ].join("\n");
    out["README.md"] = [
      "# " + title,
      "",
      "Built with Buddy's app builder (DreamCo). Plain HTML, CSS and JavaScript; no build step.",
      "",
      "## Publish it free (GitHub Pages)",
      "",
      "1. Create a new repository on GitHub and upload every file in this pack, keeping the folders.",
      "2. In the repository, open Settings -> Pages and set Source to GitHub Actions.",
      "3. Push to the main branch (or run the Publish workflow). Your app gets a public https address.",
      "",
      "## Run it on your computer",
      "",
      "Open index.html in a browser. Data the app saves stays in that browser (localStorage).",
      "",
      "## Honest limits",
      "",
      "This is a front-end app: no server, database, accounts or payments are included.",
      "Anything secret must never be put in these files, because published pages are public.",
      ""
    ].join("\n");
    return out;
  }

  function wants(words) {
    const text = String(words).toLowerCase().trim().slice(0, 300);
    const start = /^(?:(?:hey |hi )?buddy[ ,]+|please |(?:can|could|will) you |i want you to |i need you to )*(?:make|build|create|generate|code|vibe ?code|design)\b(.*)/s;
    const rest = (text.match(start) || [])[1];
    if (!rest || /\b(?:unity|unreal|swift|kotlin|flutter|react native|github|repo(?:sitory)?)\b/.test(rest)) return false;
    const thing = rest.match(/^(?: me| us)?(?: an?| my| our| the| one)?((?: [\w'&-]+){0,5}?) (?:web ?app|app|web ?site|web ?page|landing page|site|calculator|tracker|to-?do list|dashboard|booking page|portfolio|quiz)\b(?! plan| script| idea| name| logo)/);
    return Boolean(thing) && !/\b(?:plan|script|email|report|video|song|image|logo|post|ad|list) (?:for|about|of)\b/.test(thing[1] + " ");
  }

  root.DreamApp = { ask: ask, build: build, check: check, finishSignIn: finishSignIn, fixRequest: fixRequest, freeModels: freeModels, isFree: isFree, join: join, localName: localName, preview: preview, publishPack: publishPack, readFiles: readFiles, safeAddress: safeAddress, safeName: safeName, signIn: signIn, stream: stream, wants: wants, zip: zip };
})(typeof globalThis !== "undefined" ? globalThis : this);
