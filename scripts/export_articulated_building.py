import sys
from pathlib import Path
import bmesh, bpy
from mathutils import Matrix

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
from detailed_building_surfaces import build_articulated_building

PBR = {
    "stone": ((0.38, 0.37, 0.35, 1.0), 0.86, 0.0, 0.0),
    "timber": ((0.42, 0.25, 0.14, 1.0), 0.68, 0.0, 0.0),
    "metal": ((0.24, 0.27, 0.31, 1.0), 0.32, 0.82, 0.0),
    "glass": ((0.96, 0.82, 0.56, 1.0), 0.08, 0.10, 0.45),
    "roof": ((0.16, 0.19, 0.24, 1.0), 0.74, 0.15, 0.0),
}
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.unit_settings.system = "METRIC"
data = build_articulated_building()
mats = {}
for key, (rgba, rough, met, em) in PBR.items():
    m = bpy.data.materials.new("pbr_" + key)
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = met
        if em > 0 and "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = rgba
            bsdf.inputs["Emission Strength"].default_value = em
    mats[key] = m

by_mat = {}
for s in data["surfaces"]:
    mk = str(s.get("mat", "stone")).lower()
    bucket = next((k for k in PBR if k in mk), "glass" if "win" in mk else "stone")
    bm = by_mat.setdefault(bucket, bmesh.new())
    ret = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=s["size"], verts=ret["verts"])
    bmesh.ops.translate(bm, vec=s["center"], verts=ret["verts"])

objs = []
for bucket, bm in by_mat.items():
    me = bpy.data.meshes.new("hall_" + bucket)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("hall_" + bucket, me)
    ob.data.materials.append(mats[bucket])
    bpy.context.collection.objects.link(ob)
    objs.append(ob)

mins = [min((o.matrix_world @ Matrix.Translation(c).translation)[k] for o in objs for c in o.bound_box) for k in range(3)]
maxs = [max((o.matrix_world @ Matrix.Translation(c).translation)[k] for o in objs for c in o.bound_box) for k in range(2)]
shift = Matrix.Translation((-0.5 * (mins[0] + maxs[0]), -0.5 * (mins[1] + maxs[1]), -mins[2]))
for o in objs:
    o.matrix_world = shift @ o.matrix_world

out = REPO / "out" / "assets" / "landmarks" / "articulated_hall.glb"
out.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.export_scene.gltf(filepath=str(out), export_format="GLB", export_yup=True, export_apply=True)
print("ARTICULATED_HALL_OK", len(data["surfaces"]), len(objs), out.stat().st_size)
