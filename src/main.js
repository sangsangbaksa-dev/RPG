// 네온 구역 47 — 브라우저 1인칭 슈팅.
// 저사양 학교 컴퓨터 기준: 그림자 없음, 동적 조명 없음, 건물은 인스턴스 한 덩어리,
// 적 판정은 구(球) 수학으로 직접 한다(Raycaster로 메시를 훑지 않는다).
import * as THREE from 'three';
import { sfx, startMusic, setMuted } from './audio.js';

const $ = (id) => document.getElementById(id);
const rand = (a, b) => a + Math.random() * (b - a);
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

// ---------- 렌더러 ----------
const canvas = $('view');
let renderer;
try {
  renderer = new (globalThis.__n47Renderer || THREE.WebGLRenderer)({ canvas, antialias: false, powerPreference: 'low-power' });
} catch (e) {
  $('nogl').hidden = false;
  $('title').hidden = true;
  throw e;
}
const QUALITY = { low: 0.6, mid: 0.8, high: 1.0 };
let quality = localStorage.getItem('n47.quality') || 'auto';
let renderScale = quality === 'auto' ? 0.85 : QUALITY[quality];
function applySize() {
  const w = window.innerWidth, h = window.innerHeight;
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1) * renderScale);
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
}

const scene = new THREE.Scene();
const SKY = new THREE.Color(0x1a0d2e);
scene.background = SKY;
scene.fog = new THREE.Fog(0x1a0d2e, 40, 170);
const camera = new THREE.PerspectiveCamera(75, 1, 0.1, 400);
scene.add(new THREE.HemisphereLight(0x8fb7ff, 0x2a1030, 1.1));
const sun = new THREE.DirectionalLight(0xff9adf, 0.9);
sun.position.set(40, 80, 20);
scene.add(sun);

// ---------- 도시 ----------
const ARENA = 46; // 광장 반 폭(m)
const colliders = []; // {x, z, hw, hd, h}

function windowTexture() {
  const c = document.createElement('canvas');
  c.width = 64; c.height = 128;
  const g = c.getContext('2d');
  g.fillStyle = '#0b0f1c'; g.fillRect(0, 0, 64, 128);
  const tints = ['#5ef2ff', '#ff4fd8', '#ffd25e', '#9dff6a', '#ffffff'];
  for (let y = 4; y < 128; y += 8) {
    for (let x = 4; x < 64; x += 8) {
      if (Math.random() < 0.45) continue;
      g.globalAlpha = rand(0.25, 0.9);
      g.fillStyle = tints[(Math.random() * tints.length) | 0];
      g.fillRect(x, y, 4, 4);
    }
  }
  g.globalAlpha = 1;
  const t = new THREE.CanvasTexture(c);
  t.magFilter = THREE.NearestFilter;
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

function buildCity() {
  // 바닥: 광장 격자
  const fc = document.createElement('canvas');
  fc.width = fc.height = 64;
  const fg = fc.getContext('2d');
  fg.fillStyle = '#141526'; fg.fillRect(0, 0, 64, 64);
  fg.strokeStyle = '#2b2f55'; fg.lineWidth = 2; fg.strokeRect(1, 1, 62, 62);
  fg.fillStyle = '#3a2d6b'; fg.fillRect(30, 30, 4, 4);
  const ft = new THREE.CanvasTexture(fc);
  ft.wrapS = ft.wrapT = THREE.RepeatWrapping;
  ft.repeat.set(60, 60);
  ft.magFilter = THREE.NearestFilter;
  ft.colorSpace = THREE.SRGBColorSpace;
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(400, 400), new THREE.MeshLambertMaterial({ map: ft }));
  floor.rotation.x = -Math.PI / 2;
  scene.add(floor);

  // 광장 테두리 네온선
  const edge = new THREE.Mesh(new THREE.RingGeometry(ARENA - 0.4, ARENA, 4, 1),
    new THREE.MeshBasicMaterial({ color: 0x5ef2ff }));
  edge.rotation.x = -Math.PI / 2; edge.rotation.z = Math.PI / 4; edge.position.y = 0.02;
  edge.scale.set(Math.SQRT2, Math.SQRT2, 1);
  scene.add(edge);

  // 고층 건물: 인스턴스 한 덩어리(그리기 호출 1번)
  const tex = windowTexture();
  const box = new THREE.BoxGeometry(1, 1, 1);
  box.translate(0, 0.5, 0);
  const mat = new THREE.MeshBasicMaterial({ map: tex });
  const towers = [];
  for (let ring = 0; ring < 3; ring++) {
    const r = ARENA + 14 + ring * 26;
    const n = 14 + ring * 8;
    for (let i = 0; i < n; i++) {
      const a = (i / n) * Math.PI * 2 + rand(-0.08, 0.08);
      const w = rand(9, 16), d = rand(9, 16), h = rand(30, 90) + ring * 25;
      towers.push({ x: Math.cos(a) * r, z: Math.sin(a) * r, w, d, h });
    }
  }
  const inst = new THREE.InstancedMesh(box, mat, towers.length);
  const m = new THREE.Matrix4();
  towers.forEach((t, i) => {
    m.makeScale(t.w, t.h, t.d).setPosition(t.x, 0, t.z);
    inst.setMatrixAt(i, m);
  });
  inst.frustumCulled = false;
  scene.add(inst);
  // 창문이 건물 크기에 비례해 보이도록 UV 반복은 세계 좌표 대신 크게 한 번만 준다
  tex.repeat.set(2, 6);

  // 지붕 네온 띠
  const stripMat = [0x5ef2ff, 0xff4fd8, 0xffd25e].map((c) => new THREE.MeshBasicMaterial({ color: c }));
  const strip = new THREE.BoxGeometry(1, 0.6, 1);
  for (let k = 0; k < 3; k++) {
    const list = towers.filter((_, i) => i % 3 === k);
    const im = new THREE.InstancedMesh(strip, stripMat[k], list.length);
    list.forEach((t, i) => {
      m.makeScale(t.w + 0.3, 1, t.d + 0.3).setPosition(t.x, t.h - rand(2, 8), t.z);
      im.setMatrixAt(i, m);
    });
    im.frustumCulled = false;
    scene.add(im);
  }

  // 광장 안 엄폐물: 화물 상자와 낮은 벽
  const coverMat = new THREE.MeshLambertMaterial({ color: 0x3b4166 });
  const trimMat = new THREE.MeshBasicMaterial({ color: 0xff4fd8 });
  const spots = [];
  for (let i = 0; i < 16; i++) {
    let x, z;
    do { x = rand(-ARENA + 6, ARENA - 6); z = rand(-ARENA + 6, ARENA - 6); } while (Math.hypot(x, z) < 9);
    const wide = Math.random() < 0.5;
    spots.push({ x, z, w: wide ? rand(6, 10) : rand(2.5, 4), d: wide ? 1.4 : rand(2.5, 4), h: rand(1.4, 2.6) });
  }
  const cm = new THREE.InstancedMesh(box, coverMat, spots.length);
  const tm = new THREE.InstancedMesh(box, trimMat, spots.length);
  spots.forEach((s, i) => {
    m.makeScale(s.w, s.h, s.d).setPosition(s.x, 0, s.z); cm.setMatrixAt(i, m);
    m.makeScale(s.w + 0.05, 0.12, s.d + 0.05).setPosition(s.x, s.h - 0.25, s.z); tm.setMatrixAt(i, m);
    colliders.push({ x: s.x, z: s.z, hw: s.w / 2, hd: s.d / 2, h: s.h });
  });
  scene.add(cm, tm);

  // 하늘의 비행차: 상자 몇 개가 궤도를 돈다(충돌 없음, 분위기용)
  const carGeo = new THREE.BoxGeometry(3, 0.8, 1.4);
  const carMats = [0xffd25e, 0x5ef2ff, 0xff4fd8].map((c) => new THREE.MeshBasicMaterial({ color: c }));
  for (let i = 0; i < 14; i++) {
    const car = new THREE.Mesh(carGeo, carMats[i % 3]);
    car.userData = { r: rand(60, 120), y: rand(28, 70), s: rand(0.05, 0.14) * (i % 2 ? 1 : -1), a: rand(0, 6.28) };
    traffic.push(car);
    scene.add(car);
  }

  // 멀리 기상탑 같은 중앙 첨탑
  const spire = new THREE.Mesh(new THREE.CylinderGeometry(2, 8, 160, 6), new THREE.MeshBasicMaterial({ color: 0x241a40 }));
  spire.position.set(0, 80, -150);
  scene.add(spire);
  const beacon = new THREE.Mesh(new THREE.SphereGeometry(3, 8, 6), new THREE.MeshBasicMaterial({ color: 0xff4fd8 }));
  beacon.position.set(0, 162, -150);
  scene.add(beacon);
}
const traffic = [];

