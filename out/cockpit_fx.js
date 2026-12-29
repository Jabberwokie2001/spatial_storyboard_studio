window._fxBolts = []; window._fxSparks = []; window._fxRings = [];
window._initFx = function(sc) {
  if (window._fxBolts.length) return;
  const bG = new THREE.ConeGeometry(0.16, 1.35, 8); bG.rotateX(Math.PI / 2); const bM = new THREE.MeshBasicMaterial({ color: 0xfb923c });
  for (let i = 0; i < 24; i++) { const m = new THREE.Mesh(bG, bM); m.visible = false; sc.add(m); window._fxBolts.push({ m, vx: 0, vy: 0, vz: 0, life: 0, owner: null, tgt: null, fragR: 10 }); }
  const sG = new THREE.BoxGeometry(0.18, 0.18, 0.18), sM = new THREE.MeshBasicMaterial({ color: 0xfb923c });
  for (let i = 0; i < 32; i++) { const m = new THREE.Mesh(sG, sM); m.visible = false; sc.add(m); window._fxSparks.push({ m, vx: 0, vy: 0, vz: 0, life: 0 }); }
  const rG = new THREE.RingGeometry(0.28, 0.5, 20), rM = new THREE.MeshBasicMaterial({ color: 0xf97316, side: THREE.DoubleSide, transparent: true, opacity: 0.85, blending: THREE.AdditiveBlending });
  for (let i = 0; i < 8; i++) { const m = new THREE.Mesh(rG, rM); m.visible = false; sc.add(m); window._fxRings.push({ m, life: 0, maxL: 28 }); }
};
window._spawnFrag = function(pos, cam) {
  const rg = window._fxRings.find(r => r.life <= 0); if (rg) { rg.m.position.copy(pos); rg.m.scale.setScalar(1); rg.m.lookAt(cam.position); rg.m.visible = true; rg.life = rg.maxL; }
  let n = 0; for (const sp of window._fxSparks) { if (sp.life > 0) continue; sp.m.position.copy(pos); sp.vx = (Math.random() - 0.5) * 1.8; sp.vy = (Math.random() - 0.3) * 1.6; sp.vz = (Math.random() - 0.5) * 1.8; sp.m.visible = true; sp.life = 26; if (++n >= 8) break; }
};
window._spawnBolt = function(ag, tgt) {
  const b = window._fxBolts.find(x => x.life <= 0); if (!b) return;
  b.m.position.copy(ag.obj.position); const d = new THREE.Vector3().subVectors(tgt.obj.position, ag.obj.position).normalize();
  b.vx = d.x * 2.4; b.vy = d.y * 2.4; b.vz = d.z * 2.4; b.m.lookAt(tgt.obj.position); b.m.visible = true; b.life = 90; b.owner = ag; b.tgt = tgt; b.fragR = ag.mech.frag_r || 10;
};
window._stepFx = function(cam) {
  for (const b of window._fxBolts) { if (b.life <= 0) continue; b.life--; if (b.tgt && b.tgt.obj && b.tgt.respawn <= 0) { const _tr = Math.min(0.45, Math.max(0.04, Number((b.owner && b.owner.mech && b.owner.mech.turn_rate) || 0.14))); const _des = new THREE.Vector3().subVectors(b.tgt.obj.position, b.m.position).normalize().multiplyScalar(2.4); b.vx += (_des.x - b.vx) * _tr; b.vy += (_des.y - b.vy) * _tr; b.vz += (_des.z - b.vz) * _tr; const _sp = Math.hypot(b.vx, b.vy, b.vz) || 1; b.vx = b.vx / _sp * 2.4; b.vy = b.vy / _sp * 2.4; b.vz = b.vz / _sp * 2.4; b.m.lookAt(b.m.position.x + b.vx, b.m.position.y + b.vy, b.m.position.z + b.vz); } b.m.position.x += b.vx; b.m.position.y += b.vy; b.m.position.z += b.vz;
    for (const ag of (window._agents || [])) { if (ag === b.owner || ag.respawn > 0 || ag.mech.role === 'building') continue; if (ag.obj.position.distanceTo(b.m.position) <= b.fragR) { b.life = 0; const om = (b.owner && b.owner.mech) || {}, tm = ag.mech || {}; const hitOk = tm.ac ? ((1 + Math.floor(Math.random() * 20) + (Number(om.atk_bonus) || 0)) >= Number(tm.ac)) : true; if (hitOk) { const dmg = Math.max(1, Number(om.dmg) || 1); ag.hp = Math.max(0, ag.hp - dmg); if (om.fx_seq) window._spawnSeqBurst(om.fx_seq, b.m.position); window._spawnFrag(b.m.position, cam); if (ag.hp === 0) { if (tm.death_seq) window._spawnSeqBurst(tm.death_seq, ag.obj.position); ag.mode = 'frag'; ag.respawn = 180; ag.obj.visible = false; } } break; } }
    if (b.life <= 0) b.m.visible = false; }
  for (const sp of window._fxSparks) { if (sp.life <= 0) continue; sp.life--; sp.m.position.x += sp.vx; sp.m.position.y += sp.vy; sp.m.position.z += sp.vz; if (sp.life <= 0) sp.m.visible = false; }
  for (const rg of window._fxRings) { if (rg.life <= 0) continue; rg.life--; rg.m.scale.setScalar(1 + (rg.maxL - rg.life) * 0.22); rg.m.lookAt(cam.position); if (rg.life <= 0) rg.m.visible = false; }
};
window._plumeGeo = null; window._plumeMats = {};
window._attachPlume = function(obj, kind, scale) {
  if (!obj || !kind) return;
  const k = String(kind).toLowerCase();
  const col = k === 'cyan' ? 0x38bdf8 : (k === 'violet' ? 0xc084fc : (k === 'amber' ? 0xfb923c : 0));
  if (!col) return;
  if (!window._plumeGeo) { window._plumeGeo = new THREE.ConeGeometry(0.09, 0.45, 8); window._plumeGeo.rotateX(Math.PI / 2); }
  if (!window._plumeMats[k]) window._plumeMats[k] = new THREE.MeshBasicMaterial({ color: col, transparent: true, opacity: 0.85, blending: THREE.AdditiveBlending, depthWrite: false });
  const cn = new THREE.Mesh(window._plumeGeo, window._plumeMats[k]);
  const sc = Number.isFinite(Number(scale)) && Number(scale) > 0 ? Math.min(6, Math.max(0.15, Number(scale))) : 1; cn.scale.setScalar(sc); cn.position.set(0, 0, 0.65 * sc); obj.add(cn);
};
window._weather = 'clear'; window._atm = null;
window._initAtmosphere = function(sc) {
  if (window._atm) return;
  const cGrp = new THREE.Group();
  const cGeo = new THREE.PlaneGeometry(110, 56); cGeo.rotateX(Math.PI / 2);
  const cMat = new THREE.MeshBasicMaterial({ color: 0xe2e8f0, transparent: true, opacity: 0.24, side: THREE.DoubleSide, depthWrite: false });
  for (let i = 0; i < 18; i++) { const m = new THREE.Mesh(cGeo, cMat); m.position.set((i % 6 - 2.5) * 145, 115 + (i % 3) * 14, (Math.floor(i / 6) - 1) * 165); cGrp.add(m); }
  const mMat = new THREE.MeshBasicMaterial({ color: 0xcbd5e1, transparent: true, opacity: 0.14, side: THREE.DoubleSide, depthWrite: false });
  for (let i = 0; i < 10; i++) { const m = new THREE.Mesh(cGeo, mMat); m.position.set((i % 5 - 2) * 130, 1.5, (Math.floor(i / 5) - 0.5) * 160); cGrp.add(m); }
  sc.add(cGrp);
  const pN = 420, pos = new Float32Array(pN * 3);
  for (let i = 0; i < pN; i++) { pos[i * 3] = (Math.random() - 0.5) * 140; pos[i * 3 + 1] = Math.random() * 70; pos[i * 3 + 2] = (Math.random() - 0.5) * 140; }
  const pGeo = new THREE.BufferGeometry(); pGeo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  const pts = new THREE.Points(pGeo, new THREE.PointsMaterial({ color: 0xe2e8f0, size: 0.55, transparent: true, opacity: 0.72 })); pts.visible = false; sc.add(pts);
  const glass = document.createElement('canvas'); glass.width = 320; glass.height = 180;
  glass.style.cssText = 'position:fixed;inset:0;width:100%;height:100%;pointer-events:none;z-index:2;opacity:0.45';
  document.body.appendChild(glass);
  const drops = Array.from({ length: 24 }, () => ({ x: Math.random() * 320, y: Math.random() * 180, r: 1.5 + Math.random() * 2.5, v: 0.4 + Math.random() * 1.1 }));
  window._atm = { cGrp, pts, glass, ctx: glass.getContext('2d'), drops, cMat };
};
window._stepAtmosphere = function(cam, mode) {
  const a = window._atm; if (!a) return;
  const w = mode || window._weather || 'clear';
  a.cGrp.children.forEach((c, i) => { c.position.x += (i < 18 ? 0.09 : 0.03); if (c.position.x > 460) c.position.x = -460; });
  a.cMat.opacity = w === 'overcast' ? 0.44 : (w === 'rain' || w === 'snow' ? 0.36 : 0.2);
  const precip = w === 'rain' || w === 'snow'; a.pts.visible = precip;
  if (precip) {
    a.pts.position.set(cam.position.x, Math.max(0, cam.position.y - 25), cam.position.z);
    const arr = a.pts.geometry.attributes.position.array, fall = w === 'rain' ? 1.45 : 0.22;
    for (let i = 1; i < arr.length; i += 3) { arr[i] -= fall; if (arr[i] < 0) arr[i] = 70; }
    a.pts.geometry.attributes.position.needsUpdate = true;
  }
  a.ctx.clearRect(0, 0, 320, 180);
  if (precip) { a.ctx.fillStyle = w === 'snow' ? 'rgba(241,245,249,0.55)' : 'rgba(186,230,253,0.45)'; for (const d of a.drops) { d.y = (d.y + d.v * (w === 'snow' ? 0.4 : 1.3)) % 180; a.ctx.beginPath(); a.ctx.arc(d.x, d.y, d.r, 0, Math.PI * 2); a.ctx.fill(); } }
};
window._richTreesDone = false;
window._spawnRichTrees = function(sc, thFn) {
  if (window._richTreesDone || !sc || typeof thFn !== 'function') return;
  window._richTreesDone = true;
  const makeFoliageTex = (base, hi, dk) => {
    const cv = document.createElement('canvas'); cv.width = 256; cv.height = 256;
    const cx = cv.getContext('2d');
    cx.strokeStyle = 'rgba(58,42,32,0.85)'; cx.lineWidth = 4; cx.lineCap = 'round';
    for (let b = 0; b < 5; b++) {
      const ba = -Math.PI * 0.5 + (b - 2) * 0.52;
      cx.beginPath(); cx.moveTo(128, 224); cx.lineTo(128 + Math.cos(ba) * 112, 168 + Math.sin(ba) * 96); cx.stroke();
    }
    const drawLeaf = (x, y, a, len, wid, col) => {
      cx.save(); cx.translate(x, y); cx.rotate(a); cx.fillStyle = col;
      cx.beginPath(); cx.moveTo(0, 0);
      cx.quadraticCurveTo(len * 0.45, -wid, len, 0);
      cx.quadraticCurveTo(len * 0.45, wid, 0, 0);
      cx.fill(); cx.restore();
    };
    for (let layer = 0; layer < 3; layer++) {
      const col = layer === 0 ? dk : (layer === 1 ? base : hi);
      const cnt = layer === 0 ? 34 : (layer === 1 ? 38 : 26);
      for (let i = 0; i < cnt; i++) {
        const ang = i * 2.39996 + layer * 0.6;
        const rad = (layer === 0 ? 12 : (layer === 1 ? 26 : 42)) + ((i * 19) % 62);
        const lx = 128 + Math.cos(ang) * rad, ly = 132 + Math.sin(ang) * rad * 0.86 - layer * 10;
        drawLeaf(lx, ly, ang + ((i % 5) - 2) * 0.18, 24 - layer * 3 + (i % 4) * 3, 9 + (i % 3) * 2, col);
      }
    }
    const tx = new THREE.CanvasTexture(cv); tx.needsUpdate = true; return tx;
  };
  const bCv = document.createElement('canvas'); bCv.width = 32; bCv.height = 64;
  const bx = bCv.getContext('2d'); bx.fillStyle = '#e5e7eb'; bx.fillRect(0, 0, 32, 64); bx.fillStyle = '#334155';
  for (let y = 4; y < 62; y += 7) bx.fillRect((y * 5) % 18, y, 8 + (y % 7), 2);
  const birchBark = new THREE.MeshStandardMaterial({ map: new THREE.CanvasTexture(bCv), roughness: 0.9 });
  const pineBark = new THREE.MeshStandardMaterial({ color: 0x4a3525, roughness: 0.95 });
  const birchLeaf = new THREE.MeshStandardMaterial({ map: makeFoliageTex('#65a30d', '#a3e635', '#3f6212'), alphaTest: 0.35, side: THREE.DoubleSide, roughness: 0.85 });
  const pineLeaf = new THREE.MeshStandardMaterial({ map: makeFoliageTex('#166534', '#22c55e', '#052e16'), alphaTest: 0.35, side: THREE.DoubleSide, roughness: 0.88 });
  const grp = new THREE.Group(); const plG = new THREE.PlaneGeometry(7.2, 8.2); const trG = new THREE.CylinderGeometry(0.32, 0.55, 6.2, 6);
  for (let i = 0; i < 64; i++) {
    const s1 = Math.sin(i * 12.9898) * 43758.5453, s2 = Math.sin(i * 78.233) * 43758.5453;
    const tx = ((s1 - Math.floor(s1)) - 0.5) * 620, tz = ((s2 - Math.floor(s2)) - 0.5) * 620;
    const ty = thFn(tx, tz); if (Math.abs(tx) < 42 || ty < 0.8) continue;
    const isBirch = i % 2 === 0; const u = new THREE.Group(); u.position.set(tx, ty, tz);
    const tk = new THREE.Mesh(trG, isBirch ? birchBark : pineBark); tk.position.y = 3.1; u.add(tk);
    for (let k = 0; k < 3; k++) { const cr = new THREE.Mesh(plG, isBirch ? birchLeaf : pineLeaf); cr.position.y = isBirch ? 7.0 : 6.2; cr.rotation.y = (k * Math.PI) / 3; u.add(cr); }
    u.scale.setScalar(0.8 + (i % 5) * 0.14); grp.add(u);
  }
  sc.add(grp);
};

