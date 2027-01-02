// DreamCo's own 3D renderer. It draws lit, shadowed 3D with the graphics chip, up to a true 3840 by 2160 picture.
(function (root) {
  const SIZES = { "4k": [3840, 2160], "1440p": [2560, 1440], "1080p": [1920, 1080], "720p": [1280, 720] };
  const TAU = Math.PI * 2;
  const SHAPES = ["box", "ball", "cone", "tube"];
  const LAYERS = ["#5ec8ff", "#ffb347", "#c38bff", "#7dff9a"];

  const rgb = function (hex) { return [1, 3, 5].map(function (i) { return Math.pow(parseInt(hex.slice(i, i + 2), 16) / 255, 2.2); }); };
  const sub = function (a, b) { return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]; };
  const cross = function (a, b) { return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]; };
  const dot = function (a, b) { return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]; };
  const unit = function (a) { const n = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / n, a[1] / n, a[2] / n]; };
  function times(a, b) { const out = new Float32Array(16); for (let c = 0; c < 4; c += 1) for (let r = 0; r < 4; r += 1) for (let k = 0; k < 4; k += 1) out[c * 4 + r] += a[k * 4 + r] * b[c * 4 + k]; return out; }
  function lookAt(eye, aim) { const z = unit(sub(eye, aim)); const x = unit(cross(Math.abs(z[1]) > 0.999 ? [0, 0, -1] : [0, 1, 0], z)); const y = cross(z, x); return new Float32Array([x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0, -dot(x, eye), -dot(y, eye), -dot(z, eye), 1]); }
  function lens(angle, wide, near, far) { const f = 1 / Math.tan(angle / 2); return new Float32Array([f / wide, 0, 0, 0, 0, f, 0, 0, 0, 0, (far + near) / (near - far), -1, 0, 0, 2 * far * near / (near - far), 0]); }
  function flat(half, near, far) { return new Float32Array([1 / half, 0, 0, 0, 0, 1 / half, 0, 0, 0, 0, -2 / (far - near), 0, 0, 0, -(far + near) / (far - near), 1]); }

  /** Triangles for each shape: x, y, z and the direction the surface faces. Every shape fits a 1 by 1 by 1 box. */
  function mesh(kind) {
    const out = [];
    const tri = function (list) { list.forEach(function (v) { out.push(v[0], v[1], v[2], v[3], v[4], v[5]); }); };
    if (kind === "box") {
      [[0, 1], [0, -1], [1, 1], [1, -1], [2, 1], [2, -1]].forEach(function (face) {
        const n = [0, 0, 0]; n[face[0]] = face[1];
        const a = (face[0] + 1) % 3, b = (face[0] + 2) % 3;
        const at = function (u, v) { const p = n.map(function (k) { return k / 2; }); p[a] = u * face[1] / 2; p[b] = v / 2; return p.concat(n); };
        tri([at(-1, -1), at(1, -1), at(1, 1), at(-1, -1), at(1, 1), at(-1, 1)]);
      });
    } else if (kind === "ball") {
      const at = function (i, j) { const a = i / 24 * TAU, b = j / 14 * Math.PI; const n = [Math.sin(b) * Math.cos(a), Math.cos(b), Math.sin(b) * Math.sin(a)]; return n.map(function (k) { return k / 2; }).concat(n); };
      for (let i = 0; i < 24; i += 1) for (let j = 0; j < 14; j += 1) tri([at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j), at(i + 1, j + 1), at(i, j + 1)]);
    } else {
      const top = kind === "cone" ? 0 : 0.5;
      const lift = kind === "cone" ? 0.447 : 0;
      for (let i = 0; i < 24; i += 1) {
        const p = [i, i + 1].map(function (k) { return [Math.cos(k / 24 * TAU), Math.sin(k / 24 * TAU)]; });
        const side = function (k, y) { const r = y > 0 ? top : 0.5; return [p[k][0] * r, y, p[k][1] * r].concat(unit([p[k][0], lift, p[k][1]])); };
        tri([side(0, -0.5), side(0, 0.5), side(1, 0.5), side(0, -0.5), side(1, 0.5), side(1, -0.5)]);
        tri([[0, -0.5, 0, 0, -1, 0], [p[0][0] / 2, -0.5, p[0][1] / 2, 0, -1, 0], [p[1][0] / 2, -0.5, p[1][1] / 2, 0, -1, 0]]);
        if (top) tri([[0, 0.5, 0, 0, 1, 0], [p[1][0] / 2, 0.5, p[1][1] / 2, 0, 1, 0], [p[0][0] / 2, 0.5, p[0][1] / 2, 0, 1, 0]]);
      }
    }
    return new Float32Array(out);
  }

  const TURN = "vec3 turn(vec3 v, vec2 r) { float c = cos(r.y), s = sin(r.y); v = vec3(v.x, v.y * c - v.z * s, v.y * s + v.z * c); c = cos(r.x); s = sin(r.x); return vec3(v.x * c + v.z * s, v.y, -v.x * s + v.z * c); }\n";
  const INPUTS = "#version 300 es\nlayout(location=0) in vec3 p; layout(location=1) in vec3 n; layout(location=2) in vec3 at; layout(location=3) in vec3 size; layout(location=4) in vec2 spin; layout(location=5) in vec4 color; layout(location=6) in vec2 look;\n" + TURN;
  const SOLID_V = INPUTS + "uniform mat4 cam; uniform mat4 sun; out vec3 world; out vec3 face; out vec3 local; out vec4 tint; out vec2 kind; out vec4 shade; void main() { world = turn(p * size, spin) + at; face = turn(n / max(size, vec3(0.001)), spin); local = p * size; tint = color; kind = look; shade = sun * vec4(world, 1.0); gl_Position = cam * vec4(world, 1.0); }";
  const SOLID_F = "#version 300 es\nprecision highp float; precision highp sampler2DShadow;\nin vec3 world; in vec3 face; in vec3 local; in vec4 tint; in vec2 kind; in vec4 shade; uniform vec3 eye; uniform vec3 to; uniform vec3 sunColor; uniform vec3 above; uniform vec3 below; uniform vec3 mist; uniform float fog; uniform sampler2DShadow dark; out vec4 out_;\n" +
    "float hash(vec2 v) { return fract(sin(dot(v, vec2(127.1, 311.7))) * 43758.5453); }\n" +
    "float noise(vec2 v) { vec2 i = floor(v), f = fract(v); f = f * f * (3.0 - 2.0 * f); return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y); }\n" +
    "void main() { vec3 n = normalize(face); vec3 base = tint.rgb;\n" +
    " vec2 uv = abs(n.y) > 0.6 ? world.xz : abs(n.x) > 0.6 ? world.zy : world.xy;\n" +
    " if (kind.y > 0.5 && kind.y < 1.5) { vec2 g = abs(fract(uv / 2.0) - 0.5); float line = smoothstep(0.485, 0.497, max(g.x, g.y)); base *= 0.86 + 0.2 * noise(uv * 3.0) - 0.22 * line; }\n" +
    " if (kind.y > 1.5 && kind.y < 2.5) { vec2 b = vec2(uv.x + 0.5 * step(1.0, mod(uv.y * 2.0, 2.0)), uv.y * 2.0); vec2 g = abs(fract(b) - 0.5); float line = max(smoothstep(0.45, 0.48, g.x), smoothstep(0.42, 0.47, g.y)); base *= (0.84 + 0.26 * hash(floor(b))) * (1.0 - 0.35 * line); }\n" +
    " vec3 s = shade.xyz * 0.5 + 0.5; float lit = 0.0; float lean = max(0.0008, 0.0026 * (1.0 - dot(n, to)));\n" +
    " if (s.x > 0.0 && s.x < 1.0 && s.y > 0.0 && s.y < 1.0) { for (int x = -1; x <= 1; x++) for (int y = -1; y <= 1; y++) lit += texture(dark, vec3(s.xy + vec2(x, y) / 2048.0, s.z - lean)); lit /= 9.0; } else lit = 1.0;\n" +
    " vec3 view = normalize(eye - world); float d = max(dot(n, to), 0.0) * lit; vec3 sky = mix(below, above, n.y * 0.5 + 0.5);\n" +
    " float shine = pow(max(dot(n, normalize(to + view)), 0.0), 48.0) * lit * 0.35; float rim = pow(1.0 - max(dot(n, view), 0.0), 3.0) * 0.18;\n" +
    " vec3 c = base * (sky * 0.75 + sunColor * d * 2.1) + sunColor * shine + sky * rim + base * kind.x * 1.6;\n" +
    " float gone = 1.0 - exp(-pow(distance(eye, world) * fog, 2.0)); c = mix(c, mist, gone * (1.0 - min(kind.x, 0.6)));\n" +
    " c = (c * (2.51 * c + 0.03)) / (c * (2.43 * c + 0.59) + 0.14); out_ = vec4(pow(clamp(c, 0.0, 1.0), vec3(1.0 / 2.2)), tint.a); }";
  const DARK_V = INPUTS + "uniform mat4 cam; void main() { gl_Position = cam * vec4(turn(p * size, spin) + at, 1.0); if (color.a < 0.9 || look.x > 0.9) gl_Position = vec4(2.0, 2.0, 2.0, 1.0); }";
  const DARK_F = "#version 300 es\nprecision mediump float; void main() {}";
  const SKY_V = "#version 300 es\nout vec2 uv; void main() { uv = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2); gl_Position = vec4(uv * 2.0 - 1.0, 1.0, 1.0); }";
  const SKY_F = "#version 300 es\nprecision highp float; in vec2 uv; uniform vec3 above; uniform vec3 mist; uniform float stars; uniform float wide; out vec4 out_; float hash(vec2 v) { return fract(sin(dot(v, vec2(127.1, 311.7))) * 43758.5453); } void main() { vec3 c = mix(mist, above, smoothstep(0.1, 1.0, uv.y)); vec2 g = uv * vec2(wide, 1.0) * 90.0; float s = hash(floor(g)); if (s > 0.985) c += stars * (s - 0.985) * 60.0 * smoothstep(0.35, 0.0, length(fract(g) - 0.5)); out_ = vec4(pow(c, vec3(1.0 / 2.2)), 1.0); }";

  function create(canvas) {
    const gl = canvas.getContext("webgl2", { antialias: true, alpha: false, preserveDrawingBuffer: true, powerPreference: "high-performance" });
    if (!gl) throw new Error("This browser can't draw 3D. Try the newest Chrome, Edge, Firefox or Safari.");
    const program = function (vertex, fragment) {
      const p = gl.createProgram();
      [[gl.VERTEX_SHADER, vertex], [gl.FRAGMENT_SHADER, fragment]].forEach(function (row) { const s = gl.createShader(row[0]); gl.shaderSource(s, row[1]); gl.compileShader(s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS) && !gl.isContextLost()) throw new Error("3D could not start: " + gl.getShaderInfoLog(s)); gl.attachShader(p, s); });
      gl.linkProgram(p);
      const spots = {};
      return { use: function () { gl.useProgram(p); }, at: function (name) { if (!(name in spots)) spots[name] = gl.getUniformLocation(p, name); return spots[name]; } };
    };
    const solid = program(SOLID_V, SOLID_F), dark = program(DARK_V, DARK_F), sky = program(SKY_V, SKY_F);
    const empty = gl.createVertexArray();
    const kinds = {};
    SHAPES.forEach(function (kind) {
      const points = mesh(kind);
      const vao = gl.createVertexArray();
      gl.bindVertexArray(vao);
      gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
      gl.bufferData(gl.ARRAY_BUFFER, points, gl.STATIC_DRAW);
      [0, 1].forEach(function (i) { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, 3, gl.FLOAT, false, 24, i * 12); });
      const buffer = gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
      [[2, 3, 0], [3, 3, 12], [4, 2, 24], [5, 4, 32], [6, 2, 48]].forEach(function (row) { gl.enableVertexAttribArray(row[0]); gl.vertexAttribPointer(row[0], row[1], gl.FLOAT, false, 56, row[2]); gl.vertexAttribDivisor(row[0], 1); });
      kinds[kind] = { vao: vao, buffer: buffer, count: points.length / 6 };
    });
    const map = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, map);
    gl.texStorage2D(gl.TEXTURE_2D, 1, gl.DEPTH_COMPONENT24, 2048, 2048);
    [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE]].forEach(function (row) { gl.texParameteri(gl.TEXTURE_2D, row[0], row[1]); });
    const shadow = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, shadow);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, map, 0);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    let last = null;

    function put(list) {
      const sorted = {};
      SHAPES.forEach(function (kind) { sorted[kind] = []; });
      list.forEach(function (item) { sorted[item.s].push(item); });
      SHAPES.forEach(function (kind) {
        const data = new Float32Array(sorted[kind].length * 14);
        sorted[kind].forEach(function (item, i) { const c = rgb(item.c); data.set([item.at[0], item.at[1], item.at[2], item.size[0], item.size[1], item.size[2], item.yaw || 0, item.tilt || 0, c[0], c[1], c[2], item.a === undefined ? 1 : item.a, item.glow || 0, item.skin || 0], i * 14); });
        gl.bindBuffer(gl.ARRAY_BUFFER, kinds[kind].buffer);
        gl.bufferData(gl.ARRAY_BUFFER, data, gl.DYNAMIC_DRAW);
        kinds[kind].many = sorted[kind].length;
      });
    }
    function paint() { SHAPES.forEach(function (kind) { if (!kinds[kind].many) return; gl.bindVertexArray(kinds[kind].vao); gl.drawArraysInstanced(gl.TRIANGLES, 0, kinds[kind].count, kinds[kind].many); }); }

    /** picture: { list, eye, look, style, reach, stars } */
    function draw(picture) {
      if (gl.isContextLost()) return;
      const wide = canvas.width / canvas.height;
      const angle = wide < 1 ? 1.15 : 0.85;
      const cam = times(lens(angle, wide, 0.1, 400), lookAt(picture.eye, picture.look));
      const to = unit([0.45, 1, 0.35]);
      const half = picture.reach || 24;
      const sun = times(flat(half, 1, 140), lookAt([picture.look[0] + to[0] * 60, picture.look[1] + to[1] * 60, picture.look[2] + to[2] * 60], picture.look));
      last = cam;
      const clear = picture.list.filter(function (i) { return i.a !== undefined && i.a < 0.99; }).sort(function (a, b) { return Math.hypot.apply(null, sub(b.at, picture.eye)) - Math.hypot.apply(null, sub(a.at, picture.eye)); });
      const full = picture.list.filter(function (i) { return i.a === undefined || i.a >= 0.99; });
      put(full);
      gl.enable(gl.DEPTH_TEST); gl.disable(gl.BLEND); gl.depthMask(true); gl.disable(gl.CULL_FACE);
      gl.bindFramebuffer(gl.FRAMEBUFFER, shadow);
      gl.viewport(0, 0, 2048, 2048);
      gl.clear(gl.DEPTH_BUFFER_BIT);
      dark.use();
      gl.uniformMatrix4fv(dark.at("cam"), false, sun);
      paint();
      gl.bindFramebuffer(gl.FRAMEBUFFER, null);
      gl.viewport(0, 0, canvas.width, canvas.height);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      const above = rgb(picture.style.sky), mist = rgb(picture.style.low);
      gl.depthMask(false); gl.disable(gl.DEPTH_TEST);
      sky.use(); gl.bindVertexArray(empty);
      gl.uniform3fv(sky.at("above"), above); gl.uniform3fv(sky.at("mist"), mist); gl.uniform1f(sky.at("stars"), picture.stars || 0); gl.uniform1f(sky.at("wide"), wide);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      gl.enable(gl.DEPTH_TEST); gl.depthMask(true);
      solid.use();
      gl.uniformMatrix4fv(solid.at("cam"), false, cam); gl.uniformMatrix4fv(solid.at("sun"), false, sun);
      gl.uniform3fv(solid.at("eye"), picture.eye); gl.uniform3fv(solid.at("to"), to); gl.uniform3fv(solid.at("sunColor"), rgb(picture.style.light));
      // Even a black night sky gives a little light, so shapes never disappear.
      gl.uniform3fv(solid.at("above"), above.map(function (v) { return Math.max(0.24, v * 1.1); })); gl.uniform3fv(solid.at("below"), rgb(picture.style.floor).map(function (v) { return 0.08 + v * 0.45; }));
      gl.uniform3fv(solid.at("mist"), mist); gl.uniform1f(solid.at("fog"), picture.fog === undefined ? 0.011 : picture.fog);
      gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, map); gl.uniform1i(solid.at("dark"), 0);
      paint();
      if (clear.length) { gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA); gl.depthMask(false); put(clear); paint(); gl.depthMask(true); gl.disable(gl.BLEND); }
    }

    /** Set the picture size. Returns the size the device really gave. */
    function size(width, height) {
      const most = Math.min(gl.getParameter(gl.MAX_RENDERBUFFER_SIZE), gl.getParameter(gl.MAX_VIEWPORT_DIMS)[0]);
      const fit = Math.min(1, most / Math.max(width, height));
      canvas.width = Math.round(width * fit);
      canvas.height = Math.round(height * fit);
      return [gl.drawingBufferWidth, gl.drawingBufferHeight];
    }

    /** Where a 3D point lands on the picture, from 0 to 1, or null when it is behind the camera. */
    function place(at) {
      if (!last) return null;
      const m = last;
      const w = m[3] * at[0] + m[7] * at[1] + m[11] * at[2] + m[15];
      if (w < 0.1) return null;
      return { x: 0.5 + (m[0] * at[0] + m[4] * at[1] + m[8] * at[2] + m[12]) / w / 2, y: 0.5 - (m[1] * at[0] + m[5] * at[1] + m[9] * at[2] + m[13]) / w / 2, scale: 1 / w };
    }
    return { draw: draw, size: size, place: place, canvas: canvas, free: function () { const lose = gl.getExtension("WEBGL_lose_context"); if (lose) lose.loseContext(); } };
  }

  // ---- What a game looks like --------------------------------------------------
  function person(list, at, face, color, step, skin) {
    const swing = Math.sin(step) * 0.5;
    const turn = function (x, z) { return [at[0] + x * Math.cos(face) + z * Math.sin(face), at[2] - x * Math.sin(face) + z * Math.cos(face)]; };
    const add = function (s, x, y, z, size, c, tilt) { const p = turn(x, z); list.push({ s: s, at: [p[0], at[1] + y, p[1]], size: size, c: c, yaw: face, tilt: tilt || 0 }); };
    add("tube", 0, 0.95, 0, [0.62, 0.75, 0.46], color);
    add("ball", 0, 1.58, 0, [0.56, 0.6, 0.56], skin || "#a86f4e");
    add("ball", 0, 1.7, -0.05, [0.6, 0.48, 0.58], "#20140f");
    [-1, 1].forEach(function (side) { add("tube", side * 0.17, 0.32, side * swing * 0.28, [0.24, 0.66, 0.24], "#26324d", -side * swing); add("tube", side * 0.42, 0.98, -side * swing * 0.25, [0.18, 0.62, 0.18], color, side * swing); add("ball", side * 0.11, 1.6, 0.25, [0.09, 0.11, 0.07], "#ffffff"); });
  }

  function car(list, at, face, color) {
    const add = function (s, x, y, z, size, c, more) { list.push(Object.assign({ s: s, at: [at[0] + x * Math.cos(face) + z * Math.sin(face), at[1] + y, at[2] - x * Math.sin(face) + z * Math.cos(face)], size: size, c: c, yaw: face }, more)); };
    add("box", 0, 0.48, 0, [1.5, 0.46, 3], color); add("box", 0, 0.86, -0.25, [1.2, 0.44, 1.4], "#1a2233"); add("box", 0, 0.8, -1.35, [1.5, 0.1, 0.35], color);
    [[-0.75, 0.95], [0.75, 0.95], [-0.75, -0.95], [0.75, -0.95]].forEach(function (w) { add("ball", w[0], 0.34, w[1], [0.32, 0.7, 0.7], "#101014"); });
    [-0.5, 0.5].forEach(function (x) { add("box", x, 0.52, 1.5, [0.3, 0.16, 0.06], "#fff6c8", { glow: 1 }); add("box", x, 0.52, -1.5, [0.3, 0.14, 0.06], "#ff3040", { glow: 0.8 }); });
  }

  function scenery(theme, x, y, z, big, pick) {
    const at = function (up) { return [x, y + up, z]; };
    if (theme === "forest" || theme === "day") return [{ s: "tube", at: at(big * 0.5), size: [0.5, big, 0.5], c: "#5b3d26" }, { s: "cone", at: at(big * 1.3), size: [2.6, big * 1.5, 2.6], c: pick > 0.5 ? "#2f7a43" : "#3f9651" }];
    if (theme === "city" || theme === "spooky") return [{ s: "box", at: at(big * 2), size: [3, big * 4, 3], c: pick > 0.5 ? "#4a5672" : "#5d6a8a", skin: 2 }];
    if (theme === "ocean") return [{ s: "ball", at: at(big * 0.4), size: [1.8, big, 1.8], c: pick > 0.5 ? "#ff7f6b" : "#e25fa0" }];
    if (theme === "candy") return [{ s: "tube", at: at(big), size: [0.25, big * 2, 0.25], c: "#ffffff" }, { s: "ball", at: at(big * 2.2), size: [1.8, 1.8, 0.6], c: pick > 0.5 ? "#ff5fa2" : "#ffb52e" }];
    if (theme === "ice") return [{ s: "cone", at: at(big), size: [2, big * 2.4, 2], c: "#dff4ff" }];
    if (theme === "desert") return [{ s: "tube", at: at(big * 0.8), size: [0.8, big * 1.6, 0.8], c: "#3f8f4f" }];
    return [{ s: "ball", at: at(big * 0.5), size: [big * 1.4, big, big * 1.2], c: pick > 0.5 ? "#6a5a8c" : "#514571" }];
  }

  /** Turn the game's state into shapes, labels and a camera. */
  function scene(s, wide) {
    const spec = s.spec, style = spec.style, list = [], labels = [];
    const W = root.DreamWorld;
    const C = W.CELL;
    const p = s.p.at;
    const near = function (w) { return Math.abs(w - p[3]); };
    // Things in another layer of the fourth direction show as faint ghosts, tinted by their layer.
    const ghost = function (w, item) { const gap = near(w); if (gap <= 0.5) return list.push(item); if (gap < 1.6) list.push(Object.assign({}, item, { a: 0.1, c: LAYERS[Math.round(w) % 4], glow: 0.4, skin: 0 })); };
    const spin = s.t * 2.4;
    const jewel = function (at, y) { ghost(at[3], { s: "ball", at: [at[0], y + Math.sin(spin + at[0]) * 0.12, at[2]], size: [0.62, 0.62, 0.62], c: style.item, glow: 0.55 }); };
    const random = W.randomFrom("scenery" + spec.seed);
    let eye, look;
    if (s.map.type === "arena") {
      const wideM = s.map.cols * C, deep = s.map.rows * C;
      list.push({ s: "box", at: [wideM / 2, -0.25, deep / 2], size: [wideM, 0.5, deep], c: style.floor, skin: 1 });
      list.push({ s: "box", at: [wideM / 2, -1, deep / 2], size: [wideM + 160, 0.4, deep + 160], c: style.low });
      s.map.walls.forEach(function (layer, w) { if (near(w) < 1.6) layer.forEach(function (row, z) { row.forEach(function (wall, x) { if (wall) { const edge = !x || !z || x === s.map.cols - 1 || z === s.map.rows - 1; if (edge && Math.round(p[3]) !== w) return; const h = spec.kind === "city" && !edge ? 3 + ((x * 7 + z * 3 + w) % 5) : 1.6; ghost(w, { s: "box", at: [(x + 0.5) * C, h / 2, (z + 0.5) * C], size: [C, h, C], c: style.wall, skin: 2 }); } }); }); });
      s.items.forEach(function (item, i) {
        if (item.got) return;
        jewel(item.at, 0.75);
        if (spec.kind === "puzzle" && near(item.at[3]) <= 0.5) labels.push({at:[item.at[0],1.6,item.at[2]],text:"Switch " + (i + 1)});
      });
      for (let i = 0; i < 34; i += 1) { const a = random() * TAU, d = 1.12 + random() * 0.8, big = 1 + random() * 1.8, pick = random(); scenery(spec.theme, wideM / 2 + Math.cos(a) * (wideM / 2 + 3) * d, -0.8, deep / 2 + Math.sin(a) * (deep / 2 + 3) * d, big, pick).forEach(function (item) { if (item.at[2] < deep + 2) list.push(item); }); }
      if (["collect", "city", "puzzle", "code"].indexOf(spec.kind) !== -1) { const g = W.middle(s.map.goal); const ready = spec.kind === "code" || s.score >= s.need; ghost(g[3], { s: "tube", at: [g[0], 0.06, g[2]], size: [1.7, 0.14, 1.7], c: style.goal, glow: ready ? 1.1 : 0.15 }); if (ready) ghost(g[3], { s: "cone", at: [g[0], 1.6 + Math.sin(spin) * 0.15, g[2]], size: [0.7, 0.9, 0.7], c: style.goal, glow: 0.9, tilt: Math.PI }); }
      if (s.pads) s.pads.forEach(function (pad, i) { list.push({ s: "tube", at: [pad.at[0], 0.08, pad.at[2]], size: [2.4, 0.18, 2.4], c: pad.tried ? "#7a3340" : LAYERS[i % 4], glow: pad.tried ? 0 : 0.35 }); labels.push({ at: [pad.at[0], 1.7, pad.at[2]], text: pad.text }); });
      if (spec.kind === "code") {
        const steps = s.walk ? s.walk.steps : [{ cell: s.map.start, head: 0 }];
        const at = s.walk ? s.walk.at : 0;
        const one = steps[Math.floor(at)], two = steps[Math.min(steps.length - 1, Math.floor(at) + 1)], k = at - Math.floor(at);
        const a = W.middle(one.cell), b = W.middle(two.cell);
        p[3] = a[3] + (b[3] - a[3]) * k;
        let turn = two.head - one.head; if (turn === 3) turn = -1; if (turn === -3) turn = 1;
        const face = (one.head + turn * k) * Math.PI / 2;
        const here = [a[0] + (b[0] - a[0]) * k, 0, a[2] + (b[2] - a[2]) * k];
        list.push({ s: "box", at: [here[0], 0.6, here[2]], size: [0.9, 0.8, 0.9], c: style.player, yaw: face }, { s: "box", at: [here[0], 1.25, here[2]], size: [0.7, 0.5, 0.7], c: "#e8eef8", yaw: face }, { s: "box", at: [here[0] + Math.sin(face) * 0.36, 1.27, here[2] + Math.cos(face) * 0.36], size: [0.5, 0.18, 0.08], c: style.goal, glow: 1, yaw: face });
        look = [wideM / 2, 0, deep / 2]; eye = [wideM / 2, Math.max(wideM / Math.max(0.7, wide), deep) * 1.05, deep / 2 + deep * 0.75];
      } else {
        if (spec.kind === "city" && s.vehicle) car(list, p, s.p.face, style.player);
        else if (!(s.hurt > 0 && Math.floor(s.t * 12) % 2)) person(list, p, s.p.face, style.player, Math.hypot(s.p.v[0], s.p.v[2]) ? s.t * 11 : 0);
        s.foes.forEach(function (f) { if (f.hp <= 0) return; if (spec.kind === "target") { ghost(f.at[3], {s:"tube",at:[f.at[0],0.65,f.at[2]],size:[1.2,1.3,1.2],c:style.goal,glow:0.5}); return; } if (spec.kind === "city") { if (near(f.at[3]) <= 0.5) person(list, f.at, f.face, style.foe, s.t * 6); return; } ghost(f.at[3], { s: "cone", at: [f.at[0], 0.75, f.at[2]], size: [1.15, 1.5, 1.15], c: style.foe, yaw: f.face }); if (near(f.at[3]) <= 0.5) [-1, 1].forEach(function (e) { list.push({ s: "ball", at: [f.at[0] + Math.sin(f.face) * 0.3 + Math.cos(f.face) * e * 0.15, 0.85, f.at[2] + Math.cos(f.face) * 0.3 - Math.sin(f.face) * e * 0.15], size: [0.17, 0.2, 0.17], c: "#ffffff", glow: 0.9 }); }); });
        s.shots.forEach(function (shot) { list.push({ s: "ball", at: [shot.at[0], 0.9, shot.at[2]], size: [0.32, 0.32, 0.32], c: style.item, glow: 1.4 }); });
        look = [p[0], 0.8, p[2] - 1.5]; eye = [p[0], 12.5, p[2] + 10.5];
        if (spec.kind === "quiz") { look = [wideM / 2, 0, deep * 0.42]; eye = [wideM / 2, 15 * Math.max(1, 1.1 / wide), deep + 7 * Math.max(1, 1.1 / wide)]; }
      }
    } else if (s.map.type === "track") {
      const line = s.map.line, n = line.length;
      list.push({ s: "box", at: [0, -0.6, 0], size: [400, 0.8, 400], c: style.floor });
      line.forEach(function (a, i) { const b = line[(i + 1) % n]; const long = Math.hypot(b[0] - a[0], b[1] - a[1]); const face = Math.atan2(b[0] - a[0], b[1] - a[1]); const mid = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]; list.push({ s: "box", at: [mid[0], -0.16 + (i % 2) * 0.004, mid[1]], size: [s.map.half * 2, 0.1, long + 1.4], c: "#3a3f4c", yaw: face }); [-1, 1].forEach(function (side) { list.push({ s: "box", at: [mid[0] + Math.cos(face) * side * s.map.half, -0.07, mid[1] - Math.sin(face) * side * s.map.half], size: [0.5, 0.16, long + 0.5], c: i % 2 ? "#f2f2f2" : style.foe, yaw: face }); }); if (i % 4 === 0) list.push({ s: "box", at: [mid[0], -0.09, mid[1]], size: [0.18, 0.04, 1.4], c: "#ffffff", yaw: face }); });
      const face0 = Math.atan2(line[1][0] - line[0][0], line[1][1] - line[0][1]);
      for (let i = -4; i <= 4; i += 1) list.push({ s: "box", at: [line[0][0] + Math.cos(face0) * i * 0.95, -0.08, line[0][1] - Math.sin(face0) * i * 0.95], size: [0.92, 0.06, 1.2], c: i % 2 ? "#ffffff" : "#111111", yaw: face0 });
      for (let i = 0; i < 70; i += 1) { const a = random() * TAU, d = 0.25 + random() * 1.5, big = 1.2 + random() * 2, pick = random(); const x = Math.cos(a) * 60 * d, z = Math.sin(a) * 48 * d; if (line.every(function (q) { return Math.hypot(q[0] - x, q[1] - z) > s.map.half + 3.5; })) scenery(spec.theme, x, -0.2, z, big, pick).forEach(function (item) { list.push(item); }); }
      s.map.blocks.forEach(function (b) { const a = line[b.at], c = line[(b.at + 1) % n]; const face = Math.atan2(c[0] - a[0], c[1] - a[1]); ghost(b.w, { s: "box", at: [a[0], 0.8, a[1]], size: [s.map.half * 1.9, 1.7, 0.7], c: style.foe, yaw: face, glow: 0.35 }); });
      s.rivals.forEach(function (r, i) { car(list, r.at, r.face, [style.foe, "#ffb02e", "#a66bff", "#47d18c", "#e8e8f0"][i]); });
      car(list, p, s.p.face, style.player);
      look = [p[0] + Math.sin(s.p.face) * 6, 0.8, p[2] + Math.cos(s.p.face) * 6]; eye = [p[0] - Math.sin(s.p.face) * 8.5, 4.6, p[2] - Math.cos(s.p.face) * 8.5];
    } else if (s.map.type === "climb") {
      s.map.pads.forEach(function (pad, i) { const last = i === s.map.pads.length - 1; ghost(pad.at[3], { s: "box", at: [pad.at[0], pad.at[1] - 0.5, pad.at[2]], size: [pad.half * 2, 1, pad.half * 2], c: last ? style.goal : style.wall, skin: 2, glow: last ? 0.35 : 0 }); if (s.map.layers > 1 && i >= s.pad && i < s.pad + 3) labels.push({ at: [pad.at[0], pad.at[1] + 0.2, pad.at[2]], text: "layer " + (pad.at[3] + 1), small: true }); });
      s.items.forEach(function (item) { if (!item.got) jewel(item.at, item.at[1] + 0.9); });
      for (let i = 0; i < 40; i += 1) { const x = (random() - 0.5) * 60, z = 6 - random() * (12 + s.map.pads.length * 6), big = 1.5 + random() * 2.5, pick = random(); if (Math.abs(x) > 13) scenery(spec.theme, x, -9, z, big, pick).forEach(function (item) { list.push(item); }); }
      list.push({ s: "box", at: [0, -9.6, p[2]], size: [300, 1, 300], c: style.floor });
      person(list, p, s.p.face, style.player, s.p.ground && Math.hypot(s.p.v[0], s.p.v[2]) ? s.t * 12 : 0.9);
      look = [p[0], p[1] + 1, p[2] - 3]; eye = [p[0], p[1] + 6.5, p[2] + 9.5];
    } else if (spec.kind === "tabletop") {
      const board=W.boardView(s),cols=Math.max(1,board.columns),rows=Math.max(1,Math.ceil(board.cells.length/cols));
      list.push({s:"box",at:[0,-.25,0],size:[Math.max(5,cols*2),.5,Math.max(5,rows*2)],c:style.floor});
      board.cells.forEach((cell,i)=>{const x=(i%cols-(cols-1)/2)*1.6,z=(Math.floor(i/cols)-(rows-1)/2)*1.6;list.push({s:"box",at:[x,.2,z],size:[1.4,.4,1.4],c:cell.color});labels.push({at:[x,.5,z],text:cell.label});});
      labels.push({at:[0,1.1,0],text:board.title});
      look=[0,0,0];eye=[0,Math.max(7,rows*2),Math.max(6,cols*2)];
    } else if (spec.kind === "detective") {
      list.push({ s: "box", at: [0, -0.3, 0], size: [40, 0.6, 40], c: style.floor, skin: 1 }, { s: "box", at: [0, 1.5, 0], size: [4.4, 3, 2.4], c: style.wall }, { s: "box", at: [0, 1.9, 1.22], size: [2.6, 1.1, 0.1], c: "#0b1220" }, { s: "tube", at: [-2.7, 1.2, 0], size: [0.9, 1.6, 0.9], c: style.item }, { s: "tube", at: [2.7, 1.2, 0], size: [0.9, 1.6, 0.9], c: style.goal });
      [-1.4, 0, 1.4].forEach(function (x, i) { list.push({ s: "ball", at: [x, 3.25, 0], size: [0.5, 0.5, 0.5], c: i < s.score ? style.goal : "#3a4358", glow: i < s.score ? 1.2 : 0 }); });
      const shown = s.probes[s.probes.length - 1];
      labels.push({ at: [0, 1.9, 1.4], text: shown ? shown[0] + " \u2192 " + shown[1] : "?" });
      look = [0, 1.5, 0]; eye = [Math.sin(s.look || 0.4) * 9, 4, Math.cos(s.look || 0.4) * 9 * Math.max(1, 1.2 / wide)];
    } else {
      const made = simScene(s, list, labels, wide);
      look = made.look; eye = made.eye;
    }
    return { list: list, labels: labels, eye: eye, look: look, style: style, stars: ["space", "spooky", "lava"].indexOf(spec.theme) !== -1 ? 1 : 0, reach: s.map.type === "track" ? 40 : 26, fog: s.map.type === "track" ? 0.008 : spec.sim === "orbit" ? 0.001 : 0.011 };
  }

  function simScene(s, list, labels, wide) {
    const name = s.spec.sim, style = s.spec.style, frames = s.run.frames, now = frames[Math.floor(s.frame)];
    const random = root.DreamWorld.randomFrom("crowd" + s.spec.seed);
    const back = Math.max(1, 1.25 / wide);
    if (name === "orbit") {
      list.push({ s: "ball", at: [0, 0, 0], size: [12.74, 12.74, 12.74], c: "#2c6fd1" });
      for (let i = 0; i < 9; i += 1) { const a = random() * TAU, b = random() * 2 - 1, r = Math.sqrt(1 - b * b); list.push({ s: "ball", at: [Math.cos(a) * r * 5.6, b * 5.6, Math.sin(a) * r * 5.6], size: [2.6, 2.6, 2.6], c: "#3f9a55" }); }
      frames.forEach(function (f, i) { if (i % 6 === 0) list.push({ s: "ball", at: [f.x, 0, -f.y], size: i <= s.frame ? [0.3, 0.3, 0.3] : [0.16, 0.16, 0.16], c: i <= s.frame ? style.item : "#8fa0c8", glow: i <= s.frame ? 1 : 0.3 }); });
      list.push({ s: "box", at: [now.x, 0, -now.y], size: [0.8, 0.5, 0.5], c: "#ffffff", glow: 0.5 }, { s: "box", at: [now.x, 0, -now.y], size: [0.15, 0.05, 2.4], c: "#3a7bff", glow: 0.3 });
      return { look: [0, 0, 0], eye: [0, 26 * back, 22 * back] };
    }
    list.push({ s: "box", at: [0, -0.4, 0], size: [160, 0.8, 160], c: style.floor, skin: 1 });
    if (name === "cannon") {
      const size = 0.26;
      list.push({ s: "ball", at: [-13, 0.6, 0], size: [1.8, 1.8, 1.8], c: "#30384a" }, { s: "box", at: [-13 + now.Target * size, 0.1, 0], size: [1.1, 0.3, 3], c: style.goal, glow: 0.8 });
      frames.forEach(function (f, i) { if (i <= s.frame && i % 5 === 0) list.push({ s: "ball", at: [-13 + f.x * size, 0.4 + f.y * size, 0], size: [0.2, 0.2, 0.2], c: style.item, glow: 0.7 }); });
      list.push({ s: "ball", at: [-13 + now.x * size, 0.4 + now.y * size, 0], size: [0.8, 0.8, 0.8], c: style.foe });
      return { look: [0, 3, 0], eye: [0, 9 * back, 25 * back] };
    }
    if (name === "ecosystem" || name === "spread") {
      const kinds = name === "ecosystem" ? [["Rabbits", "#f1ede4", 0.55, 0.5], ["Foxes", "#e8702a", 0.8, 1]] : [["Sick", style.foe, 0.7, 1], ["Protected", style.goal, 0.7, 1], ["Well", "#d8e2f5", 0.7, 1]];
      let slot = 0;
      const places = root.DreamWorld.shuffle(Array.from({ length: 196 }, function (_, i) { return [(i % 14 - 6.5) * 1.7, (Math.floor(i / 14) - 6.5) * 1.7]; }), random);
      kinds.forEach(function (row) { for (let i = 0; i < Math.round(now[row[0]] * row[3]) && slot < 196; i += 1) { const q = places[slot]; const hop = Math.abs(Math.sin(s.frame * 0.4 + slot)) * (name === "ecosystem" ? 0.3 : 0.08); list.push({ s: "ball", at: [q[0], row[2] / 2 + hop, q[1]], size: [row[2], row[2], row[2] * 1.3], c: row[1], glow: row[0] === "Sick" ? 0.5 : 0 }); slot += 1; } });
      return { look: [0, 0, 0], eye: [0, 18 * back, 19 * back] };
    }
    if (name === "traffic") {
      list.push({ s: "box", at: [0, 0.03, 0], size: [6, 0.06, 80], c: "#3a3f4c" }, { s: "box", at: [0, 0.04, 0], size: [80, 0.06, 5], c: "#3a3f4c" });
      for (let i = 0; i < Math.min(14, now.Main); i += 1) car(list, [0, 0, 5.5 + i * 3.6], Math.PI, ["#5ec8ff", "#ffd23f", "#e8e8f0"][i % 3]);
      for (let i = 0; i < Math.min(14, now.Side); i += 1) car(list, [-5.5 - i * 3.6, 0, 0], Math.PI / 2, ["#ff7a59", "#7dff9a", "#c38bff"][i % 3]);
      [[4, 4, 1], [-4, -4, 2]].forEach(function (l) { list.push({ s: "tube", at: [l[0], 1.6, l[1]], size: [0.2, 3.2, 0.2], c: "#222836" }, { s: "ball", at: [l[0], 3.5, l[1]], size: [0.9, 0.9, 0.9], c: now.Green === l[2] ? "#35ff6b" : "#ff3344", glow: 1.4 }); });
      return { look: [-4, 0, 5], eye: [12 * back, 20 * back, 24 * back] };
    }
    list.push({ s: "box", at: [0, 2, -4], size: [9, 4, 4], c: style.wall, skin: 2 }, { s: "box", at: [0, 3, -1.9], size: [9.4, 0.4, 1.4], c: style.foe }, { s: "box", at: [0, 1.4, -1.95], size: [5, 1.6, 0.1], c: "#fff3c4", glow: 0.7 });
    for (let i = 0; i < Math.min(24, Math.round(now.Sold / 3)); i += 1) person(list, [(i % 8 - 3.5) * 1.5, 0, 1.5 + Math.floor(i / 8) * 2], Math.PI, ["#5ec8ff", "#ffd23f", "#7dff9a", "#ff7a9a"][i % 4], 0);
    const bars = frames.slice(0, Math.floor(s.frame) + 1);
    bars.forEach(function (f, i) { const tall = Math.max(0.1, Math.min(6, Math.abs(f.Profit) / 250)); list.push({ s: "box", at: [6.5 + i * 0.32, tall / 2, -2], size: [0.26, tall, 0.5], c: f.Profit >= 0 ? style.goal : style.foe, glow: 0.3 }); });
    return { look: [3, 1.5, 0], eye: [3, 9 * back, 17 * back] };
  }

  /** Words and pictures that sit on top of the 3D picture. They are drawn at the same size, so 4K text is sharp too. */
  function labels(pen, view, picture, extra) {
    const w = pen.canvas.width, h = pen.canvas.height;
    picture.labels.forEach(function (row) {
      const at = view.place(row.at);
      if (!at) return;
      const size = Math.min(h * 0.05, Math.max(h * (row.small ? 0.024 : 0.036), h * at.scale * (row.small ? 0.35 : 0.7)));
      pen.font = "700 " + Math.round(size) + "px system-ui, sans-serif";
      pen.textAlign = "center"; pen.textBaseline = "middle";
      const text = row.text.length > 34 ? row.text.slice(0, 33) + "\u2026" : row.text;
      const half = pen.measureText(text).width / 2 + size * 0.5;
      const x = Math.max(half, Math.min(w - half, at.x * w));
      pen.fillStyle = "rgba(8,12,24,.78)";
      pen.beginPath(); pen.roundRect(x - half, at.y * h - size * 0.8, half * 2, size * 1.6, size * 0.4); pen.fill();
      pen.fillStyle = "#ffffff"; pen.fillText(text, x, at.y * h);
    });
    if (extra && extra.face && extra.at) {
      const at = view.place([extra.at[0], extra.at[1] + 2.5, extra.at[2]]);
      if (at) { const r = Math.min(h * 0.09, h * at.scale * 0.75); pen.save(); pen.beginPath(); pen.arc(at.x * w, at.y * h, r, 0, TAU); pen.fillStyle = "#fff"; pen.fill(); pen.beginPath(); pen.arc(at.x * w, at.y * h, r * 0.93, 0, TAU); pen.clip(); const iw = extra.face.naturalWidth || extra.face.width, ih = extra.face.naturalHeight || extra.face.height, k = r * 2 / Math.min(iw, ih); pen.drawImage(extra.face, at.x * w - iw * k / 2, at.y * h - ih * k / 2, iw * k, ih * k); pen.restore(); }
    }
  }

  root.DreamView = { SIZES: SIZES, SHAPES: SHAPES, create: create, scene: scene, labels: labels, mesh: mesh, rgb: rgb };
})(typeof globalThis !== "undefined" ? globalThis : this);
