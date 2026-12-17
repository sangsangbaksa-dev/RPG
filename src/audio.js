// 소리는 파일 없이 WebAudio로 즉석에서 만든다(다운로드 0바이트).
let ctx = null, master = null, muted = false;
function ac() {
  if (!ctx) {
    const C = window.AudioContext || window.webkitAudioContext;
    if (!C) return null;
    ctx = new C();
    master = ctx.createGain();
    master.gain.value = 0.35;
    master.connect(ctx.destination);
  }
  if (ctx.state === 'suspended') ctx.resume();
  return ctx;
}
export function setMuted(m) { muted = m; if (master) master.gain.value = m ? 0 : 0.35; }

let noiseBuf = null;
function noise(c) {
  if (noiseBuf) return noiseBuf;
  noiseBuf = c.createBuffer(1, c.sampleRate * 0.5, c.sampleRate);
  const d = noiseBuf.getChannelData(0);
  for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
  return noiseBuf;
}
function tone(type, f0, f1, dur, vol, delay = 0) {
  const c = ac(); if (!c || muted) return;
  const t = c.currentTime + delay;
  const o = c.createOscillator(), g = c.createGain();
  o.type = type;
  o.frequency.setValueAtTime(f0, t);
  o.frequency.exponentialRampToValueAtTime(Math.max(20, f1), t + dur);
  g.gain.setValueAtTime(vol, t);
  g.gain.exponentialRampToValueAtTime(0.001, t + dur);
  o.connect(g).connect(master);
  o.start(t); o.stop(t + dur + 0.02);
}
function hiss(dur, vol, freq, q = 1) {
  const c = ac(); if (!c || muted) return;
  const t = c.currentTime;
  const s = c.createBufferSource(); s.buffer = noise(c);
  const f = c.createBiquadFilter(); f.type = 'bandpass'; f.frequency.value = freq; f.Q.value = q;
  const g = c.createGain();
  g.gain.setValueAtTime(vol, t);
  g.gain.exponentialRampToValueAtTime(0.001, t + dur);
  s.connect(f).connect(g).connect(master);
  s.start(t); s.stop(t + dur);
}

// 같은 소리가 한 프레임에 겹치면 귀가 아프니 간격을 둔다
const lastAt = {};
const SOUNDS = {
  pistol: () => { tone('square', 900, 180, 0.09, 0.25); hiss(0.05, 0.2, 3000); },
  rifle: () => { tone('sawtooth', 500, 120, 0.06, 0.18); hiss(0.05, 0.25, 2000); },
  rail: () => { tone('sine', 1800, 60, 0.45, 0.4); tone('square', 120, 40, 0.3, 0.3); hiss(0.25, 0.3, 5000, 0.5); },
  enemyShot: () => tone('triangle', 420, 200, 0.12, 0.08),
  hit: () => tone('square', 1400, 1200, 0.03, 0.1),
  head: () => { tone('square', 1900, 1700, 0.05, 0.14); tone('sine', 2600, 2600, 0.06, 0.08, 0.03); },
  boom: () => { hiss(0.35, 0.45, 500, 0.7); tone('sine', 140, 40, 0.3, 0.35); },
  bigBoom: () => { hiss(0.9, 0.6, 300, 0.5); tone('sine', 90, 25, 0.8, 0.5); },
  hurt: () => { tone('sawtooth', 160, 70, 0.18, 0.3); hiss(0.1, 0.2, 800); },
  reload: () => { tone('square', 300, 300, 0.04, 0.12); tone('square', 520, 520, 0.05, 0.12, 0.25); },
  empty: () => tone('square', 220, 220, 0.03, 0.12),
  switch: () => tone('triangle', 600, 900, 0.07, 0.12),
  pickup: () => { tone('sine', 660, 660, 0.08, 0.18); tone('sine', 990, 990, 0.1, 0.18, 0.07); },
  jump: () => tone('sine', 220, 330, 0.08, 0.06),
  wave: () => { tone('sawtooth', 220, 220, 0.25, 0.12); tone('sawtooth', 330, 330, 0.25, 0.12, 0.18); tone('sawtooth', 440, 440, 0.4, 0.12, 0.36); },
};
export function sfx(name) {
  const now = performance.now();
  if (now - (lastAt[name] || 0) < 35) return;
  lastAt[name] = now;
  SOUNDS[name]?.();
}

// 낮게 깔리는 도시 소음: 베이스 드론 하나와 느린 아르페지오
let musicOn = false;
export function startMusic() {
  const c = ac(); if (!c || musicOn) return;
  musicOn = true;
  const drone = c.createOscillator(), dg = c.createGain(), lp = c.createBiquadFilter();
  drone.type = 'sawtooth'; drone.frequency.value = 55;
  lp.type = 'lowpass'; lp.frequency.value = 220;
  dg.gain.value = 0.06;
  drone.connect(lp).connect(dg).connect(master);
  drone.start();
  const notes = [220, 261.6, 329.6, 392, 329.6, 261.6, 196, 246.9];
  let i = 0;
  setInterval(() => { if (!muted) tone('triangle', notes[i % notes.length], notes[i % notes.length], 0.35, 0.035); i++; }, 380);
}
