// 네온 구역 47 — 브라우저 1인칭 슈팅.
// 저사양 학교 컴퓨터 기준: 그림자 없음, 동적 조명 없음, 건물은 인스턴스 한 덩어리,
// 적 판정은 구(球) 수학으로 직접 한다(Raycaster로 메시를 훑지 않는다).
import * as THREE from 'three';
import { MISSIONS, CAST } from './story.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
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
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.15;
// 화질 단계: 해상도 배율과 발광 효과(fx) 켜기 여부
const QUALITY = { low: 0.6, mid: 0.8, high: 1.0 };
let quality = localStorage.getItem('n47.quality') || 'auto';
let renderScale = quality === 'auto' ? 0.85 : QUALITY[quality];
let fx = quality !== 'low';
const fxObjects = []; // 발광 스프라이트처럼 '낮음'에서 끄는 것들
function applyFx() { for (const o of fxObjects) o.visible = fx; }
function applySize() {
  const w = window.innerWidth, h = window.innerHeight;
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1) * renderScale);
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
  if (typeof sizeComposer === 'function') sizeComposer();
}

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x0d0620);
scene.fog = new THREE.Fog(0x2a1240, 45, 190);
const camera = new THREE.PerspectiveCamera(75, 1, 0.1, 400);
scene.add(new THREE.HemisphereLight(0x8fb7ff, 0x2a1030, 1.1));
const sun = new THREE.DirectionalLight(0xff9adf, 0.9);
sun.position.set(40, 80, 20);
scene.add(sun);

// ---------- 가벼운 발광: 블룸 후처리 대신 더하기 합성 스프라이트 ----------
const glowTex = (() => {
  const c = document.createElement('canvas'); c.width = c.height = 64;
  const g = c.getContext('2d');
  const gr = g.createRadialGradient?.(32, 32, 0, 32, 32, 32);
  if (gr) {
    gr.addColorStop(0, 'rgba(255,255,255,1)'); gr.addColorStop(0.25, 'rgba(255,255,255,.55)');
    gr.addColorStop(0.6, 'rgba(255,255,255,.12)'); gr.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = gr; g.fillRect(0, 0, 64, 64);
  }
  return new THREE.CanvasTexture(c);
})();
const glowMats = {};
function glowMat(color, opacity = 1) {
  const k = color + ':' + opacity;
  return (glowMats[k] ??= new THREE.SpriteMaterial({ map: glowTex, color, transparent: true, opacity, blending: THREE.AdditiveBlending, depthWrite: false, fog: false }));
}
function glow(color, size, opacity = 1, optional = true) {
  const s = new THREE.Sprite(glowMat(color, opacity));
  s.scale.setScalar(size);
  if (optional) fxObjects.push(s);
  return s;
}

// 하늘: 정점 색 그라데이션 구 하나 + 별 점 하나 = 그리기 2번
function buildSky() {
  const g = new THREE.SphereGeometry(320, 24, 12);
  const pos = g.attributes.position, col = [];
  const top = new THREE.Color(0x05030f), mid = new THREE.Color(0x2a0f4a), low = new THREE.Color(0xa0246e);
  const c = new THREE.Color();
  for (let i = 0; i < pos.count; i++) {
    const y = pos.getY(i) / 320;
    if (y > 0.25) c.copy(mid).lerp(top, Math.min(1, (y - 0.25) / 0.6));
    else c.copy(low).lerp(mid, Math.max(0, (y + 0.05) / 0.3));
    col.push(c.r, c.g, c.b);
  }
  g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  const sky = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.BackSide, fog: false, depthWrite: false }));
  sky.renderOrder = -1;
  scene.add(sky);
  const sp = [];
  for (let i = 0; i < 400; i++) {
    const a = rand(0, Math.PI * 2), y = rand(0.25, 1);
    const r = Math.sqrt(1 - y * y);
    sp.push(Math.cos(a) * r * 300, y * 300, Math.sin(a) * r * 300);
  }
  const sg = new THREE.BufferGeometry(); sg.setAttribute('position', new THREE.Float32BufferAttribute(sp, 3));
  const stars = new THREE.Points(sg, new THREE.PointsMaterial({ color: 0xc8d8ff, size: 1.6, sizeAttenuation: false, fog: false }));
  scene.add(stars); fxObjects.push(stars);
  // 침공 균열: 하늘에 붉게 갈라진 고리
  const rift = new THREE.Mesh(new THREE.RingGeometry(30, 38, 32), new THREE.MeshBasicMaterial({ color: 0xff2a6d, transparent: true, opacity: 0.55, blending: THREE.AdditiveBlending, depthWrite: false, fog: false, side: THREE.DoubleSide }));
  rift.position.set(-60, 230, -180); rift.lookAt(0, 0, 0);
  scene.add(rift); ambient.rift = rift;
  const riftGlow = glow(0xff2a6d, 140, 0.6); riftGlow.position.copy(rift.position); scene.add(riftGlow);
}
const ambient = { rift: null, ships: [], beams: [] };