// 원과 상자 충돌을 밀어낸다(플레이어, 지상 적 공용)
function pushOut(p, r) {
  for (const c of colliders) {
    if (p.y > c.h + 0.1) continue;
    const dx = p.x - c.x, dz = p.z - c.z;
    const px = clamp(dx, -c.hw, c.hw), pz = clamp(dz, -c.hd, c.hd);
    const ox = dx - px, oz = dz - pz;
    const d2 = ox * ox + oz * oz;
    if (d2 < r * r) {
      if (d2 > 1e-6) {
        const d = Math.sqrt(d2), k = (r - d) / d;
        p.x += ox * k; p.z += oz * k;
      } else {
        // 상자 안에 들어온 경우: 가장 가까운 면으로
        const ex = c.hw - Math.abs(dx), ez = c.hd - Math.abs(dz);
        if (ex < ez) p.x = c.x + Math.sign(dx || 1) * (c.hw + r);
        else p.z = c.z + Math.sign(dz || 1) * (c.hd + r);
      }
    }
  }
  p.x = clamp(p.x, -ARENA + r, ARENA - r);
  p.z = clamp(p.z, -ARENA + r, ARENA - r);
}

// 시야를 막는 엄폐물이 있는지(적의 사격, 플레이어 탄 판정에 쓴다). 2D 선분-상자 교차.
function blockedDist(ox, oy, oz, dx, dy, dz, maxD) {
  let best = maxD;
  for (const c of colliders) {
    let t0 = 0, t1 = best;
    const sl = [[ox - c.x, dx, c.hw], [oz - c.z, dz, c.hd], [oy - c.h / 2, dy, c.h / 2]];
    let hit = true;
    for (const [o, d, h] of sl) {
      if (Math.abs(d) < 1e-6) { if (Math.abs(o) > h) { hit = false; break; } continue; }
      let a = (-h - o) / d, b = (h - o) / d;
      if (a > b) [a, b] = [b, a];
      t0 = Math.max(t0, a); t1 = Math.min(t1, b);
      if (t0 > t1) { hit = false; break; }
    }
    if (hit && t0 < best) best = t0;
  }
  return best;
}

