(function () {
  const by = function (id) { return document.getElementById(id); };
  const canvas = by("stage");
  const pen = canvas.getContext("2d");
  const COLORS = ["#ffd166", "#06d6a0", "#ef476f", "#4cc9f0", "#f78c6b", "#b388ff", "#90be6d"];
  const calm = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
  let mode = "time";
  let yaw = 0.6;
  let pitch = 0.35;
  let world = null;
  let frame = 0;
  let speed = calm ? 0 : 1;
  let turning = !calm;
  let body = DreamSpace4D.shape("tesseract");
  let last = null;

  function see(point, scale, lift) {
    const x = point[0] * Math.cos(yaw) - point[2] * Math.sin(yaw);
    const deep = point[0] * Math.sin(yaw) + point[2] * Math.cos(yaw);
    const up = point[1] - lift;
    const y = up * Math.cos(pitch) - deep * Math.sin(pitch);
    const far = up * Math.sin(pitch) + deep * Math.cos(pitch);
    const zoom = 1 / (1 + far * 0.35 * scale);
    return { x: canvas.width * (0.5 + x * scale * zoom * 0.5), y: canvas.height * (0.5 - y * scale * zoom * 0.5), zoom: zoom, far: far };
  }

  function line(a, b, color, width) {
    pen.strokeStyle = color;
    pen.lineWidth = width;
    pen.beginPath();
    pen.moveTo(a.x, a.y);
    pen.lineTo(b.x, b.y);
    pen.stroke();
  }

  function drawTime() {
    const scale = 0.17;
    const h = world.half;
    const box = [[-h, 0, -h], [h, 0, -h], [h, 0, h], [-h, 0, h], [-h, h * 2, -h], [h, h * 2, -h], [h, h * 2, h], [-h, h * 2, h]].map(function (p) { return see(p, scale, h); });
    pen.fillStyle = "#18203a";
    pen.beginPath();
    box.slice(0, 4).forEach(function (p, i) { if (i) pen.lineTo(p.x, p.y); else pen.moveTo(p.x, p.y); });
    pen.fill();
    [[0, 1], [1, 2], [2, 3], [3, 0], [4, 5], [5, 6], [6, 7], [7, 4], [0, 4], [1, 5], [2, 6], [3, 7]].forEach(function (e) { line(box[e[0]], box[e[1]], "#3b4a77", 2); });
    const now = Math.round(frame);
    // The trail is the ball's path through time: solid behind it, faint ahead of it.
    world.frames[now].forEach(function (unused, ball) {
      for (let f = Math.max(0, now - 90); f < Math.min(world.frames.length - 1, now + 90); f += 3) {
        const to = Math.min(world.frames.length - 1, f + 3);
        pen.globalAlpha = (f < now ? 0.75 : 0.25) * (1 - Math.abs(f - now) / 100);
        line(see(world.frames[f][ball], scale, h), see(world.frames[to][ball], scale, h), COLORS[ball % COLORS.length], f < now ? 5 : 3);
      }
    });
    pen.globalAlpha = 1;
    world.frames[now].map(function (at, ball) { return { p: see(at, scale, h), ball: ball }; }).sort(function (a, b) { return b.p.far - a.p.far; }).forEach(function (item) {
      const r = world.radius * scale * item.p.zoom * canvas.width * 0.5;
      const glow = pen.createRadialGradient(item.p.x - r * 0.35, item.p.y - r * 0.35, r * 0.1, item.p.x, item.p.y, r);
      glow.addColorStop(0, "#ffffff");
      glow.addColorStop(0.35, COLORS[item.ball % COLORS.length]);
      glow.addColorStop(1, "#10152a");
      pen.fillStyle = glow;
      pen.beginPath();
      pen.arc(item.p.x, item.p.y, r, 0, Math.PI * 2);
      pen.fill();
    });
    by("time").value = String(now);
    by("clock").textContent = (now / world.rate).toFixed(1) + " s";
  }

  function drawSpace() {
    const turn = ["xw", "yw", "zw"].map(function (id) { return Number(by(id).value) * Math.PI / 180; });
    const points = body.points.map(function (point) {
      const turned = turn.reduce(function (p, angle, axis) { return DreamSpace4D.rotate(p, axis, 3, angle); }, point);
      return { w: turned[3], p: see(DreamSpace4D.flatten(turned, 2), 0.62, 0) };
    });
    body.edges.map(function (edge) { return { a: points[edge[0]], b: points[edge[1]] }; }).sort(function (m, n) { return m.a.w + m.b.w - n.a.w - n.b.w; }).forEach(function (edge) {
      const w = (edge.a.w + edge.b.w) / 2;
      line(edge.a.p, edge.b.p, "hsl(" + Math.round(210 - (w + 1) * 90) + " 90% 65%)", 4 + (w + 1) * 3);
    });
    points.forEach(function (point) {
      pen.fillStyle = "#ffffff";
      pen.beginPath();
      pen.arc(point.p.x, point.p.y, 7 + (point.w + 1) * 4, 0, Math.PI * 2);
      pen.fill();
    });
  }

  function draw() {
    pen.clearRect(0, 0, canvas.width, canvas.height);
    if (mode === "time") drawTime(); else drawSpace();
  }

  function rebuild() {
    world = DreamSpace4D.simulate({ balls: Number(by("balls").value), gravity: Number(by("gravity").value), bounce: Number(by("bounce").value) / 100 });
    by("time").max = String(world.frames.length - 1);
    by("balls-out").textContent = by("balls").value;
    by("bounce-out").textContent = by("bounce").value + "%";
    frame = Math.min(frame, world.frames.length - 1);
    draw();
  }

  function buttons() {
    by("play").textContent = speed > 0 ? "Pause" : "Play";
    by("back").textContent = speed < 0 ? "Pause" : "Play backwards";
    by("spin").textContent = turning ? "Stop turning" : "Keep turning";
  }

  function choose(next) {
    mode = next;
    by("time-tools").hidden = mode !== "time";
    by("space-tools").hidden = mode !== "space";
    by("mode-time").setAttribute("aria-pressed", String(mode === "time"));
    by("mode-space").setAttribute("aria-pressed", String(mode === "space"));
    by("about").textContent = mode === "time"
      ? "Time is the fourth dimension here. Slide it forward or back. Bright trails show where each ball was, and faint ones show where it will be."
      : "This shape has a real fourth direction, at right angles to left-right, up-down and forward-back. You see its 3D shadow. Yellow and orange parts are nearer to you in 4D, and blue parts are farther.";
    draw();
  }

  function facts() { by("facts").textContent = body.points.length + " corners and " + body.edges.length + " edges."; }

  function tick(now) {
    const passed = last === null ? 0 : Math.min(100, now - last) / 1000;
    last = now;
    if (mode === "time" && speed) {
      frame += speed * passed * world.rate;
      if ((speed < 0 && frame <= 0) || (speed > 0 && frame >= world.frames.length - 1)) { frame = Math.max(0, Math.min(world.frames.length - 1, frame)); speed = 0; buttons(); }
      draw();
    } else if (mode === "space" && turning) {
      by("xw").value = String((Number(by("xw").value) + passed * 24) % 360);
      draw();
    }
    requestAnimationFrame(tick);
  }

  canvas.width = canvas.height = 900;
  let grip = null;
  canvas.addEventListener("pointerdown", function (event) { grip = [event.clientX, event.clientY]; canvas.setPointerCapture(event.pointerId); });
  canvas.addEventListener("pointermove", function (event) {
    if (!grip) return;
    yaw += (event.clientX - grip[0]) * 0.01;
    pitch = Math.max(-1.4, Math.min(1.4, pitch + (event.clientY - grip[1]) * 0.01));
    grip = [event.clientX, event.clientY];
    draw();
  });
  ["pointerup", "pointercancel"].forEach(function (name) { canvas.addEventListener(name, function () { grip = null; }); });
  by("xw").step = by("yw").step = by("zw").step = "any";
  by("mode-time").addEventListener("click", function () { choose("time"); });
  by("mode-space").addEventListener("click", function () { choose("space"); });
  by("play").addEventListener("click", function () { if (speed <= 0 && frame >= world.frames.length - 1) frame = 0; speed = speed > 0 ? 0 : 1; buttons(); });
  by("back").addEventListener("click", function () { if (speed >= 0 && frame <= 0) frame = world.frames.length - 1; speed = speed < 0 ? 0 : -1; buttons(); });
  by("time").addEventListener("input", function () { speed = 0; frame = Number(by("time").value); buttons(); draw(); });
  ["balls", "bounce", "gravity"].forEach(function (id) { by(id).addEventListener("input", rebuild); });
  ["xw", "yw", "zw"].forEach(function (id) { by(id).addEventListener("input", function () { turning = false; buttons(); draw(); }); });
  by("spin").addEventListener("click", function () { turning = !turning; buttons(); });
  by("shape").addEventListener("change", function () { body = DreamSpace4D.shape(by("shape").value); facts(); draw(); });
  rebuild();
  facts();
  buttons();
  choose("time");
  requestAnimationFrame(tick);
})();