// 하늘에 떠 있는 침공 모함: 합친 형상 하나 + 붉은 등
function buildMotherships() {
  const parts = [];
  const add = (geo, x, y, z) => { geo.translate(x, y, z); parts.push(geo); };
  add(new THREE.CylinderGeometry(10, 16, 6, 6), 0, 0, 0);
  add(new THREE.BoxGeometry(46, 2, 7), 0, -1, 0);
  add(new THREE.BoxGeometry(7, 2, 34), 0, -1, 0);
  add(new THREE.ConeGeometry(6, 10, 6), 0, -7, 0);
  const hull = mergeGeometries(parts.map((g) => g.toNonIndexed()));
  const mat = new THREE.MeshLambertMaterial({ color: 0x1b1730 });
  const spots = [[0, -12, 0, 20], [22, -1, 0, 7], [-22, -1, 0, 7], [0, -1, 16, 7], [0, -1, -16, 7]];
  for (let i = 0; i < 3; i++) {
    const ship = new THREE.Group();
    ship.add(new THREE.Mesh(hull, mat));
    for (const [x, y, z, s] of spots) { const l = glow(i === 1 ? 0xff4fd8 : 0xff2a3d, s, 0.9, false); l.position.set(x, y, z); ship.add(l); }
    ship.userData = { r: 120 + i * 35, a: i * 2.1, s: 0.012 + i * 0.004, y: 105 + i * 18 };
    ship.scale.setScalar(1 + i * 0.25);
    scene.add(ship); ambient.ships.push(ship);
  }
}

// 로봇이 내려올 때 하늘에서 꽂히는 빛기둥
const beamGeo = new THREE.CylinderGeometry(0.5, 1.4, 80, 8, 1, true); beamGeo.translate(0, 40, 0);
const beamMat = new THREE.MeshBasicMaterial({ color: 0xff4fd8, transparent: true, opacity: 0.8, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide, fog: false });
function dropBeam(x, z) {
  const m = new THREE.Mesh(beamGeo, beamMat.clone());
  m.position.set(x, 0, z);
  scene.add(m);
  ambient.beams.push({ m, life: 0.7 });
}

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
  const bg = glow(0xff4fd8, 40, 0.8); bg.position.copy(beacon.position); scene.add(bg);

  // 건물 벽의 세로 네온 간판: 인스턴스 하나, 색은 인스턴스마다
  const signGeo = new THREE.PlaneGeometry(1, 1);
  const signs = new THREE.InstancedMesh(signGeo, new THREE.MeshBasicMaterial({ fog: true }), 60);
  const palette = [0x5ef2ff, 0xff4fd8, 0xffd25e, 0x9dff6a, 0xff2a6d].map((c) => new THREE.Color(c).multiplyScalar(1.6));
  const q = new THREE.Object3D();
  for (let i = 0; i < 60; i++) {
    const t = towers[(i * 7) % towers.length];
    const ang = Math.atan2(-t.z, -t.x);
    const off = Math.max(t.w, t.d) / 2 + 0.3;
    q.position.set(t.x + Math.cos(ang) * off, rand(8, Math.min(t.h - 6, 50)), t.z + Math.sin(ang) * off);
    q.lookAt(0, q.position.y, 0);
    const tall = Math.random() < 0.6;
    q.scale.set(tall ? rand(1.2, 2) : rand(5, 9), tall ? rand(8, 16) : rand(1.5, 2.5), 1);
    q.updateMatrix();
    signs.setMatrixAt(i, q.matrix);
    signs.setColorAt(i, palette[i % palette.length]);
  }
  signs.frustumCulled = false;
  scene.add(signs);

  // 바닥 빛 웅덩이: 엄폐물 네온이 바닥에 번진 것처럼(더하기 합성, 인스턴스 하나)
  const pool = new THREE.InstancedMesh(new THREE.CircleGeometry(1, 16), new THREE.MeshBasicMaterial({ map: glowTex, color: 0xff4fd8, transparent: true, opacity: 0.35, blending: THREE.AdditiveBlending, depthWrite: false }), spots.length + 4);
  spots.forEach((sp, i) => {
    q.position.set(sp.x, 0.03, sp.z); q.rotation.set(-Math.PI / 2, 0, 0); q.scale.set(sp.w + 3, sp.d + 3, 1); q.updateMatrix();
    pool.setMatrixAt(i, q.matrix);
  });
  for (let k = 0; k < 4; k++) {
    q.position.set(k % 2 ? 0 : (k ? -1 : 1) * 30, 0.03, k % 2 ? (k === 1 ? 30 : -30) : 0); q.scale.set(14, 14, 1); q.updateMatrix();
    pool.setMatrixAt(spots.length + k, q.matrix);
  }
  scene.add(pool); fxObjects.push(pool);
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