// ---------- 무기 ----------
const WEAPONS = [
  { id: 'pistol', name: '펄스 권총', dmg: 22, rate: 0.28, auto: false, mag: Infinity, spread: 0.008, color: 0x5ef2ff, pierce: false },
  { id: 'rifle', name: '돌격 소총', dmg: 13, rate: 0.085, auto: true, mag: 36, reserve: 144, spread: 0.022, color: 0xffd25e, pierce: false },
  { id: 'rail', name: '레일건', dmg: 120, rate: 0.9, auto: false, mag: 5, reserve: 15, spread: 0, color: 0xff4fd8, pierce: true },
];

// 손에 든 총: 카메라에 붙은 상자 몇 개
const gun = new THREE.Group();
const gunBody = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.14, 0.55), new THREE.MeshLambertMaterial({ color: 0x2a2f4a }));
const gunGlow = new THREE.Mesh(new THREE.BoxGeometry(0.13, 0.03, 0.4), new THREE.MeshBasicMaterial({ color: 0x5ef2ff }));
gunGlow.position.set(0, 0.06, -0.02);
const flash = new THREE.Mesh(new THREE.PlaneGeometry(0.35, 0.35), new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.9, depthWrite: false }));
flash.position.set(0, 0.02, -0.38);
flash.visible = false;
gun.add(gunBody, gunGlow, flash);
gun.position.set(0.22, -0.2, -0.45);
camera.add(gun);
scene.add(camera);

// ---------- 적 ----------
const TYPES = {
  drone: { name: '감시 드론', hp: 40, speed: 7, r: 0.8, fly: true, fire: 2.2, dmg: 6, score: 100 },
  runner: { name: '보안 로봇', hp: 60, speed: 9.5, r: 0.7, fly: false, melee: 14, score: 120 },
  mech: { name: '중장갑 메크', hp: 260, speed: 3.2, r: 1.4, fly: false, fire: 2.2, burst: 3, dmg: 10, score: 400 },
  boss: { name: '경비 함선 아르고스', hp: 2200, speed: 4, r: 3.2, fly: true, fire: 0.9, burst: 6, dmg: 9, score: 3000 },
};
const geo = {
  sphere: new THREE.SphereGeometry(1, 8, 6),
  box: new THREE.BoxGeometry(1, 1, 1),
  cone: new THREE.ConeGeometry(1, 1, 6),
};
const mats = {
  shell: new THREE.MeshLambertMaterial({ color: 0x8a90b8 }),
  dark: new THREE.MeshLambertMaterial({ color: 0x2a2d44 }),
  eye: new THREE.MeshBasicMaterial({ color: 0xff3355 }),
  eyeCyan: new THREE.MeshBasicMaterial({ color: 0x5ef2ff }),
  hit: new THREE.MeshBasicMaterial({ color: 0xffffff }),
  bullet: new THREE.MeshBasicMaterial({ color: 0xff7a2e }),
};
function part(g, m, sx, sy, sz, x, y, z) {
  const p = new THREE.Mesh(geo[g], m);
  p.scale.set(sx, sy, sz); p.position.set(x, y, z);
  return p;
}
function makeModel(kind) {
  const g = new THREE.Group();
  if (kind === 'drone') {
    g.add(part('sphere', mats.shell, 0.7, 0.45, 0.7, 0, 0, 0));
    g.add(part('box', mats.dark, 1.8, 0.08, 0.2, 0, 0.1, 0));
    g.add(part('box', mats.dark, 0.2, 0.08, 1.8, 0, 0.1, 0));
    g.add(part('sphere', mats.eye, 0.2, 0.2, 0.2, 0, 0, 0.6));
  } else if (kind === 'runner') {
    g.add(part('box', mats.shell, 0.8, 0.9, 0.5, 0, 1.3, 0));
    g.add(part('box', mats.dark, 0.5, 0.4, 0.45, 0, 2.0, 0));
    g.add(part('box', mats.eyeCyan, 0.4, 0.08, 0.05, 0, 2.02, 0.24));
    g.add(part('box', mats.dark, 0.22, 0.85, 0.22, -0.22, 0.42, 0));
    g.add(part('box', mats.dark, 0.22, 0.85, 0.22, 0.22, 0.42, 0));
  } else if (kind === 'mech') {
    g.add(part('box', mats.shell, 2.2, 1.4, 1.8, 0, 2.3, 0));
    g.add(part('box', mats.dark, 0.6, 1.6, 0.6, -0.7, 0.8, 0));
    g.add(part('box', mats.dark, 0.6, 1.6, 0.6, 0.7, 0.8, 0));
    g.add(part('box', mats.dark, 0.4, 0.4, 1.4, -1.3, 2.4, 0.4));
    g.add(part('box', mats.dark, 0.4, 0.4, 1.4, 1.3, 2.4, 0.4));
    g.add(part('box', mats.eye, 1.2, 0.18, 0.05, 0, 2.6, 0.92));
  } else {
    g.add(part('sphere', mats.shell, 3.2, 1.3, 3.2, 0, 0, 0));
    g.add(part('cone', mats.dark, 1.4, 2.2, 1.4, 0, -1.6, 0));
    g.add(part('box', mats.dark, 8, 0.3, 0.8, 0, 0.4, 0));
    g.add(part('sphere', mats.eye, 0.7, 0.7, 0.7, 0, -0.2, 2.9));
  }
  return g;
}

const enemies = [];
const ebullets = [];
const pickups = [];
const tracers = [];
const bursts = [];

