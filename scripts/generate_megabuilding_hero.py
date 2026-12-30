import json, random
from pathlib import Path
import bmesh, bpy

import os as _os_sr
REPO = Path(_os_sr.environ['STUDIO_ROOT']) if _os_sr.environ.get('STUDIO_ROOT') else Path(__file__).resolve().parent.parent
OUT = REPO / "out" / "assets" / "landmarks"
STORIES = 48
FLOOR_H = 3.5
BAY_W = 3.2

PBR = {
    "concrete": ((0.17, 0.18, 0.21, 1.0), 0.86, 0.05, 0.0),
    "steel": ((0.11, 0.13, 0.17, 1.0), 0.34, 0.86, 0.0),
    "trim": ((0.30, 0.33, 0.39, 1.0), 0.26, 0.90, 0.0),
    "win_warm": ((1.00, 0.79, 0.46, 1.0), 0.10, 0.12, 1.5),
    "neon_cyan": ((0.10, 0.88, 1.00, 1.0), 0.14, 0.05, 3.4),
    "neon_amber": ((1.00, 0.42, 0.12, 1.0), 0.14, 0.05, 2.8),
}

rng = random.Random(108)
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

for st in range(STORIES):
    tier = 0 if st < 18 else (1 if st < 34 else 2)
    bx = 16 if tier == 0 else (12 if tier == 1 else 8)
    by = 14 if tier == 0 else (10 if tier == 1 else 7)
    w, d = bx * BAY_W, by * BAY_W
    z0 = st * FLOOR_H
    zc = z0 + FLOOR_H * 0.5
    mech = (st % 12 == 11)
    add_box("concrete", 0.0, 0.0, zc, w - 0.5, d - 0.5, FLOOR_H - 0.08)
    add_box("trim", 0.0, 0.0, z0 + FLOOR_H - 0.14, w + 0.52, d + 0.52, 0.28)
    for sx in (-1, 1):
        for sy in (-1, 1):
            add_box("steel", sx * w * 0.5, sy * d * 0.5, zc, 1.35, 1.35, FLOOR_H)
            add_box("trim", sx * (w * 0.5 + 0.35), sy * (d * 0.5 + 0.35), zc, 0.38, 0.38, FLOOR_H)
    for axis, span, depth in (("x", bx, d), ("y", by, w)):
        for side in (-1, 1):
            for bi in range(span):
                u = (bi + 0.5 - span * 0.5) * BAY_W
                lit = (not mech) and (rng.random() < 0.62)
                pane = "win_warm" if lit else "steel"
                parts = (
                    (0.0, 0.02, 2.35, 0.12, 0.0, 2.15, pane),
                    (0.0, 0.24, 2.68, 0.44, -1.18, 0.20, "concrete"),
                    (0.0, 0.26, 2.74, 0.48, 1.18, 0.24, "concrete"),
                    (-1.26, 0.20, 0.22, 0.38, 0.0, 2.52, "steel"),
                    (1.26, 0.20, 0.22, 0.38, 0.0, 2.52, "steel"),
                    (-0.42, 0.14, 0.08, 0.18, 0.0, 2.16, "trim"),
                    (0.42, 0.14, 0.08, 0.18, 0.0, 2.16, "trim"),
                    (0.0, 0.16, 2.40, 0.20, 0.42, 0.09, "trim"),
                    (0.0, 0.34, 2.62, 0.28, 0.88, 0.07, "trim"),
                    (0.0, 0.34, 2.62, 0.28, -0.62, 0.07, "trim"),
                )
                for dx, dy, szx, szy, dz, szz, mt in parts:
                    if axis == "x":
                        add_box(mt, u + dx, side * (depth * 0.5 + dy), zc + dz, szx, szy, szz)
                    else:
                        add_box(mt, side * (depth * 0.5 + dy), u + dx, zc + dz, szy, szx, szz)
    if st < 14:
        for side in (-1, 1):
            add_box("neon_cyan" if st % 2 == 0 else "neon_amber", side * (w * 0.5 + 0.55), 0.0, zc, 0.24, 2.2, FLOOR_H * 0.88)
    print(f"STORY {st + 1:02d}/{STORIES} tier={tier} boxes={boxes} est_tris={boxes * 12}", flush=True)

top_z = STORIES * FLOOR_H
for k in range(6):
    add_box("steel", -8.0 + k * 3.2, 0.0, top_z + 2.2, 2.2, 5.4, 4.4)
for sx in (-6.5, 0.0, 6.5):
    add_box("trim", sx, 0.0, top_z + 14.0, 0.55, 0.55, 28.0)
    add_box("neon_cyan", sx, 0.0, top_z + 26.5, 0.72, 0.72, 2.2)

for k, bm in buckets.items():
    m = bpy.data.materials.new("mega_" + k)
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    rgba, rg, mt, em = PBR[k]
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = rg
        bsdf.inputs["Metallic"].default_value = mt
        if em > 0 and "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = rgba
            bsdf.inputs["Emission Strength"].default_value = em
    me = bpy.data.meshes.new("mega_" + k)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("mega_" + k, me)
    ob.data.materials.append(m)
    bpy.context.collection.objects.link(ob)

OUT.mkdir(parents=True, exist_ok=True)
glb = OUT / "megabuilding_hero.glb"
bpy.ops.export_scene.gltf(filepath=str(glb), export_format="GLB", export_yup=True, export_apply=True)
meta = {"id": "megabuilding_hero", "stories": STORIES, "height_m": top_z, "boxes": boxes, "est_tris": boxes * 12, "draw_calls": len(buckets), "bytes": glb.stat().st_size}
(OUT / "megabuilding_hero.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
print("MEGABUILDING_OK", boxes, boxes * 12, glb.stat().st_size, flush=True)
