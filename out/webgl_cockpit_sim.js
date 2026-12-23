
let __cascadeHud = null;
function __updateCascadeHud() {
  if (typeof document === 'undefined' || !window.__cascadeState) return;
  if (!__cascadeHud) {
    __cascadeHud = document.createElement('div');
    __cascadeHud.id = 'cascadeHudPill';
    __cascadeHud.style.cssText = 'position:fixed;top:12px;left:12px;z-index:9999;padding:6px 10px;border-radius:6px;background:rgba(9,14,26,0.82);border:1px solid #334155;color:#e2e8f0;font:12px/1.35 monospace;pointer-events:none';
    document.body.appendChild(__cascadeHud);
  }
  const st = window.__cascadeState;
  __cascadeHud.style.borderColor = st.foldActive ? '#a78bfa' : '#334155';
  __cascadeHud.textContent = `TRUST ${st.trustA.toFixed(1)} | PRESS ${(st.pressure * 100).toFixed(0)}% | ${st.lastEvent}` + (st.foldActive ? ' | FOLD ACTIVE' : '');
}


const __camSmooth = { init: false, x: 0, y: 0, z: 0, fov: 58, lastGate: 0 };
window.__cascadeState = { trustA: 0, trustB: 0, pressure: 0.35, foldActive: false, lastEvent: 'ready' };
let __dwRing = null;
function __stepCascadeGate(gIdx) {
  const slot = ((gIdx - 1) % 5) + 1;
  const st = window.__cascadeState;
  if (slot === 1 || slot === 2) {
    st.trustA = Number((st.trustA + 2.0).toFixed(2));
    st.lastEvent = 'relay_trust';
  } else if (slot === 3) {
    st.pressure = Number(Math.max(0.0, st.pressure - 0.06).toFixed(3));
    st.lastEvent = 'stabilize';
  } else if (slot === 4) {
    st.pressure = Number(Math.min(1.0, st.pressure + 0.18).toFixed(3));
    st.lastEvent = 'debris_spike';
  } else if (gIdx >= 15) {
    st.pressure = 0.25;
    st.foldActive = false;
    st.lastEvent = 'cleanup_reset';
  } else {
    st.foldActive = st.pressure >= 0.85;
    st.lastEvent = st.foldActive ? 'fold_active' : 'fold_check';
  }
}