window._fxSeqs = window._fxSeqs || {}; window._fxSeqLive = [];
window._registerSeqFrame = function(name, idx, obj) {
  if (!name || !obj) return;
  obj.traverse(ch => { if (ch.isMesh) ch.material = new THREE.MeshBasicMaterial({ color: idx <= 1 ? 0xfef08a : (idx === 2 ? 0xfb923c : 0xea580c), transparent: true, opacity: 0.92, blending: THREE.AdditiveBlending, depthWrite: false }); });
  const arr = (window._fxSeqs[name] = window._fxSeqs[name] || []); arr[Math.max(0, (idx | 0) - 1)] = obj;
};
window._spawnSeqBurst = function(name, pos) {
  const frames = (window._fxSeqs[name] || []).filter(Boolean); if (!frames.length || !frames[0].parent) return;
  const clones = frames.map(f => { const c = f.clone(); c.visible = false; c.position.copy(pos); c.rotation.set(Math.random() * 6.28, Math.random() * 6.28, Math.random() * 6.28); f.parent.add(c); return c; });
  window._fxSeqLive.push({ clones, tick: 0, step: 4 });
};
const _baseStepFx = window._stepFx;
window._stepFx = function(cam) {
  _baseStepFx(cam);
  for (let i = window._fxSeqLive.length - 1; i >= 0; i--) {
    const fx = window._fxSeqLive[i], fi = Math.floor(fx.tick / fx.step);
    fx.clones.forEach((c, idx) => { c.visible = idx === fi; if (c.visible) c.scale.setScalar(0.75 + fi * 0.35); });
    fx.tick++;
    if (fi >= fx.clones.length) { fx.clones.forEach(c => { if (c.parent) c.parent.remove(c); }); window._fxSeqLive.splice(i, 1); }
  }
};