function spawnEnemy(kind) {
  const T = TYPES[kind];
  const a = rand(0, Math.PI * 2);
  const r = ARENA - 3;
  const e = {
    kind, T, hp: T.hp * hpScale(), maxHp: T.hp * hpScale(),
    pos: new THREE.Vector3(Math.cos(a) * r, T.fly ? rand(5, 9) : 0, Math.sin(a) * r),
    cd: rand(1.2, 2.5), burstLeft: 0, flash: 0, strafe: rand(-1, 1), bob: rand(0, 6),
    model: makeModel(kind),
  };
  if (kind === 'boss') e.pos.set(0, 14, -ARENA + 4);
  e.model.position.copy(e.pos);
  scene.add(e.model);
  enemies.push(e);
  return e;
}
function hpScale() { return 1 + Math.max(0, wave - 1) * 0.08; }

function enemyFire(e) {
  const from = e.pos.clone();
  from.y += e.T.fly ? 0 : (e.kind === 'mech' ? 2.4 : 1.5);
  const to = player.pos.clone(); to.y += 1.5;
  // 조금 앞을 노린다(웨이브가 올라갈수록 정확해짐)
  to.addScaledVector(player.vel, clamp(wave * 0.04, 0, 0.35));
  const dir = to.sub(from).normalize();
  dir.x += rand(-0.03, 0.03); dir.y += rand(-0.02, 0.02); dir.z += rand(-0.03, 0.03);
  const m = new THREE.Mesh(geo.sphere, mats.bullet);
  m.scale.setScalar(e.kind === 'boss' ? 0.35 : 0.22);
  m.position.copy(from);
  scene.add(m);
  ebullets.push({ m, vel: dir.multiplyScalar(e.kind === 'boss' ? 22 : 17), life: 5, dmg: e.T.dmg });
  sfx('enemyShot');
}

// ---------- 플레이어 ----------
const player = {
  pos: new THREE.Vector3(0, 0, 8), vel: new THREE.Vector3(), yaw: 0, pitch: 0,
  hp: 100, armor: 0, onGround: true, weapon: 0, cd: 0, reload: 0,
  ammo: WEAPONS.map((w) => w.mag), reserve: WEAPONS.map((w) => w.reserve ?? Infinity),
  owned: [true, false, false], hurt: 0, kick: 0,
};
const keys = {};
let mouseDown = false;
let wantFire = false;

// ---------- 게임 흐름 ----------
let state = 'title'; // title | play | pause | over
let wave = 0, score = 0, kills = 0, combo = 0, comboT = 0;
let waveQueue = [], spawnT = 0, breakT = 0;
let best = +(localStorage.getItem('n47.best') || 0);

function waveList(n) {
  const list = [];
  if (n % 5 === 0) { list.push('boss'); for (let i = 0; i < n / 2; i++) list.push('drone'); return list; }
  const drones = 3 + n, runners = Math.max(0, n - 1) * 2, mechs = Math.floor((n - 1) / 2);
  for (let i = 0; i < drones; i++) list.push('drone');
  for (let i = 0; i < runners; i++) list.push('runner');
  for (let i = 0; i < mechs; i++) list.push('mech');
  return list.sort(() => Math.random() - 0.5);
}
function startWave() {
  wave++;
  waveQueue = waveList(wave);
  spawnT = 0.3;
  banner(wave % 5 === 0 ? `웨이브 ${wave} · 경비 함선 접근` : `웨이브 ${wave}`);
  if (wave === 3) { player.owned[1] = true; toast('돌격 소총 확보 · 2번 키'); }
  if (wave === 6) { player.owned[2] = true; toast('레일건 확보 · 3번 키, 관통'); }
  sfx('wave');
}

function newGame() {
  for (const e of enemies) scene.remove(e.model);
  for (const b of ebullets) scene.remove(b.m);
  for (const p of pickups) scene.remove(p.m);
  enemies.length = ebullets.length = pickups.length = 0;
  Object.assign(player, { hp: 100, armor: 0, weapon: 0, cd: 0, reload: 0, hurt: 0, yaw: 0, pitch: 0 });
  player.pos.set(0, 0, 8); player.vel.set(0, 0, 0);
  player.ammo = WEAPONS.map((w) => w.mag);
  player.reserve = WEAPONS.map((w) => w.reserve ?? Infinity);
  player.owned = [true, false, false];
  wave = 0; score = 0; kills = 0; combo = 0;
  startWave(); // 켜자마자 바로 전투
  setState('play');
}

function setState(s) {
  state = s;
  $('title').hidden = s !== 'title';
  $('pause').hidden = s !== 'pause';
  $('over').hidden = s !== 'over';
  $('hud').hidden = s === 'title';
}

// ---------- 입력 ----------
function lock() { canvas.requestPointerLock?.(); }
document.addEventListener('pointerlockchange', () => {
  if (document.pointerLockElement !== canvas && state === 'play') setState('pause');
});
document.addEventListener('mousemove', (ev) => {
  if (document.pointerLockElement !== canvas || state !== 'play') return;
  const sens = 0.0022 * (+localStorage.getItem('n47.sens') || 1);
  player.yaw -= ev.movementX * sens;
  player.pitch = clamp(player.pitch - ev.movementY * sens, -1.45, 1.45);
});
document.addEventListener('mousedown', (ev) => {
  if (ev.button !== 0) return;
  if (state === 'play' && document.pointerLockElement === canvas) { mouseDown = true; wantFire = true; }
});
document.addEventListener('mouseup', (ev) => { if (ev.button === 0) mouseDown = false; });
document.addEventListener('wheel', (ev) => { if (state === 'play') cycleWeapon(ev.deltaY > 0 ? 1 : -1); });
document.addEventListener('keydown', (ev) => {
  keys[ev.code] = true;
  if (state !== 'play') return;
  if (ev.code === 'Digit1') switchWeapon(0);
  if (ev.code === 'Digit2') switchWeapon(1);
  if (ev.code === 'Digit3') switchWeapon(2);
  if (ev.code === 'KeyR') startReload();
  if (ev.code === 'KeyQ') cycleWeapon(1);
});
document.addEventListener('keyup', (ev) => { keys[ev.code] = false; });

