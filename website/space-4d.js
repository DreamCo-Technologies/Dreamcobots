// DreamCo's own 4D math. Two meanings of "4D":
// 1. space plus time: a 3D world whose whole history you can move through;
// 2. a real fourth direction in space, at right angles to the other three.
(function (root) {
  function corners(values, size) {
    let list = [[]];
    for (let i = 0; i < size; i += 1) list = list.flatMap(function (start) { return values.map(function (value) { return start.concat(value); }); });
    return list;
  }

  function apart(a, b) { return Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2], a[3] - b[3]); }

  function shape(name) {
    let points;
    if (name === "simplex") {
      const s = 1 / Math.sqrt(5);
      points = [[1, 1, 1, -s], [1, -1, -1, -s], [-1, 1, -1, -s], [-1, -1, 1, -s], [0, 0, 0, 4 * s]];
    } else if (name === "cross" || name === "24-cell") {
      points = [];
      for (let axis = 0; axis < 4; axis += 1) [2, -2].forEach(function (value) { const p = [0, 0, 0, 0]; p[axis] = value; points.push(p); });
      if (name === "24-cell") points = points.concat(corners([-1, 1], 4));
    } else if (name === "tesseract") points = corners([-1, 1], 4);
    else throw new Error("Unknown 4D shape: " + name);
    const longest = Math.max.apply(null, points.map(function (p) { return Math.hypot.apply(null, p); }));
    points = points.map(function (p) { return p.map(function (value) { return value / longest; }); });
    // In these regular shapes, the edges are exactly the closest pairs of corners.
    let near = Infinity;
    points.forEach(function (a, i) { points.slice(i + 1).forEach(function (b) { near = Math.min(near, apart(a, b)); }); });
    const edges = [];
    points.forEach(function (a, i) { points.forEach(function (b, j) { if (j > i && apart(a, b) < near * 1.001) edges.push([i, j]); }); });
    return { name: name, points: points, edges: edges };
  }

  /** Turn a 4D point in the flat plane made by two of its axes (0=x 1=y 2=z 3=w). */
  function rotate(point, first, second, angle) {
    const next = point.slice();
    next[first] = point[first] * Math.cos(angle) - point[second] * Math.sin(angle);
    next[second] = point[first] * Math.sin(angle) + point[second] * Math.cos(angle);
    return next;
  }

  /** 4D to 3D the way 3D becomes a photo: things further away along w look smaller. */
  function flatten(point, distance) {
    const scale = distance / (distance - point[3]);
    return [point[0] * scale, point[1] * scale, point[2] * scale];
  }

  const RADIUS = 0.35;
  const HALF = 3;
  const RATE = 240;
  const FRAMES = 60;

  /** Balls in a 6 m box. Every moment is worked out first, so time can be moved like any other direction. */
  function simulate(options) {
    const set = Object.assign({ balls: 6, gravity: 9.81, bounce: 0.8, seconds: 12, start: null }, options);
    let seed = 7;
    const random = function () { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
    const balls = set.start ? set.start.map(function (ball) { return { at: ball.at.slice(), speed: ball.speed.slice() }; }) : [];
    for (let tries = 0; !set.start && balls.length < set.balls && tries < 5000; tries += 1) {
      const at = [(random() * 2 - 1) * 2.4, 2 + random() * 3.4, (random() * 2 - 1) * 2.4];
      if (balls.every(function (ball) { return Math.hypot(ball.at[0] - at[0], ball.at[1] - at[1], ball.at[2] - at[2]) > RADIUS * 2.2; })) {
        balls.push({ at: at, speed: [(random() * 2 - 1) * 3, (random() * 2 - 1) * 2, (random() * 2 - 1) * 3] });
      }
    }
    const frames = [];
    const dt = 1 / RATE;
    for (let tick = 0; tick <= set.seconds * RATE; tick += 1) {
      if (tick % (RATE / FRAMES) === 0) frames.push(balls.map(function (ball) { return ball.at.slice(); }));
      balls.forEach(function (ball) {
        ball.at[1] += ball.speed[1] * dt - set.gravity * dt * dt / 2;
        ball.speed[1] -= set.gravity * dt;
        ball.at[0] += ball.speed[0] * dt;
        ball.at[2] += ball.speed[2] * dt;
        [0, 1, 2].forEach(function (axis) {
          const low = axis === 1 ? RADIUS : RADIUS - HALF;
          const high = axis === 1 ? HALF * 2 - RADIUS : HALF - RADIUS;
          if (ball.at[axis] < low) { ball.at[axis] = low; ball.speed[axis] = Math.abs(ball.speed[axis]) * set.bounce; }
          if (ball.at[axis] > high) { ball.at[axis] = high; ball.speed[axis] = -Math.abs(ball.speed[axis]) * set.bounce; }
        });
      });
      for (let i = 0; i < balls.length; i += 1) {
        for (let j = i + 1; j < balls.length; j += 1) {
          const line = [0, 1, 2].map(function (k) { return balls[j].at[k] - balls[i].at[k]; });
          const gap = Math.hypot(line[0], line[1], line[2]);
          if (!gap || gap >= RADIUS * 2) continue;
          const unit = line.map(function (value) { return value / gap; });
          const push = (RADIUS * 2 - gap) / 2;
          const closing = unit.reduce(function (sum, value, k) { return sum + (balls[i].speed[k] - balls[j].speed[k]) * value; }, 0);
          unit.forEach(function (value, k) {
            balls[i].at[k] -= value * push;
            balls[j].at[k] += value * push;
            if (closing > 0) {
              const change = closing * (1 + set.bounce) / 2 * value;
              balls[i].speed[k] -= change;
              balls[j].speed[k] += change;
            }
          });
        }
      }
    }
    return { frames: frames, rate: FRAMES, radius: RADIUS, half: HALF, last: balls };
  }

  root.DreamSpace4D = { shape: shape, rotate: rotate, flatten: flatten, simulate: simulate };
})(typeof globalThis !== "undefined" ? globalThis : this);