// 손에 든 총: 무기마다 금속 몸체 한 덩어리 + 네온 한 덩어리 (그리기 두 번)
const gunMetal = new THREE.MeshLambertMaterial({ color: 0x3a3f5c });
function gunPart(list, geo, x, y, z, rx = 0) { if (rx) geo.rotateX(rx); geo.translate(x, y, z); list.push(geo.toNonIndexed()); }
function makeGun(id, color) {
  const m = [], n = [];
  const B = (w, h, d) => new THREE.BoxGeometry(w, h, d);
  const Cy = (r, l) => new THREE.CylinderGeometry(r, r, l, 10);
  if (id === 'pistol') {
    gunPart(m, B(0.06, 0.15, 0.08), 0, -0.09, 0.07, 0.25);
    gunPart(m, B(0.075, 0.075, 0.3), 0, 0.01, -0.06);
    gunPart(m, B(0.06, 0.03, 0.12), 0, -0.04, -0.02);
    gunPart(m, Cy(0.02, 0.08), 0, 0.01, -0.24, Math.PI / 2);
    gunPart(n, B(0.078, 0.012, 0.22), 0, 0.05, -0.07);
    gunPart(n, Cy(0.026, 0.015), 0, 0.01, -0.28, Math.PI / 2);
  } else if (id === 'rifle') {
    gunPart(m, B(0.085, 0.1, 0.48), 0, 0, -0.05);
    gunPart(m, Cy(0.022, 0.26), 0, 0.01, -0.42, Math.PI / 2);
    gunPart(m, B(0.05, 0.17, 0.07), 0, -0.12, -0.08, -0.2);
    gunPart(m, B(0.055, 0.14, 0.07), 0, -0.1, 0.1, 0.3);
    gunPart(m, B(0.06, 0.09, 0.2), 0, -0.02, 0.28);
    gunPart(m, Cy(0.03, 0.16), 0, 0.085, -0.04, Math.PI / 2);
    gunPart(n, B(0.09, 0.012, 0.36), 0, 0.04, -0.1);
    gunPart(n, Cy(0.032, 0.02), 0, 0.085, -0.125, Math.PI / 2);
    gunPart(n, B(0.012, 0.03, 0.06), 0.045, -0.12, -0.08);
  } else {
    gunPart(m, B(0.11, 0.12, 0.55), 0, 0, -0.08);
    gunPart(m, B(0.06, 0.15, 0.08), 0, -0.12, 0.08, 0.25);
    gunPart(m, B(0.07, 0.1, 0.18), 0, -0.01, 0.27);
    gunPart(m, B(0.02, 0.02, 0.5), 0.045, 0.075, -0.25);
    gunPart(m, B(0.02, 0.02, 0.5), -0.045, 0.075, -0.25);
    for (const z of [-0.12, -0.24, -0.36]) gunPart(n, Cy(0.07, 0.025), 0, 0.02, z, Math.PI / 2);
    gunPart(n, B(0.008, 0.008, 0.46), 0, 0.075, -0.26);
  }
  const g = new THREE.Group();
  g.add(new THREE.Mesh(mergeGeometries(m), gunMetal));
  g.add(new THREE.Mesh(mergeGeometries(n), new THREE.MeshBasicMaterial({ color })));
  g.userData.muzzle = id === 'pistol' ? -0.3 : id === 'rifle' ? -0.56 : -0.56;
  return g;
}
const gun = new THREE.Group();
const flash = new THREE.Mesh(new THREE.PlaneGeometry(0.3, 0.3), new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.9, depthWrite: false, blending: THREE.AdditiveBlending }));
const flashGlow = glow(0xffffff, 0.7, 0.9, false);
flash.visible = flashGlow.visible = false;
gun.add(flash, flashGlow);
gun.position.set(0.22, -0.2, -0.45);
camera.add(gun);
scene.add(camera);