function switchWeapon(i) {
  if (!player.owned[i] || player.weapon === i) return;
  player.weapon = i; player.reload = 0; player.cd = 0.25;
  gunGlow.material.color.setHex(WEAPONS[i].color);
  sfx('switch');
}
function cycleWeapon(d) {
  for (let k = 1; k <= 3; k++) {
    const i = (player.weapon + d * k + 3) % 3;
    if (player.owned[i]) { switchWeapon(i); return; }
  }
}
function startReload() {
  const w = WEAPONS[player.weapon];
  if (w.mag === Infinity || player.reload > 0) return;
  if (player.ammo[player.weapon] >= w.mag || player.reserve[player.weapon] <= 0) return;
  player.reload = w.id === 'rail' ? 1.6 : 1.2;
  sfx('reload');
}

// ---------- 사격 ----------
const _dir = new THREE.Vector3();
const _o = new THREE.Vector3();
function fire() {
  const w = WEAPONS[player.weapon];
  if (player.ammo[player.weapon] <= 0) { startReload(); if (player.reload <= 0) sfx('empty'); player.cd = 0.25; return; }
  player.ammo[player.weapon]--;
  player.cd = w.rate;
  player.kick = w.id === 'rail' ? 1 : 0.45;
  flash.visible = true; flash.userData.t = 0.05;
  sfx(w.id);
  camera.getWorldDirection(_dir);
  _dir.x += rand(-w.spread, w.spread); _dir.y += rand(-w.spread, w.spread); _dir.z += rand(-w.spread, w.spread);
  _dir.normalize();
  _o.copy(camera.position);
  const wall = blockedDist(_o.x, _o.y, _o.z, _dir.x, _dir.y, _dir.z, 200);
  // 구 판정: 가까운 순서로
  const hits = [];
  for (const e of enemies) {
    const c = e.pos.clone();
    c.y += e.T.fly ? 0 : (e.kind === 'mech' ? 1.8 : 1.1);
    const rr = e.kind === 'runner' ? 0.9 : e.T.r;
    const L = c.sub(_o);
    const tca = L.dot(_dir);
    if (tca < 0) continue;
    const d2 = L.lengthSq() - tca * tca;
    if (d2 > rr * rr) continue;
    const t = tca - Math.sqrt(rr * rr - d2);
    if (t < wall) hits.push({ e, t, head: d2 < (rr * 0.35) ** 2 });
  }
  hits.sort((a, b) => a.t - b.t);
  let endT = wall;
  for (const h of (w.pierce ? hits : hits.slice(0, 1))) {
    damageEnemy(h.e, w.dmg * (h.head ? 1.5 : 1), h.head);
    if (!w.pierce) endT = h.t;
  }
  const start = new THREE.Vector3(0.22, -0.16, -0.8).applyMatrix4(camera.matrixWorld);
  addTracer(start, _o.clone().addScaledVector(_dir, Math.min(endT, 120)), w.color, w.id === 'rail' ? 0.18 : 0.06);
  if (endT < 120 && !hits.length) addBurst(_o.clone().addScaledVector(_dir, endT), w.color, 4, 0.25);
}

const tracerMat = {};
function addTracer(a, b, color, life) {
  const g = new THREE.BufferGeometry().setFromPoints([a, b]);
  tracerMat[color] ??= new THREE.LineBasicMaterial({ color, transparent: true });
  const l = new THREE.Line(g, tracerMat[color]);
  scene.add(l);
  tracers.push({ l, life });
}
const burstGeo = new THREE.BoxGeometry(0.15, 0.15, 0.15);
const burstMats = {};
function addBurst(at, color, n, size) {
  burstMats[color] ??= new THREE.MeshBasicMaterial({ color });
  for (let i = 0; i < n; i++) {
    const m = new THREE.Mesh(burstGeo, burstMats[color]);
    m.position.copy(at);
    m.scale.setScalar(size * 6);
    scene.add(m);
    bursts.push({ m, v: new THREE.Vector3(rand(-6, 6), rand(1, 8), rand(-6, 6)), life: rand(0.3, 0.6) });
  }
}

function damageEnemy(e, dmg, head) {
  e.hp -= dmg;
  e.flash = 0.08;
  hitMarker(head);
  if (e.hp <= 0) killEnemy(e);
}
function killEnemy(e) {
  const i = enemies.indexOf(e);
  if (i < 0) return;
  enemies.splice(i, 1);
  scene.remove(e.model);
  addBurst(e.pos.clone().setY(e.pos.y + 1), e.kind === 'boss' ? 0xff4fd8 : 0xffd25e, e.kind === 'boss' ? 30 : 10, e.kind === 'boss' ? 0.6 : 0.3);
  sfx(e.kind === 'boss' || e.kind === 'mech' ? 'bigBoom' : 'boom');
  combo = comboT > 0 ? combo + 1 : 1;
  comboT = 2.5;
  const gain = Math.round(e.T.score * (1 + (combo - 1) * 0.25));
  score += gain; kills++;
  feed(`${e.T.name} 격파 +${gain}${combo > 1 ? ` · ${combo}연속` : ''}`);
  const roll = Math.random();
  if (e.kind === 'boss') { dropPickup(e.pos, 'hp'); dropPickup(e.pos.clone().setX(e.pos.x + 2), 'ammo'); dropPickup(e.pos.clone().setX(e.pos.x - 2), 'armor'); }
  else if (roll < 0.18) dropPickup(e.pos, 'hp');
  else if (roll < 0.36) dropPickup(e.pos, 'ammo');
  else if (roll < 0.42) dropPickup(e.pos, 'armor');
}

