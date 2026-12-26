/*
 * Background music of FreeCell Coach.
 *
 * What this file does, exactly: it plays one of the five tunes of
 * static/audio in a loop, behind the game. FCMusic.set(n) plays tune n (1 to
 * 5) and FCMusic.set(0) stops the sound at once. Turning the music back on
 * goes on from the same place; another tune starts from its beginning.
 *
 * - Web Audio is used rather than an <audio> element because it loops without
 *   a gap: the files were made so that their end runs into their beginning.
 * - Only one tune is kept in memory, as decoded sound takes a lot of room.
 * - A browser may refuse any sound before the first click or key: the music
 *   then starts with that first action.
 * - Without a sound device, or if a file cannot be read, the game stays silent
 *   and shows no error.
 */
(() => {
  "use strict";

  const NAMES = ["Quiet evening", "Slow waltz", "Rainy window", "Starry sky", "Sunday morning"];
  const VOLUME = 0.22; // kept low: the music stays behind the game

  let context = null;
  let volume = null;
  let source = null;
  let playing = 0; // tune heard, or paused, at the moment
  let wanted = 0; // tune asked for, 0 for silence
  let request = 0;

  function stopSource() {
    if (!source) return;
    try { source.stop(); } catch (_) { /* never started */ }
    source.disconnect();
    source = null;
    playing = 0;
  }

  async function set(tune) {
    wanted = tune;
    const current = ++request;
    try {
      if (!wanted) {
        if (volume) volume.gain.value = 0;
        if (context) await context.suspend();
        return;
      }
      if (!context) {
        context = new AudioContext();
        volume = context.createGain();
        volume.connect(context.destination);
      }
      // Not awaited: it only settles once the browser allows sound.
      context.resume().catch(() => {});
      if (playing === wanted) {
        volume.gain.value = VOLUME;
        return;
      }
      stopSource();
      const response = await fetch(`/static/audio/tune-${wanted}.ogg`);
      if (!response.ok) return;
      const sound = await context.decodeAudioData(await response.arrayBuffer());
      if (current !== request) return; // another choice was made meanwhile
      source = context.createBufferSource();
      source.buffer = sound;
      source.loop = true;
      source.connect(volume);
      volume.gain.value = VOLUME;
      source.start();
      playing = wanted;
    } catch (_) { /* no sound: the game goes on */ }
  }

  function wake() {
    if (wanted && context && context.state === "suspended") context.resume().catch(() => {});
  }
  document.addEventListener("pointerdown", wake, true);
  document.addEventListener("keydown", wake, true);

  window.FCMusic = {
    names: NAMES,
    set,
    /** State for the tests. */
    status: () => ({ wanted, playing, state: context ? context.state : "none", loop: Boolean(source?.loop) }),
  };
})();
