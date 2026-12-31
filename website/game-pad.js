// Move controls that work everywhere: arrow keys, on-screen buttons and swipes.
(function (root) {
  const KEYS = { ArrowLeft: "left", ArrowRight: "right", ArrowUp: "up", ArrowDown: "down", a: "left", d: "right", w: "up", s: "down" };
  const BUTTONS = [["up", "\u25b2", "Move up"], ["left", "\u25c0", "Move left"], ["wait", "\u25cf", "Wait"], ["right", "\u25b6", "Move right"], ["down", "\u25bc", "Move down"]];

  /** move(direction) returns true when the game used it, so typing and scrolling still work otherwise. */
  function attach(holder, screen, move) {
    holder.classList.add("game-pad");
    BUTTONS.forEach(function (item) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "game-pad-" + item[0];
      button.textContent = item[1];
      button.setAttribute("aria-label", item[2]);
      button.addEventListener("click", function () { move(item[0]); });
      holder.appendChild(button);
    });
    root.addEventListener("keydown", function (event) {
      if (/^(input|textarea|select)$/i.test(event.target.tagName || "")) return;
      if (KEYS[event.key] && move(KEYS[event.key])) event.preventDefault();
    });
    let start = null;
    screen.addEventListener("pointerdown", function (event) { start = [event.clientX, event.clientY]; });
    screen.addEventListener("pointerup", function (event) {
      if (!start) return;
      const dx = event.clientX - start[0];
      const dy = event.clientY - start[1];
      start = null;
      if (Math.max(Math.abs(dx), Math.abs(dy)) < 24) return;
      move(Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? "right" : "left") : dy > 0 ? "down" : "up");
    });
    const style = document.createElement("style");
    style.textContent = ".game-pad{display:grid;grid-template-columns:repeat(3,64px);grid-template-areas:'. up .' 'left wait right' '. down .';gap:6px;justify-content:center;margin:12px 0}" +
      ".game-pad button{min-height:56px;border-radius:14px;border:1px solid var(--border,#456);background:var(--card2,#223);color:var(--text,#fff);font-size:1.3rem;touch-action:manipulation}" +
      ".game-pad-up{grid-area:up}.game-pad-left{grid-area:left}.game-pad-wait{grid-area:wait}.game-pad-right{grid-area:right}.game-pad-down{grid-area:down}";
    document.head.appendChild(style);
  }

  root.DreamPad = { attach: attach };
})(window);