// ---------- 적 ----------
const TYPES = {
  drone: { name: '침공 드론', hp: 40, speed: 7, r: 0.8, fly: true, fire: 2.2, dmg: 6, score: 100 },
  runner: { name: '강습 안드로이드', hp: 60, speed: 9.5, r: 0.7, fly: false, melee: 14, score: 120 },
  mech: { name: '강철 워커', hp: 260, speed: 3.2, r: 1.4, fly: false, fire: 2.2, burst: 3, dmg: 10, score: 400 },
  boss: { name: '침공 모선 아르고스', hp: 2200, speed: 4, r: 3.2, fly: true, fire: 0.9, burst: 6, dmg: 9, score: 3000 },
};
const geo = {
  sphere: new THREE.SphereGeometry(1, 8, 6),
  box: new THREE.BoxGeometry(1, 1, 1),
  cone: new THREE.ConeGeometry(1, 1, 6),
};
const mats = {
  body: new THREE.MeshLambertMaterial({ vertexColors: true }),
  neon: new THREE.MeshBasicMaterial({ vertexColors: true }),
  hit: new THREE.MeshBasicMaterial({ color: 0xffffff }),
};
const C = { shell: 0x6b7096, dark: 0x22243a, plate: 0x3d4166, red: 0xff2a3d, pink: 0xff4fd8, cyan: 0x5ef2ff, gold: 0xffd25e };
// 부품 목록을 정점 색 형상 하나로 합친다
function bake(list) {
  const out = list.map(([g, color, sx, sy, sz, x, y, z, ry = 0]) => {
    const m = geo[g].clone().toNonIndexed();
    m.scale(sx, sy, sz); if (ry) m.rotateY(ry); m.translate(x, y, z);
    const c = new THREE.Color(color), n = m.attributes.position.count, a = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) { a[i * 3] = c.r; a[i * 3 + 1] = c.g; a[i * 3 + 2] = c.b; }
    m.setAttribute('color', new THREE.BufferAttribute(a, 3));
    m.deleteAttribute('uv');
    return m;
  });
  return mergeGeometries(out);
}
const MODELS = {
  drone: {
    body: [['sphere', C.shell, 0.7, 0.42, 0.7, 0, 0, 0], ['box', C.dark, 1.9, 0.1, 0.22, 0, 0.12, 0], ['box', C.dark, 0.22, 0.1, 1.9, 0, 0.12, 0], ['cone', C.plate, 0.35, 0.5, 0.35, 0, -0.45, 0]],
    neon: [['box', C.pink, 1.2, 0.04, 0.05, 0, 0.2, 0.6], ['sphere', C.red, 0.2, 0.2, 0.2, 0, 0, 0.62], ['box', C.cyan, 0.3, 0.05, 0.3, 0.95, 0.15, 0], ['box', C.cyan, 0.3, 0.05, 0.3, -0.95, 0.15, 0]],
    eye: [0, 0, 0.7, 1.6, C.red],
  },
  runner: {
    body: [['box', C.shell, 0.8, 0.9, 0.5, 0, 1.3, 0], ['box', C.dark, 0.5, 0.42, 0.45, 0, 2.0, 0], ['box', C.dark, 0.22, 0.85, 0.22, -0.22, 0.42, 0], ['box', C.dark, 0.22, 0.85, 0.22, 0.22, 0.42, 0],
      ['box', C.plate, 0.2, 0.75, 0.2, -0.55, 1.35, 0.1], ['box', C.plate, 0.2, 0.75, 0.2, 0.55, 1.35, 0.1]],
    neon: [['box', C.cyan, 0.42, 0.08, 0.05, 0, 2.02, 0.24], ['box', C.pink, 0.06, 0.6, 0.05, 0, 1.35, 0.26], ['box', C.pink, 0.24, 0.05, 0.24, -0.22, 0.02, 0], ['box', C.pink, 0.24, 0.05, 0.24, 0.22, 0.02, 0]],
    eye: [0, 2.02, 0.3, 1.1, C.cyan],
  },
  mech: {
    body: [['box', C.shell, 2.2, 1.4, 1.8, 0, 2.3, 0], ['box', C.dark, 0.6, 1.6, 0.6, -0.7, 0.8, 0], ['box', C.dark, 0.6, 1.6, 0.6, 0.7, 0.8, 0],
      ['box', C.dark, 0.4, 0.4, 1.6, -1.3, 2.4, 0.4], ['box', C.dark, 0.4, 0.4, 1.6, 1.3, 2.4, 0.4], ['box', C.plate, 1.6, 0.3, 1.4, 0, 3.15, -0.1]],
    neon: [['box', C.red, 1.3, 0.18, 0.05, 0, 2.6, 0.92], ['box', C.gold, 0.12, 0.12, 0.12, -1.3, 2.4, 1.25], ['box', C.gold, 0.12, 0.12, 0.12, 1.3, 2.4, 1.25], ['box', C.pink, 2.25, 0.06, 1.85, 0, 1.75, 0]],
    eye: [0, 2.6, 1.0, 2.6, C.red],
  },
  boss: {
    body: [['sphere', C.shell, 3.2, 1.3, 3.2, 0, 0, 0], ['cone', C.dark, 1.4, 2.2, 1.4, 0, -1.6, 0], ['box', C.dark, 8, 0.3, 0.8, 0, 0.4, 0], ['box', C.dark, 0.8, 0.3, 8, 0, 0.4, 0], ['box', C.plate, 2, 0.8, 2, 0, 1.2, 0]],
    neon: [['sphere', C.red, 0.7, 0.7, 0.7, 0, -0.2, 2.9], ['box', C.pink, 8.2, 0.08, 0.1, 0, 0.6, 0.4], ['box', C.pink, 0.1, 0.08, 8.2, 0.4, 0.6, 0], ['box', C.cyan, 3.3, 0.1, 3.3, 0, -0.1, 0, Math.PI / 4]],
    eye: [0, -0.2, 3.3, 7, C.red],
  },
};
for (const k in MODELS) { MODELS[k].bodyGeo = bake(MODELS[k].body); MODELS[k].neonGeo = bake(MODELS[k].neon); }
function makeModel(kind) {
  const M = MODELS[kind];
  const g = new THREE.Group();
  const body = new THREE.Mesh(M.bodyGeo, mats.body);
  g.add(body, new THREE.Mesh(M.neonGeo, mats.neon));
  const [x, y, z, size, color] = M.eye;
  const e = glow(color, size, 0.9, false); e.position.set(x, y, z); g.add(e);
  g.userData.body = body;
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
    kind, T, hp: T.hp * hpScale() * (kind === 'boss' ? bossHpMul : 1), maxHp: T.hp * hpScale() * (kind === 'boss' ? bossHpMul : 1),
    pos: new THREE.Vector3(Math.cos(a) * r, T.fly ? rand(5, 9) : 0, Math.sin(a) * r),
    cd: rand(1.2, 2.5), burstLeft: 0, flash: 0, strafe: rand(-1, 1), bob: rand(0, 6),
    model: makeModel(kind),
  };
  if (kind === 'boss') e.pos.set(0, 14, -ARENA + 4);
  e.model.position.copy(e.pos);
  scene.add(e.model);
  enemies.push(e);
  if (kind !== 'boss') dropBeam(e.pos.x, e.pos.z);
  return e;
}
function hpScale() { return mode === 'story' ? 1 + mi * 0.12 : 1 + Math.max(0, wave - 1) * 0.08; }

