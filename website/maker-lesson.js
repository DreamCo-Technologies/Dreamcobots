// Shows a lesson to a student: the teacher's words, voice and picture, then questions or a game.
(function (root) {
  function clean(raw) {
    if (!raw || raw.schema !== "dreamco.lesson.v1" || !Array.isArray(raw.steps) || !raw.steps.length) throw new Error("That is not a DreamCo lesson.");
    const media = function (v, kind) { return typeof v === "string" && v.indexOf("data:" + kind + "/") === 0 ? v : ""; };
    return { schema: raw.schema, title: String(raw.title || "My lesson").slice(0, 120), teacher: String(raw.teacher || "").slice(0, 80), note: String(raw.note || "").slice(0, 120), steps: raw.steps.slice(0, 60).map(function (s) { return { title: String(s.title || "").slice(0, 120), text: String(s.text || "").slice(0, 8000), voice: media(s.voice, "audio"), picture: media(s.picture, "image"), game: s.game ? root.DreamWorld.clean(s.game) : null }; }) };
  }

  function attach(holder, raw, options) {
    const lesson = clean(raw), set = Object.assign({ at: 0 }, options);
    const done = new Set();
    let at = set.at, play = null;
    const el = function (kind, text, more) { const n = document.createElement(kind); if (text) n.textContent = text; return Object.assign(n, more); };
    function show() {
      if (play) { play.stop(); play = null; }
      const s = lesson.steps[at];
      const box = el("article");
      box.append(el("h1", lesson.title), el("p", "Part " + (at + 1) + " of " + lesson.steps.length + (lesson.teacher ? " \u00b7 taught by " + lesson.teacher : "") + (lesson.note ? " \u00b7 " + lesson.note : "")));
      if (s.title) box.append(el("h2", s.title));
      if (s.picture) box.append(el("img", "", { src: s.picture, alt: s.title || "Lesson picture" }));
      if (s.voice) { const sound = el("audio", "", { controls: true, src: s.voice }); sound.style.width = "100%"; box.append(sound); }
      s.text.split(/\n{2,}/).filter(Boolean).forEach(function (p) { const line = el("p", p); line.style.whiteSpace = "pre-wrap"; box.append(line); });
      const place = el("div");
      if (s.game) box.append(place);
      const row = el("p"), state = el("span", done.size + " of " + lesson.steps.length + " parts finished");
      const go = function (text, to) { const b = el("button", text, { type: "button", className: "btn btn-outline" }); b.style.cssText = "min-height:44px;margin-right:8px"; b.disabled = to < 0 || to > lesson.steps.length; b.addEventListener("click", function () { done.add(at); if (to === lesson.steps.length) { state.textContent = "Lesson finished. Well done!"; return; } at = to; show(); holder.scrollIntoView({ block: "start" }); }); return b; };
      row.append(go("Back", at - 1), go(at === lesson.steps.length - 1 ? "Finish" : "Next", at + 1), state);
      state.setAttribute("role", "status");
      box.append(row);
      holder.replaceChildren(box);
      if (s.game) play = root.DreamPlay.attach(place, s.game, { onEnd: function (world) { if (world.status === "won") { done.add(at); state.textContent = done.size + " of " + lesson.steps.length + " parts finished"; } } });
    }
    show();
    return { stop: function () { if (play) play.stop(); holder.replaceChildren(); } };
  }
  root.DreamLesson = { attach: attach, clean: clean };
})(typeof globalThis !== "undefined" ? globalThis : this);
