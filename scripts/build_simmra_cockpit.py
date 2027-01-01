# CE-762: Single-canvas native Three.js WebGL cockpit viewer builder
import json, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT_HTML = ROOT / "out" / "simmra_fighter_cockpit_legacy.html"
OUT_HTML.parent.mkdir(parents=True, exist_ok=True)

def _load_city(name: str) -> dict:
    cand = ROOT / "gis_ingest" / "comparative_study_out" / f"{name}_blocks.json"
    if cand.exists():
        data = json.loads(cand.read_text("utf-8-sig"))
        if isinstance(data, dict) and isinstance(data.get("blocks"), list):
            return data
    return {"blocks": [{"x": (i - 4) * 14, "z": -35 - (i % 3) * 18, "w": 6, "d": 6, "h": 10 + (i % 4) * 6} for i in range(9)]}

ottawa = _load_city("ottawa")
toronto = _load_city("toronto")
payload = json.dumps({"ottawa": ottawa["blocks"], "toronto": toronto["blocks"]})
html = r"""<!doctype html><html><head><meta charset="utf-8"><title>SIMMRA Native WebGL Cockpit</title>
<style>body{margin:0;overflow:hidden;background:#040914;color:#e2e8f0;font-family:monospace}
#hud{position:fixed;top:12px;left:12px;z-index:2;background:rgba(4,9,20,.82);border:1px solid #38bdf8;padding:8px 10px;font-size:12px}</style>
<script src="assets/vendor/three.min.js"></script>
<script src="assets/vendor/GLTFLoader.js"></script>
</head><body><div id="hud"><b>SIMMRA WEBGL COCKPIT</b> | <span id="stat">READY</span> | <span id="gates">GATES 0/5</span> | <span id="zone">ZONE BASE</span> | Click steer, W/S thrust, A/D yaw, V cam, C city</div>
<script>
const CITIES = __PAYLOAD__; let city = "ottawa", camMode = 0, yaw = 0, pitch = 0, thr = 0.55;
let px = 0, py = 18, pz = 28, gatesHit = 0;
const sc = new THREE.Scene(); sc.background = new THREE.Color(0x040914); sc.fog = new THREE.FogExp2(0x040914, 0.0045);
const cam = new THREE.PerspectiveCamera(62, innerWidth / innerHeight, 0.5, 2400);
const ren = new THREE.WebGLRenderer({ antialias: true }); ren.setSize(innerWidth, innerHeight); document.body.appendChild(ren.domElement);
sc.add(new THREE.AmbientLight(0x38bdf8, 0.8));
const dl = new THREE.DirectionalLight(0xffffff, 0.95); dl.position.set(40, 80, 30); sc.add(dl);
sc.add(new THREE.GridHelper(640, 64, 0x0ea5e9, 0x0c4a6e));
const player = new THREE.Group(); player.rotation.order = "YXZ"; sc.add(player);
const cityGrp = new THREE.Group(); sc.add(cityGrp);
function rebuildCity() {
  while (cityGrp.children.length) cityGrp.remove(cityGrp.children[0]);
  const mat = new THREE.MeshStandardMaterial({ color: 0x0284c7, roughness: 0.6, metalness: 0.2 });
  for (const b of CITIES[city]) { const h = b.h || 12; const m = new THREE.Mesh(new THREE.BoxGeometry(b.w || 6, h, b.d || 6), mat); m.position.set(b.x || 0, h / 2, b.z || 0); cityGrp.add(m); }
}
rebuildCity();
const hoops = [];
for (let i = 0; i < 5; i++) {
  const t = new THREE.Mesh(new THREE.TorusGeometry(14, 0.85, 12, 36), new THREE.MeshStandardMaterial({ color: 0x34d399, emissive: 0x065f46 }));
  t.position.set(Math.sin(i * 0.8) * 26, 18 + (i % 2) * 8, -45 - i * 58); sc.add(t); hoops.push({ m: t, hit: false });
}
const placeGrp = new THREE.Group(); sc.add(placeGrp);
fetch("/api/placements").then(r => r.ok ? r.json() : []).then(d => {
  const sectorParam = new URLSearchParams(location.search).get("sector") || "";
  const rawList = Array.isArray(d) ? d : (Array.isArray(d.items) ? d.items : []);
  window._PLACEMENTS = sectorParam ? rawList.filter(it => String(it.sector || "") === sectorParam) : rawList;
  const list = window._PLACEMENTS;
  const gltf = THREE.GLTFLoader ? new THREE.GLTFLoader() : null;
  list.forEach((it, idx) => {
    const pxp = Number(it.x ?? (idx - 1) * 40) * 0.25;
    const pyp = Math.max(4, Number(it.y ?? 56) * 0.08);
    const pzp = it.z !== undefined ? Number(it.z) * 0.05 : (-30 - idx * 24);
    const scVal = Math.max(0.25, Number(it.scale || 1));
    const col = it.color ? new THREE.Color(it.color) : new THREE.Color(0xfacc15);
    const isGate = /gate/i.test(String(it.name || "") + " " + String(it.kind || ""));
    const geo = isGate ? new THREE.TorusGeometry(6, 0.45, 10, 28) : new THREE.OctahedronGeometry(4, 0);
    const marker = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color: col, roughness: 0.45, metalness: 0.35 }));
    marker.position.set(pxp, pyp, pzp); marker.scale.setScalar(isGate ? scVal * 0.6 : 1);
    placeGrp.add(marker);
    const rel = String(it.model || "").trim().replace(/^\/+/, "").replace(/^out\/+/, "");
    if (rel && gltf) {
      gltf.load(rel, g => {
        placeGrp.remove(marker);
        g.scene.position.set(pxp, pyp, pzp);
        g.scene.scale.setScalar(scVal);
        placeGrp.add(g.scene);
      }, undefined, () => {});
    }
  });
}).catch(() => {});
const glbParam = new URLSearchParams(location.search).get("glb") || "flyer_out/FLY_tech_00_interceptor.glb";
if (glbParam && THREE.GLTFLoader) {
  new THREE.GLTFLoader().load(glbParam, g => { player.clear(); player.add(g.scene); document.getElementById("stat").textContent = "GLB_OK"; }, undefined, () => { document.getElementById("stat").textContent = "GLB_ERR"; });
}
ren.domElement.addEventListener("click", () => { if (ren.domElement.requestPointerLock) ren.domElement.requestPointerLock(); });
addEventListener("mousemove", e => { if (document.pointerLockElement === ren.domElement) { yaw -= e.movementX * 0.0024; pitch = Math.max(-1.1, Math.min(1.1, pitch - e.movementY * 0.0024)); } });
const keys = {};
addEventListener("keydown", e => { const k = e.key.toLowerCase(); keys[k] = true; if (k === "c") { city = city === "ottawa" ? "toronto" : "ottawa"; rebuildCity(); } if (k === "v") { camMode = (camMode + 1) % 2; } });
addEventListener("keyup", e => { keys[e.key.toLowerCase()] = false; });
addEventListener("resize", () => { cam.aspect = innerWidth / innerHeight; cam.updateProjectionMatrix(); ren.setSize(innerWidth, innerHeight); });
function loop() {
  requestAnimationFrame(loop);
  if (keys.a) yaw += 0.025; if (keys.d) yaw -= 0.025;
  if (keys.w) thr = Math.min(1.6, thr + 0.02); if (keys.s) thr = Math.max(0, thr - 0.02);
  const cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch);
  const fx = -sy * cp, fy = sp, fz = -cy * cp;
  px += fx * thr; py = Math.max(3, py + fy * thr); pz += fz * thr;
  player.position.set(px, py, pz); player.rotation.y = yaw; player.rotation.x = pitch;
  if (camMode === 0) { cam.position.set(px + fx * 6, py + fy * 6 + 3, pz + fz * 6); cam.lookAt(px + fx * 200, py + fy * 200, pz + fz * 200); }
  else { cam.position.set(px - fx * 26, py - fy * 14 + 9, pz - fz * 26); cam.lookAt(px + fx * 80, py + fy * 80, pz + fz * 80); }
  hoops.forEach(h => { if (!h.hit && h.m.position.distanceTo(player.position) < 15) { h.hit = true; h.m.material.color.setHex(0xfacc15); gatesHit++; document.getElementById("gates").textContent = "GATES " + gatesHit + "/5"; } });
  let zGrav = 0, zTop = null, zHits = 0;
  for (const it of (window._PLACEMENTS || [])) {
    const v = { radius: 800 };
    String((it.rules || []).join(" ")).replace(/\b(gravity|top_speed|radius)\s*[=:]\s*(-?[\d.]+)/gi, (_, k, val) => { v[k.toLowerCase()] = Number(val); });
    const dx = px - Number(it.x || 0) * 0.25, dz = pz - Number(it.z || 0) * 0.05;
    if (Math.hypot(dx, dz) <= v.radius * 0.25) { zHits++; if (v.gravity) zGrav += v.gravity; if (v.top_speed != null) zTop = zTop == null ? v.top_speed : Math.min(zTop, v.top_speed); }
  }
  const zEl = document.getElementById("zone");
  if (zEl) zEl.textContent = zHits ? ("ZONE " + zHits + " g=" + zGrav.toFixed(1) + (zTop != null ? " cap=" + zTop : "")) : "ZONE BASE";
  ren.render(sc, cam);
}
loop();
</script></body></html>
""".replace("__PAYLOAD__", payload)
OUT_HTML.write_text(html, encoding="utf-8")
print(f"SIMMRA_COCKPIT_BUILT | path={OUT_HTML} | ottawa_blocks={len(ottawa['blocks'])} | toronto_blocks={len(toronto['blocks'])}")