function enemyFire(e) {
  const from = e.pos.clone();
  from.y += e.T.fly ? 0 : (e.kind === 'mech' ? 2.4 : 1.5);
  const to = player.pos.clone(); to.y += 1.5;
  // 조금 앞을 노린다(웨이브가 올라갈수록 정확해짐)
  to.addScaledVector(player.vel, clamp(wave * 0.04, 0, 0.35));
  const dir = to.sub(from).normalize();
  dir.x += rand(-0.03, 0.03); dir.y += rand(-0.02, 0.02); dir.z += rand(-0.03, 0.03);
  const m = new THREE.Sprite(glowMat(e.kind === 'boss' ? 0xff4fd8 : 0xff7a2e));
  m.scale.setScalar(e.kind === 'boss' ? 1.6 : 1.1);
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
const gunModels = WEAPONS.map((w) => { const g = makeGun(w.id, w.color); g.visible = false; gun.add(g); return g; });
function showGun() { gunModels.forEach((g, i) => { g.visible = i === player.weapon; }); const z = gunModels[player.weapon].userData.muzzle; flash.position.set(0, 0.015, z); flashGlow.position.set(0, 0.015, z); flashGlow.material.color.setHex(WEAPONS[player.weapon].color); }
showGun();
const keys = {};
let mouseDown = false;
let wantFire = false;

// ---------- 게임 흐름 ----------
let state = 'title'; // title | cut | play | pause | over | end
let mode = 'story'; // story | endless
let mi = 0, wi = 0, bossHpMul = 1;
let wave = 0, score = 0, kills = 0, combo = 0, comboT = 0;
let waveQueue = [], spawnT = 0, breakT = 0;
let best = +(localStorage.getItem('n47.best') || 0);
let saved = clamp(+(localStorage.getItem('n47.mission') || 0), 0, MISSIONS.length - 1);
let endlessOpen = localStorage.getItem('n47.endless') === '1';
const KIND = { d: 'drone', r: 'runner', m: 'mech', B: 'boss' };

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
  if (mode === 'story') {
    const M = MISSIONS[mi], codes = [...M.waves[wi]];
    waveQueue = codes.filter((c) => c !== 'B').map((c) => KIND[c]).sort(() => Math.random() - 0.5);
    if (codes.includes('B')) { waveQueue.unshift('boss'); banner('침공 모선 아르고스 강하'); }
    else banner(`${M.title} · ${wi + 1} / ${M.waves.length}`);
    radio(M.radio?.[wi]);
  } else {
    waveQueue = waveList(wave);
    banner(wave % 5 === 0 ? `무한 방어 ${wave} · 모선 접근` : `무한 방어 ${wave}`);
    if (wave === 3) { player.owned[1] = true; toast('돌격 소총 확보 · 2번 키'); }
    if (wave === 6) { player.owned[2] = true; toast('레일건 확보 · 3번 키, 관통'); }
  }
  spawnT = 0.3;
  sfx('wave');
}
function waveCleared() {
  if (mode === 'story' && ++wi >= MISSIONS[mi].waves.length) return missionDone();
  startWave();
}
function clearField() {
  for (const e of enemies) scene.remove(e.model);
  for (const b of ebullets) scene.remove(b.m);
  for (const p of pickups) scene.remove(p.m);
  enemies.length = ebullets.length = pickups.length = 0;
  waveQueue = []; breakT = 0;
}
function resetPlayer() {
  Object.assign(player, { hp: 100, armor: 0, weapon: 0, cd: 0, reload: 0, hurt: 0, yaw: 0, pitch: 0, kick: 0 });
  player.pos.set(0, 0, 8); player.vel.set(0, 0, 0);
  player.ammo = WEAPONS.map((w) => w.mag);
  player.reserve = WEAPONS.map((w) => w.reserve ?? Infinity);
  player.owned = [true, false, false];
  showGun();
}
function applySky(sky) {
  scene.fog.color.setHex(sky?.fog ?? 0x2a1240);
  renderer.toneMappingExposure = 1.15 * (sky?.tint ?? 1);
}
function startStory(m) {
  mode = 'story'; score = 0; kills = 0; combo = 0;
  mi = m; beginMission();
}
function beginMission() {
  const M = MISSIONS[mi];
  wi = 0; wave = mi * 2; bossHpMul = M.bossHp || 1;
  clearField(); resetPlayer(); applySky(M.sky);
  for (let k = 0; k <= mi; k++) if (MISSIONS[k].unlock != null) player.owned[MISSIONS[k].unlock] = true;
  $('obj').textContent = M.goal;
  document.exitPointerLock?.();
  playCut(M.intro, `임무 ${mi + 1} · ${M.title}`, M.sub, () => {
    if (M.unlock != null) toast(M.unlock === 1 ? '돌격 소총 지급 · 2번 키' : '레일건 지급 · 3번 키, 관통');
    startWave(); setState('play'); lock();
  });
}
function missionDone() {
  const M = MISSIONS[mi];
  score += 1000 + Math.round(player.hp) * 10;
  if (score > best) { best = score; localStorage.setItem('n47.best', String(best)); }
  document.exitPointerLock?.();
  clearField();
  if (!M.ending) { saved = mi + 1; localStorage.setItem('n47.mission', String(saved)); }
  playCut(M.outro, '임무 완료', `${M.title} · 점수 ${score.toLocaleString()}`, () => {
    if (M.ending) {
      endlessOpen = true; localStorage.setItem('n47.endless', '1');
      saved = 0; localStorage.setItem('n47.mission', '0');
      $('endStats').textContent = `격파 ${kills} · 점수 ${score.toLocaleString()}`;
      setState('end');
    } else { mi++; beginMission(); }
  });
}
function startEndless() {
  mode = 'endless'; score = 0; kills = 0; combo = 0; wave = 0; bossHpMul = 1;
  clearField(); resetPlayer(); applySky(null);
  $('obj').textContent = '끝없이 내려오는 침공 기체를 막아라';
  startWave();
  setState('play');
}
const newGame = startEndless; // 점검 스크립트 호환

