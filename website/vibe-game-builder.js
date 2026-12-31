(function () {
  const by = function (id) { return document.getElementById(id); };
  const pen = by("screen").getContext("2d");
  const history = [];
  let level = null;
  let playing = false;

  function draw() {
    const style = DreamGame.styleOf(level);
    const size = 40;
    pen.canvas.width = level.cols * size;
    pen.canvas.height = level.rows * size;
    const round = function (x, y, scale, color) {
      pen.fillStyle = color;
      pen.beginPath();
      pen.arc((x + 0.5) * size, (y + 0.5) * size, size * scale, 0, Math.PI * 2);
      pen.fill();
    };
    level.cells.forEach(function (row, y) {
      row.forEach(function (cell, x) {
        pen.fillStyle = cell === "wall" ? style.wall : cell === "goal" ? style.goal : style.floor;
        pen.fillRect(x * size, y * size, size, size);
        if (cell === "coin") round(x, y, 0.22, style.coin);
        if (cell === "goal") { pen.strokeStyle = style.floor; pen.lineWidth = 4; pen.strokeRect((x + 0.22) * size, (y + 0.22) * size, size * 0.56, size * 0.56); }
        if (cell === "hazard") {
          pen.fillStyle = style.hazard;
          pen.beginPath();
          pen.moveTo((x + 0.5) * size, (y + 0.12) * size);
          pen.lineTo((x + 0.88) * size, (y + 0.86) * size);
          pen.lineTo((x + 0.12) * size, (y + 0.86) * size);
          pen.fill();
        }
      });
    });
    round(level.player.x, level.player.y, 0.36, style.player);
    round(level.player.x - 0.12, level.player.y - 0.06, 0.06, "#101014");
    round(level.player.x + 0.12, level.player.y - 0.06, 0.06, "#101014");
    document.querySelector(".vibe canvas").style.background = style.sky;
  }

  function progress() {
    const left = DreamGame.count(level, "coin");
    by("status").textContent = left ? left + " left to collect. Stay away from triangles." : "Now get to the square exit.";
  }

  function start() {
    const made = history[history.length - 1];
    level = JSON.parse(JSON.stringify(made.level));
    playing = true;
    by("game").hidden = false;
    by("name").textContent = level.title;
    by("undo").disabled = history.length < 2;
    by("edit").href = "game-builder.html#game=" + encodeURIComponent(JSON.stringify(made.level));
    const items = made.did.slice();
    items.push("Tested: a robot player won it in " + made.moves + " moves");
    if (made.note) items.push(made.note);
    by("did").replaceChildren.apply(by("did"), items.map(function (text) {
      const item = document.createElement("li");
      item.textContent = text;
      return item;
    }));
    draw();
    progress();
  }

  function run(words, before) {
    by("result").textContent = "";
    try {
      const made = DreamVibe.make(words, before);
      if (!made.level) { by("result").textContent = made.note; return; }
      if (!before) history.length = 0;
      history.push(made);
      start();
      by("change").value = "";
      by("name").scrollIntoView({ block: "start", behavior: "smooth" });
    } catch (error) {
      by("result").textContent = error.message;
    }
  }

  function change() { run(by("change").value, history[history.length - 1].recipe); }

  DreamPad.attach(by("pad"), by("screen"), function (direction) {
    if (!playing) return false;
    const result = DreamGame.step(level, direction);
    level = result.level;
    draw();
    if (result.status === "playing") progress();
    else {
      playing = false;
      by("status").textContent = result.status === "won" ? DreamGame.styleOf(level).win : "An enemy got you. Press Start over.";
    }
    return true;
  });
  by("build").addEventListener("click", function () { run(by("idea").value); });
  by("apply").addEventListener("click", change);
  by("change").addEventListener("keydown", function (event) { if (event.key === "Enter") change(); });
  by("again").addEventListener("click", start);
  by("undo").addEventListener("click", function () { if (history.length > 1) { history.pop(); start(); } });
  document.querySelectorAll("[data-idea]").forEach(function (button) {
    button.addEventListener("click", function () { by("idea").value = button.dataset.idea; run(button.dataset.idea); });
  });
  // Buddy can send a game idea here.
  try {
    const idea = location.hash.indexOf("#idea=") === 0 && decodeURIComponent(location.hash.slice(6)).slice(0, 2000);
    if (idea) { by("idea").value = idea; run(idea); }
  } catch (error) {
    by("result").textContent = "That link is broken. Type your game above.";
  }
})();
