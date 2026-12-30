# CE-750
import json, math, os, subprocess
from pathlib import Path
import bmesh, bpy

ROOT = Path(os.environ["STUDIO_ROOT"]) if os.environ.get("STUDIO_ROOT") else Path(__file__).resolve().parent.parent
OUT = ROOT / "out" / "assets" / "landmarks"
CARDS = ROOT / "out" / "cards"
ASSETS = ("ring_booster_cyan", "ring_course_amber", "gate_arch_hex", "pad_hex_h", "pad_dock_bay")
PBR = {
    "hull": ((0.22, 0.25, 0.30, 1.0), 0.36, 0.82, 0.0),
    "dark": ((0.09, 0.11, 0.14, 1.0), 0.44, 0.78, 0.0),
    "cyan": ((0.10, 0.86, 1.00, 1.0), 0.14, 0.05, 3.4),
    "amber": ((1.00, 0.64, 0.12, 1.0), 0.16, 0.05, 3.0),
}

def build_asset(stem: str) -> Path:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    buckets = {k: bmesh.new() for k in PBR}
    def box(mat, cx, cy, cz, sx, sy, sz, rot_y=0.0):
        ret = bmesh.ops.create_cube(buckets[mat], size=1.0)
        bmesh.ops.scale(buckets[mat], vec=(sx, sy, sz), verts=ret["verts"])
        if rot_y:
            ca, sa = math.cos(rot_y), math.sin(rot_y)
            for v in ret["verts"]:
                vx, vz = v.co.x, v.co.z
                v.co.x, v.co.z = vx * ca + vz * sa, -vx * sa + vz * ca
        bmesh.ops.translate(buckets[mat], vec=(cx, cy, cz), verts=ret["verts"])
    if stem.startswith("ring_"):
        glow = "cyan" if "cyan" in stem else "amber"
        segs, rad = 24, 14.0
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            x, z = math.cos(a) * rad, math.sin(a) * rad + rad + 2.0
            box("hull", x, 0.0, z, 2.2, 3.4, 3.9, rot_y=-a)
            box("dark", x * 1.06, 0.0, (z - rad - 2.0) * 1.06 + rad + 2.0, 0.9, 4.1, 2.2, rot_y=-a)
            box(glow, x * 0.90, 0.0, (z - rad - 2.0) * 0.90 + rad + 2.0, 0.55, 2.6, 2.8, rot_y=-a)
        box("dark", 0.0, 0.0, 1.2, 12.0, 5.2, 2.4)
    elif stem == "gate_arch_hex":
        for i in range(13):
            a = math.pi * i / 12.0
            x, z = math.cos(a) * 15.0, math.sin(a) * 18.0 + 4.0
            box("hull", x, 0.0, z, 2.6, 4.0, 3.6, rot_y=-a)
            box("cyan" if i % 2 == 0 else "amber", x * 0.88, 0.0, z, 0.6, 3.0, 2.0, rot_y=-a)
        for sx in (-15.0, 15.0):
            box("dark", sx, 0.0, 2.5, 5.6, 6.4, 5.0)
    else:
        for i in range(6):
            a = math.pi / 3.0 * i
            box("dark", math.cos(a) * 12.0, math.sin(a) * 12.0, 1.2, 12.5, 4.2, 2.4, rot_y=a)
        box("hull", 0.0, 0.0, 1.5, 22.0, 22.0, 2.6)
        box("amber", -3.2, 0.0, 2.86, 1.1, 9.2, 0.14)
        box("amber", 3.2, 0.0, 2.86, 1.1, 9.2, 0.14)
        box("amber", 0.0, 0.0, 2.86, 5.6, 1.1, 0.14)
        for sx in (-11.0, 11.0):
            for sy in (-11.0, 11.0):
                box("cyan", sx, sy, 3.4, 1.2, 1.2, 1.4)
        if stem == "pad_dock_bay":
            for sx in (-9.5, 9.5):
                box("hull", sx, 0.0, 7.2, 3.4, 16.0, 9.2)
            box("dark", 0.0, 0.0, 12.2, 22.4, 16.4, 2.2)
            box("cyan", 0.0, -8.2, 11.4, 15.0, 0.5, 0.8)
    tris = 0
    for k, bm in buckets.items():
        m = bpy.data.materials.new(f"{stem}_{k}")
        bsdf = m.node_tree.nodes.get("Principled BSDF")
        rgba, rg, mt, em = PBR[k]
        if bsdf:
            bsdf.inputs["Base Color"].default_value = rgba
            bsdf.inputs["Roughness"].default_value = rg
            bsdf.inputs["Metallic"].default_value = mt
            if em > 0 and "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = rgba
                bsdf.inputs["Emission Strength"].default_value = em
        me = bpy.data.meshes.new(f"{stem}_{k}")
        bm.to_mesh(me)
        tris += sum(max(0, len(f.verts) - 2) for f in bm.faces)
        bm.free()
        ob = bpy.data.objects.new(f"{stem}_{k}", me)
        ob.data.materials.append(m)
        bpy.context.collection.objects.link(ob)
    OUT.mkdir(parents=True, exist_ok=True)
    glb = OUT / f"{stem}.glb"
    bpy.ops.export_scene.gltf(filepath=str(glb), export_format="GLB", export_yup=True, export_apply=True)
    (OUT / f"{stem}.json").write_text(json.dumps({"id": stem, "tris": tris, "draw_calls": len(buckets), "bytes": glb.stat().st_size}, indent=2), encoding="utf-8")
    if os.environ.get("AUTO_THUMBS", "1") == "1":
        env = dict(os.environ, SPRITE_LIT="1")
        subprocess.run([bpy.app.binary_path, "--background", "--python", str(ROOT / "scripts" / "blender_8dir_render.py"), "--", str(glb), str(CARDS / stem), stem], env=env, check=True)
    print(f"INFRA_OK {stem} tris={tris} bytes={glb.stat().st_size}", flush=True)
    return glb

if __name__ == "__main__":
    for st in ASSETS:
        build_asset(st)