// 컷신: 화자 이름 + 한 글자씩 찍히는 대사
let cut = null;
function playCut(lines, head, sub, done) {
  cut = { lines, i: -1, shown: 0, done };
  $('cutHead').textContent = head; $('cutSub').textContent = sub;
  setState('cut');
  nextLine();
}
function renderLine() { $('line').textContent = cut.lines[cut.i][1].slice(0, Math.floor(cut.shown)); }
function nextLine() {
  if (!cut) return;
  if (cut.i >= 0 && Math.floor(cut.shown) < cut.lines[cut.i][1].length) { cut.shown = 999; renderLine(); return; }
  if (++cut.i >= cut.lines.length) return endCut();
  const sp = CAST[cut.lines[cut.i][0]] || CAST[''];
  $('who').textContent = sp.name; $('who').style.color = sp.color;
  $('line').classList.toggle('narr', !sp.name);
  $('cutStep').textContent = `${cut.i + 1} / ${cut.lines.length}`;
  cut.shown = 0; renderLine();
  sfx('switch');
}
function endCut() { const d = cut?.done; cut = null; d?.(); }
function updateCut(dt) {
  if (!cut || cut.i < 0) return;
  const L = cut.lines[cut.i][1];
  if (cut.shown < L.length) { cut.shown += dt * 38; renderLine(); }
}
let radioT = 0;
function radio(t) {
  if (!t) return;
  $('radioTxt').textContent = t;
  $('radio').classList.add('on'); radioT = 6;
}

