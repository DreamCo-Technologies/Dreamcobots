(function () {
  const canvas = document.getElementById("board");
  const context = canvas.getContext("2d");
  const view = document.getElementById("view3d");
  const gl = view.getContext("2d");
  const status = document.getElementById("status");
  let tool = "wall";
  let mode = "edit";
  let design = null;
  let level = DreamGame.preset("collect");
  document.getElementById("title").value = level.title;

  function drawBoard(target, width, height, fit) {
    const size = fit ? Math.min(width / level.cols, height / level.rows) : width / level.cols;
    target.clearRect(0, 0, width, height);
    const colors = look();
    const graphics = colors.graphics;
    const artist = globalThis.DreamGameGraphics;
    target.save();
    if (fit) {
      target.fillStyle = colors.sky;
      target.fillRect(0, 0, width, height);
      target.translate((width - size * level.cols) / 2, (height - size * level.rows) / 2);
    }
    target.fillStyle = colors.empty;
    for (let y = 0; y < level.rows; y += 1) {
      for (let x = 0; x < level.cols; x += 1) {
        const cell = level.cells[y][x];
        if (graphics && artist && ["empty", "wall", "coin", "goal", "hazard"].includes(cell)) {
          artist.draw(target, cell === "wall" ? "wall" : "floor", x * size, y * size, size, colors, graphics);
          if (["coin", "goal", "hazard"].includes(cell)) artist.draw(target, cell, x * size, y * size, size, colors, graphics);
        } else {
          target.fillStyle = colors[cell] || colors.empty;
          target.fillRect(x * size, y * size, size - 1, size - 1);
        }
      }
    }
    if (graphics && artist) {
      artist.draw(target, "player", level.player.x * size, level.player.y * size, size, colors, graphics);
    } else {
      target.fillStyle = colors.player;
      target.beginPath();
      target.arc((level.player.x + 0.5) * size, (level.player.y + 0.5) * size, size * 0.3, 0, Math.PI * 2);
      target.fill();
    }
    target.restore();
  }

  function draw() {
    drawBoard(context, canvas.width, canvas.height, false);
    draw3d();
  }

  // The camera follows from behind and above, so the player and the way ahead are always in view.
  function draw3d() {
    const style = look();
    const cam = { x: level.player.x + 0.5, y: level.player.y + 6, z: 5.2, yaw: Math.PI, pitch: 0.72 };
    function face(points, color, light) {
      const flat = points.map(function (point) { return DreamGame.project({ x: point[0], y: point[1], z: point[2] }, cam); });
      if (flat.some(function (point) { return !point; })) return;
      gl.fillStyle = DreamGame.shade(color, light * style.light);
      gl.beginPath();
      flat.forEach(function (point) { gl.lineTo(view.width / 2 - point.x * 560, view.height * 0.46 - point.y * 560); });
      gl.fill();
    }
    function block(x, y, size, z0, z1, color) {
      const side = x + size / 2 < cam.x ? x + size : x;
      face([[side, y, z0], [side, y + size, z0], [side, y + size, z1], [side, y, z1]], color, 0.5);
      face([[x, y + size, z0], [x + size, y + size, z0], [x + size, y + size, z1], [x, y + size, z1]], color, 0.72);
      face([[x, y, z1], [x + size, y, z1], [x + size, y + size, z1], [x, y + size, z1]], color, 1);
    }
    gl.fillStyle = style.sky;
    gl.fillRect(0, 0, view.width, view.height);
    for (let y = 0; y < level.rows; y += 1) for (let x = 0; x < level.cols; x += 1) {
      const color = level.cells[y][x] === "goal" ? style.goal : style.floor;
      face([[x, y, 0], [x + 1, y, 0], [x + 1, y + 1, 0], [x, y + 1, 0]], color, (x + y) % 2 ? 1 : 0.88);
    }
    // Far rows first, and the outside of each row first, so near blocks cover far ones.
    for (let y = 0; y < level.rows; y += 1) {
      const row = level.cells[y].map(function (cell, x) { return x; }).sort(function (a, b) { return Math.abs(b + 0.5 - cam.x) - Math.abs(a + 0.5 - cam.x); });
      row.forEach(function (x) {
        const cell = level.cells[y][x];
        if (cell === "wall") block(x, y, 1, 0, style.wallHeight, style.wall);
        if (cell === "coin") block(x + 0.33, y + 0.33, 0.34, 0.15, 0.5, style.coin);
        if (cell === "hazard") block(x + 0.12, y + 0.12, 0.76, 0, 0.7, style.hazard);
        if (level.player.x === x && level.player.y === y) block(x + 0.22, y + 0.22, 0.56, 0, 0.9, style.player);
      });
    }
  }

  function setStatus(text) { status.textContent = text; }

  function look() { return DreamGame.styleOf(level); }

  function readLook() {
    const graphics = look().graphics;
    level.style = {
      sky: document.getElementById("sky").value,
      floor: document.getElementById("floor").value,
      wall: document.getElementById("wall").value,
      coin: document.getElementById("coin").value,
      goal: document.getElementById("goal").value,
      hazard: document.getElementById("hazard").value,
      player: document.getElementById("player").value,
      empty: "#101625",
      wallHeight: Number(document.getElementById("wall-height").value),
      light: Number(document.getElementById("light").value),
      win: document.getElementById("win-line").value
    };
    if (graphics) level.style.graphics = graphics;
  }

  function showLook() {
    const style = look();
    ["sky", "floor", "wall", "coin", "goal", "hazard", "player"].forEach(function (name) {
      document.getElementById(name).value = style[name];
    });
    document.getElementById("wall-height").value = String(style.wallHeight);
    document.getElementById("light").value = String(style.light);
    document.getElementById("win-line").value = style.win;
    document.getElementById("cols").value = String(level.cols);
    document.getElementById("rows").value = String(level.rows);
  }

  canvas.addEventListener("click", function (event) {
    if (mode !== "edit") return;
    const rect = canvas.getBoundingClientRect();
    const x = Math.floor((event.clientX - rect.left) / rect.width * level.cols);
    const y = Math.floor((event.clientY - rect.top) / rect.height * level.rows);
    level = DreamGame.paint(level, x, y, tool);
    level.title = document.getElementById("title").value.trim() || "Untitled";
    draw();
  });

  document.querySelectorAll("[data-tool]").forEach(function (button) {
    button.addEventListener("click", function () { tool = button.dataset.tool; setStatus("Tool: " + tool); });
  });
  document.querySelectorAll("[data-preset]").forEach(function (button) {
    button.addEventListener("click", function () {
      backToDesign();
      const kept = look();
      level = DreamGame.preset(button.dataset.preset);
      level.style = kept;
      document.getElementById("title").value = level.title;
      showLook();
      draw();
      setStatus("Editing " + level.title + ". Your colors stayed.");
    });
  });
  ["sky", "floor", "wall", "coin", "goal", "hazard", "player", "wall-height", "light", "win-line"].forEach(function (id) {
    document.getElementById(id).addEventListener("input", function () {
      backToDesign();
      readLook();
      draw();
    });
  });
  document.getElementById("cols").addEventListener("change", function () {
    backToDesign();
    level = DreamGame.resize(level, Number(document.getElementById("cols").value), Number(document.getElementById("rows").value));
    showLook();
    draw();
  });
  document.getElementById("rows").addEventListener("change", function () {
    backToDesign();
    level = DreamGame.resize(level, Number(document.getElementById("cols").value), Number(document.getElementById("rows").value));
    showLook();
    draw();
  });

  document.getElementById("play").addEventListener("click", function () {
    if (mode === "play") backToDesign();
    design = JSON.parse(JSON.stringify(level));
    mode = "play";
    draw();
    view.scrollIntoView({ block: "center" });
    setStatus("Playing in 3D. Use the buttons, swipe the 3D view, or press the arrow keys. Collect everything, then step on the goal.");
  });
  document.getElementById("stop").addEventListener("click", function () {
    backToDesign();
    draw();
    setStatus("Editing. The 3D view stays in sync.");
  });
  document.getElementById("save").addEventListener("click", function () {
    backToDesign();
    level.title = document.getElementById("title").value.trim() || "Untitled";
    readLook();
    level.view = "3d";
    const file = new Blob([JSON.stringify(level)], { type: "application/json" });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(file);
    link.download = "dreamco-game.json";
    link.click();
    URL.revokeObjectURL(link.href);
  });
  // Draw from the game geometry, not a resized screenshot. Preserve the live editor canvas.
  document.getElementById("game-png-4k").addEventListener("click", function () {
    const button = this;
    button.disabled = true;
    const output = document.createElement("canvas");
    output.width = 3840;
    output.height = 2160;
    const finish = function () { output.width = output.height = 0; button.disabled = false; };
    try {
      const target = output.getContext("2d", { alpha: false });
      if (!target) throw new Error("4K image rendering is not available on this device.");
      drawBoard(target, output.width, output.height, true);
      output.toBlob(function (blob) {
        try {
          if (!blob || blob.type !== "image/png") throw new Error("4K PNG export did not complete.");
          const link = document.createElement("a");
          link.download = "gametitan-scene-3840x2160.png";
          link.href = URL.createObjectURL(blob);
          link.click();
          setTimeout(function () { URL.revokeObjectURL(link.href); }, 1000);
          setStatus("Exported the current 2D game scene at 3840 × 2160.");
        } catch (error) { setStatus(error.message); }
        finally { finish(); }
      }, "image/png");
    } catch (error) { setStatus(error.message); finish(); }
  });
  document.getElementById("load").addEventListener("change", function (event) {
    const file = event.target.files && event.target.files[0];
    if (!file) return;
    file.text().then(function (text) {
      const loaded = DreamGame.clean(JSON.parse(text));
      backToDesign();
      level = loaded;
      document.getElementById("title").value = level.title || "Untitled";
      showLook();
      draw();
      setStatus("Loaded " + level.title + ".");
    }).catch(function () { setStatus("That file is not a DreamCo game."); });
  });

  function move(dir) {
    if (mode !== "play") return false;
    const result = DreamGame.step(level, dir);
    level = result.level;
    if (result.status !== "playing") {
      const line = result.status === "won" ? look().win : "An enemy got you. Press Play to try again.";
      backToDesign();
      setStatus(line);
    }
    draw();
    return true;
  }

  // Playing uses up coins and moves enemies, so the design is kept apart and put back.
  function backToDesign() {
    if (design) level = design;
    design = null;
    mode = "edit";
  }

  DreamPad.attach(document.getElementById("pad"), view, move);

  function openShared() {
    const shared = location.hash.indexOf("#game=") === 0 && location.hash.slice(6);
    if (!shared) return false;
    level = DreamGame.clean(JSON.parse(decodeURIComponent(shared)));
    document.getElementById("title").value = level.title;
    return true;
  }

  let opened = "Editing Collect. Change any color, the wall height, the light, the room size, or the win line.";
  try {
    if (openShared()) opened = "Editing " + level.title + ". Press Play, or change anything.";
  } catch (error) {
    opened = "That game link is broken, so here is a starter room.";
  }
  showLook();
  draw();
  setStatus(opened);
  if (globalThis.DreamGameGraphicsUI) {
    DreamGameGraphicsUI.attach(function (pack) {
      backToDesign();
      const style = look();
      const palette = DreamGameGraphics.validatePalette(pack.palette);
      const graphics = DreamGameGraphics.validate(pack.graphics);
      level.style = Object.assign(style, palette, { graphics: graphics });
      showLook();
      draw();
      setStatus("Original graphics applied: sprites and tiles in 2D, colors in the 3D view.");
    });
  }
})();
