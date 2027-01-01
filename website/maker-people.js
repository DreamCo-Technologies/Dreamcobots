// The approved voices and pictures. A voice or picture can only be used for the things its owner said yes to.
// Everything stays in this browser until the person puts it in something they share.
(function (root) {
  const USES = { game: "Games", song: "Songs", movie: "Movies", ad: "Ads", lesson: "Lessons" };
  let database = null;
  function shelf(mode, use) {
    database = database || new Promise(function (done, fail) { const open = indexedDB.open("dreamco-people", 1); open.onupgradeneeded = function () { open.result.createObjectStore("people", { keyPath: "id" }); }; open.onsuccess = function () { done(open.result); }; open.onerror = function () { fail(open.error); }; });
    return database.then(function (db) { return new Promise(function (done, fail) { const job = db.transaction("people", mode); const ask = use(job.objectStore("people")); job.oncomplete = function () { done(ask.result); }; job.onerror = job.onabort = function () { fail(job.error); }; }); });
  }

  /** Check an entry before it is kept. Someone else's voice or picture needs their name, how they agreed, and what for. */
  function check(entry) {
    const text = function (v, most) { return String(v || "").replace(/\s+/g, " ").trim().slice(0, most); };
    const next = { id: text(entry.id, 60), name: text(entry.name, 60), kind: entry.kind, who: entry.who, said: text(entry.said, 240), adult: entry.adult === true, made: entry.made === "clone" ? "clone" : "real", uses: (entry.uses || []).filter(function (u) { return USES[u]; }), time: Number(entry.time) || Date.now(), blob: entry.blob };
    if (["voice", "picture"].indexOf(next.kind) === -1) throw new Error("Choose a voice or a picture.");
    if (!next.name) throw new Error("Write whose " + next.kind + " it is.");
    if (["me", "other"].indexOf(next.who) === -1) throw new Error("Say whether this is you or someone who said yes.");
    if (next.who === "other" && next.said.length < 8) throw new Error("Write how " + next.name + " said yes, such as \u201csigned form, December 31\u201d.");
    if (!next.adult) throw new Error("Confirm that this person is an adult. Don't add a child's voice or picture here.");
    if (!next.uses.length) throw new Error("Choose at least one thing it may be used for.");
    return next;
  }

  /** Give back the voice or picture only when it was approved for this use. */
  function allowed(entry, use) {
    if (!entry) throw new Error("That voice or picture was removed.");
    if (entry.uses.indexOf(use) === -1) throw new Error(entry.name + " did not say yes to " + (USES[use] || use).toLowerCase() + ". Ask them first, then change what it may be used for.");
    return entry;
  }

  /** Words that go on anything made with a cloned voice. */
  function notice(entries) { return entries.some(function (e) { return e && e.made === "clone"; }) ? "Includes an AI-made voice, used with permission" : ""; }

  async function add(entry) { const next = check(Object.assign({}, entry, { id: root.crypto.randomUUID() })); await shelf("readwrite", function (s) { return s.put(next); }); return next; }
  const list = function () { return shelf("readonly", function (s) { return s.getAll(); }).catch(function () { return []; }); };
  const remove = function (id) { return shelf("readwrite", function (s) { return s.delete(id); }); };
  async function use(id, what) { return allowed(await shelf("readonly", function (s) { return s.get(id); }), what); }

  root.DreamPeople = { USES: USES, check: check, allowed: allowed, notice: notice, add: add, list: list, remove: remove, use: use };
})(typeof globalThis !== "undefined" ? globalThis : this);
