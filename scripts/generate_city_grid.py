# CE-750
import json, os, random, subprocess
from pathlib import Path
import bmesh, bpy

ROOT = Path(os.environ["STUDIO_ROOT"]) if os.environ.get("STUDIO_ROOT") else Path(__file__).resolve().parent.parent
OUT = ROOT / "out" / "assets" / "landmarks"
CARDS = ROOT / "out" / "cards"
SECTOR_M = 200.0
MAX_HEIGHT_M = 180.0
GRID_RADIUS = int(os.environ.get("CITY_GRID_RADIUS", "1"))
PBR = {
    "concrete": ((0.18, 0.19, 0.22, 1.0), 0.86, 0.05, 0.0),
    "steel": ((0.11, 0.13, 0.16, 1.0), 0.38, 0.84, 0.0),
    "trim": ((0.28, 0.31, 0.36, 1.0), 0.30, 0.88, 0.0),
    "win_warm": ((1.00, 0.78, 0.44, 1.0), 0.12, 0.10, 1.4),
    "neon_cyan": ((0.12, 0.86, 1.00, 1.0), 0.15, 0.05, 3.2),
    "neon_red": ((1.00, 0.24, 0.18, 1.0), 0.15, 0.05, 2.8),
}

def build_sector(sx: int, sz: int) -> Path:
    stem = f"city_sector_{sx}_{sz}"
    glb = OUT / f"{stem}.glb"
    if sx == 0 and sz == 0 and glb.is_file():
        return glb
    rng = random.Random(77 + sx * 31 + sz * 97)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    buckets = {k: bmesh.new() for k in PBR}
    def add_box(mat, cx, cy, cz, w, d, h):
        ret = bmesh.ops.create_cube(buckets[mat], size=1.0)
        bmesh.ops.scale(buckets[mat], vec=(w, d, h), verts=ret["verts"])
        bmesh.ops.translate(buckets[mat], vec=(cx, cy, cz), verts=ret["verts"])
    add_box("concrete", 0.0, 0.0, -0.5, SECTOR_M, SECTOR_M, 1.0)
    towers = []
    for gx, cx in enumerate((-62.0, 0.0, 62.0)):
        for gy, cy in enumerate((-62.0, 0.0, 62.0)):
            h = MAX_HEIGHT_M * rng.uniform(0.58, 0.82)
            bw, bd = rng.uniform(26.0, 38.0), rng.uniform(26.0, 38.0)
            towers.append([round(cx, 2), round(cy, 2), round(bw * 0.56, 2), round(bd * 0.56, 2), round(h, 2)])
            add_box("concrete", cx, cy, h * 0.20, bw * 1.12, bd * 1.12, h * 0.40)
            add_box("steel", cx, cy, h * 0.56, bw * 0.90, bd * 0.90, h * 0.44)
            add_box("trim", cx, cy, h * 0.88, bw * 0.62, bd * 0.62, h * 0.24)
            add_box("neon_cyan" if (gx + gy + sx + sz) % 2 == 0 else "neon_red", cx + bw * 0.58, cy, h * 0.34, 0.6, 4.2, h * 0.22)
    for k, bm in buckets.items():
        m = bpy.data.materials.new("city_" + k)
        bsdf = m.node_tree.nodes.get("Principled BSDF")
        rgba, rg, mt, em = PBR[k]
        if bsdf:
            bsdf.inputs["Base Color"].default_value = rgba
            bsdf.inputs["Roughness"].default_value = rg
            bsdf.inputs["Metallic"].default_value = mt
            if em > 0 and "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = rgba
                bsdf.inputs["Emission Strength"].default_value = em
        me = bpy.data.meshes.new("city_" + k)
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new("city_" + k, me)
        ob.data.materials.append(m)
        bpy.context.collection.objects.link(ob)
    OUT.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(glb), export_format="GLB", export_yup=True, export_apply=True)
    meta = {"sector": [sx, sz], "sector_m": SECTOR_M, "offset_m": [sx * SECTOR_M, sz * SECTOR_M], "aabbs": towers, "bytes": glb.stat().st_size}
    (OUT / f"{stem}.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    if os.environ.get("AUTO_THUMBS", "1") == "1":
        env = dict(os.environ, SPRITE_LIT="1")
        subprocess.run([bpy.app.binary_path, "--background", "--python", str(ROOT / "scripts" / "blender_8dir_render.py"), "--", str(glb), str(CARDS / stem), stem], env=env, check=True)
    print(f"SECTOR_OK {stem} bytes={glb.stat().st_size}", flush=True)
    return glb

if __name__ == "__main__":
    for sx in range(-GRID_RADIUS, GRID_RADIUS + 1):
        for sz in range(-GRID_RADIUS, GRID_RADIUS + 1):
            build_sector(sx, sz)
