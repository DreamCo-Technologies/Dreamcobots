// DreamCo's own file reader. It runs in the browser, never runs the file, and sends nothing anywhere.
(function (root) {
  const LIMIT = 256 * 1024 * 1024;
  const latin = new TextDecoder("latin1");
  const utf8 = new TextDecoder();
  const HIDE = [
    /(api[_-]?key|access[_-]?token|refresh[_-]?token|client[_-]?secret|password|secret)\s*[:=]\s*['"]?[^\s,'";}]+/gi,
    /\bgh[pousr]_[A-Za-z0-9]{20,}\b/g, /\bsk-[A-Za-z0-9_-]{20,}\b/g, /\bAKIA[0-9A-Z]{16}\b/g,
    /\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b/gi, /\b\d{3}-\d{2}-\d{4}\b/g, /(?<!\d)(?:\+?1[ .-]?)?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?!\d)/g
  ];
  const hide = function (text) { return HIDE.reduce(function (value, pattern) { return value.replace(pattern, "[HIDDEN]"); }, text); };
  const unique = function (list) { return Array.from(new Set(list)).sort(); };
  const starts = function (bytes, text) { return latin.decode(bytes.subarray(0, text.length)) === text; };

  function cursor(bytes, little) {
    const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    return {
      size: bytes.length,
      u8: function (at) { return view.getUint8(at); },
      u16: function (at) { return view.getUint16(at, little); },
      u32: function (at) { return view.getUint32(at, little); },
      u64: function (at) { return Number(view.getBigUint64(at, little)); },
      text: function (at) {
        if (!(at >= 0 && at < bytes.length)) throw new RangeError("text is outside the file");
        let end = at;
        while (end < bytes.length && end < at + 4096 && bytes[end]) end += 1;
        return utf8.decode(bytes.subarray(at, end));
      }
    };
  }

  function elf(bytes) {
    const wide = bytes[4] === 2;
    const c = cursor(bytes, bytes[5] === 1);
    const word = wide ? c.u64 : c.u32;
    const phoff = word(wide ? 32 : 28);
    const shoff = word(wide ? 40 : 32);
    const base = wide ? 54 : 42;
    const segments = [];
    for (let i = 0; i < c.u16(base + 2); i += 1) {
      const at = phoff + i * c.u16(base);
      segments.push(wide ? { type: c.u32(at), flags: c.u32(at + 4), offset: c.u64(at + 8), address: c.u64(at + 16), size: c.u64(at + 32) }
        : { type: c.u32(at), offset: c.u32(at + 4), address: c.u32(at + 8), size: c.u32(at + 16), flags: c.u32(at + 24) });
    }
    const place = function (address) {
      const home = segments.find(function (s) { return s.type === 1 && address >= s.address && address < s.address + s.size; });
      if (!home) throw new RangeError("address is not in the file");
      return home.offset + address - home.address;
    };
    const entries = [];
    const step = wide ? 16 : 8;
    segments.filter(function (s) { return s.type === 2; }).forEach(function (s) {
      for (let at = s.offset; at + step <= Math.min(c.size, s.offset + s.size); at += step) {
        const key = word(at);
        if (!key) break;
        entries.push([key, word(at + step / 2)]);
      }
    });
    const tags = new Map(entries);
    const names = tags.has(5) ? place(tags.get(5)) : 0;
    const libraries = entries.filter(function (e) { return e[0] === 1; }).map(function (e) { return c.text(names + e[1]); });
    const exported = [];
    const imported = [];
    let debug = false;
    const shsize = c.u16(base + 4);
    const shnum = shoff ? c.u16(base + 6) : 0;
    const field = function (index, slot) { const at = shoff + index * shsize; return slot < 2 ? c.u32(at + slot * 4) : wide ? c.u64(at + 8 + (slot - 2) * 8 + (slot > 6 ? -8 : 0)) : c.u32(at + slot * 4); };
    const nameTable = shnum ? field(c.u16(base + 8), 4) : 0;
    for (let i = 0; i < shnum; i += 1) {
      const at = shoff + i * shsize;
      if (c.text(nameTable + c.u32(at)).indexOf(".debug_") === 0) debug = true;
      if (c.u32(at + 4) !== 11) continue;
      const start = field(i, 4);
      const size = field(i, 5);
      const link = c.u32(at + (wide ? 40 : 24));
      const each = wide ? 24 : 16;
      for (let s = start + each; s + each <= Math.min(c.size, start + size); s += each) {
        const info = c.u8(s + (wide ? 4 : 12)) >> 4;
        if (!c.u32(s) || info < 1 || info > 2) continue;
        (c.u16(s + (wide ? 6 : 14)) ? exported : imported).push(c.text(field(link, 4) + c.u32(s)));
      }
    }
    const stack = segments.find(function (s) { return s.type === 0x6474e551; });
    const relro = segments.some(function (s) { return s.type === 0x6474e552; });
    const now = tags.has(24) || Boolean((tags.get(30) || 0) & 8) || Boolean((tags.get(0x6ffffffb) || 0) & 1);
    const machine = c.u16(18);
    return {
      format: "elf", label: "Linux program", system: "Linux", processor: { 3: "x86", 40: "arm", 62: "x86-64", 183: "arm64", 243: "riscv", 8: "mips" }[machine] || "type " + machine,
      bits: wide ? 64 : 32, libraries: libraries, exports: unique(exported), imports: unique(imported), debug: debug,
      safety: { "random memory position": c.u16(16) === 3, "no code in the stack": stack ? !(stack.flags & 1) : null, "locked link table": relro ? (now ? "full" : "partial") : false }
    };
  }

  function pe(bytes) {
    const c = cursor(bytes, true);
    const start = c.u32(60);
    if (c.u32(start) !== 0x4550) throw new RangeError("not a Windows program");
    const optional = start + 24;
    const wide = c.u16(optional) === 0x20b;
    const flags = c.u16(optional + 70);
    const folders = optional + (wide ? 112 : 96);
    const sections = [];
    for (let i = 0; i < c.u16(start + 6); i += 1) {
      const at = optional + c.u16(start + 20) + i * 40;
      sections.push({ name: latin.decode(bytes.subarray(at, at + 8)).replace(/\0+$/, ""), span: Math.max(c.u32(at + 8), c.u32(at + 16)), address: c.u32(at + 12), raw: c.u32(at + 20) });
    }
    const place = function (address) {
      const home = sections.find(function (s) { return address >= s.address && address < s.address + s.span; });
      if (!home) throw new RangeError("address is not in the file");
      return home.raw + address - home.address;
    };
    const folder = function (i) { return i < c.u32(folders - 4) ? c.u32(folders + i * 8) : 0; };
    const libraries = [];
    const imported = [];
    let exported = [];
    for (let at = folder(1) ? place(folder(1)) : 0; at && c.u32(at + 12); at += 20) {
      libraries.push(c.text(place(c.u32(at + 12))));
      const size = wide ? 8 : 4;
      for (let e = place(c.u32(at) || c.u32(at + 16)); ; e += size) {
        const low = c.u32(e);
        const high = wide ? c.u32(e + 4) : 0;
        if (!low && !high) break;
        if (!((wide ? high : low) >>> 31)) imported.push(c.text(place(low) + 2));
      }
    }
    if (folder(0)) {
      const at = place(folder(0));
      const table = place(c.u32(at + 32));
      for (let i = 0; i < c.u32(at + 24); i += 1) exported.push(c.text(place(c.u32(table + i * 4))));
    }
    const machine = c.u16(start + 4);
    return {
      format: "pe", label: "Windows program", system: "Windows", processor: { 0x14c: "x86", 0x8664: "x86-64", 0xaa64: "arm64", 0x1c4: "arm" }[machine] || "type " + machine,
      bits: wide ? 64 : 32, libraries: libraries, imports: unique(imported), exports: unique(exported), dotnet: Boolean(folder(14)), signed: Boolean(folder(4)),
      safety: { "random memory position": Boolean(flags & 0x40), "no code in the stack": Boolean(flags & 0x100), "control flow guard": Boolean(flags & 0x4000) }
    };
  }

  function macho(bytes) {
    const magic = cursor(bytes, false).u32(0);
    if (magic === 0xcafebabe) {
      const top = cursor(bytes, false);
      const parts = [];
      if (top.u32(4) > 20) throw new RangeError("not a Mac program");
      for (let i = 0; i < top.u32(4); i += 1) { const at = 8 + i * 20; parts.push(macho(bytes.subarray(top.u32(at + 8), top.u32(at + 8) + top.u32(at + 12)))); }
      return Object.assign({}, parts[0], { processor: parts.map(function (p) { return p.processor; }).join(" and ") });
    }
    const little = bytes[0] === 0xce || bytes[0] === 0xcf;
    const wide = bytes[0] === 0xcf || bytes[3] === 0xcf;
    const c = cursor(bytes, little);
    const libraries = [];
    const imported = [];
    const exported = [];
    let signed = false;
    for (let i = 0, at = wide ? 32 : 28; i < c.u32(16); i += 1) {
      const command = c.u32(at) & 0x7fffffff;
      const size = c.u32(at + 4);
      if (size < 8) throw new RangeError("broken load command");
      if ([0xc, 0x18, 0x1f, 0x23].indexOf(command) !== -1) libraries.push(c.text(at + c.u32(at + 8)));
      if (command === 0x1d) signed = true;
      if (command === 2) {
        const each = wide ? 16 : 12;
        for (let s = 0; s < Math.min(c.u32(at + 12), 500000); s += 1) {
          const row = c.u32(at + 8) + s * each;
          const kind = c.u8(row + 4);
          if (kind & 0xe0 || !(kind & 1)) continue;
          ((kind & 0xe) ? exported : imported).push(c.text(c.u32(at + 16) + c.u32(row)).replace(/^_/, ""));
        }
      }
      at += size;
    }
    const cpu = c.u32(4);
    return {
      format: "mach-o", label: "Mac or iPhone program", system: "Mac or iPhone", processor: { 7: "x86", 0x1000007: "x86-64", 12: "arm", 0x100000c: "arm64" }[cpu] || "type " + cpu,
      bits: wide ? 64 : 32, libraries: libraries, imports: unique(imported), exports: unique(exported), signed: signed,
      safety: { "random memory position": Boolean(c.u32(24) & 0x200000), "no code in the stack": !(c.u32(24) & 0x20000) }
    };
  }

  function wasm(bytes) {
    let at = 8;
    const number = function () { let value = 0; let shift = 0; let byte; do { byte = bytes[at]; at += 1; if (byte === undefined || shift > 35) throw new RangeError("broken number"); value += (byte & 127) * Math.pow(2, shift); shift += 7; } while (byte & 128); return value; };
    const name = function () { const size = number(); at += size; return utf8.decode(bytes.subarray(at - size, at)); };
    const limits = function () { const flag = number(); number(); if (flag & 1) number(); };
    const imported = [];
    const exported = [];
    const KIND = ["function", "table", "memory", "global", "tag"];
    while (at < bytes.length) {
      const id = bytes[at];
      at += 1;
      const size = number();
      const end = at + size;
      if (id === 2) for (let i = number(); i > 0; i -= 1) { const row = name() + "." + name(); const kind = number(); imported.push(row); if (kind === 0) number(); else if (kind === 1) { at += 1; limits(); } else if (kind === 2) limits(); else at += 2; }
      if (id === 7) for (let i = number(); i > 0; i -= 1) { exported.push(name() + " (" + (KIND[number()] || "other") + ")"); number(); }
      at = end;
    }
    return { format: "wasm", label: "Web program (WebAssembly)", imports: imported, exports: exported };
  }

  function sqlite(bytes) {
    const c = cursor(bytes, false);
    const page = c.u16(16) === 1 ? 65536 : c.u16(16);
    const usable = page - c.u8(20);
    const tables = {};
    const varint = function (at) { let value = 0; for (let i = 0; i < 9; i += 1) { const byte = c.u8(at + i); if (i === 8) return [value * 256 + byte, at + 9]; value = value * 128 + (byte & 127); if (!(byte & 128)) return [value, at + i + 1]; } return [value, at + 9]; };
    const seen = new Set();
    const walk = function (number) {
      if (seen.has(number) || seen.size > 2000) return;
      seen.add(number);
      const base = (number - 1) * page;
      const head = base + (number === 1 ? 100 : 0);
      const kind = c.u8(head);
      const cells = c.u16(head + 3);
      const first = head + (kind === 5 ? 12 : 8);
      for (let i = 0; i < cells; i += 1) {
        let at = base + c.u16(first + i * 2);
        if (kind === 5) { walk(c.u32(at)); continue; }
        if (kind !== 13) continue;
        let size;
        [size, at] = varint(at);
        at = varint(at)[1];
        // Long definitions continue on overflow pages.
        const top = usable - 35;
        const low = Math.floor((usable - 12) * 32 / 255) - 23;
        const kept = size <= top ? size : (function () { const k = low + (size - low) % (usable - 4); return k <= top ? k : low; })();
        const body = new Uint8Array(Math.min(size, 1 << 20));
        body.set(bytes.subarray(at, at + Math.min(kept, body.length)));
        for (let filled = kept, next = size > kept ? c.u32(at + kept) : 0; next && filled < body.length;) {
          const from = (next - 1) * page;
          const part = bytes.subarray(from + 4, from + Math.min(usable, 4 + body.length - filled));
          if (!part.length) break;
          body.set(part, filled);
          filled += part.length;
          next = c.u32(from);
        }
        const b = cursor(body, false);
        const read = function (p) { let value = 0; for (let k = 0; k < 9; k += 1) { const byte = b.u8(p + k); value = value * 128 + (byte & 127); if (!(byte & 128)) return [value, p + k + 1]; } return [value, p + 9]; };
        let [header, p] = read(0);
        let data = header;
        const values = [];
        while (p < header) {
          let type;
          [type, p] = read(p);
          const length = type >= 12 ? Math.floor((type - 12) / 2) : [0, 1, 2, 3, 4, 6, 8, 8, 0, 0, 0, 0][type];
          values.push(type >= 13 && type % 2 ? utf8.decode(body.subarray(data, data + length)) : null);
          data += length;
        }
        if (values[0] === "table" && values[4]) tables[values[1]] = columns(values[4]);
      }
      if (kind === 5) walk(c.u32(head + 8));
    };
    walk(1);
    return { format: "sqlite", label: "Database", tables: tables };
  }

  function columns(sql) {
    const inside = sql.slice(sql.indexOf("(") + 1, sql.lastIndexOf(")"));
    const parts = [];
    let depth = 0;
    let quote = "";
    let word = "";
    for (const letter of inside) {
      if (quote) { if (letter === quote) quote = ""; } else if ("'\"`".indexOf(letter) !== -1) quote = letter;
      else if (letter === "(") depth += 1;
      else if (letter === ")") depth -= 1;
      if (letter === "," && !depth && !quote) { parts.push(word); word = ""; } else word += letter;
    }
    return parts.concat(word).map(function (part) { return part.trim(); })
      .filter(function (part) { return part && !/^(constraint|primary\s+key|foreign\s+key|unique|check)\b/i.test(part); })
      .map(function (part) { const match = part.match(/^(?:"([^"]+)"|`([^`]+)`|\[([^\]]+)\]|(\S+))/); return match[1] || match[2] || match[3] || match[4]; });
  }

  function models(bytes) {
    if (starts(bytes, "GGUF")) {
      const c = cursor(bytes, true);
      let at = 24;
      const string = function () { const size = c.u64(at); at += 8 + size; return utf8.decode(bytes.subarray(at - size, at)); };
      const SIZE = [1, 1, 2, 2, 4, 4, 4, 1, 0, 0, 8, 8, 8];
      const value = function (type) {
        if (type === 8) return string();
        if (type === 9) { const inner = c.u32(at); const count = c.u64(at + 4); at += 12; if (inner > 7 && inner !== 8 && inner < 10) throw new RangeError("nested list"); if (inner === 8) for (let i = 0; i < count; i += 1) string(); else at += count * SIZE[inner]; return null; }
        at += SIZE[type];
        return type === 4 ? c.u32(at - 4) : type === 10 ? c.u64(at - 8) : null;
      };
      const settings = {};
      for (let i = 0, total = c.u64(16); i < total; i += 1) { const key = string(); const type = c.u32(at); at += 4; const got = value(type); if (got !== null && String(got).length < 200) settings[key] = got; }
      return { format: "gguf", label: "AI model", tensors: c.u64(8), parameters: null, settings: settings };
    }
    const size = cursor(bytes, true).u64(0);
    const header = JSON.parse(utf8.decode(bytes.subarray(8, 8 + size)));
    const rows = Object.keys(header).filter(function (key) { return key !== "__metadata__"; });
    return { format: "safetensors", label: "AI model", tensors: rows.length, parameters: rows.reduce(function (sum, key) { return sum + header[key].shape.reduce(function (a, b) { return a * b; }, 1); }, 0), settings: {} };
  }

  function androidXml(bytes) {
    const c = cursor(bytes, true);
    let strings = [];
    const nodes = [];
    for (let at = 8; at + 8 <= bytes.length;) {
      const kind = c.u16(at);
      const size = c.u32(at + 4);
      if (size < 8) break;
      if (kind === 1) {
        const short = Boolean(c.u32(at + 16) & 256);
        for (let i = 0; i < c.u32(at + 8); i += 1) {
          let s = at + c.u32(at + 20) + c.u32(at + 28 + i * 4);
          if (short) { s += c.u8(s) & 128 ? 2 : 1; let length = c.u8(s); s += 1; if (length & 128) { length = (length & 127) << 8 | c.u8(s); s += 1; } strings.push(utf8.decode(bytes.subarray(s, s + length))); }
          else { let length = c.u16(s); s += 2; if (length & 32768) { length = (length & 32767) << 16 | c.u16(s); s += 2; } strings.push(new TextDecoder("utf-16le").decode(bytes.subarray(s, s + length * 2))); }
        }
      }
      if (kind === 0x102) {
        const node = { tag: strings[c.u32(at + 20)], set: {} };
        for (let i = 0; i < c.u16(at + 28); i += 1) {
          const a = at + 16 + c.u16(at + 24) + i * 20;
          const text = c.u32(a + 8);
          node.set[strings[c.u32(a + 4)]] = text !== 0xffffffff ? strings[text] : c.u8(a + 15) === 3 ? strings[c.u32(a + 16)] : c.u32(a + 16);
        }
        nodes.push(node);
      }
      at += size;
    }
    const pick = function (tag) { return nodes.filter(function (n) { return n.tag === tag; }).map(function (n) { return String(n.set.name || ""); }).filter(Boolean); };
    const top = nodes.find(function (n) { return n.tag === "manifest"; }) || { set: {} };
    return { id: top.set.package || null, version: top.set.versionName || null, permissions: unique(pick("uses-permission")), screens: pick("activity"), services: pick("service"), listeners: pick("receiver") };
  }

  function dex(bytes) {
    const c = cursor(bytes, true);
    const string = function (i) { let at = c.u32(c.u32(60) + i * 4); while (c.u8(at) & 128) at += 1; return c.text(at + 1); };
    const type = function (i) { return string(c.u32(c.u32(68) + i * 4)); };
    const classes = [];
    for (let i = 0; i < c.u32(96); i += 1) classes.push(type(c.u32(c.u32(100) + i * 32)).replace(/^L|;$/g, "").replace(/\//g, "."));
    return { classes: classes, methods: c.u32(88) };
  }

  async function unzipEntry(bytes, row) {
    const c = cursor(bytes, true);
    const start = row.at + 30 + c.u16(row.at + 26) + c.u16(row.at + 28);
    const packed = bytes.subarray(start, start + row.packed);
    if (row.method === 0) return packed;
    if (row.method !== 8 || typeof DecompressionStream === "undefined") throw new RangeError("this packing is not supported");
    const reader = new Blob([packed]).stream().pipeThrough(new DecompressionStream("deflate-raw")).getReader();
    const parts = [];
    let size = 0;
    for (;;) {
      const next = await reader.read();
      if (next.done) break;
      size += next.value.length;
      // A small zip can hide a huge file, so stop at the size it declared.
      if (size > Math.min(row.size, 64 * 1024 * 1024)) { await reader.cancel(); throw new RangeError("the packed file is larger than it says"); }
      parts.push(next.value);
    }
    const whole = new Uint8Array(size);
    parts.reduce(function (at, part) { whole.set(part, at); return at + part.length; }, 0);
    return whole;
  }

  function listZip(bytes) {
    const c = cursor(bytes, true);
    let end = bytes.length - 22;
    while (end >= 0 && end > bytes.length - 66000 && c.u32(end) !== 0x06054b50) end -= 1;
    if (end < 0 || c.u32(end) !== 0x06054b50) throw new RangeError("the zip has no list of files");
    const rows = [];
    for (let i = 0, at = c.u32(end + 16); i < c.u16(end + 10); i += 1) {
      if (c.u32(at) !== 0x02014b50) throw new RangeError("the list of files is broken");
      const name = c.u16(at + 28);
      rows.push({ name: utf8.decode(bytes.subarray(at + 46, at + 46 + name)), method: c.u16(at + 10), packed: c.u32(at + 20), size: c.u32(at + 24), at: c.u32(at + 42) });
      at += 46 + name + c.u16(at + 30) + c.u16(at + 32);
    }
    return rows;
  }

  async function zip(bytes) {
    const rows = listZip(bytes).filter(function (row) { return !/\/$/.test(row.name); });
    const names = new Set(rows.map(function (row) { return row.name; }));
    const out = { format: "zip", label: names.has("AndroidManifest.xml") ? "Android app" : names.has("META-INF/MANIFEST.MF") ? "Java program" : rows.some(function (r) { return /^Payload\/[^/]+\.app\//.test(r.name); }) ? "iPhone app" : names.has("word/document.xml") ? "Word document" : names.has("xl/workbook.xml") ? "Excel workbook" : "Zip file", files: rows.map(function (r) { return { name: r.name, bytes: r.size }; }), warnings: [] };
    const sum = { routes: [], forms: [], imports: [], functions: [], hosts: [], languages: {} };
    let budget = 48 * 1024 * 1024;
    let looked = 0;
    const source = rows.filter(function (row) { return codeKind(row.name) && row.size < 1500000 && !/(^|\/)(node_modules|vendor|dist|\.git)\//.test(row.name) && !/\.min\.js$/.test(row.name); });
    for (const row of rows) {
      const special = row.name === "AndroidManifest.xml" || /^classes\d*\.dex$/.test(row.name);
      if (!special && source.indexOf(row) === -1) continue;
      budget -= row.size;
      if (budget < 0 || (!special && looked >= 1500)) { out.warnings.push("Only part of this file was read, because it is very large."); break; }
      try {
        const inner = await unzipEntry(bytes, row);
        if (row.name === "AndroidManifest.xml") out.android = androidXml(inner);
        else if (special) { const found = dex(inner); out.classes = (out.classes || []).concat(found.classes); out.methods = (out.methods || 0) + found.methods; }
        else {
          looked += 1;
          const code = source_(utf8.decode(inner), codeKind(row.name));
          sum.languages[code.language] = (sum.languages[code.language] || 0) + 1;
          ["routes", "forms", "imports", "functions", "hosts"].forEach(function (key) { for (const value of code[key]) sum[key].push(value); });
        }
      } catch (error) { out.warnings.push(row.name + " could not be read: " + error.message); }
    }
    if (looked) Object.assign(out, sum, { code_files: looked, imports: unique(sum.imports), hosts: unique(sum.hosts), routes: unique(sum.routes) });
    return out;
  }

  const CODE = { js: "JavaScript", mjs: "JavaScript", cjs: "JavaScript", jsx: "JavaScript", ts: "TypeScript", tsx: "TypeScript", py: "Python", html: "HTML", htm: "HTML", vue: "HTML", php: "PHP", rb: "Ruby", go: "Go", rs: "Rust", java: "Java", kt: "Kotlin", swift: "Swift", cs: "C#", c: "C", h: "C", cpp: "C++", hpp: "C++", dart: "Dart", lua: "Lua", gd: "Godot", sh: "Shell" };
  const codeKind = function (name) { const end = String(name).toLowerCase().match(/\.([a-z]+)$/); return end && CODE[end[1]] || null; };

  function every(text, pattern, slot, limit) { const out = []; for (const m of text.matchAll(pattern)) { const value = Array.isArray(slot) ? slot.map(function (s) { return m[s]; }).find(Boolean) : m[slot]; if (value) out.push(value); if (out.length >= (limit || 5000)) break; } return out; }

  function source_(text, language) {
    // Names only: the code's own wording never leaves this function.
    const page = language === "HTML";
    const plain = language === "Python" || language === "Ruby" || language === "Shell" ? text.replace(/^\s*#.*$/gm, "") : text.replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[;{}(),\s])\/\/.*$/gm, "$1");
    const functions = {
      Python: [/^\s*(?:async\s+)?(?:def|class)\s+(\w+)/gm, 1], Go: [/^func\s+(?:\([^)]*\)\s*)?(\w+)/gm, 1], Rust: [/\bfn\s+(\w+)/g, 1], PHP: [/\bfunction\s+(\w+)/g, 1], Ruby: [/^\s*def\s+([\w.?!]+)/gm, 1],
      Swift: [/\bfunc\s+(\w+)/g, 1], Kotlin: [/\bfun\s+(?:\w+\.)?(\w+)/g, 1], Lua: [/\bfunction\s+([\w.:]+)/g, 1], Godot: [/^\s*func\s+(\w+)/gm, 1],
      JavaScript: [/\bfunction\s*\*?\s*(\w+)|\b(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s*)?(?:function|\([^()]*\)\s*(?::[^=]+)?=>|\w+\s*=>)|\bclass\s+(\w+)/g, [1, 2, 3]]
    }[language === "TypeScript" || page ? "JavaScript" : language] || [/^[ \t]*(?:[\w<>[\],*&:]+[ \t]+)+\*?(\w+)[ \t]*\([^;{}()]*\)[^;{]*\{/gm, 1];
    const imports = { Python: [/^\s*(?:from\s+([\w.]+)\s+import|import\s+([\w.]+))/gm, [1, 2]], Go: [/^\s*(?:import\s+)?(?:\w+\s+)?"([\w./-]+)"\s*$/gm, 1], Java: [/^import\s+(?:static\s+)?([\w.]+)/gm, 1], Kotlin: [/^import\s+([\w.]+)/gm, 1], Rust: [/^\s*use\s+(\w+)/gm, 1], C: [/^\s*#include\s*[<"]([^>"]+)/gm, 1], "C++": [/^\s*#include\s*[<"]([^>"]+)/gm, 1], "C#": [/^using\s+([\w.]+)\s*;/gm, 1], Swift: [/^import\s+(\w+)/gm, 1], Dart: [/^import\s+'([^']+)/gm, 1] }[language] ||
      [/\bfrom\s*["']([^"']+)["']|\brequire\(\s*["']([^"']+)["']|\bimport\s*\(?\s*["']([^"']+)["']/g, [1, 2, 3]];
    const routes = every(plain, /(?:\b(?:app|router|server|api|bp|blueprint)\.|@\w+\.)(get|post|put|patch|delete|route)\(\s*["'`]([^"'`]+)["'`]/gi, 0).map(function (hit) { const m = hit.match(/(get|post|put|patch|delete|route)\(\s*["'`]([^"'`]+)/i); return (m[1].toLowerCase() === "route" ? "ANY" : m[1].toUpperCase()) + " " + m[2]; }).filter(function (row) { return / \//.test(row); });
    const out = { language: language, functions: unique(every(plain, functions[0], functions[1])), imports: unique(every(plain, imports[0], imports[1])), routes: unique(routes), forms: [], hosts: unique(every(text, /https?:\/\/([a-z0-9.-]+\.[a-z]{2,})/gi, 1).map(function (h) { return h.toLowerCase(); })) };
    if (page || /<form\b/i.test(text)) {
      const label = function (tag) { for (const key of ["aria-label", "placeholder", "name", "id"]) { const m = tag.match(new RegExp("\\b" + key + "\\s*=\\s*[\"']([^\"']+)", "i")); if (m) return hide(m[1]).slice(0, 60); } return null; };
      out.forms = every(text, /<form\b[\s\S]*?<\/form>/gi, 0, 200).map(function (form) { return every(form, /<(?:input|select|textarea)\b[^>]*>/gi, 0, 60).filter(function (tag) { return !/type\s*=\s*["']?(?:hidden|submit|button)/i.test(tag); }).map(label).filter(Boolean); }).filter(function (fields) { return fields.length; });
      out.buttons = unique(every(text, /<button\b[^>]*>([\s\S]*?)<\/button>/gi, 1, 300).map(function (b) { return hide(b.replace(/<[^>]*>/g, "").replace(/\s+/g, " ").trim()).slice(0, 60); }).filter(Boolean));
      const title = text.match(/<title[^>]*>([^<]*)/i);
      out.title = title ? hide(title[1].trim()).slice(0, 120) : null;
    }
    return out;
  }

  function data(value, text, name) {
    if (value === undefined) {
      const line = text.split(/\r?\n/)[0];
      const mark = line.split("\t").length > line.split(",").length ? "\t" : ",";
      return { format: "csv", label: "Table of data", tables: { [name.replace(/\.\w+$/, "") || "table"]: line.split(mark).map(function (cell) { return hide(cell.replace(/^"|"$/g, "").trim()).slice(0, 60); }) } };
    }
    if (value && (value.openapi || value.swagger)) {
      return { format: "openapi", label: "Description of a web service", routes: Object.keys(value.paths || {}).flatMap(function (path) { return Object.keys(value.paths[path] || {}).filter(function (m) { return /^(get|post|put|patch|delete|head|options)$/.test(m); }).map(function (m) { return m.toUpperCase() + " " + path; }); }).sort(), title: value.info && value.info.title || null };
    }
    if (value && value.log && Array.isArray(value.log.entries)) {
      const hosts = [];
      const routes = value.log.entries.map(function (entry) {
        const url = new URL(entry.request.url);
        hosts.push(url.hostname);
        return entry.request.method + " " + url.pathname.replace(/\/(\d+|[0-9a-f-]{16,})(?=\/|$)/gi, "/{id}");
      });
      return { format: "har", label: "Recording of web traffic", routes: unique(routes), hosts: unique(hosts), requests: routes.length };
    }
    const rows = Array.isArray(value) ? value : [value];
    const keys = unique(rows.slice(0, 5000).flatMap(function (row) { return row && typeof row === "object" ? Object.keys(row) : []; }));
    return { format: "json", label: "Data file", tables: keys.length ? { [name.replace(/\.\w+$/, "") || "data"]: keys } : {} };
  }

  function media(bytes) {
    const c = cursor(bytes, false);
    if (starts(bytes, "\x89PNG")) return { format: "png", label: "Picture", width: c.u32(16), height: c.u32(20) };
    if (starts(bytes, "GIF8")) { const l = cursor(bytes, true); return { format: "gif", label: "Picture", width: l.u16(6), height: l.u16(8) }; }
    if (bytes[0] === 0xff && bytes[1] === 0xd8) {
      for (let at = 2; at < bytes.length - 9;) { const mark = c.u8(at + 1); if (mark >= 0xc0 && mark <= 0xcf && [0xc4, 0xc8, 0xcc].indexOf(mark) === -1) return { format: "jpeg", label: "Picture", width: c.u16(at + 7), height: c.u16(at + 5) }; at += 2 + c.u16(at + 2); }
      return { format: "jpeg", label: "Picture" };
    }
    if (starts(bytes, "RIFF") && latin.decode(bytes.subarray(8, 12)) === "WAVE") {
      const l = cursor(bytes, true);
      for (let at = 12, rate = 0; at < bytes.length - 8;) { const id = latin.decode(bytes.subarray(at, at + 4)); const size = l.u32(at + 4); if (id === "fmt ") rate = l.u32(at + 16); if (id === "data" && rate) return { format: "wav", label: "Sound", seconds: Math.round(size / rate * 100) / 100 }; at += 8 + size + size % 2; }
      return { format: "wav", label: "Sound" };
    }
    if (latin.decode(bytes.subarray(4, 8)) === "ftyp") {
      const find = function (from, to, path) {
        for (let at = from; at + 8 <= to;) { const size = c.u32(at) || to - at; if (size < 8 && size !== 1) return null; const real = size === 1 ? c.u64(at + 8) : size; if (latin.decode(bytes.subarray(at + 4, at + 8)) === path[0]) return path.length === 1 ? at + 8 : find(at + 8, at + real, path.slice(1)); at += real; }
        return null;
      };
      const at = find(0, bytes.length, ["moov", "mvhd"]);
      return { format: "mp4", label: "Video", seconds: at === null ? null : Math.round((c.u8(at) ? c.u64(at + 24) / c.u32(at + 20) : c.u32(at + 16) / c.u32(at + 12)) * 100) / 100 };
    }
    return null;
  }

  function entropy(bytes) {
    const count = new Uint32Array(256);
    for (let i = 0; i < bytes.length; i += 1) count[bytes[i]] += 1;
    let total = 0;
    for (const n of count) if (n) total -= n / bytes.length * Math.log2(n / bytes.length);
    return Math.round(total * 1e4) / 1e4;
  }

  function readable(bytes, wanted) {
    const rows = [];
    const text = latin.decode(bytes);
    for (const match of text.matchAll(/[\x20-\x7e]{6,400}/g)) {
      const value = hide(match[0]);
      if (!wanted || value.toLowerCase().indexOf(wanted.toLowerCase()) !== -1) rows.push({ at: match.index, text: value });
      if (rows.length === 200) break;
    }
    return rows;
  }

  async function open(bytes, name) {
    const magic = bytes.length >= 4 ? cursor(bytes, false).u32(0) : 0;
    if (magic === 0x7f454c46) return elf(bytes);
    if (starts(bytes, "MZ")) return pe(bytes);
    if ([0xcefaedfe, 0xcffaedfe, 0xfeedface, 0xfeedfacf].indexOf(magic) !== -1 || (magic === 0xcafebabe && !/\.class$/i.test(name))) return macho(bytes);
    if (magic === 0x0061736d) return wasm(bytes);
    if (starts(bytes, "PK\x03\x04")) return zip(bytes);
    if (starts(bytes, "SQLite format 3\0")) return sqlite(bytes);
    if (starts(bytes, "GGUF") || (bytes[8] === 123 && cursor(bytes, true).u64(0) <= bytes.length - 8 && !bytes[7])) return models(bytes);
    if (starts(bytes, "dex\n")) { const found = dex(bytes); return { format: "dex", label: "Android code", classes: found.classes, methods: found.methods }; }
    const seen = media(bytes);
    if (seen) return seen;
    if (bytes.subarray(0, 4096).indexOf(0) !== -1) return null;
    const text = utf8.decode(bytes);
    if (/\.(json|har)$/i.test(name) || /^\s*[{[]/.test(text)) { try { return data(JSON.parse(text), text, name); } catch (error) { if (!codeKind(name)) throw error; } }
    if (/\.(csv|tsv)$/i.test(name)) return data(undefined, text, name);
    const language = codeKind(name) || (/^\s*<(?:!doctype html|html)/i.test(text) ? "HTML" : null);
    if (language) return Object.assign({ format: "code", label: language === "HTML" ? "Web page" : language + " code" }, source_(text, language));
    return { format: "text", label: "Text", lines: text.split("\n").length };
  }

  /** Read one file. The result holds names and numbers, not the file's own code or rows. */
  async function read(input, name) {
    const bytes = input instanceof Uint8Array ? input : new Uint8Array(input);
    if (!bytes.length) throw new Error("That file is empty.");
    if (bytes.length > LIMIT) throw new Error("That file is over 256 MB. Try a smaller one.");
    const digest = await crypto.subtle.digest("SHA-256", bytes);
    const report = { name: String(name || "file"), bytes: bytes.length, sha256: Array.from(new Uint8Array(digest)).map(function (b) { return b.toString(16).padStart(2, "0"); }).join(""), entropy: entropy(bytes), format: "unknown", label: "Unknown file", ran: false, warnings: [] };
    try { Object.assign(report, await open(bytes, report.name), { warnings: [] }); }
    catch (error) { report.warnings.push("Part of this file looks damaged or unusual: " + error.message); }
    return report;
  }

  const list = function (names, most) { const n = most || 12; return names.slice(0, n).join(", ") + (names.length > n ? " and " + (names.length - n) + " more" : ""); };

  /** Plain statements about a file, each with where it came from. */
  function facts(report) {
    const out = [];
    const say = function (kind, text, items) { out.push({ kind: kind, text: text, items: items || [], from: report.name + " (fingerprint " + report.sha256.slice(0, 12) + ")" }); };
    say("identity", "It is a " + report.label.replace(/^Description/, "description").replace(/^Recording/, "recording") + ", " + report.bytes.toLocaleString("en-US") + " bytes" + (report.processor ? ", for " + report.system + " on " + report.processor : "") + ".");
    if (report.title) say("title", "It calls itself \"" + report.title + "\".");
    if (report.android) {
      if (report.android.id) say("identity", "Its app ID is " + report.android.id + (report.android.version ? ", version " + report.android.version : "") + ".");
      if (report.android.screens.length) say("screens", "It has " + report.android.screens.length + " screens.", report.android.screens.map(function (s) { return s.split(".").pop(); }));
      if (report.android.permissions.length) say("permissions", "It asks for " + report.android.permissions.length + " permissions.", report.android.permissions.map(function (s) { return s.split(".").pop(); }));
    }
    if (report.forms && report.forms.length) report.forms.forEach(function (fields) { say("form", "It has a form asking for " + list(fields) + ".", fields); });
    if (report.buttons && report.buttons.length) say("buttons", "It has " + report.buttons.length + " kinds of button.", report.buttons);
    if (report.routes && report.routes.length) say("routes", "Its web service answers " + report.routes.length + " requests.", report.routes);
    Object.keys(report.tables || {}).forEach(function (name) { say("table", "It keeps \"" + name + "\" with " + list(report.tables[name]) + ".", [name].concat(report.tables[name])); });
    if (report.languages) say("code", "It has " + report.code_files + " code files: " + Object.keys(report.languages).map(function (l) { return report.languages[l] + " " + l; }).join(", ") + ".");
    if (report.functions && report.functions.length) say("functions", "It has " + report.functions.length + " named parts.", report.functions);
    if (report.libraries && report.libraries.length) say("needs", "It needs " + report.libraries.length + " outside libraries.", report.libraries);
    if (report.format === "code" || report.languages) if ((report.imports || []).length) say("needs", "It uses " + report.imports.length + " other pieces of code.", report.imports);
    if (report.exports && report.exports.length) say("offers", "It offers " + report.exports.length + " functions to other programs.", report.exports);
    if (report.hosts && report.hosts.length) say("hosts", "It mentions " + report.hosts.length + " web addresses.", report.hosts);
    if (report.classes) say("code", "It has " + report.classes.length + " classes and " + report.methods + " methods.", report.classes);
    if (report.tensors) say("model", "It is an AI model with " + report.tensors.toLocaleString("en-US") + " blocks of weights" + (report.parameters ? " and " + report.parameters.toLocaleString("en-US") + " numbers" : "") + ".");
    if (report.width) say("media", "It is " + report.width + " by " + report.height + " pixels.");
    if (report.seconds) say("media", "It lasts " + report.seconds + " seconds.");
    if (report.files) say("files", "It holds " + report.files.length + " files.", report.files.map(function (f) { return f.name; }));
    if (report.safety) say("safety", "Safety settings: " + Object.keys(report.safety).map(function (k) { const v = report.safety[k]; return k + " " + (v === null ? "unknown" : v === true ? "on" : v === false ? "off" : v); }).join("; ") + ".");
    if (report.entropy >= 7.2 && ["unknown", "elf", "pe", "mach-o"].indexOf(report.format) !== -1) say("packed", "Most of it is squeezed or scrambled, so there may be parts I can't see.");
    return out;
  }

  const TOPICS = [[/permission|access|allowed/, ["permissions"]], [/screen|page|activit/, ["screens", "title", "form", "buttons"]], [/form|field|ask|input|button|sign.?(up|in)|log.?in/, ["form", "buttons"]], [/route|api|request|endpoint|server|service/, ["routes"]], [/table|database|store|column|keep|save|schema/, ["table"]], [/librar|depend|need|use|import|package|built with/, ["needs"]], [/export|offer|provide/, ["offers"]], [/function|method|class|part|code|language/, ["code", "functions"]], [/address|host|website|connect|talk|send/, ["hosts", "routes"]], [/safe|secur|harden|protect/, ["safety", "permissions"]], [/file|inside|contain/, ["files"]], [/model|weight|ai\b/, ["model"]], [/encrypt|scrambl|pack|compress/, ["packed"]], [/size|big|long|wide|pixel|what (is|kind|type)|about/, ["identity", "title", "media", "model"]]];

  /** Answer from the facts only. Null means this reader does not know. */
  function answer(report, question) {
    const all = facts(report);
    const kinds = TOPICS.filter(function (topic) { return topic[0].test(question.toLowerCase()); }).flatMap(function (topic) { return topic[1]; });
    const hits = all.filter(function (fact) { return kinds.indexOf(fact.kind) !== -1; });
    if (kinds.indexOf("packed") !== -1 && !hits.some(function (h) { return h.kind === "packed"; })) return "It does not look scrambled. It scores " + report.entropy + " out of 8.";
    if (!hits.length) return null;
    return hits.map(function (fact) { return fact.text + (fact.items.length && ["form", "table"].indexOf(fact.kind) === -1 ? " " + list(fact.items, 15) + "." : ""); }).join("\n");
  }

  root.DreamReader = { read: read, facts: facts, answer: answer, readable: readable, hide: hide };
})(typeof globalThis !== "undefined" ? globalThis : this);
