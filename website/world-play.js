// Plays a DreamCo world inside any page: controls, score, sound, 4K picture and time rewind.
(function (root) {
  const KEYS = { ArrowLeft: "left", a: "left", ArrowRight: "right", d: "right", ArrowUp: "up", w: "up", ArrowDown: "down", s: "down", " ": "act", q: "kata", e: "ana", r: "rewind" };
  const HELP = {
    tabletop: "Play an original 2D rules game using the labeled controls.",
    puzzle: "Activate the numbered switches in order, then reach the exit. Rewind to retry.", target: "Aim at the glowing sports targets and launch balls with Space or the Throw button.",
    city: "Explore the city, complete the mission pickups and reach the glowing depot. Space or Drive toggles walking and driving.", collect: "Collect everything, then step on the glowing exit.", race: "Finish every lap before the other cars.", shooter: "Clear out every enemy.", survival: "Stay alive until the clock runs out.",
    platform: "Jump from block to block to the green one.", quiz: "Walk onto the right answer.", code: "Write a program that gets the robot to the green circle.", detective: "Test the machine, work out its secret rule, then predict what it will do.", simulation: "Change the settings, press Run, and use the time slider to look back or ahead."
  };
  const STYLE = ".dw{color:var(--text,#eef3fb);font:16px/1.45 system-ui,sans-serif}.dw *{box-sizing:border-box}.dw-stage{position:relative;aspect-ratio:16/9;background:#0b1020;border-radius:14px;overflow:hidden;touch-action:none}.dw-stage canvas+canvas{background:none!important}.dw-stage.tall{aspect-ratio:4/5}.dw-stage canvas{position:absolute;inset:0;width:100%;height:100%}.dw-stage:fullscreen{border-radius:0;aspect-ratio:auto}.dw-top{position:absolute;left:10px;right:10px;top:8px;display:flex;justify-content:space-between;gap:8px;pointer-events:none;font-weight:700;text-shadow:0 1px 4px #000;color:#fff}.dw-say{position:absolute;left:0;right:0;bottom:10px;text-align:center;pointer-events:none;font-weight:700;color:#fff;text-shadow:0 1px 5px #000;padding:0 12px}.dw-end{position:absolute;inset:0;display:grid;place-content:center;gap:12px;text-align:center;background:rgba(6,10,22,.72);color:#fff;padding:16px}.dw-end strong{font-size:1.5rem}.dw [hidden]{display:none!important}.dw button,.dw select,.dw input,.dw textarea{font:inherit;min-height:44px;border-radius:10px;border:1px solid var(--border,#3a4a6a);background:var(--card2,#1b2540);color:var(--text,#eef3fb);padding:8px 14px}.dw button.main{background:#2f6bff;border-color:#2f6bff;color:#fff;font-weight:700}.dw-row{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0;align-items:center}.dw-pad{display:flex;justify-content:space-between;gap:12px;margin:10px 0;user-select:none;-webkit-user-select:none}.dw-pad>div{display:grid;gap:6px;grid-template-columns:repeat(3,52px)}.dw-pad>div+div{grid-template-columns:repeat(2,52px)}.dw-pad button{padding:0;min-height:52px;touch-action:none}.dw-pad button.on{background:#2f6bff}.dw textarea{width:100%;font-family:ui-monospace,monospace}.dw input[type=range]{width:100%;padding:0}.dw label{display:block;margin:8px 0}.dw-small{font-size:.86rem;opacity:.8}@media(prefers-reduced-motion:reduce){.dw *{transition:none!important}}";

  const BOARD_STYLE = ".dw-board{padding:16px;border:1px solid #64748b;border-radius:14px;background:#0f172a;color:#f8fafc}.dw-board h3{margin:0 0 10px}.dw-board-stats{font-weight:700}.dw-board-grid{display:grid;gap:6px;margin:14px 0}.dw-board-cell{display:flex;min-height:48px;align-items:center;justify-content:center;text-align:center;padding:8px;border:1px solid #94a3b8;border-radius:8px;overflow-wrap:anywhere}.dw-board-actions{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}.dw-board button{min-height:44px;white-space:normal;border:1px solid #94a3b8;border-radius:8px;padding:8px 12px;background:#1e293b;color:#f8fafc;cursor:pointer}.dw-board button:focus-visible{outline:3px solid #facc15;outline-offset:2px}.dw-board button:disabled{opacity:.65;cursor:default}";
  function node(kind, text, more) { const el = document.createElement(kind); if (text) el.textContent = text; return Object.assign(el, more); }

  /** The 2D player needs no WebGL or external assets. All action legality lives in DreamWorld. */
  function attachBoard(holder,spec,options) {
    const W=root.DreamWorld;
    let state=W.create(spec),closed=false,running=false,raf=0,last=0,acc=0,lastControls="";
    const box=node("section","",{className:"dw dw-board",tabIndex:0});
    box.setAttribute("aria-label",spec.title+" 2D game");
    const heading=node("h3"), description=node("p"), stats=node("p","",{className:"dw-board-stats"}), grid=node("div","",{className:"dw-board-grid"}), controls=node("div","",{className:"dw-board-actions"}), notice=node("p","",{className:"dw-small"});
    notice.setAttribute("role","status");
    const button=(label,action)=>{const n=node("button",label,{type:"button"});n.addEventListener("click",action);return n;};
    const rhythm=state.spec.activity==="rhythm";
    const restart=button("Restart",()=>{running=false;state=W.create(spec);lastControls="";render();});
    const undo=button("Undo last action",()=>{if(W.rewind(state))render();});
    const play=button("Start visual timing",()=>{if(state.status!=="playing")return;running=!running;last=0;acc=0;play.textContent=running?"Pause timing":"Resume timing";});
    const toolbar=node("div","",{className:"dw-row"});toolbar.append(restart);if(rhythm)toolbar.append(play);else toolbar.append(undo);
    function perform(id){if(state.status!=="playing"||(rhythm&&!running))return;if(W.boardAction(state,id))render();}
    function render(){
      if(closed)return;
      const v=W.boardView(state);heading.textContent=v.title;description.textContent=v.text||"";
      stats.textContent=v.stats;notice.textContent=state.status==="playing"?state.say:state.status.toUpperCase()+": "+state.say;
      undo.disabled=!state.past.length;play.disabled=state.status!=="playing";
      if(state.status!=="playing"){running=false;play.textContent="Start visual timing";}
      const legal=new Set(v.actions.map(a=>a.id)),cellIds=new Set();
      grid.style.gridTemplateColumns="repeat("+Math.max(1,v.columns)+",minmax(0,1fr))";grid.hidden=!v.cells.length;
      const nodes=v.cells.map(c=>{
        let n;
        if(c.id){cellIds.add(c.id);n=button(c.label,()=>perform(c.id));n.disabled=!legal.has(c.id);n.setAttribute("aria-label",c.label+" "+(c.at+1));}
        else n=node("span",c.label);
        n.className="dw-board-cell";n.style.background=c.color;n.style.color=c.color==="#eab308"||c.color==="#ca8a04"?"#111827":"#fff";return n;
      });
      const keys=JSON.stringify(v.actions.filter(a=>!cellIds.has(a.id)))+state.status;
      // Do not replace focusable lane buttons during a rhythm tick.
      if(keys!==lastControls){controls.replaceChildren(...v.actions.filter(a=>!cellIds.has(a.id)).map(a=>button(a.label,()=>perform(a.id))));lastControls=keys;}
      const boardKey=JSON.stringify(v.cells)+[...legal].join(",");
      if(grid.dataset.key!==boardKey){grid.dataset.key=boardKey;grid.replaceChildren(...nodes);}
      if(state.status!=="playing"&&options&&options.onEnd&&!state.reported){state.reported=true;options.onEnd(state);}
    }
    const key=e=>{if(rhythm&&/^[1-4]$/.test(e.key)&&!e.repeat){e.preventDefault();perform("lane:"+(Number(e.key)-1));}};
    box.addEventListener("keydown",key);
    function tick(now){
      if(closed)return;
      if(running&&state.status==="playing"){if(last)acc+=Math.min(.1,(now-last)/1000);let steps=0;while(acc>=W.STEP&&steps++<6){W.step(state,{},W.STEP);acc-=W.STEP;}render();}
      last=now;raf=root.requestAnimationFrame(tick);
    }
    heading.textContent=state.spec.title;box.append(heading,description,stats,grid,controls,toolbar,notice);
    holder.replaceChildren(box);render();if(rhythm)raf=root.requestAnimationFrame(tick);
    return {state:()=>state,canvas:null,stop:()=>{closed=true;if(raf)root.cancelAnimationFrame(raf);box.removeEventListener("keydown",key);holder.replaceChildren();}};
  }

  /** options: { quality, face, sound: async () => beat, onEnd } */
  function attach(holder, spec, options) {
    const set = Object.assign({ quality: "auto" }, options);
    const W = root.DreamWorld, V = root.DreamView;
    if (!document.getElementById("dw-style")) document.head.append(node("style", STYLE + BOARD_STYLE, { id: "dw-style" }));
    if (spec.kind === "tabletop") return attachBoard(holder,spec,set);
    let state = W.create(spec);
    let view = null, going = false, closed = false, last = 0, left = 0, slow = 0, quick = 0, frames = 0, counted = 0, song = null, audio = null, quality = set.quality;
    let calm = 1;
    const held = {};
    const box = node("div", "", { className: "dw" });
    const stage = node("div", "", { className: "dw-stage" });
    const canvas = node("canvas"), over = node("canvas");
    canvas.setAttribute("role", "img"); canvas.setAttribute("aria-label", spec.title + ". " + HELP[spec.kind]);
    over.setAttribute("aria-hidden", "true");
    const pen = over.getContext("2d");
    const score = node("span"), hearts = node("span"), say = node("div", "", { className: "dw-say" }), end = node("div", "", { className: "dw-end", hidden: true }), top = node("div", "", { className: "dw-top" });
    say.setAttribute("role", "status");
    top.append(score, hearts);
    stage.append(canvas, over, top, say, end);
    const row = node("div", "", { className: "dw-row" });
    const button = function (text, act, main) { const b = node("button", text, { type: "button", className: main ? "main" : "" }); b.addEventListener("click", act); return b; };
    const live = ["code", "detective", "simulation"].indexOf(state.spec.kind) === -1;
    const play = button("Play", function () { start(); }, true);
    const back = button("Rewind time", function () {});
    const music = button("Music", toggleSong);
    const pick = node("select");
    pick.setAttribute("aria-label", "Picture quality");
    [["auto", "Auto quality"], ["4k", "4K (3840 \u00d7 2160)"], ["1440p", "1440p"], ["1080p", "1080p"], ["720p", "720p"]].forEach(function (o) { pick.append(node("option", o[1], { value: o[0] })); });
    pick.value = quality;
    pick.addEventListener("change", function () { quality = pick.value; calm = 1; fit(); });
    const full = button("Full screen", function () { if (document.fullscreenElement) document.exitFullscreen(); else if (stage.requestFullscreen) stage.requestFullscreen().catch(function () {}); });
    const about = node("p", HELP[state.spec.kind] + (state.spec.dims === 4 && live ? " This world has a fourth direction: use Q and E, or the 4D buttons, to shift between layers." : ""), { className: "dw-small" });
    const gauge = node("span", "", { className: "dw-small" });
    if (live) row.append(play, back);
    if (set.sound) row.append(music);
    row.append(pick, full, gauge);
    box.append(stage);
    const panel = node("div");
    if (live) box.append(pad());
    box.append(panel, row, about);
    holder.replaceChildren(box);
    if (state.spec.kind === "code") codePanel();
    if (state.spec.kind === "detective") detectivePanel();
    if (state.spec.kind === "simulation") simPanel();

    function pad() {
      const wrap = node("div", "", { className: "dw-pad" });
      const one = node("div"), two = node("div");
      const key = function (text, name, label, spot) { const b = node("button", text, { type: "button" }); b.setAttribute("aria-label", label); b.style.gridArea = spot; const on = function (e) { e.preventDefault(); held[name] = true; b.classList.add("on"); if (!going) start(); }; const off = function () { held[name] = false; b.classList.remove("on"); }; b.addEventListener("pointerdown", on); ["pointerup", "pointercancel", "pointerleave"].forEach(function (n) { b.addEventListener(n, off); }); b.addEventListener("keydown", function (e) { if (e.key === "Enter") on(e); }); b.addEventListener("keyup", off); return b; };
      one.append(key("\u25b2", "up", "Forward", "1/2"), key("\u25c0", "left", "Left", "2/1"), key("\u25bc", "down", "Back", "2/2"), key("\u25b6", "right", "Right", "2/3"));
      if (["shooter", "survival"].indexOf(spec.kind) !== -1) two.append(key("Fire", "act", "Fire", "2/2"));
      if (spec.kind === "target") two.append(key("Throw", "act", "Throw at target", "2/2"));
      if (spec.kind === "city") two.append(key("Drive", "act", "Toggle driving or walking", "2/2"));
      if (spec.kind === "platform") two.append(key("Jump", "act", "Jump", "2/2"));
      if (state.spec.dims === 4) two.append(key("4D \u2212", "kata", "Shift back in the fourth direction", "1/1"), key("4D +", "ana", "Shift forward in the fourth direction", "1/2"));
      wrap.append(one, two);
      return wrap;
    }

    function codePanel() {
      const text = node("textarea", "", { rows: 6, spellcheck: false, value: "forward 2\n" });
      text.setAttribute("aria-label", "Your program");
      const line = node("div", "", { className: "dw-row" });
      line.append(button("Run my program", function () { try { end.hidden = true; W.runProgram(state, text.value); say.textContent = ""; } catch (error) { say.textContent = error.message; } }, true), button("Show one answer", function () { text.value = W.solveProgram(state); }));
      panel.append(node("p", "Words you can use: forward, back, left, right" + (state.map.layers > 1 ? ", ana, kata (move through 4D)" : "") + ". Loops: repeat 3 { forward }, while clear { forward }, if wall { left }.", { className: "dw-small" }), text, line);
    }

    function detectivePanel() {
      const number = node("input", "", { type: "number", step: 1, value: 1 });
      number.setAttribute("aria-label", "Number to test");
      const seen = node("p"), one = node("input", "", { type: "number" }), two = node("input", "", { type: "number" });
      const ask1 = node("label"), ask2 = node("label");
      const show = function () { seen.textContent = state.probes.length ? "Seen so far: " + state.probes.map(function (r) { return r[0] + " \u2192 " + r[1]; }).join(", ") : "Put a number in and see what comes out. You have 8 tests for each machine."; ask1.replaceChildren(document.createTextNode("What will " + state.machine.tests[0] + " give? "), one); ask2.replaceChildren(document.createTextNode("What will " + state.machine.tests[1] + " give? "), two); };
      const line = node("div", "", { className: "dw-row" });
      line.append(number, button("Test it", function () { try { W.probe(state, Number(number.value)); beep("shot"); state.say = ""; } catch (error) { state.say = error.message; } show(); }, true));
      const answer = button("Check my rule", function () { if (state.status === "won") return; W.predict(state, [one.value, two.value]); state.events.forEach(beep); one.value = two.value = ""; show(); finish(); }, true);
      panel.append(line, seen, ask1, ask2, answer);
      show();
    }

    function simPanel() {
      const sim = root.DreamSims.LIST[state.spec.sim];
      about.textContent = "Goal: " + sim.goal + " This is a simple teaching model, not a prediction.";
      const time = node("input", "", { type: "range", min: 0, step: 1, value: 0 });
      time.setAttribute("aria-label", "Move through time");
      const values = node("p");
      const again = function () { state.run = root.DreamSims.run(state.spec.sim, state.params, state.spec.seed); state.frame = 0; state.status = "playing"; state.say = ""; end.hidden = true; time.max = state.run.frames.length - 1; };
      sim.params.forEach(function (p) {
        const out = node("output", " " + state.params[p.id]);
        const slide = node("input", "", { type: "range", min: p.min, max: p.max, step: p.step });
        slide.value = state.params[p.id];
        slide.addEventListener("input", function () { state.params[p.id] = Number(slide.value); out.textContent = " " + slide.value; state.going = false; again(); });
        const label = node("label", p.label + ":"); label.append(out, slide); panel.append(label);
      });
      const line = node("div", "", { className: "dw-row" });
      line.append(button("Run", function () { again(); state.going = true; }, true), button("Pause", function () { state.going = !state.going; }));
      time.addEventListener("input", function () { state.going = false; state.frame = Number(time.value); });
      const label = node("label", "Time (the fourth dimension)"); label.append(time);
      panel.append(line, label, values);
      again();
      state.show = function () { time.value = state.frame; const f = state.run.frames[Math.floor(state.frame)]; values.textContent = Object.keys(f).filter(function (k) { return ["x", "y", "Green"].indexOf(k) === -1; }).map(function (k) { return k + ": " + f[k]; }).join("  \u00b7  "); };
    }

    function input() { return { x: (held.right ? 1 : 0) - (held.left ? 1 : 0), z: (held.down ? 1 : 0) - (held.up ? 1 : 0), w: (held.ana ? 1 : 0) - (held.kata ? 1 : 0), jump: held.act, fire: held.act }; }

    function start() { end.hidden = true; if (state.status !== "playing" || !going) { if (state.status !== "playing" || state.t > 0) state = W.create(spec); going = true; } play.textContent = "Start over"; sounds(); }
    play.addEventListener("click", function () { if (going && state.t > 0.2) { state = W.create(spec); } });

    function sounds() { if (!audio) { const Sound = root.AudioContext || root.webkitAudioContext; if (Sound) audio = new Sound(); } if (audio && audio.state === "suspended") audio.resume(); }
    function beep(name) {
      if (!audio) return;
      const notes = { item: [880, 1320, 0.12], shot: [420, 180, 0.08], boom: [160, 50, 0.22], hurt: [220, 90, 0.25], bump: [140, 80, 0.12], jump: [300, 620, 0.14], won: [660, 1320, 0.5], lost: [300, 90, 0.5] }[name];
      if (!notes) return;
      const o = audio.createOscillator(), g = audio.createGain(), t = audio.currentTime;
      o.type = name === "boom" || name === "hurt" ? "sawtooth" : "triangle";
      o.frequency.setValueAtTime(notes[0], t); o.frequency.exponentialRampToValueAtTime(notes[1], t + notes[2]);
      g.gain.setValueAtTime(0.16, t); g.gain.exponentialRampToValueAtTime(0.001, t + notes[2]);
      o.connect(g).connect(audio.destination); o.start(t); o.stop(t + notes[2]);
    }
    async function toggleSong() {
      sounds();
      if (song && song.stop) { song.stop(); song = null; music.textContent = "Music"; return; }
      if (song || !audio) return;
      song = {};
      music.textContent = "Making music\u2026";
      try {
        const beat = await set.sound();
        if (closed) return;
        const data = audio.createBuffer(2, beat.left.length, beat.rate);
        data.copyToChannel(beat.left, 0); data.copyToChannel(beat.right, 1);
        const source = audio.createBufferSource(), g = audio.createGain();
        source.buffer = data; source.loop = true; source.loopEnd = beat.song ? beat.song.seconds : data.duration; g.gain.value = 0.5;
        source.connect(g).connect(audio.destination); source.start();
        song = source; music.textContent = "Stop music";
      } catch (error) { song = null; music.textContent = "Music"; say.textContent = "The music could not be made."; }
    }

    function finish() {
      if (state.status === "playing") return;
      going = going && live && state.status === "playing";
      play.textContent = "Play again";
      const words = node("strong", state.status === "won" ? "You did it!" : "So close!");
      const more = node("span", state.say);
      const line = node("div", "", { className: "dw-row" });
      line.style.justifyContent = "center";
      if (live) { line.append(button("Play again", function () { state = W.create(spec); going = true; end.hidden = true; }, true)); if (state.status === "lost") line.append(button("Rewind time", function () { for (let i = 0; i < 30; i += 1) W.rewind(state); going = true; end.hidden = true; })); }
      else if (state.spec.kind !== "detective") line.append(button("Keep trying things", function () { state.status = "playing"; end.hidden = true; }, true));
      end.replaceChildren(words, more, line);
      end.hidden = false;
      if (set.onEnd) set.onEnd(state);
    }

    function fit() {
      if (!view) return;
      const wide = stage.clientWidth;
      const tall = quality === "auto" && root.innerWidth < 600 && !document.fullscreenElement;
      stage.classList.toggle("tall", tall);
      const want = V.SIZES[quality] || [Math.min(3840, Math.round(wide * Math.min(2, root.devicePixelRatio || 1) * calm)), 0];
      if (!want[1]) want[1] = Math.round(want[0] * stage.clientHeight / Math.max(1, wide));
      const got = view.size(want[0], want[1]);
      over.width = canvas.width; over.height = canvas.height;
      over.style.objectFit = canvas.style.objectFit = quality === "auto" ? "fill" : "contain";
      gauge.dataset.size = got[0] + " \u00d7 " + got[1];
    }

    function tick(now) {
      if (closed) return;
      const passed = Math.min(0.1, (now - last) / 1000 || 0);
      last = now;
      if (held.rewind && live && state.past.length) { if (now - quick > 90) { quick = now; W.rewind(state); going = true; end.hidden = true; } }
      else if (going || !live) {
        left += passed;
        let turns = 0;
        while (left >= W.STEP && turns < 8) {
          const before = state.status;
          W.step(state, input(), W.STEP);
          state.events.forEach(beep);
          left -= W.STEP; turns += 1;
          if (before === "playing" && state.status !== "playing") { finish(); break; }
        }
        if (turns === 8) left = 0;
      }
      const picture = V.scene(state, canvas.width / canvas.height);
      view.draw(picture);
      pen.clearRect(0, 0, over.width, over.height);
      V.labels(pen, view, picture, { face: set.face, at: live && state.map.type !== "track" ? state.p.at : null });
      if (state.show) state.show();
      const s = state;
      score.textContent = { puzzle: "Switches " + s.score + " / " + s.need, target: "Targets " + s.score + " / " + s.need, city: "Missions " + s.score + " / " + s.need + " · " + (s.vehicle ? "Driving" : "Walking"), collect: s.score + " / " + s.need, race: "Lap " + Math.min(s.need, (s.score || 0) + 1) + " / " + s.need + "  \u00b7  Place " + s.place + (s.wait > 0 ? "  \u00b7  Get ready\u2026" : ""), shooter: s.score + " / " + s.need, survival: Math.max(0, Math.ceil(s.spec.seconds - s.t)) + " s", platform: s.score + " / " + s.need, quiz: s.question || "", code: "", detective: "Machine " + Math.min(3, (s.round || 0) + 1) + " of 3", simulation: root.DreamSims && s.spec.sim ? root.DreamSims.LIST[s.spec.sim].label : "" }[s.spec.kind];
      hearts.textContent = (live && ["quiz", "race"].indexOf(s.spec.kind) === -1 ? "\u2665".repeat(Math.max(0, s.hp)) : "") + (s.spec.dims === 4 && live ? "  4D layer " + (Math.round(s.p.at[3]) + 1) + " / " + s.spec.layers : "");
      if (s.say && end.hidden) say.textContent = s.say; else if (live) say.textContent = going ? "" : "Press Play";
      frames += 1;
      if (now - counted > 1000) {
        const rate = Math.round(frames * 1000 / (now - counted));
        gauge.textContent = gauge.dataset.size + ", " + rate + " pictures a second";
        // Auto quality steps down on slow devices. A size you chose yourself is never changed.
        slow = rate < 28 && counted ? slow + 1 : 0;
        if (quality === "auto" && slow > 1 && calm > 0.6) { calm *= 0.8; slow = 0; fit(); }
        frames = 0; counted = now;
      }
      requestAnimationFrame(tick);
    }

    const down = function (event) { if (/^(input|textarea|select)$/i.test(event.target.tagName || "") || !live || !box.isConnected) return; const name = KEYS[event.key.length === 1 ? event.key.toLowerCase() : event.key]; if (!name) return; if (event.target.tagName === "BUTTON" && event.key === " ") return; held[name] = true; if (!going && name !== "rewind" && end.hidden) start(); event.preventDefault(); };
    const up = function (event) { const name = KEYS[event.key.length === 1 ? event.key.toLowerCase() : event.key]; if (name) held[name] = false; };
    const letGo = function () { Object.keys(held).forEach(function (k) { held[k] = false; }); };
    root.addEventListener("keydown", down); root.addEventListener("keyup", up); root.addEventListener("blur", letGo); root.addEventListener("resize", fit); document.addEventListener("fullscreenchange", fit);
    back.addEventListener("pointerdown", function () { held.rewind = true; }); ["pointerup", "pointerleave", "pointercancel"].forEach(function (n) { back.addEventListener(n, function () { held.rewind = false; }); });
    back.addEventListener("click", function (event) { if (event.detail === 0) for (let i = 0; i < 10; i += 1) W.rewind(state); });
    try { view = V.create(canvas); fit(); requestAnimationFrame(tick); } catch (error) { say.textContent = error.message; }

    return {
      state: function () { return state; }, canvas: canvas,
      stop: function () { closed = true; if (song && song.stop) song.stop(); if (audio) audio.close(); if (view) view.free(); root.removeEventListener("keydown", down); root.removeEventListener("keyup", up); root.removeEventListener("blur", letGo); root.removeEventListener("resize", fit); document.removeEventListener("fullscreenchange", fit); holder.replaceChildren(); }
    };
  }

  root.DreamPlay = { attach: attach, HELP: HELP };
})(window);
