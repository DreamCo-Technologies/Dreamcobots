// Makes beats away from the page so it never freezes.
importScripts("beat-engine.js");
self.onmessage = function (event) {
  const job = event.data;
  try {
    const beat = self.DreamBeats.render(job.recipe, { mute: job.mute, progress: function (part) { self.postMessage({ id: job.id, progress: part }); } });
    const send = [beat.left.buffer, beat.right.buffer];
    self.DreamBeats.PARTS.forEach(function (part) { beat.stems[part].forEach(function (side) { send.push(side.buffer); }); });
    self.postMessage({ id: job.id, beat: beat }, send);
  } catch (error) { self.postMessage({ id: job.id, error: error.message }); }
};
