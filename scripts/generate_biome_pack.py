import json, math, random, sys
from pathlib import Path
import bmesh, bpy
from mathutils import Vector

import os as _os_sr
REPO = Path(_os_sr.environ['STUDIO_ROOT']) if _os_sr.environ.get('STUDIO_ROOT') else Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
from blender_rich_tree import add_leaf_blade, add_limb, hex_rgba
from flora_season_recipes import resolve_flora_form

SPECIES = [
    ("trees", "pinus_strobus_tall", "pine_tall", 1.2, 0.12, 5, 0.58, 0.08, True, "#1F4E35"),
    ("trees", "pinus_banksiana_thick", "pine_thick", 1.0, 0.28, 4, 0.66, 0.04, True, "#235238"),
    ("trees", "pinus_krummholz_bay", "pine_krummholz", 0.14, 0.90, 3, 0.78, -0.05, True, "#2A583D"),
    ("trees", "thuja_headland", "pine_krummholz", 0.22, 0.78, 4, 0.52, -0.08, True, "#244C32"),
    ("trees", "betula_papyrifera", "fruit_blossom", 0.75, 0.35, 3, 0.54, -0.14, False, "#699B42"),
    ("trees", "quercus_rubra", "pine_thick", 0.95, 0.22, 3, 0.72, -0.06, False, "#4E7A34"),
    ("trees", "acer_saccharum", "pine_tall", 1.10, 0.16, 2, 0.56, -0.04, False, "#5A8F3D"),
    ("trees", "malus_blossom", "fruit_blossom", 0.90, 0.20, 3, 0.68, -0.08, False, "#F7C6D4"),
    ("shrubs", "juniperus_mat", "shrub_flowering", 0.18, 0.82, 4, 0.82, -0.18, True, "#2E5E42"),
    ("shrubs", "vaccinium_bloom", "shrub_flowering", 0.42, 0.48, 3, 0.62, -0.04, False, "#F4D03F"),
    ("grasses", "danthonia_tuft", "grass_wildflower", 0.25, 0.65, 5, 0.48, 0.12, False, "#7CA854"),
    ("grasses", "aster_meadow", "grass_wildflower", 0.55, 0.30, 5, 0.44, 0.16, False, "#9B59B6"),
]

def make_mat(name, hx):
    m = bpy.data.materials.new(name)
    bsdf = m.node_tree.nodes.get("Principled BSDF") if m.use_nodes else None
    if bsdf:
        bsdf.inputs["Base Color"].default_value = hex_rgba(hx)
        bsdf.inputs["Roughness"].default_value = 0.72
    return m

def build_species(biome, layer, sp, arch, soil_m, wind, whorl, spread, drape, needle, hx, seed):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rng = random.Random(seed)
    f = resolve_flora_form(arch, soil_m, wind)
    h, r0 = f["scale_m"], f["trunk_r_m"]
    lean = Vector((math.tan(math.radians(f["lean_deg"])) * 0.55, 0.0, 1.0)).normalized()
    bm_w, bm_f = bmesh.new(), bmesh.new()

    def dress(a, b, d, rad):
        leaf_len = max(0.035, rad * (3.8 if needle else 5.2))
        leaf_w = leaf_len * (0.18 if needle else 0.52)
        cnt = 8 if needle else 5
        for i in range(cnt):
            pos = a.lerp(b, (i + rng.random()) / cnt)
            ld = (d + Vector((rng.uniform(-0.8, 0.8), rng.uniform(-0.8, 0.8), drape))).normalized()
            add_leaf_blade(bm_f, pos, ld, leaf_len * rng.uniform(0.85, 1.18), leaf_w, rng)

    def grow(p, d, ln, rad, order):
        tip = p + d * ln
        r_tip = max(0.008, rad * 0.62)
        add_limb(bm_w, p, tip, rad, r_tip, 5 if order == 0 else 4)
        if order >= 2 or layer == "grasses":
            dress(p, tip, d, r_tip)
        if order < (1 if layer == "grasses" else 2):
            for k in range(whorl):
                az = 2.0 * math.pi * k / whorl + rng.uniform(-0.25, 0.25)
                bias = Vector((f["flag_bias"] * 0.45, 0.0, 0.0))
                nd = (d + Vector((math.cos(az) * spread, math.sin(az) * spread, drape)) + bias).normalized()
                grow(p.lerp(tip, 0.48 + 0.45 * (k / max(1, whorl))), nd, ln * 0.64, r_tip * 0.86, order + 1)

    grow(Vector((0, 0, 0)), lean, h * (0.62 if layer == "trees" else 0.78), r0, 0)
    out_dir = REPO / "out" / "assets" / "flora" / biome / layer / sp
    out_dir.mkdir(parents=True, exist_ok=True)
    for nm, bm, hx_c in ((sp + "_wood", bm_w, "#4B3624"), (sp + "_foliage", bm_f, hx)):
        me = bpy.data.meshes.new(nm)
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new(nm, me)
        ob.data.materials.append(make_mat(nm + "_mat", hx_c))
        bpy.context.collection.objects.link(ob)
    glb = out_dir / f"{sp}.glb"
    bpy.ops.export_scene.gltf(filepath=str(glb), export_format="GLB", export_yup=True, export_apply=True)
    return {"layer": layer, "species": sp, "scale_m": f["scale_m"], "trunk_r_m": r0, "bytes": glb.stat().st_size}

rows = [build_species("georgian_bay", *row, 100 + idx) for idx, row in enumerate(SPECIES)]
by_layer = {}
for r in rows:
    by_layer[r["layer"]] = by_layer.get(r["layer"], 0) + 1
manifest = {"biome": "georgian_bay", "species_count": len(rows), "by_layer": by_layer, "total_bytes": sum(r["bytes"] for r in rows), "items": rows}
(REPO / "out" / "assets" / "flora" / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