const pickupDefs = {
  hp: { color: 0x9dff6a, label: '수리 키트 +35' },
  ammo: { color: 0xffd25e, label: '탄창' },
  armor: { color: 0x5ef2ff, label: '방어막 +40' },
};
function dropPickup(at, kind) {
  const m = new THREE.Mesh(geo.box, new THREE.MeshBasicMaterial({ color: pickupDefs[kind].color }));
  m.scale.setScalar(0.6);
  m.position.set(clamp(at.x, -ARENA + 2, ARENA - 2), 0.8, clamp(at.z, -ARENA + 2, ARENA - 2));
  scene.add(m);
  pickups.push({ m, kind, life: 20 });
}

function hurtPlayer(dmg) {
  if (player.armor > 0) {
    const a = Math.min(player.armor, dmg * 0.7);
    player.armor -= a; dmg -= a;
  }
  player.hp -= dmg;
  player.hurt = 0.35;
  sfx('hurt');
  if (player.hp <= 0) gameOver();
}

function gameOver() {
  player.hp = 0;
  setState('over');
  document.exitPointerLock?.();
  if (score > best) { best = score; localStorage.setItem('n47.best', String(best)); }
  $('overStats').textContent = `웨이브 ${wave} · 격파 ${kills} · 점수 ${score.toLocaleString()} · 최고 ${best.toLocaleString()}`;
  sfx('bigBoom');
}

// ---------- HUD ----------
let feedT = 0;
function feed(t) { const f = $('feed'); f.textContent = t; f.classList.remove('show'); void f.offsetWidth; f.classList.add('show'); feedT = 2; }
function toast(t) { const el = $('toast'); el.textContent = t; el.classList.remove('show'); void el.offsetWidth; el.classList.add('show'); }
function banner(t) { const el = $('banner'); el.textContent = t; el.classList.remove('show'); void el.offsetWidth; el.classList.add('show'); }
let hmT = 0;
function hitMarker(head) { const h = $('hitmark'); h.classList.toggle('head', !!head); h.style.opacity = 1; hmT = 0.12; sfx(head ? 'head' : 'hit'); }
function drawHud() {
  $('hpFill').style.width = `${clamp(player.hp, 0, 100)}%`;
  $('arFill').style.width = `${clamp(player.armor, 0, 100)}%`;
  $('hpNum').textContent = Math.ceil(player.hp);
  const w = WEAPONS[player.weapon];
  $('wName').textContent = w.name;
  $('ammo').textContent = player.reload > 0 ? '재장전…' : w.mag === Infinity ? '∞' : `${player.ammo[player.weapon]} / ${player.reserve[player.weapon]}`;
  $('wave').textContent = `웨이브 ${wave}`;
  $('score').textContent = score.toLocaleString();
  $('left').textContent = `남은 적 ${enemies.length + waveQueue.length}`;
  $('vignette').style.opacity = player.hurt > 0 ? player.hurt * 2 : player.hp < 30 ? 0.35 : 0;
  const slots = document.querySelectorAll('#slots span');
  slots.forEach((s, i) => { s.classList.toggle('on', i === player.weapon); s.classList.toggle('off', !player.owned[i]); });
  const boss = enemies.find((e) => e.kind === 'boss');
  $('bossBar').hidden = !boss;
  if (boss) $('bossFill').style.width = `${(boss.hp / boss.maxHp) * 100}%`;
}

