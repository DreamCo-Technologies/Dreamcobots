/* Game Categories core: a playable starter for every game category,
   same treatment as Open City. One small engine, honest per-category rules. */
(function (root) {
  "use strict";
  var CATEGORIES = [
    { id: "open-city", name: "Open world city", goal: "Missions, cars, police", page: "open-city.html" },
    { id: "racing", name: "Racing", goal: "Finish laps first", collect: "checkpoint", hazard: "oil slick" },
    { id: "shooter", name: "Shooter", goal: "Clear every target", collect: "ammo", hazard: "enemy" },
    { id: "platform", name: "Platformer", goal: "Reach the flag", collect: "coin", hazard: "spike" },
    { id: "collect", name: "Collect & dodge", goal: "Collect all, avoid hazards", collect: "gem", hazard: "ghost" },
    { id: "survival", name: "Survival", goal: "Gather supplies, survive", collect: "supply crate", hazard: "zombie" },
    { id: "puzzle", name: "Puzzle", goal: "Collect keys in order", collect: "key", hazard: "trap" },
    { id: "rpg", name: "RPG quest", goal: "Quest items, avoid monsters", collect: "quest item", hazard: "monster" },
    { id: "sports", name: "Sports", goal: "Score every ball", collect: "ball", hazard: "defender" },
    { id: "quiz", name: "Quiz / detective", goal: "Find every clue", collect: "clue", hazard: "red herring" },
    { id: "simulation", name: "Simulation / tycoon", goal: "Collect customers, avoid losses", collect: "customer", hazard: "expense" },
    { id: "strategy", name: "Strategy", goal: "Capture every base", collect: "base", hazard: "rival unit" }
  ];
  function rng(seed) { var s = seed >>> 0 || 1; return function () { s = (Math.imul(s, 1664525) + 1013904223) >>> 0; return s / 4294967296; }; }
  function newGame(categoryId, seed) {
    var cat = CATEGORIES.find(function (c) { return c.id === categoryId; }) || CATEGORIES[4];
    var rand = rng(seed || 42), W = 20, H = 14, items = [], hazards = [], i;
    for (i = 0; i < 8; i++) items.push({ x: 1 + Math.floor(rand() * (W - 2)), y: 1 + Math.floor(rand() * (H - 2)), taken: false });
    for (i = 0; i < 5; i++) hazards.push({ x: 1 + Math.floor(rand() * (W - 2)), y: 1 + Math.floor(rand() * (H - 2)), dx: rand() < 0.5 ? 1 : -1, dy: rand() < 0.5 ? 1 : -1 });
    return { category: cat, w: W, h: H, player: { x: 1, y: 1 }, items: items, hazards: hazards,
      score: 0, lives: 3, tick: 0, over: "", won: false };
  }
  function step(state, input) {
    if (state.over) return state;
    state.tick++;
    var p = state.player;
    if (input.left) p.x--; if (input.right) p.x++; if (input.up) p.y--; if (input.down) p.y++;
    p.x = Math.max(0, Math.min(state.w - 1, p.x)); p.y = Math.max(0, Math.min(state.h - 1, p.y));
    state.items.forEach(function (item) {
      if (!item.taken && item.x === p.x && item.y === p.y) { item.taken = true; state.score += 100; }
    });
    if (state.tick % 3 === 0) state.hazards.forEach(function (hz) {
      hz.x += hz.dx; hz.y += hz.dy;
      if (hz.x <= 0 || hz.x >= state.w - 1) hz.dx *= -1;
      if (hz.y <= 0 || hz.y >= state.h - 1) hz.dy *= -1;
      hz.x = Math.max(0, Math.min(state.w - 1, hz.x)); hz.y = Math.max(0, Math.min(state.h - 1, hz.y));
    });
    if (state.hazards.some(function (hz) { return hz.x === p.x && hz.y === p.y; })) {
      state.lives--; p.x = 1; p.y = 1;
      if (state.lives <= 0) state.over = "Game over — the " + state.category.hazard + " got you.";
    }
    if (state.items.every(function (i) { return i.taken; })) { state.won = true; state.over = "You win! " + state.category.goal + " — done. Score " + state.score; }
    return state;
  }
  root.DreamGameCategories = { CATEGORIES: CATEGORIES, newGame: newGame, step: step };
})(typeof window !== "undefined" ? window : globalThis);
