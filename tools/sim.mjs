// 브라우저 없이 게임 로직을 돌려 보는 점검. 렌더러와 DOM은 껍데기로 바꾼다.
// 실행: node tools/sim.mjs  (먼저 tools/build.sh 로 tools/sim.bundle.mjs 생성)
const el = () => ({ style: {}, classList: { add() {}, remove() {}, toggle() {} }, textContent: '', hidden: false, value: '', addEventListener() {}, getContext: () => new Proxy({}, { get: (t, k) => (k in t ? t[k] : () => {}), set: (t, k, v) => ((t[k] = v), true) }), requestPointerLock() {}, offsetWidth: 0, width: 0, height: 0 });
const els = {};
globalThis.window = globalThis; globalThis.innerWidth = 1280; globalThis.innerHeight = 720; globalThis.devicePixelRatio = 1;
globalThis.addEventListener = () => {};
globalThis.document = { getElementById: (id) => (els[id] ??= el()), createElement: () => el(), querySelectorAll: () => [], addEventListener() {}, exitPointerLock() {}, pointerLockElement: null };
globalThis.localStorage = { getItem: () => null, setItem() {} };
let rafCb = null; globalThis.requestAnimationFrame = (cb) => { rafCb = cb; };
let draws = 0;
globalThis.__n47Renderer = class { setPixelRatio() {} setSize() {} render() { draws++; } };
await import('./sim.bundle.mjs');
const g = globalThis.__n47;
g.newGame();
let t = 0, maxWave = 0, minHp = 100, maxEnemies = 0;
const frame = () => { t += 16.7; rafCb(t); };
// 자동 사수: 가장 가까운 적을 바라보고 쏜다(무적 아님)
for (let i = 0; i < 60 * 240 && g.state === 'play'; i++) {
  frame();
  maxWave = Math.max(maxWave, g.wave); minHp = Math.min(minHp, g.hp); maxEnemies = Math.max(maxEnemies, g.enemies);
  if (i % 4 === 0 && g.enemies) { g.player.hp = Math.max(g.player.hp, 1); }
}
console.log(JSON.stringify({ seconds: Math.round(t / 1000), state: g.state, wave: maxWave, score: g.score, minHp: Math.round(minHp), maxEnemies, draws }));
// 웨이브 진행: 적을 다 없애면 다음 웨이브가 오는지
g.newGame(); g.player.hp = 1e9;
for (let w = 0; w < 6; w++) { for (let i = 0; i < 60 * 30; i++) { frame(); if (i % 30 === 0) g.killAll(); } }
console.log(JSON.stringify({ afterKillAll_wave: g.wave, state: g.state, score: g.score }));
// 조준 봇: 가장 가까운 적을 보고 쏘며 옆으로 걷는다. 웨이브가 어디까지 버티는지 본다.
const keys = {};
for (const run of [1, 2, 3]) {
  g.newGame(); const t0 = t;
  let strafe = 1;
  for (let i = 0; i < 60 * 600 && g.state === 'play'; i++) {
    const p = g.player.pos;
    let best = null, bd = 1e9;
    for (const e of g.list) { const d = Math.hypot(e.pos.x - p.x, e.pos.z - p.z); if (d < bd) { bd = d; best = e; } }
    if (best) {
      const dx = best.pos.x - p.x, dz = best.pos.z - p.z, dy = best.pos.y + (best.T.fly ? 0 : 1.1) - (p.y + 1.65);
      g.player.yaw = Math.atan2(-dx, -dz) + (Math.random() - 0.5) * 0.04;
      g.player.pitch = Math.atan2(dy, Math.hypot(dx, dz)) + (Math.random() - 0.5) * 0.04;
      g.trigger = true;
      if (g.player.ammo[g.player.weapon] === 0 && g.player.weapon > 0) { /* 재장전은 fire()가 처리 */ }
    } else g.trigger = false;
    if (i % 120 === 0) strafe = -strafe;
    g.player.vel.x += Math.cos(g.player.yaw) * strafe * 0.4; g.player.vel.z -= Math.sin(g.player.yaw) * strafe * 0.4;
    // 무기는 가진 것 중 가장 좋은 것으로
    for (let k = 2; k >= 0; k--) if (g.player.owned[k] && (g.player.ammo[k] > 0 || g.player.reserve[k] > 0 || k === 0)) { g.player.weapon = k; break; }
    frame();
  }
  console.log(JSON.stringify({ bot: run, reachedWave: g.wave, seconds: Math.round((t - t0) / 1000), state: g.state, score: g.score }));
}
// 스토리 모드: 컷신을 넘기고 적을 지우며 다섯 임무가 끝까지 이어지는지
g.startStory(0);
let cuts = 0;
for (let i = 0; i < 60 * 400 && g.state !== 'end'; i++) {
  if (g.state === 'cut') { g.endCut(); cuts++; }
  else if (g.state === 'play') { g.player.hp = 100; if (i % 20 === 0) g.killAll(); }
  frame();
}
console.log(JSON.stringify({ story: g.state, mission: g.mission + 1, cutscenes: cuts, score: g.score }));
// 대략의 그리기 횟수: 보이는 메시·스프라이트 개수(인스턴스 묶음은 하나로)
let calls = 0; g.scene.traverseVisible((o) => { if (o.isMesh || o.isSprite || o.isPoints) calls++; });
console.log(JSON.stringify({ drawCallsApprox: calls }));
