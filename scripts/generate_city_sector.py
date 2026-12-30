import json, random
from pathlib import Path
import bmesh, bpy

import os as _os_sr
REPO = Path(_os_sr.environ['STUDIO_ROOT']) if _os_sr.environ.get('STUDIO_ROOT') else Path(__file__).resolve().parent.parent
OUT = REPO / "out" / "assets" / "landmarks"
SECTOR_M = 200.0
MAX_HEIGHT_M = 180.0
BRIDGE_CEIL_RATIO = 0.30

PBR = {
    "concrete": ((0.18, 0.19, 0.22, 1.0), 0.86, 0.05, 0.0),
    "steel": ((0.11, 0.13, 0.16, 1.0), 0.38, 0.84, 0.0),
    "trim": ((0.28, 0.31, 0.36, 1.0), 0.30, 0.88, 0.0),
    "win_warm": ((1.00, 0.78, 0.44, 1.0), 0.12, 0.10, 1.4),
    "neon_cyan": ((0.12, 0.86, 1.00, 1.0), 0.15, 0.05, 3.2),
    "neon_red": ((1.00, 0.24, 0.18, 1.0), 0.15, 0.05, 2.8),
}

rng = random.Random(77)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.unit_settings.system = "METRIC"
buckets = {k: bmesh.new() for k in PBR}
boxes = 0

def add_box(mat, cx, cy, cz, sx, sy, sz):
    global boxes
    bm = buckets[mat]
    ret = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=ret["verts"])
    bmesh.ops.translate(bm, vec=(cx, cy, cz), verts=ret["verts"])
    boxes += 1

add_box("concrete", 0.0, 0.0, -0.5, SECTOR_M, SECTOR_M, 1.0)
coords = [-62.0, 0.0, 62.0]
towers = []
for gx, cx in enumerate(coords):
    for gy, cy in enumerate(coords):
        h = MAX_HEIGHT_M * rng.uniform(0.60, 0.80)
        bw, bd = rng.uniform(28.0, 38.0), rng.uniform(28.0, 38.0)
        towers.append((gx, gy, cx, cy, bw, bd, h))
        print(f"TOWER {gx},{gy} h={h:.1f}m footprint={bw:.1f}x{bd:.1f}m boxes={boxes}", flush=True)
        add_box("concrete", cx, cy, h * 0.20, bw * 1.12, bd * 1.12, h * 0.40)
        add_box("steel", cx, cy, h * 0.56, bw * 0.90, bd * 0.90, h * 0.44)
        add_box("trim", cx, cy, h * 0.88, bw * 0.62, bd * 0.62, h * 0.24)
        for z in range(9, int(h * 0.84), 9):
            w_scale = 1.13 if z < h * 0.40 else 0.91
            add_box("win_warm", cx, cy, float(z), bw * w_scale, bd * 0.72, 1.1)
            add_box("win_warm", cx, cy, float(z), bw * 0.72, bd * w_scale, 1.1)
        sign_mat = "neon_cyan" if (gx + gy) % 2 == 0 else "neon_red"
        add_box(sign_mat, cx + bw * 0.58, cy, h * 0.34, 0.6, 4.2, h * 0.22)
        add_box("trim", cx, cy, h + 3.0, 4.5, 4.5, 6.0)

bridges = 0
max_bridge_z = MAX_HEIGHT_M * BRIDGE_CEIL_RATIO
by_grid = {(t[0], t[1]): t for t in towers}
for (gx, gy), (_, _, cx, cy, bw, bd, h) in by_grid.items():
    for dx, dy in ((1, 0), (0, 1)):
        nb = by_grid.get((gx + dx, gy + dy))
        if nb and bridges < 6:
            bz = min(max_bridge_z, min(h, nb[6]) * 0.24)
            mx, my = 0.5 * (cx + nb[2]), 0.5 * (cy + nb[3])
            sx = abs(nb[2] - cx) if dx else 6.5
            sy = abs(nb[3] - cy) if dy else 6.5
            add_box("steel", mx, my, bz, sx, sy, 3.2)
            add_box("neon_cyan", mx, my, bz - 1.7, sx, sy * 0.4, 0.45)
            bridges += 1
            print(f"BRIDGE #{bridges} z={bz:.1f}m span={max(sx, sy):.1f}m (ceil={max_bridge_z:.1f}m)", flush=True)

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
glb = OUT / "city_sector_0_0.glb"
bpy.ops.export_scene.gltf(filepath=str(glb), export_format="GLB", export_yup=True, export_apply=True)
meta = {"sector": [0, 0], "sector_m": SECTOR_M, "boxes": boxes, "est_tris": boxes * 12, "bridges": bridges, "bridge_ceil_m": max_bridge_z, "aabbs": [[round(t[2], 2), round(t[3], 2), round(t[4] * 0.56, 2), round(t[5] * 0.56, 2), round(t[6], 2)] for t in towers], "bytes": glb.stat().st_size}
(OUT / "city_sector_0_0.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
print("CITY_SECTOR_OK", boxes, bridges, glb.stat().st_size)
