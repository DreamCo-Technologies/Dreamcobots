// Turns an invention idea into a 4D prototype: a 3D model whose parts come together over time, with a parts list,
// tools, costs to check, weight, battery time and files for a 3D printer. Sizes are in centimetres.
(function (root) {
  const cut = function (text, most) { return String(text || "").replace(/\s+/g, " ").trim().slice(0, most); };
  const round = function (n, places) { const k = Math.pow(10, places || 0); return Math.round(n * k) / k; };
  // name, words, shape, size, colour, material, price guess in dollars, kg, watts used, what it does, how it is held on
  const PARTS = {
    battery: ["Rechargeable battery pack", /\b(batter|rechargeable|cordless|portable|electric)/, "box", [9, 4, 6], "#2f8f4e", "lithium pack with built-in protection", 25, 0.4, 0, "stores the power", "strap and bracket"],
    solar: ["Solar panel", /\b(solar|sun.?power)/, "box", [30, 1, 22], "#1c3a78", "glass and silicon", 30, 0.9, 0, "charges the battery in sunlight", "4 screws"],
    board: ["Controller board", /\b(smart|app|bluetooth|wifi|automatic|program|control|sensor|detect|alert|remote|gps|ai)\b/, "box", [7, 1, 5], "#0f7a5a", "circuit board", 12, 0.03, 1, "runs the program", "4 standoffs"],
    motor: ["Gear motor", /\b(motor|moves?|spin|rotat|turns?|drives?|lift|electric|mix|stir|pull|walk)/, "tube", [4, 7, 4], "#8b94a6", "steel and copper", 14, 0.25, 12, "makes things move", "motor bracket"],
    pump: ["Water pump", /\b(water|pump|spray|irrigat|hydrat|drink|shower|rinse)/, "tube", [5, 8, 5], "#3f6fd1", "plastic and steel", 11, 0.2, 8, "pushes water", "clamp"],
    tank: ["Tank", /\b(water|tank|liquid|soap|fuel|spray|drink|coffee|bottle)/, "tube", [14, 20, 14], "#7fc4e8", "food-safe plastic", 9, 0.4, 0, "holds the liquid", "cradle"],
    screen: ["Screen", /\b(screen|display|shows?|monitor|touch|watch|dashboard|map)/, "box", [12, 8, 1], "#101826", "glass", 28, 0.12, 2, "shows information", "bezel"],
    light: ["LED light", /\b(light|lamp|led|glow|lantern|flash|night|bright)/, "ball", [4, 4, 4], "#fff2b0", "LED and lens", 4, 0.03, 5, "gives light", "socket"],
    camera: ["Camera", /\b(camera|sees?|record|video|photo|watch(es)? for|security|recogni)/, "box", [3.5, 3.5, 3], "#1d2230", "lens module", 18, 0.04, 2, "sees what is in front", "2 screws"],
    speaker: ["Speaker", /\b(speaker|sound|music|voice|talks?|alarm|beep|loud|sing)/, "tube", [6, 3, 6], "#333b4d", "paper cone and magnet", 6, 0.1, 3, "makes sound", "ring and screws"],
    microphone: ["Microphone", /\b(microphone|listen|voice|hears?|noise)/, "tube", [1.4, 3, 1.4], "#c0c6d4", "microphone capsule", 4, 0.01, 0.2, "hears sound", "clip"],
    fan: ["Fan", /\b(fan|cool|air|dry|blow|vent|breeze)/, "tube", [12, 3, 12], "#cfd8e6", "plastic", 9, 0.15, 6, "moves air", "4 screws"],
    heater: ["Heating pad with safety cut-off", /\b(heat|warm|hot|cook|melt)/, "box", [14, 0.6, 14], "#c4512d", "silicone heater", 16, 0.15, 40, "makes heat", "bonded under a guard"],
    sensor: ["Sensor", /\b(sensor|detect|measure|temperature|motion|distance|alert|smoke|moisture|smart|avoid)/, "box", [2.4, 1.6, 1.6], "#e8b93c", "sensor module", 5, 0.01, 0.3, "measures the world around it", "2 screws"],
    wheel: ["Wheel", /\b(wheels?|roll|cart|drive|car|bike|scooter|wagon|stroller|robot|vehicle|skate)/, "wheel", [12, 12, 4], "#1b1f2a", "rubber on plastic", 5, 0.25, 0, "lets it roll", "axle and locknut"],
    handle: ["Handle", /\b(handle|carry|hold|grip|push|hand.?held|portable|bag|umbrella|tool)/, "box", [14, 2.5, 3], "#d98b3a", "wood or plastic", 5, 0.12, 0, "a place to hold it", "2 bolts"],
    arm: ["Arm", /\b(arm|reach|grab|pick|lift|extend|hook|claw)/, "box", [4, 22, 4], "#b9c3d6", "aluminium tube", 12, 0.35, 0, "reaches out", "pivot bolt"],
    rotor: ["Motor and propeller", /\b(drone|fly|flies|flying|hover|propeller|helicopter)/, "rotor", [18, 1, 18], "#4a5568", "plastic blade and brushless motor", 13, 0.07, 45, "lifts it into the air", "4 screws"],
    strap: ["Strap", /\b(wear|strap|backpack|belt|vest|helmet|shoulder|harness|bag|wrist)/, "box", [4, 30, 1], "#3b4252", "nylon webbing", 4, 0.08, 0, "holds it to the body", "stitched loops"],
    button: ["Button", /\b(button|press|switch|start|control|electric)/, "tube", [2.4, 1.2, 2.4], "#e0393e", "plastic", 1.5, 0.01, 0, "turns it on and off", "panel nut"],
    magnet: ["Magnet", /\b(magnet|snap|attach|stick)/, "tube", [2, 0.6, 2], "#9aa3b5", "neodymium", 1.5, 0.02, 0, "holds parts together without tools", "glued in a pocket"],
    lock: ["Lock", /\b(lock|secure|safe|theft|key)/, "box", [4, 5, 2.5], "#c9a227", "steel", 9, 0.12, 0.5, "keeps it closed", "2 bolts"],
    shelf: ["Shelf", /\b(shelf|shelves|storage|organi[sz]|drawer|compartment|tray|cup ?holder)/, "box", [26, 1.6, 18], "#c89b66", "plywood", 7, 0.6, 0, "holds things", "corner brackets"],
    filter: ["Filter", /\b(filter|purif|clean (?:water|air)|dust|smoke)/, "tube", [8, 10, 8], "#f0f2f6", "carbon filter", 8, 0.15, 0, "cleans what passes through", "twist holder"]
  };
  // body size, legs or not, and the parts every design of this kind needs
  const BODIES = [
    ["drone", /\b(drone|fly|flies|flying|hover)/, "Frame", [16, 5, 16], "#5a6b8c", "carbon-filled plastic", 0.25, ["rotor", "battery", "board"]],
    ["wearable", /\b(wear|backpack|vest|belt|helmet|glasses|glove|shoes?|jacket|wrist|watch)/, "Shell", [24, 32, 10], "#4a6fa5", "fabric over foam", 0.5, ["strap"]],
    ["furniture", /\b(chair|table|desk|bed|shelf|furniture|crib|bench|rack)\b/, "Top", [46, 3, 30], "#c89b66", "plywood", 2.2, ["leg"]],
    ["vehicle", /\b(car|bike|scooter|cart|wagon|stroller|robot|vehicle|rover|truck|skate|wheel)/, "Chassis", [34, 10, 22], "#4f7fd6", "aluminium or 3D-printed plastic", 1.1, ["wheel"]],
    ["handheld", /\b(tool|hand.?held|wand|brush|pen|remote|umbrella|flashlight|knife|phone|toy)/, "Body", [6, 18, 5], "#5b8def", "3D-printed plastic", 0.18, []],
    ["station", /\b(street|station|kiosk|pole|sign|outdoor|garden|charger|booth|vending|mailbox)/, "Cabinet", [30, 60, 24], "#5f7f9f", "painted steel sheet", 7, []],
    ["device", /./, "Case", [26, 16, 20], "#6c86c4", "3D-printed plastic", 0.7, []]
  ];
  PARTS.leg = ["Leg", null, "box", [4, 34, 4], "#a97c4c", "wood", 4, 0.5, 0, "holds it up", "2 bolts"];
  const COLORS = { red: "#e0393e", orange: "#f3722c", yellow: "#ffd23f", green: "#2dc653", blue: "#3a86ff", purple: "#8338ec", pink: "#ff70a6", white: "#f1f4f9", black: "#20242e", gray: "#8d99ae", grey: "#8d99ae", brown: "#7f4f24", gold: "#e0b020", silver: "#c3cad6" };

  function piece(key, at, from, more) { const p = PARTS[key]; return Object.assign({ key: key, name: p[0], shape: p[2], size: p[3].slice(), at: at, from: from, color: p[4], material: p[5], price: p[6], kg: p[7], watts: p[8], job: p[9], join: p[10], qty: 1, yaw: 0 }, more); }

  /** Words into a design. */
  function design(words) {
    const raw = cut(words, 1500), text = raw.toLowerCase();
    if (text.length < 4) throw new Error("Describe your invention first.");
    const kind = BODIES.find(function (row) { return row[1].test(text); });
    const color = Object.keys(COLORS).find(function (c) { return new RegExp("\\b" + c + "\\b").test(text); });
    const scale = /\b(tiny|mini|small|pocket)\b/.test(text) ? 0.6 : /\b(huge|giant|large|big|full.?size)\b/.test(text) ? 1.8 : 1;
    const S = kind[3].map(function (n) { return n * scale; });
    const lift = { drone: 14, wearable: 4, vehicle: 9, furniture: 34, handheld: 6, station: 0, device: 0 }[kind[0]] * scale;
    const mid = lift + S[1] / 2;
    const list = [{ key: "body", name: kind[2], shape: "box", size: S.map(function (n) { return round(n, 1); }), at: [0, mid, 0], from: [0, 1, 0], color: color ? COLORS[color] : kind[4], material: kind[5], price: round(6 + S[0] * S[1] * S[2] * 0.0012, 0), kg: round(kind[6] * Math.pow(scale, 2), 2), watts: 0, job: "holds everything together", join: "", qty: 1, yaw: 0, body: true }];
    const wanted = kind[7].slice();
    Object.keys(PARTS).forEach(function (key) { if (PARTS[key][1] && PARTS[key][1].test(text) && wanted.indexOf(key) === -1 && !(key === "wheel" && ["drone", "wearable", "furniture"].indexOf(kind[0]) !== -1 && !/wheel|roll/.test(text)) && !(key === "motor" && kind[0] === "drone")) wanted.push(key); });
    const powered = wanted.some(function (k) { return PARTS[k][8] > 0; });
    if (powered) ["battery", "button"].forEach(function (k) { if (wanted.indexOf(k) === -1) wanted.push(k); });
    if (wanted.indexOf("solar") !== -1 && wanted.indexOf("battery") === -1) wanted.push("battery");
    const x = S[0] / 2, y = S[1] / 2, z = S[2] / 2;
    const slots = {
      front: [[0, 0.25], [-0.5, 0.25], [0.5, 0.25], [-0.5, -0.4], [0.5, -0.4], [0, -0.4]], top: [[0, 0], [-0.55, 0], [0.55, 0], [0, 0.55], [0, -0.55]], inside: [[-0.45, 0], [0.45, 0], [0, 0.4], [0, -0.4]], side: [[1, 0], [-1, 0]]
    };
    const next = { front: 0, top: 0, inside: 0, side: 0 };
    const spot = function (where) { const all = slots[where]; const at = all[next[where] % all.length]; next[where] += 1; return at; };
    wanted.forEach(function (key) {
      const size = PARTS[key][3].map(function (n) { return n * (["battery", "board", "motor", "sensor", "button", "microphone", "camera", "magnet"].indexOf(key) !== -1 ? Math.min(1, scale * 1.1) : scale); });
      const fit = function (most) { const k = Math.min(1, most[0] / size[0], most[1] / size[1], most[2] / size[2]); return size.map(function (n) { return round(n * k, 1); }); };
      if (key === "wheel") { const r = Math.min(size[0], S[1] * 1.4 + 4); [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(function (s) { list.push(piece(key, [s[0] * x * 0.72, r / 2, s[1] * (z + size[2] / 2 + 0.3)], [0, 0, s[1]], { size: [round(r, 1), round(r, 1), round(size[2], 1)], move: "roll" })); }); return; }
      if (key === "rotor") { [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(function (s, i) { list.push(piece(key, [s[0] * (x + size[0] * 0.42), mid + y + 1, s[1] * (z + size[2] * 0.42)], [s[0], 1, s[1]], { size: size.map(function (n) { return round(n, 1); }), move: i % 2 ? "spin" : "back" })); }); return; }
      if (key === "leg") { [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(function (s) { list.push(piece(key, [s[0] * (x - 3), lift / 2, s[1] * (z - 3)], [0, -1, 0], { size: [round(size[0], 1), round(lift, 1), round(size[2], 1)] })); }); return; }
      if (key === "strap") { [-1, 1].forEach(function (s) { list.push(piece(key, [s * x * 0.55, mid, -z - 0.6], [0, 0, -1], { size: [round(size[0], 1), round(S[1] * 0.92, 1), 1] })); }); return; }
      if (["battery", "board", "motor", "pump", "heater", "filter"].indexOf(key) !== -1) { const at = spot("inside"); const s = fit([S[0] * 0.46, S[1] * 0.7, S[2] * 0.46]); list.push(piece(key, [at[0] * (x - s[0] / 2), mid - y + s[1] / 2 + 0.6, at[1] * (z - s[2] / 2)], [0, 1, 0], { size: s, inside: true, move: key === "motor" ? "spin" : undefined })); return; }
      if (["solar", "tank", "light", "fan", "handle"].indexOf(key) !== -1) { const at = spot("top"); const s = key === "solar" ? [round(S[0] * 1.05, 1), 1, round(S[2] * 1.05, 1)] : fit([S[0] * 0.9, 60, S[2] * 0.9]); const high = list.some(function (p) { return p.key === "solar"; }) && key !== "solar" ? 1 : 0; list.push(piece(key, key === "solar" ? [0, mid + y + 0.5, 0] : [at[0] * x * 0.8, mid + y + s[1] / 2 + high, at[1] * z * 0.8], [0, 1, 0], { size: s, move: key === "fan" ? "spin" : key === "light" ? "glow" : undefined })); return; }
      if (["arm", "shelf", "lock", "magnet"].indexOf(key) !== -1) { const at = spot("side"); const s = size.map(function (n) { return round(n, 1); }); list.push(piece(key, [at[0] * (x + s[0] / 2), key === "shelf" ? mid : mid + (key === "arm" ? s[1] * 0.3 : 0), 0], [at[0], 0, 0], { size: s, move: key === "arm" ? "swing" : undefined })); return; }
      const at = spot("front"); const s = fit([S[0] * 0.8, S[1] * 0.75, 12]);
      const deep = PARTS[key][2] === "tube";
      list.push(piece(key, [at[0] * (x - s[0] / 2) * 1, mid + at[1] * (y - (deep ? s[0] : s[1]) / 2), z + (deep ? s[1] : s[2]) / 2], [0, 0, 1], { size: s, tilt: deep ? Math.PI / 2 : 0, move: key === "screen" ? "glow" : undefined }));
    });
    if (powered) list.push({ key: "wires", name: "Wires, fuse and connectors", shape: "none", size: [0, 0, 0], at: [0, 0, 0], from: [0, 0, 0], color: "#d04040", material: "copper wire", price: 6, kg: 0.05, watts: 0, job: "carry power, and cut it off if something goes wrong", join: "crimped or soldered", qty: 1, yaw: 0 });
    list.push({ key: "screws", name: "Screws, nuts and washers", shape: "none", size: [0, 0, 0], at: [0, 0, 0], from: [0, 0, 0], color: "#999999", material: "steel", price: 5, kg: 0.05, watts: 0, job: "hold the parts together", join: "", qty: 1, yaw: 0 });
    const named = raw.match(/\b(?:called|named|call it)\s+["\u201c]?([^"\u201d.,!?\n]{1,50})/i);
    const plain = cut(raw.replace(/^(?:please )?(?:make|build|create|design|invent)? ?(?:me )?(?:an?|the)? ?(?:invention|prototype|gadget|device)?\s*(?:of|for|that|which|called)?\s*(?:an?\s)?/i, "").split(/[.,;]| (?:that|which|who|to|so|with) /)[0], 60).replace(/^(.{24,44}?)\s.*$/, "$1");
    return clean({ schema: "dreamco.invention.v1", name: named ? named[1].trim() : plain ? plain[0].toUpperCase() + plain.slice(1) : "My invention", idea: raw, kind: kind[0], hours: 3, parts: list });
  }

  /** Limit every value, so a saved or shared design can never break the page. */
  function clean(raw) {
    if (!raw || raw.schema !== "dreamco.invention.v1" || !Array.isArray(raw.parts) || !raw.parts.length) throw new Error("That is not a DreamCo invention.");
    const n = function (v, low, high, normal) { const k = Number(v); return Number.isFinite(k) ? Math.max(low, Math.min(high, k)) : normal; };
    const three = function (v, low, high) { return [0, 1, 2].map(function (i) { return n(v && v[i], low, high, 0); }); };
    return { schema: raw.schema, name: cut(raw.name, 60) || "My invention", idea: cut(raw.idea, 1500), kind: cut(raw.kind, 20), hours: n(raw.hours, 0.1, 1000, 3), parts: raw.parts.slice(0, 80).map(function (p) { return { key: cut(p.key, 20), name: cut(p.name, 80) || "Part", shape: ["box", "ball", "cone", "tube", "wheel", "rotor", "none"].indexOf(p.shape) !== -1 ? p.shape : "box", size: three(p.size, 0, 1000), at: three(p.at, -2000, 2000), from: three(p.from, -1, 1), color: /^#[0-9a-fA-F]{6}$/.test(p.color) ? p.color : "#8899bb", material: cut(p.material, 80), price: n(p.price, 0, 1e6, 0), kg: n(p.kg, 0, 1e5, 0), watts: n(p.watts, 0, 1e5, 0), job: cut(p.job, 160), join: cut(p.join, 80), qty: Math.round(n(p.qty, 1, 999, 1)), yaw: n(p.yaw, -7, 7, 0), tilt: n(p.tilt, -7, 7, 0), move: ["spin", "back", "roll", "swing", "glow"].indexOf(p.move) !== -1 ? p.move : undefined, inside: p.inside === true, body: p.body === true }; }) };
  }

  const WH = 40;
  /** Totals and warnings worked out from the parts list. */
  function check(d) {
    const sum = function (key) { return d.parts.reduce(function (n, p) { return n + p[key] * p.qty; }, 0); };
    const watts = sum("watts"), cost = sum("price"), kg = sum("kg");
    const packs = d.parts.filter(function (p) { return p.key === "battery"; }).reduce(function (n, p) { return n + p.qty; }, 0);
    const rotors = d.parts.filter(function (p) { return p.key === "rotor"; }).reduce(function (n, p) { return n + p.qty; }, 0);
    const has = function (key) { return d.parts.some(function (p) { return p.key === key; }); };
    const run = watts && packs ? packs * WH * 0.8 / watts : null;
    const tips = [];
    if (watts && !packs) tips.push("It uses power, but it has no battery.");
    if (run !== null && run < 0.5) tips.push("The battery lasts under half an hour. Add a second pack or use less power.");
    if (rotors) { const lift = rotors * 0.45; tips.push(lift > kg * 2 ? "Four small rotors lift about " + round(lift, 1) + " kg. That is enough for this weight." : "Too heavy to fly well. Four small rotors lift about " + round(lift, 1) + " kg, and it should weigh less than half of that. Make it lighter."); }
    if (has("heater")) tips.push("Heat can burn people and start fires. Use a thermal cut-off, and test it outside with someone watching.");
    if (has("battery")) tips.push("Use a battery pack with built-in protection and its own matching charger.");
    if (has("pump") || has("tank")) { if (watts) tips.push("Keep electric parts above the water, in a sealed box."); }
    if (d.parts.some(function (p) { return p.move === "spin" || p.move === "back"; })) tips.push("Cover spinning parts so fingers and hair can't reach them.");
    if (has("wheel") && kg > 20) tips.push("It is heavy. Check that the wheels are rated for the weight.");
    return { cost: round(cost), kg: round(kg, 2), watts: round(watts, 1), hours: run === null ? null : round(run, 1), tips: tips };
  }

  function steps(d) {
    const order = d.parts.filter(function (p) { return p.shape !== "none"; });
    const groups = [];
    order.forEach(function (p) { const last = groups[groups.length - 1]; if (last && last.name === p.name) last.parts.push(p); else groups.push({ name: p.name, parts: [p] }); });
    // The base first, then what goes inside, then everything outside.
    return groups.sort(function (a, b) { const rank = function (g) { return g.parts[0].body ? 0 : g.parts[0].key === "leg" ? 1 : g.parts[0].inside ? 2 : 3; }; return rank(a) - rank(b); }).map(function (g) { const p = g.parts[0], n = g.parts.reduce(function (s, q) { return s + q.qty; }, 0); return { parts: g.parts, text: p.body ? "Make the " + p.name.toLowerCase() + " (" + p.size.map(function (v) { return round(v, 1); }).join(" \u00d7 ") + " cm) from " + p.material + "." : "Add " + (n > 1 ? n + " \u00d7 " : "the ") + p.name.toLowerCase() + (p.join ? " with " + p.join : "") + ". It " + p.job + "." }; });
  }

  const SECONDS = 1.6;
  const length = function (d) { return steps(d).length * SECONDS + 6; };

  /** The design at one moment. Time runs from loose parts, to built, to working. */
  function scene(d, time, options) {
    const set = Object.assign({ apart: 0, wide: 1.6, turn: 0.6, xray: true }, options);
    const all = steps(d), done = all.length * SECONDS, list = [], labels = [];
    let far = 10;
    d.parts.forEach(function (p) { if (p.shape !== "none") [0, 1, 2].forEach(function (i) { far = Math.max(far, Math.abs(p.at[i] - (i === 1 ? 20 : 0)) + p.size[i] / 2); }); });
    const k = 6 / far;
    const working = Math.max(0, time - done);
    all.forEach(function (step, i) {
      const t = Math.max(0, Math.min(1, (time - i * SECONDS) / (SECONDS * 0.8)));
      const ease = 1 - Math.pow(1 - t, 3);
      if (!t && !set.apart) return;
      const gone = Math.max((1 - ease) * 1.6, set.apart);
      step.parts.forEach(function (p, j) {
        const push = p.body ? 0 : gone * far * 0.75;
        const at = [0, 1, 2].map(function (a) { return (p.at[a] + p.from[a] * push) * k; });
        const size = p.size.map(function (v) { return Math.max(0.02, v * k); });
        const item = { s: "box", at: at, size: size, c: p.color, yaw: p.yaw, tilt: p.tilt || 0, glow: p.move === "glow" && working ? 0.9 : 0 };
        if (p.body && set.xray && d.parts.some(function (q) { return q.inside; })) item.a = 0.42;
        const spin = working * 9;
        if (p.shape === "tube" || p.shape === "ball" || p.shape === "cone") item.s = p.shape;
        if (p.move === "swing" && working) { const a = Math.sin(working * 2) * 0.5; item.tilt = a; item.at = [at[0], at[1] + (Math.cos(a) - 1) * size[1] / 2, at[2] + Math.sin(a) * size[1] / 2]; }
        if (p.shape === "wheel") { item.s = "tube"; item.size = [size[0], size[2], size[1]]; item.tilt = Math.PI / 2; list.push(item); const a = -working * 3; const out = at[2] + Math.sign(p.at[2] || 1) * size[2] * 0.5; list.push({ s: "tube", at: [at[0], at[1], out], size: [size[0] * 0.55, 0.06, size[0] * 0.55], tilt: Math.PI / 2, c: "#aeb8ca" }); [0, 1, 2, 3, 4].forEach(function (b) { const r = size[0] * 0.17, turn = a + b * Math.PI * 0.4; list.push({ s: "ball", at: [at[0] + Math.cos(turn) * r, at[1] + Math.sin(turn) * r, out], size: [size[0] * 0.09, size[0] * 0.09, 0.14], c: "#3a4356" }); }); }
        else if (p.shape === "rotor") { list.push({ s: "tube", at: [at[0], at[1] - 0.12, at[2]], size: [size[0] * 0.18, 0.35, size[0] * 0.18], c: "#2a3040" }); [0, Math.PI / 2].forEach(function (b) { list.push({ s: "box", at: [at[0], at[1] + 0.1, at[2]], size: [size[0], 0.05, size[0] * 0.09], c: p.color, yaw: b + (p.move === "back" ? -spin : spin) * 2 }); }); }
        else if (p.move === "spin" && working && p.key === "fan") { list.push(item); [0, Math.PI / 2].forEach(function (b) { list.push({ s: "box", at: [at[0], at[1] + size[1] * 0.55, at[2]], size: [size[0] * 0.85, 0.05, size[0] * 0.14], c: "#5ec8ff", yaw: b + spin * 2 }); }); }
        else list.push(item);
        if (!j && (set.apart > 0.3 || (t > 0 && t < 1) || set.labels)) labels.push({ at: [at[0], at[1] + size[1] / 2 + 0.35, at[2]], text: p.name + (step.parts.length > 1 ? " \u00d7 " + step.parts.length : ""), small: true });
      });
    });
    list.push({ s: "box", at: [0, -0.15, 0], size: [40, 0.3, 40], c: "#55627c", skin: 1 });
    const hover = d.kind === "drone" && working ? Math.min(1.6, working * 0.6) + Math.sin(working * 2) * 0.12 : 0;
    if (hover) { list.slice(0, -1).forEach(function (item) { item.at[1] += hover; }); labels.forEach(function (l) { l.at[1] += hover; }); }
    const back = 16 * Math.max(1, 1.15 / set.wide) * (1 + set.apart * 0.55);
    return { list: list, labels: labels, look: [0, 2.4 + hover * 0.5, 0], eye: [Math.sin(set.turn) * back, 6 + set.apart * 2, Math.cos(set.turn) * back], style: { sky: "#23324f", low: "#8ea6cc", floor: "#55627c", light: "#fff6e4" }, reach: 14, fog: 0.004, step: Math.min(all.length - 1, Math.floor(time / SECONDS)), working: working > 0 };
  }

  const cell = function (v) { const t = String(v); return /^[=+\-@]/.test(t) && !/^-?\d/.test(t) ? "\"'" + t.replace(/"/g, "\"\"") + "\"" : /[",\n]/.test(t) ? "\"" + t.replace(/"/g, "\"\"") + "\"" : t; };
  function csv(d) { return [["Part", "How many", "Material", "Size (cm)", "Price guess each ($)", "Weight each (kg)", "Power each (W)", "What it does", "How it is attached"]].concat(d.parts.map(function (p) { return [p.name, p.qty, p.material, p.shape === "none" ? "" : p.size.map(function (v) { return round(v, 1); }).join(" x "), p.price, p.kg, p.watts, p.job, p.join]; })).map(function (r) { return r.map(cell).join(","); }).join("\n") + "\n"; }

  function tools(d) {
    const has = function (key) { return d.parts.some(function (p) { return p.key === key; }); };
    return ["Tape measure and pencil", "Screwdrivers and small wrenches", "Drill and bits", "Safety glasses"].concat(d.parts.some(function (p) { return /3D-printed/.test(p.material); }) ? ["3D printer, or a library or makerspace that has one"] : [], d.parts.some(function (p) { return /wood|plywood/.test(p.material); }) ? ["Saw, sandpaper and wood glue"] : [], has("wires") ? ["Wire strippers, soldering iron and multimeter"] : [], has("strap") ? ["Heavy needle or sewing machine"] : []);
  }

  function report(d) {
    const c = check(d);
    return ["# " + d.name, "", d.idea, "", "## At a glance", "", "- Parts: about $" + c.cost + ". These are guesses. Check real prices before you buy.", "- Weight: about " + c.kg + " kg", c.hours !== null ? "- Battery time: about " + c.hours + " hours with everything on (" + c.watts + " watts, " + WH + " watt-hours in each pack)" : c.watts ? "- Power: " + c.watts + " watts" : "- Power: none needed", "", "## Parts", "", "| Part | How many | Material | What it does |", "|---|---|---|---|"].concat(d.parts.map(function (p) { return "| " + [p.name, p.qty, p.material, p.job].map(function (v) { return String(v).replace(/\|/g, "/"); }).join(" | ") + " |"; }), ["", "## Tools", ""], tools(d).map(function (t) { return "- " + t; }), ["", "## Build steps", ""], steps(d).map(function (s, i) { return (i + 1) + ". " + s.text; }), ["", "## Check before you build", ""], c.tips.map(function (t) { return "- " + t; }), ["- This is a first model to think with. It has not been tested for strength or safety. Ask someone with experience before you use it around people.", "- To see if someone already invented it, search Google Patents and the patent office. Talk to a patent lawyer before you show it in public if you want a patent."]).join("\n");
  }

  root.DreamInvent = { PARTS: PARTS, SECONDS: SECONDS, design: design, clean: clean, check: check, steps: steps, length: length, scene: scene, csv: csv, tools: tools, report: report, piece: piece };
})(typeof globalThis !== "undefined" ? globalThis : this);
