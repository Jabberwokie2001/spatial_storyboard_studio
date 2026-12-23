# CE-762: Single-canvas native Three.js WebGL cockpit viewer builder
import json, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT_HTML = ROOT / "out" / "simmra_fighter_cockpit.html"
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
payload = json.dumps({'ottawa': ottawa['blocks'], 'toronto': toronto['blocks']})
html_lines = [
    '<!doctype html><html><head><meta charset="utf-8"><title>SIMMRA Native WebGL Cockpit</title>',
    '<style>body{margin:0;overflow:hidden;background:#040914;color:#e2e8f0;font-family:monospace}',
    '#hud{position:fixed;top:12px;left:12px;z-index:2;background:rgba(4,9,20,.82);border:1px solid #38bdf8;padding:8px 10px;font-size:12px}</style>',
    '<script src="assets/vendor/three.min.js"></script>',
    '<script src="assets/vendor/GLTFLoader.js"></script>',
    '</head><body><div id="hud"><b>SIMMRA WEBGL COCKPIT</b> | <span id="stat">READY</span> | WASD fly, C city, Q/E alt</div>',
    '<script>',
    f'const CITIES = {payload}; let city = "ottawa";',
    'const sc = new THREE.Scene(); sc.background = new THREE.Color(0x040914); sc.fog = new THREE.FogExp2(0x040914, 0.008);',
    'const cam = new THREE.PerspectiveCamera(65, innerWidth / innerHeight, 0.1, 600); cam.position.set(0, 14, 24); sc.add(cam);',
    'const ren = new THREE.WebGLRenderer({ antialias: true }); ren.setSize(innerWidth, innerHeight); document.body.appendChild(ren.domElement);',
    'sc.add(new THREE.AmbientLight(0x38bdf8, 0.75));',
    'const dl = new THREE.DirectionalLight(0xffffff, 0.95); dl.position.set(40, 80, 30); sc.add(dl);',
    'sc.add(new THREE.GridHelper(320, 40, 0x0ea5e9, 0x0c4a6e));',
    'const canopy = new THREE.Group();',
    'const strutMat = new THREE.MeshStandardMaterial({ color: 0x1e293b, metalness: 0.7, roughness: 0.35 });',
    'const strutGeo = new THREE.BoxGeometry(0.035, 1.35, 0.035);',
    'for (const sx of [-0.62, 0.62]) { const s = new THREE.Mesh(strutGeo, strutMat); s.position.set(sx, -0.05, -0.95); s.rotation.z = sx > 0 ? 0.24 : -0.24; canopy.add(s); }',
    'const ret = new THREE.Mesh(new THREE.RingGeometry(0.022, 0.028, 24), new THREE.MeshBasicMaterial({ color: 0x34d399, side: THREE.DoubleSide }));',
    'ret.position.set(0, 0, -0.95); canopy.add(ret); cam.add(canopy);',
    'const cityGrp = new THREE.Group(); sc.add(cityGrp);',
    'function rebuildCity() { while (cityGrp.children.length) cityGrp.remove(cityGrp.children[0]);',
    '  const mat = new THREE.MeshStandardMaterial({ color: 0x0284c7, roughness: 0.6, metalness: 0.2 });',
    '  for (const b of CITIES[city]) { const h = b.h || 12; const m = new THREE.Mesh(new THREE.BoxGeometry(b.w || 6, h, b.d || 6), mat); m.position.set(b.x || 0, h / 2, b.z || 0); cityGrp.add(m); } }',
    'rebuildCity();',
    'const glbParam = new URLSearchParams(location.search).get("glb") || "assets/oss_flight/low_poly_f-15.glb";',
    'if (glbParam && THREE.GLTFLoader) { new THREE.GLTFLoader().load(glbParam, g => { g.scene.position.set(0, 8, -28); sc.add(g.scene); document.getElementById("stat").textContent = "GLB_OK"; }, undefined, () => { document.getElementById("stat").textContent = "GLB_ERR"; }); }',
    'const keys = {}; addEventListener("keydown", e => { const k = e.key.toLowerCase(); keys[k] = true; if (k === "c") { city = city === "ottawa" ? "toronto" : "ottawa"; rebuildCity(); } });',
    'addEventListener("keyup", e => { keys[e.key.toLowerCase()] = false; });',
    'addEventListener("resize", () => { cam.aspect = innerWidth / innerHeight; cam.updateProjectionMatrix(); ren.setSize(innerWidth, innerHeight); });',
    'function loop() { requestAnimationFrame(loop); const sp = 0.65;',
    '  if (keys.w) cam.position.z -= sp; if (keys.s) cam.position.z += sp;',
    '  if (keys.a) cam.position.x -= sp; if (keys.d) cam.position.x += sp;',
    '  if (keys.e) cam.position.y += sp * 0.6; if (keys.q) cam.position.y = Math.max(2, cam.position.y - sp * 0.6);',
    '  ren.render(sc, cam); } loop();',
    '</script></body></html>',
]
OUT_HTML.write_text("\n".join(html_lines) + "\n", encoding="utf-8")
print(f"SIMMRA_COCKPIT_BUILT | path={OUT_HTML} | ottawa_blocks={len(ottawa['blocks'])} | toronto_blocks={len(toronto['blocks'])}")
