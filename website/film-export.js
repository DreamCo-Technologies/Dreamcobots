// Turns a planned film and its sound into a video file on this device.
(function (root) {
  const wait = function (target, name, ms) { return new Promise(function (done) { const end = function () { clearTimeout(clock); target.removeEventListener(name, end); done(); }; const clock = setTimeout(end, ms); target.addEventListener(name, end); }); };

  async function pictureSetup(width, height, fps, bitrate) {
    if (typeof VideoEncoder === "undefined") return null;
    // Pictures larger than Full HD need the higher levels.
    const big = width * height > 1920 * 1088;
    for (const codec of big ? ["avc1.640033", "avc1.640034", "avc1.4d0033", "avc1.42e033"] : ["avc1.640028", "avc1.4d0028", "avc1.42e028", "avc1.42e01f"]) {
      const config = { codec: codec, width: width, height: height, framerate: fps, bitrate: bitrate, avc: { format: "avc" }, latencyMode: "quality" };
      try { if ((await VideoEncoder.isConfigSupported(config)).supported) return config; } catch (error) { /* try the next kind */ }
    }
    return null;
  }
  async function soundSetup(rate) {
    if (typeof AudioEncoder === "undefined") return null;
    for (const codec of ["mp4a.40.2", "opus"]) {
      const config = { codec: codec, sampleRate: rate, numberOfChannels: 2, bitrate: 192000 };
      try { if ((await AudioEncoder.isConfigSupported(config)).supported) return config; } catch (error) { /* try the next kind */ }
    }
    return null;
  }

  async function encodeSound(config, beat, seconds) {
    const samples = [];
    let extra = null, failed = null;
    const encoder = new AudioEncoder({ output: function (chunk, meta) { const data = new Uint8Array(chunk.byteLength); chunk.copyTo(data); samples.push({ data: data, duration: Math.round((chunk.duration || (config.codec === "opus" ? 20000 : 21333)) * beat.rate / 1e6) }); if (meta && meta.decoderConfig && meta.decoderConfig.description) { const d = meta.decoderConfig.description; extra = new Uint8Array(d.buffer ? d.buffer.slice(d.byteOffset, d.byteOffset + d.byteLength) : d); } }, error: function (error) { failed = error; } });
    encoder.configure(config);
    const size = 4800;
    const total = Math.round(seconds * beat.rate);
    for (let at = 0; at < total && !failed; at += size) {
      const n = Math.min(size, total - at);
      const both = new Float32Array(n * 2);
      both.set(beat.left.subarray(at, at + n), 0);
      both.set(beat.right.subarray(at, at + n), n);
      const data = new AudioData({ format: "f32-planar", sampleRate: beat.rate, numberOfFrames: n, numberOfChannels: 2, timestamp: Math.round(at / beat.rate * 1e6), data: both });
      encoder.encode(data);
      data.close();
      if (encoder.encodeQueueSize > 40) await new Promise(function (r) { setTimeout(r, 4); });
    }
    await encoder.flush();
    encoder.close();
    if (failed) throw failed;
    const aac = config.codec !== "opus";
    if (aac) samples.forEach(function (s) { s.duration = 1024; });
    return { codec: aac ? "aac" : "opus", config: extra || Uint8Array.of(0x11, 0x90), rate: beat.rate, bitrate: config.bitrate, samples: samples };
  }

  /**
   * options: { width, height, fps, media, progress(0..1), stopped() }
   * Returns { blob, type, seconds, frames, way }.
   */
  async function make(film, beat, options) {
    const set = Object.assign({ width: 1080, height: 1920, fps: 30, media: [], paint: null, progress: function () {}, stopped: function () { return false; } }, options);
    const canvas = document.createElement("canvas");
    canvas.width = set.width;
    canvas.height = set.height;
    const pen = canvas.getContext("2d", { alpha: false });
    const frames = Math.round(film.seconds * set.fps);
    const clips = set.media.filter(function (m) { return m.tagName === "VIDEO"; });
    const picture = await pictureSetup(set.width, set.height, set.fps, Math.round(set.width * set.height * set.fps * 0.13));
    const sound = picture && await soundSetup(beat.rate);
    if (!picture || !sound) return record(film, beat, set, canvas, pen);
    const samples = [];
    let extra = null, failed = null;
    const encoder = new VideoEncoder({ output: function (chunk, meta) { const data = new Uint8Array(chunk.byteLength); chunk.copyTo(data); samples.push({ data: data, at: chunk.timestamp, key: chunk.type === "key" }); if (meta && meta.decoderConfig && meta.decoderConfig.description) { const d = meta.decoderConfig.description; extra = new Uint8Array(d.buffer ? d.buffer.slice(d.byteOffset, d.byteOffset + d.byteLength) : d); } }, error: function (error) { failed = error; } });
    encoder.configure(picture);
    for (let i = 0; i < frames; i += 1) {
      if (failed) throw failed;
      if (set.stopped()) { encoder.close(); return null; }
      const t = i / set.fps;
      const scene = film.scenes.find(function (s) { return t < s.end; });
      const clip = scene && scene.media !== null ? set.media[scene.media] : null;
      if (clip && clips.indexOf(clip) !== -1 && clip.duration) { clip.currentTime = Math.min(clip.duration - 0.05, (t - scene.start + (scene.from || 0)) % clip.duration); await wait(clip, "seeked", 1500); }
      if (set.paint) set.paint(pen, set.width, set.height, t); else root.DreamMovie.draw(pen, set.width, set.height, film, t, set.media);
      const frame = new VideoFrame(canvas, { timestamp: Math.round(i * 1e6 / set.fps), duration: Math.round(1e6 / set.fps) });
      encoder.encode(frame, { keyFrame: i % (set.fps * 2) === 0 });
      frame.close();
      while (encoder.encodeQueueSize > 6) await new Promise(function (r) { setTimeout(r, 4); });
      if (i % 5 === 0) { set.progress(i / frames * 0.95); await new Promise(function (r) { setTimeout(r); }); }
    }
    await encoder.flush();
    encoder.close();
    if (failed) throw failed;
    if (samples.some(function (s, i) { return i && s.at <= samples[i - 1].at; })) throw new Error("This device gave the frames out of order.");
    samples.forEach(function (s) { s.duration = Math.round(90000 / set.fps); });
    const audio = await encodeSound(sound, beat, film.seconds);
    set.progress(1);
    return { blob: new Blob(root.DreamMp4.write({ width: set.width, height: set.height, config: extra, samples: samples }, audio), { type: "video/mp4" }), type: "mp4", seconds: film.seconds, frames: samples.length, way: "frame by frame" };
  }

  /** Older browsers: play it once and record the screen of the film. It takes as long as the film. */
  async function record(film, beat, set, canvas, pen) {
    const type = typeof MediaRecorder !== "undefined" && ["video/mp4;codecs=avc1.42E01E,mp4a.40.2", "video/mp4", "video/webm;codecs=vp9,opus", "video/webm"].find(function (t) { return MediaRecorder.isTypeSupported(t); });
    if (!type || !canvas.captureStream) throw new Error("This browser can't make video files. Try the newest Chrome or Safari.");
    const Sound = root.AudioContext || root.webkitAudioContext;
    const audio = new Sound({ sampleRate: beat.rate });
    await audio.resume();
    const data = audio.createBuffer(2, beat.left.length, beat.rate);
    data.copyToChannel(beat.left, 0);
    data.copyToChannel(beat.right, 1);
    const source = audio.createBufferSource();
    source.buffer = data;
    const out = audio.createMediaStreamDestination();
    source.connect(out);
    const parts = [];
    const recorder = new MediaRecorder(new MediaStream(canvas.captureStream(set.fps).getVideoTracks().concat(out.stream.getAudioTracks())), { mimeType: type, videoBitsPerSecond: 8e6 });
    recorder.ondataavailable = function (event) { if (event.data.size) parts.push(event.data); };
    const ended = new Promise(function (done) { recorder.onstop = done; });
    set.media.forEach(function (m) { if (m.tagName === "VIDEO") { m.loop = true; m.muted = true; m.play().catch(function () {}); } });
    recorder.start(1000);
    const start = audio.currentTime + 0.05;
    source.start(start);
    let count = 0;
    await new Promise(function (done) { const step = function () { const t = Math.max(0, audio.currentTime - start); if (set.paint) set.paint(pen, set.width, set.height, t); else root.DreamMovie.draw(pen, set.width, set.height, film, t, set.media); count += 1; set.progress(Math.min(1, t / film.seconds)); if (t >= film.seconds || set.stopped()) done(); else requestAnimationFrame(step); }; step(); });
    recorder.stop();
    await ended;
    set.media.forEach(function (m) { if (m.tagName === "VIDEO") m.pause(); });
    await audio.close();
    if (set.stopped()) return null;
    return { blob: new Blob(parts, { type: type.split(";")[0] }), type: type.indexOf("mp4") !== -1 ? "mp4" : "webm", seconds: film.seconds, frames: count, way: "recorded while playing" };
  }

  root.DreamFilmExport = { make: make };
})(window);
