// DreamCo's own MP4 file writer: takes encoded picture and sound pieces and packs them into one video file.
(function (root) {
  const join = function (parts) { const out = new Uint8Array(parts.reduce(function (n, p) { return n + p.length; }, 0)); let at = 0; parts.forEach(function (p) { out.set(p, at); at += p.length; }); return out; };
  const text = function (s) { return Uint8Array.from(s, function (c) { return c.charCodeAt(0); }); };
  const u8 = function () { return Uint8Array.from(arguments); };
  const u16 = function (n) { return u8(n >> 8 & 255, n & 255); };
  const u32 = function (n) { return u8(n >>> 24, n >>> 16 & 255, n >>> 8 & 255, n & 255); };
  const box = function (name) { const body = join(Array.prototype.slice.call(arguments, 1)); return join([u32(body.length + 8), text(name), body]); };
  const full = function (name, version, flags) { return box.apply(null, [name, u8(version, 0, flags >> 8, flags & 255)].concat(Array.prototype.slice.call(arguments, 3))); };
  const zeros = function (n) { return new Uint8Array(n); };
  const MATRIX = join([u32(65536), zeros(12), u32(65536), zeros(12), u32(0x40000000)]);

  function esds(config, bitrate) {
    const tag = function (id, body) { return join([u8(id, body.length), body]); };
    return full("esds", 0, 0, tag(3, join([u16(1), u8(0), tag(4, join([u8(0x40, 0x15, 0, 0, 0), u32(bitrate), u32(bitrate), tag(5, config)])), tag(6, u8(2))])));
  }

  function runs(values) { const out = []; values.forEach(function (v) { const last = out[out.length - 1]; if (last && last[1] === v) last[0] += 1; else out.push([1, v]); }); return join([u32(out.length)].concat(out.map(function (r) { return join([u32(r[0]), u32(r[1])]); }))); }

  /**
   * video: { width, height, config, samples: [{ data, duration (1/90000 s), key }] }
   * audio: { codec: "aac" or "opus", config, rate, bitrate, samples: [{ data, duration (in samples) }] }
   */
  function write(video, audio) {
    const tracks = [video, audio].filter(Boolean);
    const length = function (track) { return track.samples.reduce(function (n, s) { return n + s.duration; }, 0); };
    const scale = function (track) { return track === video ? 90000 : track.rate; };
    const seconds = Math.max.apply(null, tracks.map(function (t) { return length(t) / scale(t); }));
    // About one second of picture, then one second of sound, so players can start straight away.
    const chunks = [];
    const place = tracks.map(function () { return { at: 0, time: 0, chunks: [] }; });
    for (let second = 1; place.some(function (p, i) { return p.at < tracks[i].samples.length; }); second += 1) tracks.forEach(function (track, i) {
      const p = place[i];
      const from = p.at;
      while (p.at < track.samples.length && p.time < second * scale(track)) { p.time += track.samples[p.at].duration; p.at += 1; }
      if (p.at > from) { p.chunks.push({ count: p.at - from, order: chunks.length }); chunks.push(track.samples.slice(from, p.at).map(function (s) { return s.data; })); }
    });
    const sizes = chunks.map(function (c) { return c.reduce(function (n, d) { return n + d.length; }, 0); });
    const build = function (start) {
      const offsets = [];
      sizes.reduce(function (at, size) { offsets.push(at); return at + size; }, start);
      const traks = tracks.map(function (track, i) {
        const picture = track === video;
        const entry = picture
          ? box("avc1", zeros(6), u16(1), zeros(16), u16(video.width), u16(video.height), u32(0x480000), u32(0x480000), u32(0), u16(1), zeros(32), u16(24), u16(65535), box("avcC", video.config), box("colr", text("nclx"), u16(1), u16(1), u16(1), u8(0)))
          : box(audio.codec === "opus" ? "Opus" : "mp4a", zeros(6), u16(1), zeros(8), u16(2), u16(16), u32(0), u32(audio.rate * 65536), audio.codec === "opus" ? box("dOps", u8(0, 2), u16(audio.skip || 312), u32(48000), u16(0), u8(0)) : esds(audio.config, audio.bitrate));
        const list = place[i].chunks;
        const map = list.map(function (c, n) { return [n + 1, c.count]; }).filter(function (c, n, all) { return !n || all[n - 1][1] !== c[1]; });
        const parts = [full("stsd", 0, 0, u32(1), entry), full("stts", 0, 0, runs(track.samples.map(function (s) { return s.duration; }))),
          full("stsc", 0, 0, u32(map.length), join(map.map(function (m) { return join([u32(m[0]), u32(m[1]), u32(1)]); }))),
          full("stsz", 0, 0, u32(0), u32(track.samples.length), join(track.samples.map(function (s) { return u32(s.data.length); }))),
          full("stco", 0, 0, u32(list.length), join(list.map(function (c) { return u32(offsets[c.order]); })))];
        if (picture) { const keys = track.samples.map(function (s, n) { return s.key ? n + 1 : 0; }).filter(Boolean); parts.push(full("stss", 0, 0, u32(keys.length), join(keys.map(u32)))); }
        return box("trak",
          full("tkhd", 0, 3, zeros(8), u32(i + 1), u32(0), u32(Math.round(length(track) / scale(track) * 1000)), zeros(8), u16(0), u16(0), u16(picture ? 0 : 256), u16(0), MATRIX, u32(picture ? video.width * 65536 : 0), u32(picture ? video.height * 65536 : 0)),
          box("mdia", full("mdhd", 0, 0, zeros(8), u32(scale(track)), u32(length(track)), u16(0x55c4), u16(0)), full("hdlr", 0, 0, u32(0), text(picture ? "vide" : "soun"), zeros(12), text("DreamCo\0")),
            box("minf", picture ? full("vmhd", 0, 1, zeros(8)) : full("smhd", 0, 0, zeros(4)), box("dinf", full("dref", 0, 0, u32(1), full("url ", 0, 1))), box.apply(null, ["stbl"].concat(parts)))));
      });
      return box.apply(null, ["moov", full("mvhd", 0, 0, zeros(8), u32(1000), u32(Math.round(seconds * 1000)), u32(65536), u16(256), zeros(10), MATRIX, zeros(24), u32(tracks.length + 1))].concat(traks));
    };
    const head = box("ftyp", text("isom"), u32(512), text("isomiso2avc1mp41"));
    const start = head.length + build(0).length + 8;
    const total = sizes.reduce(function (a, b) { return a + b; }, 0);
    return [head, build(start), u32(total + 8), text("mdat")].concat(chunks.flat());
  }

  root.DreamMp4 = { write: write };
})(typeof globalThis !== "undefined" ? globalThis : this);
