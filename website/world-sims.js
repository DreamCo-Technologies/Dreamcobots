// Simulations you can steer. Every moment is worked out first, so time is a slider you can move both ways.
// These are simple teaching models. They show how things push on each other; they do not predict real life.
(function (root) {
  const RATE = 30;
  const TAU = Math.PI * 2;
  const range = function (id, label, min, max, value, step) { return { id: id, label: label, min: min, max: max, value: value, step: step || 1 }; };

  const LIST = {
    ecosystem: {
      label: "Foxes and rabbits", goal: "Keep both the foxes and the rabbits alive for a year.",
      params: [range("rabbits", "Rabbits at the start", 5, 200, 150), range("foxes", "Foxes at the start", 1, 60, 45), range("grass", "How fast grass grows", 1, 10, 3)],
      run: function (p) {
        const frames = [];
        let rabbits = p.rabbits, foxes = p.foxes, grass = 100, low = Infinity;
        for (let day = 0; day <= 365; day += 1) {
          frames.push({ Rabbits: Math.round(rabbits), Foxes: Math.round(foxes), Grass: Math.round(grass) });
          low = Math.min(low, rabbits, foxes);
          const food = grass / (grass + 40);
          const caught = 0.0045 * rabbits * foxes / (1 + 0.012 * rabbits);
          grass = Math.max(0, Math.min(200, grass + p.grass * 1.6 - rabbits * 0.09 * food));
          rabbits = Math.max(0, rabbits + rabbits * (0.075 * food - 0.018) - caught);
          foxes = Math.max(0, foxes + caught * 0.11 - foxes * 0.03);
          if (rabbits < 1) rabbits = 0;
          if (foxes < 1) foxes = 0;
        }
        const last = frames[frames.length - 1];
        const win = last.Rabbits >= 3 && last.Foxes >= 2;
        return { frames: frames, unit: "day", win: win, say: win ? "Balanced! Both kinds lived through the year." : last.Rabbits < 3 ? "The rabbits ran out, so the foxes will too." : "The foxes ran out." };
      }
    },
    spread: {
      label: "How an illness spreads", goal: "Keep the most people sick at one time under 15 out of 100.",
      params: [range("meet", "People each person meets a day", 1, 20, 12), range("protected", "People already protected (%)", 0, 90, 10), range("rest", "Sick people who stay home (%)", 0, 100, 20)],
      run: function (p) {
        const frames = [];
        let well = 100 - p.protected - 1, sick = 1, over = p.protected, most = 0;
        for (let day = 0; day <= 160; day += 1) {
          frames.push({ Well: Math.round(well * 10) / 10, Sick: Math.round(sick * 10) / 10, Protected: Math.round(over * 10) / 10 });
          most = Math.max(most, sick);
          const fresh = Math.min(well, well * sick / 100 * p.meet * 0.05 * (1 - p.rest / 100 * 0.85));
          const better = sick / 9;
          well -= fresh; sick += fresh - better; over += better;
        }
        return { frames: frames, unit: "day", win: most < 15, say: "At the worst point " + Math.round(most) + " out of 100 were sick at once." };
      }
    },
    orbit: {
      label: "Launch a satellite", goal: "Give it a speed and direction that keeps it going around the planet.",
      params: [range("speed", "Launch speed (km/s)", 3, 12, 5, 0.1), range("angle", "Direction (0 is sideways)", -60, 60, 20)],
      run: function (p) {
        // Earth, starting 1,600 km up. Distances are in thousands of km.
        const PULL = 398.6, PLANET = 6.37;
        const angle = p.angle * Math.PI / 180;
        let at = [7.97, 0], speed = [Math.sin(angle) * p.speed / 1000, Math.cos(angle) * p.speed / 1000], turned = 0, hit = false, away = false;
        const frames = [];
        for (let i = 0; i <= 900; i += 1) {
          frames.push({ x: at[0], y: at[1], Height: Math.round((Math.hypot(at[0], at[1]) - PLANET) * 1000) });
          for (let k = 0; k < 20 && !hit && !away; k += 1) {
            const before = Math.atan2(at[1], at[0]);
            const r = Math.hypot(at[0], at[1]);
            const pull = PULL / 1e6 / (r * r * r);
            speed = [speed[0] - at[0] * pull * 1.5, speed[1] - at[1] * pull * 1.5];
            at = [at[0] + speed[0] * 1.5, at[1] + speed[1] * 1.5];
            let turn = Math.atan2(at[1], at[0]) - before;
            if (turn > Math.PI) turn -= TAU; if (turn < -Math.PI) turn += TAU;
            turned += turn;
            const now = Math.hypot(at[0], at[1]);
            if (now < PLANET) hit = true;
            if (now > 60) away = true;
          }
        }
        const win = !hit && !away && Math.abs(turned) >= TAU;
        return { frames: frames, unit: "half minute", win: win, say: win ? "It's in orbit!" : hit ? "It fell back to the planet. Try more speed, or aim more sideways." : "It flew too far away. Try less speed." };
      }
    },
    cannon: {
      label: "Hit the target", goal: "Land the ball on the target.",
      params: [range("angle", "Angle", 5, 85, 30), range("power", "Launch speed (m/s)", 5, 60, 20), range("gravity", "Gravity (Earth is 9.8, the Moon is 1.6)", 1, 25, 9.8, 0.1)],
      run: function (p, random) {
        const target = 25 + Math.round(random() * 70);
        const angle = p.angle * Math.PI / 180;
        const vx = Math.cos(angle) * p.power, vy = Math.sin(angle) * p.power;
        const land = 2 * vy / p.gravity;
        const frames = [];
        for (let i = 0; i <= 200; i += 1) { const t = land * i / 200; frames.push({ x: vx * t, y: Math.max(0, vy * t - p.gravity * t * t / 2), Target: target, Distance: Math.round(vx * t * 10) / 10 }); }
        const off = vx * land - target;
        const win = Math.abs(off) <= 2;
        return { frames: frames, unit: "moment", win: win, say: win ? "Direct hit!" : "It landed " + Math.abs(off).toFixed(1) + " metres too " + (off < 0 ? "short." : "far.") };
      }
    },
    shop: {
      label: "Run a shop", goal: "Make at least $500 profit in 30 days.",
      params: [range("price", "Price ($)", 1, 20, 15), range("stock", "Items made each day", 5, 120, 100), range("ads", "Spent on ads each day ($)", 0, 60, 5)],
      run: function (p, random) {
        const frames = [];
        let cash = 0, sold = 0;
        for (let day = 0; day <= 30; day += 1) {
          frames.push({ Profit: Math.round(cash), Sold: sold });
          const wanted = Math.max(0, (110 - p.price * 7.5) * (0.55 + 0.45 * p.ads / (p.ads + 14)) * (0.85 + random() * 0.3));
          sold = Math.round(Math.min(p.stock, wanted));
          cash += sold * p.price - p.stock * 3 - p.ads - 60;
        }
        const last = frames[30].Profit;
        return { frames: frames, unit: "day", win: last >= 500, say: last >= 500 ? "You made $" + last + "." : last >= 0 ? "You made $" + last + ". The goal is $500." : "You lost $" + -last + "." };
      }
    },
    hustle: {
      label: "Try out a hustle", goal: "Earn back what you spent to start within 12 weeks.",
      params: [range("price", "What one customer pays ($)", 1, 1000, 30), range("cost", "What one job costs you ($)", 0, 900, 8), range("jobs", "Customers a week once people know you", 0, 100, 6), range("start", "Money spent to start ($)", 0, 5000, 300), range("ads", "Spent on ads each week ($)", 0, 300, 20)],
      run: function (p, random) {
        const frames = [];
        let cash = -p.start, sold = 0, week = null;
        for (let day = 0; day <= 84; day += 1) {
          frames.push({ Profit: Math.round(cash), Sold: sold });
          if (cash >= 0 && week === null && day) week = Math.ceil(day / 7);
          const known = Math.min(1, 0.25 + day / 60) * (0.7 + 0.3 * p.ads / (p.ads + 25));
          const today = p.jobs / 7 * known * (0.6 + random() * 0.8);
          sold = Math.floor(today) + (random() < today % 1 ? 1 : 0);
          cash += sold * (p.price - p.cost) - p.ads / 7;
        }
        const win = week !== null && frames[84].Profit >= 0;
        return { frames: frames, unit: "day", win: win, say: win ? "In this practice run you earned your money back in week " + week + " and ended at $" + frames[84].Profit + "." : "In this practice run you were still $" + Math.abs(frames[84].Profit) + " short after 12 weeks." };
      }
    },
    traffic: {
      label: "Time the traffic lights", goal: "Keep both roads under 12 waiting cars.",
      params: [range("main", "Green time for the main road (s)", 5, 90, 15), range("side", "Green time for the side road (s)", 5, 90, 40), range("cars", "Cars a minute on the main road", 10, 40, 24)],
      run: function (p, random) {
        const frames = [];
        let one = 0, two = 0, most = 0, clock = 0;
        const round = p.main + p.side + 6;
        for (let s = 0; s <= 600; s += 1) {
          const at = clock % round;
          const main = at < p.main, side = at >= p.main + 3 && at < p.main + 3 + p.side;
          frames.push({ Main: Math.round(one), Side: Math.round(two), Green: main ? 1 : side ? 2 : 0 });
          most = Math.max(most, one, two);
          one = Math.max(0, one + p.cars / 60 * (0.7 + random() * 0.6) - (main ? 0.9 : 0));
          two = Math.max(0, two + 9 / 60 * (0.7 + random() * 0.6) - (side ? 0.9 : 0));
          clock += 1;
        }
        return { frames: frames, unit: "second", win: most < 12, say: "The longest line was " + Math.round(most) + " cars." };
      }
    }
  };

  function run(name, params, seed) {
    const sim = LIST[name];
    const made = sim.run(params, root.DreamWorld.randomFrom(name + seed));
    made.rate = Math.max(8, made.frames.length / 14);
    return made;
  }

  /** Search the settings for one that reaches the goal, so no one is given an impossible task. */
  function solve(name, seed) {
    const sim = LIST[name];
    const random = root.DreamWorld.randomFrom("solve" + name + seed);
    for (let i = 0; i < 4000; i += 1) {
      const params = {};
      sim.params.forEach(function (p) { params[p.id] = Math.round((p.min + random() * (p.max - p.min)) / p.step) * p.step; });
      if (run(name, params, seed).win) return params;
    }
    return null;
  }

  root.DreamSims = { LIST: LIST, RATE: RATE, run: run, solve: solve };
})(typeof globalThis !== "undefined" ? globalThis : this);