function setState(s) {
  state = s;
  $('title').hidden = s !== 'title';
  $('pause').hidden = s !== 'pause';
  $('over').hidden = s !== 'over';
  $('end').hidden = s !== 'end';
  $('dialog').hidden = s !== 'cut';
  $('hud').hidden = s === 'title' || s === 'cut' || s === 'end';
  gun.visible = s === 'play' || s === 'pause' || s === 'over';
  if (s === 'title') refreshTitle();
}
function refreshTitle() {
    $('contBtn').hidden = saved <= 0;
  $('contBtn').textContent = `이어하기 · 임무 ${saved + 1} ${MISSIONS[saved].title}`;
  $('endlessBtn').hidden = !endlessOpen;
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
  showGun(); player.kick = 0.8;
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
  flash.visible = flashGlow.visible = true; flash.userData.t = 0.05; flash.rotation.z = Math.random() * 3; flashGlow.scale.setScalar(w.id === 'rail' ? 1.3 : 0.7);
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
    addBurst(_o.clone().addScaledVector(_dir, h.t), h.head ? 0xffffff : w.color, h.head ? 7 : 4, 0.16);
    if (!w.pierce) endT = h.t;
  }
  const start = new THREE.Vector3(0.22, -0.18, -0.45 + gunModels[player.weapon].userData.muzzle).applyMatrix4(camera.matrixWorld);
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
  $('overStats').textContent = mode === 'story' ? `임무 ${mi + 1} ${MISSIONS[mi].title} · 격파 ${kills} · 점수 ${score.toLocaleString()}` : `무한 방어 ${wave} · 격파 ${kills} · 점수 ${score.toLocaleString()} · 최고 ${best.toLocaleString()}`;
  $('againBtn').textContent = mode === 'story' ? '이 임무 다시' : '다시 하기';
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
  $('wave').textContent = mode === 'story' ? `임무 ${mi + 1} · ${wi + 1}/${MISSIONS[mi].waves.length}` : `무한 방어 ${wave}`;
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
  gun.position.set(0.22 + player.kick * 0.01, -0.2 + bob - player.kick * 0.025, -0.45 + player.kick * 0.09);
  if (flash.visible) { flash.userData.t -= dt; if (flash.userData.t <= 0) flash.visible = flashGlow.visible = false; }

  // 사격
  player.cd -= dt;
  let rx = player.kick * 0.22;
  if (player.reload > 0) {
    player.reload -= dt;
    rx -= 0.5 * Math.sin(Math.max(0, Math.min(1, player.reload)) * Math.PI);
    if (player.reload <= 0) {
      const w = WEAPONS[player.weapon];
      const take = Math.min(w.mag - player.ammo[player.weapon], player.reserve[player.weapon]);
      player.ammo[player.weapon] += take; player.reserve[player.weapon] -= take;
    }
  }
  gun.rotation.x = rx;
  gun.rotation.z = -player.kick * 0.05;
  camera.updateMatrixWorld();
  if ((mouseDown && WEAPONS[player.weapon].auto) || wantFire) { if (player.cd <= 0 && player.reload <= 0) fire(); }
  wantFire = false;

  // 웨이브
  if (waveQueue.length) {
    spawnT -= dt;
    const cap = 8 + Math.min(wave, 10);
    if (radioT > 0 && (radioT -= dt) <= 0) $('radio').classList.remove('on');
    if (spawnT <= 0 && enemies.length < cap) { spawnEnemy(waveQueue.shift()); spawnT = Math.max(0.35, 1.3 - wave * 0.07); }
  } else if (!enemies.length) {
    if (breakT <= 0) { breakT = 4; banner(`웨이브 ${wave} 정리 · +${wave * 200}`); score += wave * 200; player.hp = Math.min(100, player.hp + 20); }
    breakT -= dt;
    if (breakT <= 0) waveCleared();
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
      e.model.userData.body.material = e.flash > 0 ? mats.hit : mats.body;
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
  for (const sh of ambient.ships) {
    const u = sh.userData; u.a += u.s * dt;
    sh.position.set(Math.cos(u.a) * u.r, u.y + Math.sin(u.a * 3) * 2, Math.sin(u.a) * u.r);
    sh.rotation.y += dt * 0.05;
  }
  for (let i = ambient.beams.length - 1; i >= 0; i--) {
    const b = ambient.beams[i]; b.life -= dt;
    b.m.material.opacity = Math.max(0, b.life / 0.7) * 0.8;
    b.m.scale.x = b.m.scale.z = 0.4 + b.life;
    if (b.life <= 0) { scene.remove(b.m); b.m.material.dispose(); ambient.beams.splice(i, 1); }
  }
  if (ambient.rift) { ambient.rift.rotation.z += dt * 0.15; ambient.rift.material.opacity = 0.45 + Math.sin(performance.now() / 400) * 0.15; }
}

// ---------- 블룸: '높음'에서만, 절반 해상도로 ----------
let composer = null, bloomOn = false;
function setBloom(on) {
  if (globalThis.__n47Renderer) on = false; // 점검용 가짜 렌더러에선 끔
  bloomOn = on;
  if (!on || composer) return;
  try {
    composer = new EffectComposer(renderer);
    composer.addPass(new RenderPass(scene, camera));
    const v = new THREE.Vector2(innerWidth / 2, innerHeight / 2);
    composer.addPass(new UnrealBloomPass(v, 0.55, 0.4, 0.82));
    composer.addPass(new OutputPass());
    sizeComposer();
  } catch { composer = null; bloomOn = false; }
}
function sizeComposer() { if (composer) { composer.setPixelRatio(renderer.getPixelRatio()); composer.setSize(innerWidth, innerHeight); } }