// ---------- 갱신 ----------
const _fwd = new THREE.Vector3(), _right = new THREE.Vector3();
function update(dt) {
  // 이동
  const speed = keys.ShiftLeft || keys.ShiftRight ? 10.5 : 7;
  _fwd.set(-Math.sin(player.yaw), 0, -Math.cos(player.yaw));
  _right.set(-_fwd.z, 0, _fwd.x);
  const mv = new THREE.Vector3();
  if (keys.KeyW || keys.ArrowUp) mv.add(_fwd);
  if (keys.KeyS || keys.ArrowDown) mv.sub(_fwd);
  if (keys.KeyD || keys.ArrowRight) mv.add(_right);
  if (keys.KeyA || keys.ArrowLeft) mv.sub(_right);
  if (mv.lengthSq() > 0) mv.normalize().multiplyScalar(speed);
  const accel = player.onGround ? 14 : 4;
  player.vel.x += (mv.x - player.vel.x) * Math.min(1, accel * dt);
  player.vel.z += (mv.z - player.vel.z) * Math.min(1, accel * dt);
  if (keys.Space && player.onGround) { player.vel.y = 7.2; player.onGround = false; sfx('jump'); }
  player.vel.y -= 20 * dt;
  player.pos.addScaledVector(player.vel, dt);
  // 바닥, 상자 위 착지
  let floorY = 0;
  for (const c of colliders) {
    if (Math.abs(player.pos.x - c.x) < c.hw + 0.2 && Math.abs(player.pos.z - c.z) < c.hd + 0.2 && player.pos.y >= c.h - 0.35) floorY = Math.max(floorY, c.h);
  }
  if (player.pos.y <= floorY) { player.pos.y = floorY; player.vel.y = 0; player.onGround = true; }
  else player.onGround = player.pos.y - floorY < 0.05;
  pushOut(player.pos, 0.45);

  camera.position.set(player.pos.x, player.pos.y + 1.65, player.pos.z);
  camera.rotation.set(player.pitch + player.kick * 0.03, player.yaw, 0, 'YXZ');
  player.kick = Math.max(0, player.kick - dt * 6);
  const bob = player.onGround ? Math.sin(performance.now() / 110) * Math.min(1, mv.length() / 7) * 0.012 : 0;
  gun.position.set(0.22, -0.2 + bob - player.kick * 0.02, -0.45 + player.kick * 0.06);
  if (flash.visible) { flash.userData.t -= dt; if (flash.userData.t <= 0) flash.visible = false; }

  // 사격
  player.cd -= dt;
  if (player.reload > 0) {
    player.reload -= dt;
    gun.rotation.x = -0.5 * Math.sin(Math.min(1, player.reload) * Math.PI);
    if (player.reload <= 0) {
      const w = WEAPONS[player.weapon];
      const need = w.mag - player.ammo[player.weapon];
      const take = Math.min(need, player.reserve[player.weapon]);
      player.ammo[player.weapon] += take; player.reserve[player.weapon] -= take;
      gun.rotation.x = 0;
    }
  } else if (player.cd <= 0 && (wantFire || (mouseDown && WEAPONS[player.weapon].auto))) {
    fire();
  }
  wantFire = false;

  // 웨이브
  if (waveQueue.length) {
    spawnT -= dt;
    const cap = 8 + Math.min(wave, 10);
    if (spawnT <= 0 && enemies.length < cap) { spawnEnemy(waveQueue.shift()); spawnT = Math.max(0.35, 1.3 - wave * 0.07); }
  } else if (!enemies.length) {
    if (breakT <= 0) { breakT = 4; banner(`웨이브 ${wave} 정리 · +${wave * 200}`); score += wave * 200; player.hp = Math.min(100, player.hp + 20); }
    breakT -= dt;
    if (breakT <= 0) startWave();
  }
  comboT -= dt;

  // 적
  const pp = player.pos;
  for (const e of enemies) {
    const T = e.T;
    const to = new THREE.Vector3(pp.x - e.pos.x, 0, pp.z - e.pos.z);
    const dist = to.length();
    to.normalize();
    e.bob += dt;
    if (T.fly) {
      // 거리를 두고 옆으로 돌며 쏜다
      const want = e.kind === 'boss' ? 22 : 13;
      const side = new THREE.Vector3(-to.z, 0, to.x).multiplyScalar(e.strafe);
      const v = to.clone().multiplyScalar(dist > want ? 1 : -0.6).add(side).normalize().multiplyScalar(T.speed);
      e.pos.addScaledVector(v, dt);
      e.pos.y = (e.kind === 'boss' ? 14 : 6.5) + Math.sin(e.bob * 1.7) * 1.2;
      if (Math.random() < dt * 0.4) e.strafe = rand(-1, 1);
      e.pos.x = clamp(e.pos.x, -ARENA + 1, ARENA - 1); e.pos.z = clamp(e.pos.z, -ARENA + 1, ARENA - 1);
    } else {
      const v = to.clone().multiplyScalar(T.speed * (e.kind === 'runner' && dist < 3 ? 0.4 : 1));
      if (e.kind === 'mech' && dist < 12) v.multiplyScalar(0);
      e.pos.addScaledVector(v, dt);
      pushOut(e.pos, T.r);
    }
    // 적끼리 겹치지 않게
    for (const o of enemies) {
      if (o === e) continue;
      const dx = e.pos.x - o.pos.x, dz = e.pos.z - o.pos.z;
      const d = Math.hypot(dx, dz), m = T.r + o.T.r;
      if (d > 0 && d < m && Math.abs(e.pos.y - o.pos.y) < 2) { e.pos.x += (dx / d) * (m - d) * 0.5; e.pos.z += (dz / d) * (m - d) * 0.5; }
    }
    // 공격
    e.cd -= dt;
    if (T.melee) {
      if (dist < 1.6 && e.cd <= 0) { hurtPlayer(T.melee); e.cd = 0.9; }
    } else if (e.cd <= 0) {
      const eyeY = e.pos.y + (T.fly ? 0 : 2.4);
      const dy = pp.y + 1.5 - eyeY;
      const dl = Math.hypot(pp.x - e.pos.x, dy, pp.z - e.pos.z);
      const clear = blockedDist(e.pos.x, eyeY, e.pos.z, (pp.x - e.pos.x) / dl, dy / dl, (pp.z - e.pos.z) / dl, dl) >= dl - 0.5;
      if (clear && dist < 60) {
        enemyFire(e);
        if (T.burst) {
          e.burstLeft = e.burstLeft > 0 ? e.burstLeft - 1 : T.burst - 1;
          e.cd = e.burstLeft > 0 ? 0.16 : T.fire * rand(0.8, 1.3);
        } else e.cd = T.fire * rand(0.8, 1.4);
      } else e.cd = 0.4;
    }
    e.model.position.copy(e.pos);
    e.model.rotation.y = Math.atan2(to.x, to.z);
    if (e.kind === 'runner') e.model.position.y = Math.abs(Math.sin(e.bob * 10)) * 0.12;
    // 맞으면 잠깐 하얗게
    if (e.flash > 0) {
      e.flash -= dt;
      e.model.traverse((m) => { if (m.isMesh) { m.userData.mat ??= m.material; m.material = e.flash > 0 ? mats.hit : m.userData.mat; } });
    }
  }

  // 적 탄
  for (let i = ebullets.length - 1; i >= 0; i--) {
    const b = ebullets[i];
    b.m.position.addScaledVector(b.vel, dt);
    b.life -= dt;
    const p = b.m.position;
    const dx = p.x - pp.x, dy = p.y - (pp.y + 1.1), dz = p.z - pp.z;
    let dead = b.life <= 0 || p.y < 0;
    if (!dead && dx * dx + dz * dz < 0.36 && Math.abs(dy) < 1.0) { hurtPlayer(b.dmg); dead = true; }
    if (!dead) for (const c of colliders) {
      if (Math.abs(p.x - c.x) < c.hw && Math.abs(p.z - c.z) < c.hd && p.y < c.h) { dead = true; break; }
    }
    if (dead) { scene.remove(b.m); ebullets.splice(i, 1); }
  }

  // 줍기
  for (let i = pickups.length - 1; i >= 0; i--) {
    const k = pickups[i];
    k.m.rotation.y += dt * 2; k.m.position.y = 0.8 + Math.sin(performance.now() / 300) * 0.15;
    k.life -= dt;
    if (Math.hypot(k.m.position.x - pp.x, k.m.position.z - pp.z) < 1.3) {
      if (k.kind === 'hp') player.hp = Math.min(100, player.hp + 35);
      if (k.kind === 'armor') player.armor = Math.min(100, player.armor + 40);
      if (k.kind === 'ammo') { player.reserve[1] += 36; player.reserve[2] += 3; }
      toast(pickupDefs[k.kind].label); sfx('pickup');
      k.life = 0;
    }
    if (k.life <= 0) { scene.remove(k.m); k.m.material.dispose(); pickups.splice(i, 1); }
  }

  // 효과
  for (let i = tracers.length - 1; i >= 0; i--) {
    const t = tracers[i]; t.life -= dt;
    if (t.life <= 0) { scene.remove(t.l); t.l.geometry.dispose(); tracers.splice(i, 1); }
  }
  for (let i = bursts.length - 1; i >= 0; i--) {
    const b = bursts[i]; b.life -= dt;
    b.v.y -= 18 * dt; b.m.position.addScaledVector(b.v, dt);
    b.m.scale.multiplyScalar(1 - dt * 2);
    if (b.life <= 0) { scene.remove(b.m); bursts.splice(i, 1); }
  }
  player.hurt = Math.max(0, player.hurt - dt);
  if (hmT > 0) { hmT -= dt; if (hmT <= 0) $('hitmark').style.opacity = 0; }
}

