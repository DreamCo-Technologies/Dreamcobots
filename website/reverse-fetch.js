// Fetch code or a page from a link the user may study, then hand the bytes to
// DreamReader. Fetched material is only read and measured here: it is never
// run, inserted into the page, or sent anywhere else.
(function (root) {
  const MAX_FILE = 32 * 1024 * 1024;
  const MAX_REPO_FILES = 40;
  const MAX_REPO_FILE = 512 * 1024;
  const MAX_REPO_TOTAL = 8 * 1024 * 1024;
  const CODE = /\.(?:js|mjs|cjs|jsx|ts|tsx|py|html?|vue|php|rb|go|rs|java|kt|swift|cs|c|h|cpp|hpp|dart|lua|gd|sh|json)$/i;
  const SKIP_FOLDER = /(?:^|\/)(?:node_modules|vendor|dist|build|\.git)\//i;
  const SKIP_FILE = /\.min\.js$/i;

  function parse(raw) {
    let url;
    try { url = new URL(String(raw || "").trim()); } catch (error) { throw new Error("That is not a link I can read. Paste a full https:// address."); }
    if (url.protocol !== "https:" && url.protocol !== "http:") throw new Error("Only http and https links can be fetched.");
    if (url.username || url.password) throw new Error("Take the password out of that link first. This tool never signs in for you.");
    url.hash = "";
    return url;
  }

  const fileName = function (url, fallback) {
    const last = decodeURIComponent(url.pathname.split("/").filter(Boolean).pop() || "");
    return last && last.indexOf(".") !== -1 ? last : (fallback || "index.html");
  };

  /** Decide what a link points at, without fetching anything yet. */
  function plan(raw) {
    const url = parse(raw);
    const parts = url.pathname.split("/").filter(Boolean).map(decodeURIComponent);
    if (url.hostname === "github.com" && parts.length >= 2) {
      const owner = parts[0];
      const repo = parts[1].replace(/\.git$/, "");
      if (parts[2] === "blob" && parts.length >= 5) {
        const branch = parts[3];
        const path = parts.slice(4).join("/");
        return { kind: "github-file", source: url.href, fetchUrl: "https://raw.githubusercontent.com/" + [owner, repo, branch].concat(path.split("/")).map(encodeURIComponent).join("/"), name: path.split("/").pop() };
      }
      if (parts.length === 2 || (parts[2] === "tree" && parts.length >= 4)) {
        return { kind: "github-repo", source: url.href, owner: owner, repo: repo, branch: parts[2] === "tree" ? parts[3] : null, prefix: parts[2] === "tree" ? parts.slice(4).join("/") : "" };
      }
    }
    return { kind: "file", source: url.href, fetchUrl: url.href, name: fileName(url) };
  }

  async function get(fetchImpl, url, asJson) {
    let response;
    const stop = typeof AbortController !== "undefined" ? new AbortController() : null;
    const timer = stop ? setTimeout(function () { stop.abort(); }, 30000) : null;
    try {
      response = await fetchImpl(url, { credentials: "omit", redirect: "follow", signal: stop ? stop.signal : undefined });
    } catch (error) {
      throw new Error("That site would not let this page read the link (the browser blocked cross-site reading, or the address did not answer). Save the file and open it above instead, or paste a raw-file link such as a GitHub raw address.");
    } finally { if (timer) clearTimeout(timer); }
    if (!response.ok) throw new Error("That link answered " + response.status + (response.status === 404 ? " — nothing is there." : ".") + " Check the address, or save the file and open it above.");
    const size = Number(response.headers && response.headers.get ? response.headers.get("content-length") : 0);
    if (size > MAX_FILE) throw new Error("That download is over 32 MB. Save a smaller piece of it and open it above.");
    if (asJson) return response.json();
    const bytes = new Uint8Array(await response.arrayBuffer());
    if (bytes.length > MAX_FILE) throw new Error("That download is over 32 MB. Save a smaller piece of it and open it above.");
    if (!bytes.length) throw new Error("That link returned an empty file.");
    return { bytes: bytes, type: response.headers && response.headers.get ? String(response.headers.get("content-type") || "") : "" };
  }

  async function readOne(fetchImpl, reader, fetchUrl, name, source) {
    const got = await get(fetchImpl, fetchUrl, false);
    const label = /\./.test(name) ? name : (/html/.test(got.type) ? name + ".html" : name);
    const report = await reader.read(got.bytes, label);
    return { name: label, source: source, report: report, facts: reader.facts(report) };
  }

  async function repo(fetchImpl, reader, wanted, say) {
    let branch = wanted.branch;
    if (!branch) {
      const meta = await get(fetchImpl, "https://api.github.com/repos/" + encodeURIComponent(wanted.owner) + "/" + encodeURIComponent(wanted.repo), true);
      branch = meta.default_branch;
      if (!branch) throw new Error("GitHub did not name a main branch for that repository.");
    }
    say("Listing " + wanted.owner + "/" + wanted.repo + " (" + branch + ")…");
    const tree = await get(fetchImpl, "https://api.github.com/repos/" + encodeURIComponent(wanted.owner) + "/" + encodeURIComponent(wanted.repo) + "/git/trees/" + encodeURIComponent(branch) + "?recursive=1", true);
    const rows = (tree.tree || []).filter(function (row) {
      return row.type === "blob" && CODE.test(row.path) && !SKIP_FOLDER.test(row.path) && !SKIP_FILE.test(row.path) && row.size <= MAX_REPO_FILE &&
        (!wanted.prefix || row.path === wanted.prefix || row.path.indexOf(wanted.prefix + "/") === 0);
    }).sort(function (a, b) { return a.size - b.size; });
    if (!rows.length) throw new Error("No readable code files were found there (they may all be too large, or in folders this tool skips).");
    const picked = [];
    let total = 0;
    for (const row of rows) {
      if (picked.length >= MAX_REPO_FILES || total + row.size > MAX_REPO_TOTAL) break;
      picked.push(row);
      total += row.size;
    }
    const items = [];
    for (const row of picked) {
      say("Reading " + row.path + " (" + (items.length + 1) + " of " + picked.length + ")…");
      const raw = "https://raw.githubusercontent.com/" + [wanted.owner, wanted.repo, branch].concat(row.path.split("/")).map(encodeURIComponent).join("/");
      items.push(await readOne(fetchImpl, reader, raw, row.path.split("/").pop(), wanted.source));
    }
    const notes = [];
    if (tree.truncated) notes.push("GitHub shortened the file list, so some files were not seen.");
    if (rows.length > picked.length) notes.push("Read " + picked.length + " of " + rows.length + " readable code files (smallest first, capped for size). Paste a folder link to study one part in full.");
    return { items: items, notes: notes };
  }

  /**
   * Fetch a link and analyze what comes back with DreamReader.
   * options: { fetchImpl, reader, onProgress } — injectable for tests.
   * Returns { items: [{ name, source, report, facts }], notes: [string] }.
   */
  async function fetchAndAnalyze(raw, options) {
    const opts = options || {};
    const fetchImpl = opts.fetchImpl || (typeof fetch !== "undefined" ? fetch.bind(root) : null);
    const reader = opts.reader || root.DreamReader;
    const say = typeof opts.onProgress === "function" ? opts.onProgress : function () {};
    if (!fetchImpl) throw new Error("This browser cannot fetch links here. Save the file and open it above instead.");
    if (!reader) throw new Error("The reader is not loaded yet. Reload the page and try again.");
    const wanted = plan(raw);
    if (wanted.kind === "github-repo") return repo(fetchImpl, reader, wanted, say);
    say("Fetching " + wanted.name + "…");
    const item = await readOne(fetchImpl, reader, wanted.fetchUrl, wanted.name, wanted.source);
    return { items: [item], notes: [] };
  }

  root.DreamFetch = { plan: plan, fetchAndAnalyze: fetchAndAnalyze };
})(typeof globalThis !== "undefined" ? globalThis : this);