import * as THREE from 'three';
import { GLTFLoader } from './assets/vendor/GLTFLoader.js';
const C = window.AETHER_CFG;
const hudCv = document.getElementById('hudCv'), ctx = hudCv.getContext('2d');
const secSel = document.getElementById('secSel'), stLbl = document.getElementById('stLbl'), glbLbl = document.getElementById('glbLbl');
let W = hudCv.width = innerWidth, H = hudCv.height = innerHeight;
const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setSize(W, H); renderer.toneMapping = THREE.ACESFilmicToneMapping;
document.getElementById('glWrap').appendChild(renderer.domElement);
const scene = new THREE.Scene(); scene.background = new THREE.Color(0x0b192c); scene.fog = new THREE.FogExp2(0x1e3a5f, 0.00011);
const camera = new THREE.PerspectiveCamera(62, W / H, 1, 18000);
const sun = new THREE.DirectionalLight(0xfff5e4, 2.3); sun.position.set(-1200, 2400, -1600); scene.add(sun);
scene.add(new THREE.HemisphereLight(0xbae6fd, 0x14532d, 1.25));
onresize = () => { W = hudCv.width = innerWidth; H = hudCv.height = innerHeight; camera.aspect = W / H; camera.updateProjectionMatrix(); renderer.setSize(W, H); };
Object.entries(C.SECS).forEach(([k, v]) => { const o = document.createElement('option'); o.value = k; o.textContent = v.id + '. ' + v.name; secSel.appendChild(o); });
let curTer = C.TER_MAP.canyon, px = 0, py = 260, pz = -3800, yaw = 0, pitch = 0, thr = 160, spd = 0, frags = 0, cd = 0;
let zoomTarget = null, lockIdx = 0, targets = [], crumbs = [], lastCrumb = new THREE.Vector3(0, 260, -3800), keys = {}, bolts = [], camMode = 1;
const worldGroup = new THREE.Group(), playerGroup = new THREE.Group(), crumbGroup = new THREE.Group(), boltGroup = new THREE.Group();
scene.add(worldGroup, playerGroup, crumbGroup, boltGroup);
const fb = new THREE.Mesh(new THREE.ConeGeometry(8, 32, 6), new THREE.MeshStandardMaterial({ color: 0x38bdf8 })); fb.rotation.x = Math.PI / 2; playerGroup.add(fb);
let mixer = null; const clock = new THREE.Clock();
new GLTFLoader().load('assets/oss_flight/f-15.glb', g => { playerGroup.clear(); const m = g.scene, box = new THREE.Box3().setFromObject(m), sz = box.getSize(new THREE.Vector3()), ctr = box.getCenter(new THREE.Vector3()), sc = 34 / Math.max(0.01, sz.x, sz.y, sz.z); m.position.sub(ctr).multiplyScalar(sc); m.scale.multiplyScalar(sc); playerGroup.add(m); glbLbl.textContent = 'f-15.glb (WebGL)'; if (g.animations && g.animations.length) { mixer = new THREE.AnimationMixer(m); mixer.clipAction(g.animations[0]).play(); } });
function addBeacon(name, x, y, z, c) { const r = 10 + c * 24, col = c > 0.7 ? 0xfacc15 : (c > 0.4 ? 0x38bdf8 : 0xa78bfa); const m = new THREE.Mesh(new THREE.SphereGeometry(r, 14, 10), new THREE.MeshBasicMaterial({ color: col })); m.position.set(x, y, z); const halo = new THREE.Mesh(new THREE.RingGeometry(r * 1.4, r * 2.1, 24), new THREE.MeshBasicMaterial({ color: col, side: THREE.DoubleSide, transparent: true, opacity: 0.45 })); halo.position.set(x, y, z); worldGroup.add(m, halo); targets.push({ name, pos: new THREE.Vector3(x, y, z), halo }); }
function buildWorld() { worldGroup.clear(); targets = []; const tv = curTer.verts, tg = curTer.grid, pos = [], cols = [], idx = []; for (let r = 0; r <= tg; r++) for (let c = 0; c <= tg; c++) { const v = tv[r][c], sh = Math.min(1.35, 0.48 + v[1] / 380); pos.push(v[0], v[1], v[2]); cols.push(0.18 * sh, 0.56 * sh, 0.22 * sh); } for (let r = 0; r < tg; r++) for (let c = 0; c < tg; c++) { const a = r * (tg + 1) + c, b = a + 1, d = (r + 1) * (tg + 1) + c, e = d + 1; idx.push(a, d, b, b, d, e); } const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); geo.setAttribute('color', new THREE.Float32BufferAttribute(cols, 3)); geo.setIndex(idx); geo.computeVertexNormals(); worldGroup.add(new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.85 })));
(curTer.slalom_gates || []).forEach((g, i) => { const t = new THREE.Mesh(new THREE.TorusGeometry(g.radius_m || 62, 4, 12, 36), new THREE.MeshStandardMaterial({ color: 0x10b981, emissive: 0x059669 })); t.position.set(g.x, g.y, g.z); worldGroup.add(t); addBeacon('Gate-' + (i + 1), g.x, g.y, g.z, 0.85); });
(curTer.landmarks || []).forEach((lm, i) => addBeacon(lm.name, lm.x, lm.y + 60, lm.z, i === 0 ? 1.0 : 0.45));
((C.WAR && C.WAR.motherships) || []).forEach(ms => { const hull = new THREE.Mesh(new THREE.BoxGeometry(160, 44, 340), new THREE.MeshStandardMaterial({ color: ms.faction === 'BCU' ? 0x0284c7 : 0xe11d48, metalness: 0.65, roughness: 0.3 })); hull.position.set(ms.x, ms.y, ms.z); worldGroup.add(hull); addBeacon(ms.id, ms.x, ms.y + 40, ms.z, 0.95); });
((C.WAR && C.WAR.spires) || []).forEach(sp => { const m = new THREE.Mesh(new THREE.ConeGeometry(28, sp.h, 8), new THREE.MeshStandardMaterial({ color: 0x64748b, roughness: 0.7 })); m.position.set(sp.x, sp.h * 0.5, sp.z); worldGroup.add(m); });
if (C.BD && C.BD.boss) { const b = C.BD.boss, bm = new THREE.Mesh(new THREE.OctahedronGeometry(75, 1), new THREE.MeshStandardMaterial({ color: 0xf43f5e, emissive: 0x881337 })); bm.position.set(b.x, b.y, b.z); worldGroup.add(bm); addBeacon(b.id, b.x, b.y + 90, b.z, 1.0); } }
function getGroundY(wx, wz) { const tv = curTer.verts, tg = curTer.grid, half = curTer.span * 0.5, st = curTer.span / tg, fx = Math.max(0, Math.min(tg - 1.001, (wx + half) / st)), fz = Math.max(0, Math.min(tg - 1.001, (wz + half) / st)), cx = fx | 0, rz = fz | 0, tx = fx - cx, tz = fz - rz; return tv[rz][cx][1] * (1 - tx) * (1 - tz) + tv[rz][cx + 1][1] * tx * (1 - tz) + tv[rz + 1][cx][1] * (1 - tx) * tz + tv[rz + 1][cx + 1][1] * tx * tz; }
function warp(c) { const s = C.SECS[c] || Object.values(C.SECS)[0]; if (!s) return; secSel.value = c; document.getElementById('secLbl').textContent = s.name; curTer = C.TER_MAP[s.terrain] || C.TER_MAP.canyon; px = 0; py = 260; pz = -3800; yaw = 0; pitch = 0; zoomTarget = null; crumbGroup.clear(); crumbs = []; buildWorld(); }
secSel.onchange = () => { warp(secSel.value); secSel.blur(); }; document.getElementById('camBtn').onclick = () => { camMode = (camMode + 1) % 3; }; document.getElementById('trailBtn').onclick = () => { crumbGroup.clear(); crumbs = []; }; warp(Object.keys(C.SECS)[0]);
renderer.domElement.onclick = () => { if (document.pointerLockElement !== renderer.domElement) renderer.domElement.requestPointerLock(); };
addEventListener('mousemove', e => { if (document.pointerLockElement === renderer.domElement) { yaw -= e.movementX * 0.0024; pitch = Math.max(-1.35, Math.min(1.35, pitch - e.movementY * 0.0024)); } });
addEventListener('wheel', e => { thr = Math.max(-400, Math.min(400, thr + (e.deltaY < 0 ? 25 : -25))); });
addEventListener('keydown', e => { if (['Tab', 'Space', 'ArrowUp', 'ArrowDown'].includes(e.code)) e.preventDefault(); keys[e.code] = 1; if (e.code === 'KeyV') camMode = (camMode + 1) % 3; if (e.code === 'KeyX') { thr = 0; spd = 0; zoomTarget = null; } if (e.code === 'Tab' && targets.length) lockIdx = (lockIdx + 1) % targets.length; if (e.code === 'Enter' && targets[lockIdx]) zoomTarget = targets[lockIdx].pos.clone(); }, { passive: false });
addEventListener('keyup', e => keys[e.code] = 0);
const enemies = ((C.M && C.M.squadrons) || []).filter(d => d.faction === 'ANI').map((d, i) => { const m = new THREE.Mesh(new THREE.OctahedronGeometry(16, 1), new THREE.MeshStandardMaterial({ color: 0xfb7185, emissive: 0x881337 })); scene.add(m); return { ...d, x: d.x * 4.5, z: d.z * 4.5, t: i + 1, mesh: m }; });
const wingMesh = new THREE.Mesh(new THREE.ConeGeometry(7, 26, 5), new THREE.MeshStandardMaterial({ color: 0x34d399 })); wingMesh.rotation.x = Math.PI / 2; scene.add(wingMesh);
function loop() { const dt = clock.getDelta(); if (mixer) mixer.update(dt); const cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch), fx = sy * cp, fy = sp, fz = cy * cp;
if (zoomTarget) { const cur = new THREE.Vector3(px, py, pz), d = cur.distanceTo(zoomTarget); if (d > 140) { cur.lerp(zoomTarget, 0.06); px = cur.x; py = cur.y; pz = cur.z; yaw = Math.atan2(zoomTarget.x - px, zoomTarget.z - pz); } else zoomTarget = null; } else { const drive = (keys.KeyF || keys.KeyW || keys.ArrowUp) ? 1 : (keys.KeyS || keys.ArrowDown ? -1 : 0); const tSpd = drive * (Math.abs(thr) / 400) * 30 * (thr < 0 ? -1 : 1); spd = spd * 0.88 + tSpd * 0.12; if (Math.abs(spd) < 0.05) spd = 0; px += fx * spd; py += fy * spd; pz += fz * spd; }
const gY = getGroundY(px, pz); if (py < gY + 18) py = gY + 18;
if (Math.hypot(px - lastCrumb.x, py - lastCrumb.y, pz - lastCrumb.z) > 95) { lastCrumb.set(px, py, pz); const cm = new THREE.Mesh(new THREE.SphereGeometry(3.2, 8, 8), new THREE.MeshBasicMaterial({ color: 0x38bdf8 })); cm.position.copy(lastCrumb); crumbGroup.add(cm); crumbs.push(cm); if (crumbs.length > 180) crumbGroup.remove(crumbs.shift()); }
if (cd > 0) cd--; if (keys.Space && cd === 0) { cd = 5; const bm = new THREE.Mesh(new THREE.SphereGeometry(2.5, 6, 6), new THREE.MeshBasicMaterial({ color: 0x00f5d4 })); bm.position.set(px + fx * 20, py + fy * 20, pz + fz * 20); boltGroup.add(bm); bolts.push({ m: bm, vx: fx * 52, vy: fy * 52, vz: fz * 52, life: 95 }); }
for (const e of enemies) { e.t += 0.012; e.x += Math.cos(e.t) * 3.2; e.z += Math.sin(e.t * 0.8) * 3.2; e.mesh.position.set(e.x, e.y, e.z); e.mesh.rotation.y += 0.03; }
wingMesh.position.lerp(new THREE.Vector3(px - cy * 48 - sy * 34, py + 10, pz + sy * 48 - cy * 34), 0.1); wingMesh.rotation.y = yaw;
for (const bl of bolts) { bl.m.position.x += bl.vx; bl.m.position.y += bl.vy; bl.m.position.z += bl.vz; bl.life--; for (const e of enemies) { if (bl.m.position.distanceTo(e.mesh.position) < 38) { frags++; bl.life = 0; e.x = (Math.random() - 0.5) * 3600; e.z = pz + 1400 + Math.random() * 2200; } } if (bl.life <= 0) boltGroup.remove(bl.m); } bolts = bolts.filter(x => x.life > 0);
playerGroup.position.set(px, py, pz); playerGroup.rotation.order = 'YXZ'; playerGroup.rotation.y = yaw; playerGroup.rotation.x = -pitch; playerGroup.visible = (camMode > 0); targets.forEach(t => t.halo.lookAt(camera.position));
if (camMode === 0) { camera.position.set(px + fx * 6, py + fy * 6 + 3, pz + fz * 6); camera.lookAt(px + fx * 200, py + fy * 200, pz + fz * 200); } else if (camMode === 1) { const tx = px - sy * 68, ty = py + 22 - sp * 22, tz = pz - cy * 68; if (!__camSmooth.init) { __camSmooth.x = tx; __camSmooth.y = ty; __camSmooth.z = tz; __camSmooth.init = true; } __camSmooth.x += (tx - __camSmooth.x) * 0.12; __camSmooth.y += (ty - __camSmooth.y) * 0.12; __camSmooth.z += (tz - __camSmooth.z) * 0.12; camera.position.set(__camSmooth.x, __camSmooth.y, __camSmooth.z); camera.lookAt(px + fx * 180, py + fy * 180, pz + fz * 180); if (typeof gateIdx === 'number' && gateIdx > __camSmooth.lastGate) { __camSmooth.lastGate = gateIdx; __stepCascadeGate(gateIdx); } __updateCascadeHud(); if (!__dwRing && typeof THREE !== 'undefined' && typeof scene !== 'undefined') {   __dwRing = new THREE.Mesh(new THREE.RingGeometry(4, 7, 28), new THREE.MeshBasicMaterial({ color: 0xe0f2fe, transparent: true, opacity: 0.0, side: THREE.DoubleSide }));   __dwRing.rotation.x = -Math.PI / 2; scene.add(__dwRing); } if (__dwRing) {   const s = Math.max(0, Math.min(1, (65 - py) / 55));   const pulse = 1 + ((performance.now() * 0.0025) % 1) * 1.8;   __dwRing.position.set(px, 2, pz); __dwRing.scale.set(pulse, pulse, 1); __dwRing.material.opacity = s * 0.35; } } else { camera.position.set(px - 320, py + 320, pz - 320); camera.lookAt(px, py, pz); }
renderer.render(scene, camera); ctx.clearRect(0, 0, W, H); const lk = targets[lockIdx]; if (lk) { const p3 = lk.pos.clone().project(camera); if (p3.z < 1) { const sx = (p3.x * 0.5 + 0.5) * W, sy = (-p3.y * 0.5 + 0.5) * H; ctx.strokeStyle = '#facc15'; ctx.lineWidth = 1.8; ctx.beginPath(); ctx.arc(sx, sy, 22, 0, 6.283); ctx.stroke(); ctx.fillStyle = '#fde047'; ctx.font = '12px monospace'; ctx.fillText(lk.name + ' (' + Math.round(lk.pos.distanceTo(playerGroup.position)) + 'm)', sx + 26, sy + 4); } }
stLbl.textContent = 'throttle ' + (thr >= 0 ? '+' : '') + thr + ' | trail ' + crumbs.length + ' crumbs | ALT ' + Math.round(py) + 'm | FRAGS ' + frags; requestAnimationFrame(loop); } requestAnimationFrame(loop);