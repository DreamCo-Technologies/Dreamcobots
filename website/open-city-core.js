/* Open City core: GTA-style (original) top-down city game logic.
   Walk, drive, enter/exit cars, police wanted stars, money, missions.
   Pure logic, no DOM, so tests can prove the systems work. */
(function (root) {
  "use strict";
  var BLOCK = 6, ROAD = 2, BLOCKS = 5; /* city units */
  var SIZE = BLOCKS * (BLOCK + ROAD) + ROAD;
  function isRoad(x, y) {
    var mx = ((Math.floor(x) % (BLOCK + ROAD)) + BLOCK + ROAD) % (BLOCK + ROAD);
    var my = ((Math.floor(y) % (BLOCK + ROAD)) + BLOCK + ROAD) % (BLOCK + ROAD);
    return mx < ROAD || my < ROAD || x < ROAD || y < ROAD || x >= SIZE - ROAD || y >= SIZE - ROAD;
  }
  function blocked(x, y) { return x < 0.4 || y < 0.4 || x > SIZE - 0.4 || y > SIZE - 0.4 || !isRoad(x, y); }
  function rng(seed) { var s = seed >>> 0 || 1; return function () { s = (Math.imul(s, 1664525) + 1013904223) >>> 0; return s / 4294967296; }; }
  function roadPoint(rand) {
    for (var i = 0; i < 200; i++) { var x = 1 + rand() * (SIZE - 2), y = 1 + rand() * (SIZE - 2); if (isRoad(x, y)) return { x: x, y: y }; }
    return { x: 1, y: 1 };
  }
  function newGame(seed) {
    var rand = rng(seed || 12345);
    var cars = [], peds = [], i, p;
    for (i = 0; i < 14; i++) { p = roadPoint(rand); cars.push({ x: p.x, y: p.y, angle: Math.floor(rand() * 4) * Math.PI / 2, speed: 0, parked: i < 6, color: ["#e74c3c", "#3498db", "#f1c40f", "#9b59b6", "#ecf0f1"][i % 5] }); }
    for (i = 0; i < 16; i++) { p = roadPoint(rand); peds.push({ x: p.x, y: p.y, angle: rand() * Math.PI * 2, speed: 0.8 }); }
    var mission = roadPoint(rand);
    return { size: SIZE, player: { x: 1.5, y: 1.5, angle: 0, inCar: -1, health: 100 },
      cars: cars, peds: peds, police: [], wanted: 0, money: 50, busted: 0, over: "",
      mission: { x: mission.x, y: mission.y, reward: 100, done: 0, text: "Drive or walk to the gold marker" },
      time: 0, randState: seed || 12345 };
  }
  function move(state, input, dt) {
    if (state.over) return state;
    state.time += dt;
    var p = state.player, turn = (input.left ? -1 : 0) + (input.right ? 1 : 0);
    var drive = (input.up ? 1 : 0) - (input.down ? 1 : 0);
    if (p.inCar >= 0) {
      var car = state.cars[p.inCar];
      car.angle += turn * 2.4 * dt * (car.speed < 0 ? -1 : 1);
      car.speed += drive * 14 * dt; car.speed *= Math.pow(0.35, dt);
      car.speed = Math.max(-6, Math.min(16, car.speed));
      var nx = car.x + Math.cos(car.angle) * car.speed * dt;
      var ny = car.y + Math.sin(car.angle) * car.speed * dt;
      if (!blocked(nx, ny)) { car.x = nx; car.y = ny; }
      else { if (Math.abs(car.speed) > 7) addWanted(state, 1, "reckless crash"); car.speed = 0; }
      p.x = car.x; p.y = car.y; p.angle = car.angle;
      state.cars.forEach(function (other, i) {
        if (i !== p.inCar && Math.hypot(other.x - car.x, other.y - car.y) < 1.1 && Math.abs(car.speed) > 5) {
          addWanted(state, 1, "hit a car"); car.speed *= 0.4;
        }
      });
    } else {
      if (drive || turn) {
        p.angle = Math.atan2(drive ? drive : 0, turn ? turn : 0.0001) + (drive < 0 ? Math.PI : 0);
        if (turn && !drive) p.angle = turn > 0 ? 0 : Math.PI;
        if (drive && !turn) p.angle = drive > 0 ? -Math.PI / 2 : Math.PI / 2;
        if (drive && turn) p.angle = Math.atan2(drive > 0 ? -1 : 1, turn);
        var speed = input.run ? 7 : 4.2;
        var wx = p.x + Math.cos(p.angle) * speed * dt, wy = p.y + Math.sin(p.angle) * speed * dt;
        if (!blocked(wx, p.y)) p.x = wx;
        if (!blocked(p.x, wy)) p.y = wy;
      }
    }
    /* traffic + pedestrians wander roads */
    state.cars.forEach(function (c, i) {
      if (c.parked || i === p.inCar) return;
      c.speed = 5;
      var tx = c.x + Math.cos(c.angle) * c.speed * dt, ty = c.y + Math.sin(c.angle) * c.speed * dt;
      if (blocked(tx, ty)) c.angle += Math.PI / 2; else { c.x = tx; c.y = ty; }
    });
    state.peds.forEach(function (ped) {
      var tx = ped.x + Math.cos(ped.angle) * ped.speed * dt, ty = ped.y + Math.sin(ped.angle) * ped.speed * dt;
      if (blocked(tx, ty)) ped.angle += 1.7; else { ped.x = tx; ped.y = ty; }
      if (p.inCar >= 0 && Math.abs(state.cars[p.inCar].speed) > 4 && Math.hypot(ped.x - p.x, ped.y - p.y) < 0.8) addWanted(state, 2, "hit a pedestrian");
    });
    /* police chase */
    var wantedCops = state.wanted <= 0 ? 0 : Math.min(6, Math.ceil(state.wanted) + 1);
    while (state.police.length < wantedCops) { var sp = roadPoint(rng(state.time * 1000 + state.police.length * 77 + 9)); state.police.push({ x: sp.x, y: sp.y, angle: 0, speed: 0 }); }
    if (state.police.length > wantedCops) state.police.length = wantedCops;
    var nearest = 999;
    state.police.forEach(function (cop) {
      var dx = p.x - cop.x, dy = p.y - cop.y, dist = Math.hypot(dx, dy);
      nearest = Math.min(nearest, dist);
      cop.angle = Math.atan2(dy, dx); cop.speed = 9 + state.wanted;
      var tx = cop.x + Math.cos(cop.angle) * cop.speed * dt, ty = cop.y + Math.sin(cop.angle) * cop.speed * dt;
      if (!blocked(tx, cop.y)) cop.x = tx;
      if (!blocked(cop.x, ty)) cop.y = ty;
    });
    if (state.wanted > 0 && nearest < 1.2 && (p.inCar < 0 || Math.abs(state.cars[p.inCar].speed) < 2)) {
      state.busted += dt * 34;
      if (state.busted >= 100) { state.over = "Busted! The police caught you."; state.money = Math.max(0, state.money - 50); }
    } else state.busted = Math.max(0, state.busted - dt * 18);
    if (state.wanted > 0 && nearest > 18) { state.wanted = Math.max(0, state.wanted - dt * 0.08); if (state.wanted < 0.05) { state.wanted = 0; state.police = []; } }
    /* mission */
    if (Math.hypot(p.x - state.mission.x, p.y - state.mission.y) < 1.4) {
      state.money += state.mission.reward; state.mission.done += 1;
      var next = roadPoint(rng(state.mission.done * 999 + 31));
      state.mission.x = next.x; state.mission.y = next.y; state.mission.reward += 25;
      state.mission.text = "Delivered! Next marker pays $" + state.mission.reward;
    }
    return state;
  }
  function addWanted(state, stars, why) {
    if (state.time - (state.lastCrimeAt || -9) < 2.5) return;
    state.lastCrimeAt = state.time; state.lastCrime = why;
    state.wanted = Math.min(5, Math.floor(state.wanted) + stars);
  }
  function toggleCar(state) {
    var p = state.player;
    if (p.inCar >= 0) {
      var car = state.cars[p.inCar]; car.speed = 0; car.parked = true;
      p.inCar = -1; p.x = car.x + 0.9; p.y = car.y;
      if (blocked(p.x, p.y)) { p.x = car.x; p.y = car.y + 0.9; }
      return "You got out of the car.";
    }
    var best = -1, bestDist = 1.8;
    state.cars.forEach(function (c, i) { var d = Math.hypot(c.x - p.x, c.y - p.y); if (d < bestDist) { bestDist = d; best = i; } });
    if (best < 0) return "No car close enough. Walk up to a car first.";
    p.inCar = best; state.cars[best].parked = false;
    var chosen = state.cars[best];
    if (blocked(chosen.x + Math.cos(chosen.angle) * 2, chosen.y + Math.sin(chosen.angle) * 2)) {
      chosen.angle = !blocked(chosen.x + 2, chosen.y) ? 0 : !blocked(chosen.x - 2, chosen.y) ? Math.PI :
        !blocked(chosen.x, chosen.y + 2) ? Math.PI / 2 : -Math.PI / 2;
    }
    if (!state.cars[best].owned) addWanted(state, 1, "took a car");
    return "You got in. Drive with arrows/WASD, E to get out.";
  }
  root.DreamCity = { newGame: newGame, move: move, toggleCar: toggleCar, isRoad: isRoad, blocked: blocked, SIZE: SIZE };
})(typeof window !== "undefined" ? window : globalThis);