function updateAmbient(dt) {
  for (const c of traffic) {
    const u = c.userData; u.a += u.s * dt;
    c.position.set(Math.cos(u.a) * u.r, u.y, Math.sin(u.a) * u.r);
    c.rotation.y = -u.a + (u.s > 0 ? 0 : Math.PI);
  }
}

// ---------- 자동 화질: 프레임이 느리면 해상도를 낮춘다 ----------
let ftAvg = 16, ftN = 0;
function autoQuality(dt) {
  if (quality !== 'auto') return;
  ftAvg = ftAvg * 0.95 + dt * 1000 * 0.05;
  if (++ftN % 90 !== 0) return;
  if (ftAvg > 24 && renderScale > 0.5) { renderScale = Math.max(0.5, renderScale - 0.1); applySize(); }
  else if (ftAvg < 14 && renderScale < 1) { renderScale = Math.min(1, renderScale + 0.05); applySize(); }
}

// ---------- 루프 ----------
let last = performance.now(), fpsT = 0, frames = 0;
function loop(now) {
  const dt = Math.min(0.05, (now - last) / 1000);
  last = now;
  updateAmbient(dt);
  if (state === 'play') { update(dt); drawHud(); autoQuality(dt); }
  else if (state === 'title') {
    // 처음 화면: 광장 위를 천천히 돈다
    const a = now / 9000;
    camera.position.set(Math.cos(a) * 30, 14, Math.sin(a) * 30);
    camera.lookAt(0, 8, 0);
  }
  renderer.render(scene, camera);
  frames++; fpsT += dt;
  if (fpsT > 0.5) { $('fps').textContent = `${Math.round(frames / fpsT)} fps · ${Math.round(renderScale * 100)}%`; frames = 0; fpsT = 0; }
  requestAnimationFrame(loop);
}

// ---------- 시작 ----------
buildCity();
applySize();
window.addEventListener('resize', applySize);
$('best').textContent = best ? `최고 점수 ${best.toLocaleString()}` : '';
$('qualitySel').value = quality;
$('qualitySel').addEventListener('change', (ev) => {
  quality = ev.target.value; localStorage.setItem('n47.quality', quality);
  renderScale = quality === 'auto' ? 0.85 : QUALITY[quality]; applySize();
});
$('sens').value = localStorage.getItem('n47.sens') || 1;
$('sens').addEventListener('input', (ev) => localStorage.setItem('n47.sens', ev.target.value));
$('mute').addEventListener('change', (ev) => setMuted(ev.target.checked));
$('startBtn').addEventListener('click', () => { startMusic(); newGame(); lock(); });
$('resumeBtn').addEventListener('click', () => { setState('play'); lock(); });
$('againBtn').addEventListener('click', () => { newGame(); lock(); });
canvas.addEventListener('click', () => { if (state === 'play' && document.pointerLockElement !== canvas) lock(); });
setState('title');
requestAnimationFrame(loop);

// 점검용: 자동 테스트가 상태를 읽는다
window.__n47 = { get state() { return state; }, get wave() { return wave; }, get enemies() { return enemies.length; }, get hp() { return player.hp; }, newGame, fire, player, killAll: () => [...enemies].forEach(killEnemy), list: enemies, set trigger(v) { mouseDown = v; wantFire = v; }, camera, get score() { return score; } };
