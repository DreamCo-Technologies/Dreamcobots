// Vibe coding for games: plain words in, a playable level out. It runs in the browser with no AI model.
// Every game is playtested by a small robot player before you get it.
(function (root) {
  const Game = root.DreamGame;
  const NUMBERS = { no: 0, zero: 0, a: 1, an: 1, one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10, eleven: 11, twelve: 12, dozen: 12, fifteen: 15, twenty: 20 };
  const COUNT = "(\\d+|" + Object.keys(NUMBERS).join("|") + ")";
  const COINS = "(?:coins?|stars?|gems?|diamonds?|crystals?|keys?|treasures?|apples?|houses?|candies|candy|pizzas?|hearts?|fish|points?|prizes?)";
  const HAZARDS = "(?:enemies|enemy|monsters?|ghosts?|zombies?|robots?|aliens?|dragons?|sharks?|spiders?|bad guys?|hazards?|traps?|fireballs?)";
  const THEMES = [
    [/\b(space|star|galaxy|alien|moon|rocket)/, "space", { sky: "#05030f", floor: "#1d1836", wall: "#5b4b9a", coin: "#ffe066", hazard: "#ff4d6d", goal: "#4dffd2", player: "#9ad1ff" }],
    [/\b(ocean|sea|underwater|shark|fish|beach)/, "ocean", { sky: "#0b4f6c", floor: "#d9c79a", wall: "#1b7f8c", coin: "#ffd166", hazard: "#7a2e4d", goal: "#80ffdb", player: "#ff9f6e" }],
    [/\b(forest|jungle|tree|garden|farm)/, "forest", { sky: "#9bd1f0", floor: "#4f8a46", wall: "#5a3d28", coin: "#ff595e", hazard: "#6a1b4d", goal: "#ffe66d", player: "#1d3557" }],
    [/\b(desert|sand|egypt|pyramid)/, "desert", { sky: "#f6b26b", floor: "#e3c17a", wall: "#a9743a", coin: "#2a9d8f", hazard: "#9b2226", goal: "#3a0ca3", player: "#264653" }],
    [/\b(ice|snow|winter|frozen)/, "ice", { sky: "#cfe8ff", floor: "#eef7ff", wall: "#7fb2e5", coin: "#f4a261", hazard: "#5a189a", goal: "#2dc653", player: "#d62828" }],
    [/\b(lava|volcano|fire|hell)/, "lava", { sky: "#1b0a07", floor: "#3b2320", wall: "#6d3b2e", coin: "#ffd60a", hazard: "#ff4800", goal: "#70e000", player: "#e0e1dd" }],
    [/\b(candy|sweet|cake)/, "candy", { sky: "#ffd6ec", floor: "#fff1b8", wall: "#ff8fab", coin: "#7b2cbf", hazard: "#3d2645", goal: "#06d6a0", player: "#118ab2" }],
    [/\b(city|town|street|house)/, "city", { sky: "#8fb8de", floor: "#6c757d", wall: "#343a40", coin: "#ffd23f", hazard: "#d00000", goal: "#38b000", player: "#f8f9fa" }],
    [/\b(night|dark|spooky|haunted|ghost|horror)/, "spooky", { sky: "#0a0a14", floor: "#1f1f2e", wall: "#3a3a55", coin: "#f9c74f", hazard: "#9ef01a", goal: "#f3722c", player: "#e5e5e5" }]
  ];
  const COLORS = { red: "#e63946", orange: "#f3722c", yellow: "#ffd23f", green: "#2dc653", blue: "#3a86ff", purple: "#8338ec", pink: "#ff70a6", white: "#f8f9fa", black: "#101014", gray: "#8d99ae", grey: "#8d99ae", brown: "#7f4f24", gold: "#ffbf00", teal: "#2a9d8f" };
  const PARTS = { sky: "sky", background: "sky", floor: "floor", ground: "floor", wall: "wall", walls: "wall", coin: "coin", coins: "coin", player: "player", hero: "player", character: "player", goal: "goal", exit: "goal", enemies: "hazard", enemy: "hazard", monsters: "hazard", ghosts: "hazard", hazards: "hazard" };

  function randomFrom(text) {
    let seed = 2166136261;
    for (const letter of text) seed = Math.imul(seed ^ letter.charCodeAt(0), 16777619) >>> 0;
    return function () {
      seed = (seed + 0x6d2b79f5) >>> 0;
      let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function amount(text, noun, limit) {
    const match = text.match(new RegExp("\\b(" + "add |remove )?" + COUNT + "(?: more| extra)? (?:[a-z]+ )?" + noun + "\\b"));
    if (!match) return null;
    const value = Math.min(limit, /^\d+$/.test(match[2]) ? Number(match[2]) : NUMBERS[match[2]]);
    const more = /^add/.test(match[1] || "") || / (more|extra) /.test(match[0]);
    return { value: value, change: /^remove/.test(match[1] || "") ? -1 : more ? 1 : 0 };
  }

  function read(words, before) {
    const raw = String(words).slice(0, 2000);
    const text = raw.toLowerCase();
    const recipe = Object.assign({ cols: 16, rows: 10, coins: 4, hazards: 1, maze: false, theme: null, style: {}, title: "My game", win: "You won!", seed: raw }, before || {});
    recipe.style = Object.assign({}, recipe.style);
    const did = [];
    const size = text.match(/\b(\d+)\s*(?:x|by)\s*(\d+)\b/);
    if (size) { recipe.cols = Number(size[1]); recipe.rows = Number(size[2]); }
    else if (/\b(huge|giant|massive)\b/.test(text)) { recipe.cols = 24; recipe.rows = 16; }
    else if (/\bbigger\b/.test(text)) { recipe.cols += 4; recipe.rows += 3; }
    else if (/\bsmaller\b/.test(text)) { recipe.cols -= 4; recipe.rows -= 3; }
    else if (/\b(big|large)\b/.test(text)) { recipe.cols = 20; recipe.rows = 13; }
    else if (/\b(small|tiny|little)\b/.test(text)) { recipe.cols = 10; recipe.rows = 8; }
    recipe.cols = Math.max(8, Math.min(24, recipe.cols));
    recipe.rows = Math.max(6, Math.min(16, recipe.rows));
    if (!before || before.cols !== recipe.cols || before.rows !== recipe.rows) did.push("Room: " + recipe.cols + " by " + recipe.rows);
    for (const theme of before && !/\b(theme|world|make it|turn it|set in|in a|in the|in space)\b/.test(text) ? [] : THEMES) {
      if (theme[0].test(text)) { recipe.theme = theme[1]; recipe.style = Object.assign({}, theme[2]); did.push("Look: " + theme[1]); break; }
    }
    for (const part of [["coins", COINS, 20, "Things to collect"], ["hazards", HAZARDS, 8, "Enemies"]]) {
      const found = amount(text, part[1], part[2]);
      if (found) recipe[part[0]] = Math.max(0, Math.min(part[2], found.change ? recipe[part[0]] + found.change * found.value : found.value));
      else if (new RegExp("\\b(?:remove|without|no more)(?: the| any| all)* " + part[1] + "\\b").test(text)) recipe[part[0]] = 0;
      else if (part[0] === "hazards" && /\bharder\b/.test(text)) recipe.hazards = Math.min(8, recipe.hazards + 2);
      else if (part[0] === "hazards" && /\beasier\b/.test(text)) recipe.hazards = Math.max(0, recipe.hazards - 2);
      else if (part[0] === "hazards" && !before && /\b(hard|difficult)\b/.test(text)) recipe.hazards = 4;
      else if (part[0] === "hazards" && !before && /\b(easy|simple|kids?|toddlers?)\b/.test(text)) recipe.hazards = 0;
      else if (before) continue;
      did.push(part[3] + ": " + recipe[part[0]]);
    }
    if (/\b(?:no|remove the|without a) maze\b/.test(text)) { recipe.maze = false; did.push("Maze: off"); }
    else if (/\b(maze|labyrinth|dungeon|castle)\b/.test(text)) { recipe.maze = true; did.push("Maze: on"); }
    for (const match of text.matchAll(new RegExp("\\b(" + Object.keys(PARTS).join("|") + ")(?: (?:to|be|is|are|color|in))* (" + Object.keys(COLORS).join("|") + ")\\b", "g"))) {
      recipe.style[PARTS[match[1]]] = COLORS[match[2]]; did.push(match[1] + ": " + match[2]);
    }
    for (const match of text.matchAll(new RegExp("\\b(" + Object.keys(COLORS).join("|") + ") (" + Object.keys(PARTS).join("|") + ")\\b", "g"))) {
      recipe.style[PARTS[match[2]]] = COLORS[match[1]]; did.push(match[2] + ": " + match[1]);
    }
    const name = raw.match(/\b(?:called|named|titled?|call it|name it)\s+["“]?([^"”.,!?\n]{1,40})/i);
    if (name) { recipe.title = name[1].trim(); did.push("Title: " + recipe.title); }
    else if (!before && recipe.theme) recipe.title = recipe.theme[0].toUpperCase() + recipe.theme.slice(1) + " game";
    const win = raw.match(/\b(?:win (?:message|line)|when (?:you|i|they) win,? (?:say|show))\s*(?:is|to|:)?\s*["“]?([^"”\n]{1,80})/i);
    if (win) { recipe.win = win[1].trim(); did.push("Win message: " + recipe.win); }
    return { recipe: recipe, did: did };
  }

  function lay(recipe, random) {
    const level = Game.blank(recipe.cols, recipe.rows);
    const cols = level.cols;
    const rows = level.rows;
    for (let y = 0; y < rows; y += 1) for (let x = 0; x < cols; x += 1) if (!x || !y || x === cols - 1 || y === rows - 1 || recipe.maze) level.cells[y][x] = "wall";
    if (recipe.maze) {
      const stack = [[1, 1]];
      level.cells[1][1] = "empty";
      while (stack.length) {
        const here = stack[stack.length - 1];
        const next = [[2, 0], [-2, 0], [0, 2], [0, -2]].map(function (d) { return [here[0] + d[0], here[1] + d[1], here[0] + d[0] / 2, here[1] + d[1] / 2]; })
          .filter(function (p) { return p[0] > 0 && p[1] > 0 && p[0] < cols - 1 && p[1] < rows - 1 && level.cells[p[1]][p[0]] === "wall"; });
        if (!next.length) { stack.pop(); continue; }
        const pick = next[Math.floor(random() * next.length)];
        level.cells[pick[3]][pick[2]] = "empty";
        level.cells[pick[1]][pick[0]] = "empty";
        stack.push(pick);
      }
      // A few extra openings give the player ways around enemies.
      for (let tries = 0; tries < cols * rows / 8; tries += 1) {
        const x = 1 + Math.floor(random() * (cols - 2));
        const y = 1 + Math.floor(random() * (rows - 2));
        if ((x + y) % 2) level.cells[y][x] = "empty";
      }
    }
    const reach = paths(level, level.player).seen;
    const open = Object.keys(reach).filter(function (key) { return reach[key] > 3; });
    for (let i = open.length - 1; i > 0; i -= 1) { const j = Math.floor(random() * (i + 1)); const swap = open[i]; open[i] = open[j]; open[j] = swap; }
    const far = open.slice().sort(function (a, b) { return reach[b] - reach[a]; })[0];
    function put(key, kind) { const at = key.split(",").map(Number); level.cells[at[1]][at[0]] = kind; }
    const rest = open.filter(function (key) { return key !== far; });
    put(far, "goal");
    rest.splice(0, recipe.coins).forEach(function (key) { put(key, "coin"); });
    rest.splice(0, recipe.hazards).forEach(function (key) { put(key, "hazard"); });
    level.patrol = true;
    level.title = recipe.title;
    level.style = Object.assign({}, recipe.style, { win: recipe.win });
    return level;
  }

  function paths(level, start, avoid) {
    const seen = {};
    const from = {};
    const queue = [[start.x, start.y]];
    seen[start.x + "," + start.y] = 0;
    while (queue.length) {
      const here = queue.shift();
      const key = here.join(",");
      [["left", -1, 0], ["right", 1, 0], ["up", 0, -1], ["down", 0, 1]].forEach(function (move) {
        const x = here[0] + move[1];
        const y = here[1] + move[2];
        const id = x + "," + y;
        if (!level.cells[y] || level.cells[y][x] === undefined || id in seen || level.cells[y][x] === "wall" || (avoid && avoid[id])) return;
        seen[id] = seen[key] + 1;
        from[id] = { key: key, move: move[0] };
        queue.push([x, y]);
      });
    }
    return { seen: seen, from: from };
  }

  /** A robot player tries to win. Returns its moves, or null when it cannot. */
  function playtest(level) {
    let now = level;
    const moves = [];
    let left = Game.count(now, "coin");
    let since = 0;
    for (let turn = 0; turn < 2500; turn += 1) {
      const danger = {};
      now.cells.forEach(function (row, y) { row.forEach(function (cell, x) { if (cell === "hazard") for (let d = -1; d <= 1; d += 1) danger[(x + d) + "," + y] = true; }); });
      const want = Game.count(now, "coin") ? "coin" : "goal";
      let choice = null;
      [danger, null].forEach(function (avoid) {
        if (choice) return;
        const map = paths(now, now.player, avoid);
        const spots = Object.keys(map.seen).filter(function (key) { const at = key.split(","); return now.cells[at[1]][at[0]] === want && map.seen[key]; }).sort(function (a, b) { return map.seen[a] - map.seen[b]; });
        if (!spots.length) return;
        let key = spots[0];
        while (map.from[key].key !== now.player.x + "," + now.player.y) key = map.from[key].key;
        choice = map.from[key].move;
      });
      const options = [choice, "wait", "left", "right", "up", "down"].filter(Boolean).map(function (move) { return { move: move, result: Game.step(now, move) }; });
      const best = options.find(function (option) { return option.result.status === "won"; }) || options.find(function (option) { return option.result.status !== "lost"; });
      if (!best) return null;
      moves.push(best.move);
      if (best.result.status === "won") return moves;
      now = best.result.level;
      // Give up when enemies keep the robot from getting anything done.
      since += 1;
      if (Game.count(now, "coin") !== left) { left = Game.count(now, "coin"); since = 0; }
      if (since > 160) return null;
    }
    return null;
  }

  /** Words (and the last recipe, when changing a game) -> a game that has been won once. */
  function make(words, before) {
    if (!String(words).trim()) throw new Error("Describe a game first.");
    const plan = read(words, before);
    if (before && !plan.did.length) return { level: null, recipe: before, did: [], note: "I didn't understand that change. Try a color, a number of coins or enemies, a size, a maze, a look or a title." };
    let recipe = plan.recipe;
    for (let attempt = 0; attempt < 130; attempt += 1) {
      if (attempt && attempt % 10 === 0 && recipe.hazards) recipe = Object.assign({}, recipe, { hazards: recipe.hazards - 1 });
      const level = lay(recipe, randomFrom(recipe.seed + "#" + attempt));
      const moves = playtest(level);
      if (!moves) continue;
      const fewer = recipe.hazards < plan.recipe.hazards;
      const coins = Game.count(level, "coin");
      const notes = [];
      if (fewer) notes.push("I used " + recipe.hazards + " enemies so the game can be won.");
      if (coins < recipe.coins) notes.push("Only " + coins + " things to collect fit in this room.");
      return { level: level, recipe: recipe, did: plan.did, moves: moves.length, note: notes.join(" ") };
    }
    throw new Error("I couldn't make a winnable game from that. Try fewer enemies or a bigger room.");
  }

  /** Is this a request for the kind of game made here? Buddy asks before answering. */
  function wants(words) {
    const text = String(words).toLowerCase().trim();
    if (!/^(?:(?:hey |hi )?buddy[ ,]+|please |(?:can|could|will) you |i want you to )*(?:make|build|create|generate|code|vibe ?code)\b.*\bgame\b/.test(text)) return false;
    if (/\b(unity|unreal|godot|roblox|bevy|multiplayer|online|chess|cards?|racing|shooter|quiz|puzzle|app store)\b/.test(text)) return false;
    return /^\D{0,40}\bgame\W*$/.test(text) || /\bmaze\b/.test(text) || THEMES.some(function (theme) { return theme[0].test(text); }) || Boolean(amount(text, COINS, 20) || amount(text, HAZARDS, 8));
  }

  root.DreamVibe = { wants: wants, make: make, read: read, playtest: playtest };
})(typeof globalThis !== "undefined" ? globalThis : this);
