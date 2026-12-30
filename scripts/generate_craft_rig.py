import json, os
from pathlib import Path
import bmesh, bpy
from mathutils import Matrix

import os as _os_sr
REPO = Path(_os_sr.environ['STUDIO_ROOT']) if _os_sr.environ.get('STUDIO_ROOT') else Path(__file__).resolve().parent.parent
OUT = REPO / "out" / "assets" / "crafts"

def build_craft_recipe(prompt: str = "") -> dict:
    r = {"hull_len_m": 6.2, "hull_w_m": 1.8, "wingspan_m": 7.6, "pods": 2}
    t = (prompt or "").lower()
    if "wider" in t:
        r["wingspan_m"] += 2.4
    if "sleeker" in t:
        r["hull_len_m"] += 1.8
        r["hull_w_m"] = max(1.1, r["hull_w_m"] - 0.35)
    if "quad" in t or "four" in t:
        r["pods"] = 4
    return r

PBR = {
    "alloy": ((0.54, 0.58, 0.64, 1.0), 0.30, 0.85, 0.0),
    "tile": ((0.16, 0.17, 0.20, 1.0), 0.86, 0.05, 0.0),
    "trim": ((0.24, 0.26, 0.30, 1.0), 0.42, 0.72, 0.0),
    "canopy": ((0.12, 0.36, 0.52, 1.0), 0.08, 0.12, 0.15),
    "thruster": ((0.22, 0.78, 1.00, 1.0), 0.18, 0.20, 1.8),
}

def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    r = build_craft_recipe(os.environ.get("CRAFT_PROMPT", "sleeker wider"))
    if os.environ.get("CRAFT_RECIPE_JSON"):
        r.update(json.loads(os.environ["CRAFT_RECIPE_JSON"]))
    hl, hw, ws, pods = r["hull_len_m"], r["hull_w_m"], r["wingspan_m"], r["pods"]
    parts = [
        ("craft_fuselage", "alloy", (0.0, 0.0, 1.1), (hw, hl * 0.72, 0.92)),
        ("craft_nose", "tile", (0.0, hl * 0.46, 1.02), (hw * 0.62, hl * 0.28, 0.56)),
        ("craft_belly", "tile", (0.0, -0.1, 0.58), (hw * 0.88, hl * 0.68, 0.18)),
        ("craft_canopy", "canopy", (0.0, hl * 0.16, 1.66), (hw * 0.58, hl * 0.32, 0.44)),
        ("craft_spine", "trim", (0.0, -hl * 0.18, 1.62), (0.34, hl * 0.38, 0.24)),
        ("craft_wing_L", "alloy", (ws * 0.28, -0.35, 1.08), (ws * 0.46, 1.85, 0.12)),
        ("craft_wing_R", "alloy", (-ws * 0.28, -0.35, 1.08), (ws * 0.46, 1.85, 0.12)),
        ("craft_fin_L", "trim", (ws * 0.49, -0.55, 1.48), (0.10, 1.25, 0.78)),
        ("craft_fin_R", "trim", (-ws * 0.49, -0.55, 1.48), (0.10, 1.25, 0.78)),
    ]
    xs = [-hw * 0.62, hw * 0.62] if pods == 2 else [-ws * 0.36, -hw * 0.58, hw * 0.58, ws * 0.36]
    for i, px in enumerate(xs):
        parts.append((f"craft_pod_{i}", "trim", (px, -hl * 0.16, 1.02), (0.56, 2.2, 0.54)))
        parts.append((f"craft_thruster_{i}", "thruster", (px, -hl * 0.35, 1.02), (0.42, 0.28, 0.42)))
    mats = {}
    for k, (rgba, rg, mt, em) in PBR.items():
        m = bpy.data.materials.new("craft_" + k)
        bsdf = m.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = rgba
            bsdf.inputs["Roughness"].default_value = rg
            bsdf.inputs["Metallic"].default_value = mt
            if em > 0 and "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = rgba
                bsdf.inputs["Emission Strength"].default_value = em
        mats[k] = m
    for nm, mk, ctr, sz in parts:
        me = bpy.data.meshes.new(nm)
        bm = bmesh.new()
        ret = bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=sz, verts=ret["verts"])
        bmesh.ops.translate(bm, vec=ctr, verts=ret["verts"])
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new(nm, me)
        ob.data.materials.append(mats[mk])
        bpy.context.collection.objects.link(ob)
    OUT.mkdir(parents=True, exist_ok=True)
    glb = OUT / "recon_drone.glb"
    bpy.ops.export_scene.gltf(filepath=str(glb), export_format="GLB", export_yup=True, export_apply=True)
    print("CRAFT_OK", len(parts), glb.stat().st_size)

if __name__ == "__main__":
    main()
