window._fxBolts = []; window._fxSparks = []; window._fxRings = [];
window._initFx = function(sc) {
  if (window._fxBolts.length) return;
  const bG = new THREE.BoxGeometry(0.45, 0.45, 3.6), bM = new THREE.MeshBasicMaterial({ color: 0xfde047 });
  for (let i = 0; i < 24; i++) { const m = new THREE.Mesh(bG, bM); m.visible = false; sc.add(m); window._fxBolts.push({ m, vx: 0, vy: 0, vz: 0, life: 0, owner: null, fragR: 10 }); }
  const sG = new THREE.BoxGeometry(0.7, 0.7, 0.7), sM = new THREE.MeshBasicMaterial({ color: 0xfb923c });
  for (let i = 0; i < 32; i++) { const m = new THREE.Mesh(sG, sM); m.visible = false; sc.add(m); window._fxSparks.push({ m, vx: 0, vy: 0, vz: 0, life: 0 }); }
  const rG = new THREE.RingGeometry(1.0, 1.8, 20), rM = new THREE.MeshBasicMaterial({ color: 0xf97316, side: THREE.DoubleSide, transparent: true, opacity: 0.85, blending: THREE.AdditiveBlending });
  for (let i = 0; i < 8; i++) { const m = new THREE.Mesh(rG, rM); m.visible = false; sc.add(m); window._fxRings.push({ m, life: 0, maxL: 28 }); }
};
window._spawnFrag = function(pos, cam) {
  const rg = window._fxRings.find(r => r.life <= 0); if (rg) { rg.m.position.copy(pos); rg.m.scale.setScalar(1); rg.m.lookAt(cam.position); rg.m.visible = true; rg.life = rg.maxL; }
  let n = 0; for (const sp of window._fxSparks) { if (sp.life > 0) continue; sp.m.position.copy(pos); sp.vx = (Math.random() - 0.5) * 1.8; sp.vy = (Math.random() - 0.3) * 1.6; sp.vz = (Math.random() - 0.5) * 1.8; sp.m.visible = true; sp.life = 26; if (++n >= 8) break; }
};
window._spawnBolt = function(ag, tgt) {
  const b = window._fxBolts.find(x => x.life <= 0); if (!b) return;
  b.m.position.copy(ag.obj.position); const d = new THREE.Vector3().subVectors(tgt.obj.position, ag.obj.position).normalize();
  b.vx = d.x * 2.4; b.vy = d.y * 2.4; b.vz = d.z * 2.4; b.m.lookAt(tgt.obj.position); b.m.visible = true; b.life = 55; b.owner = ag; b.fragR = ag.mech.frag_r || 10;
};
window._stepFx = function(cam) {
  for (const b of window._fxBolts) { if (b.life <= 0) continue; b.life--; b.m.position.x += b.vx; b.m.position.y += b.vy; b.m.position.z += b.vz;
    for (const ag of (window._agents || [])) { if (ag === b.owner || ag.respawn > 0 || ag.mech.role === 'building') continue; if (ag.obj.position.distanceTo(b.m.position) <= b.fragR) { b.life = 0; ag.hp = Math.max(0, ag.hp - 1); window._spawnFrag(b.m.position, cam); if (ag.hp === 0) { ag.mode = 'frag'; ag.respawn = 180; ag.obj.visible = false; } break; } }
    if (b.life <= 0) b.m.visible = false; }
  for (const sp of window._fxSparks) { if (sp.life <= 0) continue; sp.life--; sp.m.position.x += sp.vx; sp.m.position.y += sp.vy; sp.m.position.z += sp.vz; if (sp.life <= 0) sp.m.visible = false; }
  for (const rg of window._fxRings) { if (rg.life <= 0) continue; rg.life--; rg.m.scale.setScalar(1 + (rg.maxL - rg.life) * 0.65); rg.m.lookAt(cam.position); if (rg.life <= 0) rg.m.visible = false; }
};