// ---------- 자동 화질: 프레임이 느리면 해상도를 낮춘다 ----------
let ftAvg = 16, ftN = 0;
function autoQuality(dt) {
  if (quality !== 'auto') return;
  ftAvg = ftAvg * 0.95 + dt * 1000 * 0.05;
  if (++ftN % 90 !== 0) return;
  if (ftAvg > 24 && renderScale > 0.5) { renderScale = Math.max(0.5, renderScale - 0.1); applySize(); }
  else if (ftAvg < 14 && renderScale < 1) { renderScale = Math.min(1, renderScale + 0.05); applySize(); }
  else if (ftAvg < 12 && renderScale >= 1 && !bloomOn) setBloom(true);
  if (ftAvg > 20 && bloomOn) bloomOn = false;
}

// ---------- 루프 ----------
let last = performance.now(), fpsT = 0, frames = 0;
function loop(now) {
  const dt = clamp((now - last) / 1000, 0, 0.05);
  last = now;
  updateAmbient(dt);
  if (state === 'play') { update(dt); drawHud(); autoQuality(dt); }
  else if (state === 'title' || state === 'cut' || state === 'end') {
    // 처음 화면과 컷신: 광장 위를 천천히 돌며 하늘의 모함을 올려다본다
    if (state === 'cut') updateCut(dt);
    const a = now / (state === 'cut' ? 14000 : 9000);
    camera.position.set(Math.cos(a) * 30, state === 'cut' ? 6 : 14, Math.sin(a) * 30);
    camera.lookAt(0, state === 'cut' ? 30 : 8, 0);
  }
  if (renderer.info) { renderer.info.autoReset = false; renderer.info.reset?.(); }
  if (bloomOn && composer) composer.render(); else renderer.render(scene, camera);
  frames++; fpsT += dt;
  if (fpsT > 0.5) { $('fps').textContent = `${Math.round(frames / fpsT)} fps · ${Math.round(renderScale * 100)}% · 그리기 ${renderer.info?.render?.calls ?? '-'}${bloomOn ? ' · 블룸' : ''}`; frames = 0; fpsT = 0; }
  requestAnimationFrame(loop);
}

// ---------- 시작 ----------
buildSky();
buildMotherships();
buildCity();
applySize();
applyFx();
setBloom(quality === 'high');
window.addEventListener('resize', applySize);
$('best').textContent = best ? `최고 점수 ${best.toLocaleString()}` : '';
$('qualitySel').value = quality;
$('qualitySel').addEventListener('change', (ev) => {
  quality = ev.target.value; localStorage.setItem('n47.quality', quality);
  renderScale = quality === 'auto' ? 0.85 : QUALITY[quality]; fx = quality !== 'low'; applyFx(); applySize(); setBloom(quality === 'high'); if (quality !== 'high') bloomOn = false;
});
$('sens').value = localStorage.getItem('n47.sens') || 1;
$('sens').addEventListener('input', (ev) => localStorage.setItem('n47.sens', ev.target.value));
$('mute').addEventListener('change', (ev) => setMuted(ev.target.checked));
$('startBtn').addEventListener('click', () => { startMusic(); startStory(0); });
$('contBtn').addEventListener('click', () => { startMusic(); startStory(saved); });
$('endlessBtn').addEventListener('click', () => { startMusic(); startEndless(); lock(); });
$('endEndless').addEventListener('click', () => { startEndless(); lock(); });
$('endTitle').addEventListener('click', () => setState('title'));
$('dialog').addEventListener('click', (ev) => { if (ev.target.id === 'skipBtn') endCut(); else nextLine(); });
document.addEventListener('keydown', (ev) => {
  if (state !== 'cut') return;
  if (ev.code === 'Space' || ev.code === 'Enter') { ev.preventDefault(); nextLine(); }
  if (ev.code === 'Escape') endCut();
});
$('resumeBtn').addEventListener('click', () => { setState('play'); lock(); });
$('againBtn').addEventListener('click', () => { if (mode === 'story') beginMission(); else { startEndless(); lock(); } });
canvas.addEventListener('click', () => { if (state === 'play' && document.pointerLockElement !== canvas) lock(); });
setState('title');
requestAnimationFrame(loop);

// 점검용: 자동 테스트가 상태를 읽는다
window.__n47 = { get state() { return state; }, get wave() { return wave; }, get enemies() { return enemies.length; }, get hp() { return player.hp; }, newGame, fire, player, killAll: () => [...enemies].forEach(killEnemy), list: enemies, set trigger(v) { mouseDown = v; wantFire = v; }, camera, get score() { return score; }, startStory, startEndless, endCut, nextLine, get mission() { return mi; }, get mode() { return mode; }, scene };
