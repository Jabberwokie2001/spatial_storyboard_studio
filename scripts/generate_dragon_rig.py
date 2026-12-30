from pathlib import Path
import bmesh, bpy

import os as _os_sr
REPO = Path(_os_sr.environ['STUDIO_ROOT']) if _os_sr.environ.get('STUDIO_ROOT') else Path(__file__).resolve().parent.parent
OUT = REPO / "out" / "assets" / "creatures"
OUT.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.unit_settings.system = "METRIC"

BONES = [
    ("root", None, (0.0, 0.0, 1.4), (0.0, 0.4, 1.4), (0.35, 0.45, 0.35)),
    ("spine_0", "root", (0.0, 0.4, 1.4), (0.0, 1.3, 1.55), (0.42, 0.9, 0.42)),
    ("spine_1", "spine_0", (0.0, 1.3, 1.55), (0.0, 2.1, 1.75), (0.36, 0.8, 0.36)),
    ("neck", "spine_1", (0.0, 2.1, 1.75), (0.0, 2.9, 2.25), (0.22, 0.85, 0.22)),
    ("head", "neck", (0.0, 2.9, 2.25), (0.0, 3.55, 2.3), (0.28, 0.65, 0.26)),
    ("wing_L", "spine_1", (0.35, 1.8, 1.85), (2.9, 1.4, 2.45), (2.55, 1.15, 0.06)),
    ("wing_R", "spine_1", (-0.35, 1.8, 1.85), (-2.9, 1.4, 2.45), (2.55, 1.15, 0.06)),
    ("tail_0", "root", (0.0, 0.0, 1.4), (0.0, -1.2, 1.15), (0.24, 1.2, 0.24)),
    ("tail_1", "tail_0", (0.0, -1.2, 1.15), (0.0, -2.5, 0.9), (0.12, 1.3, 0.12)),
]
arm_data = bpy.data.armatures.new("DragonArmature")
arm_obj = bpy.data.objects.new("DragonRig", arm_data)
bpy.context.collection.objects.link(arm_obj)
bpy.context.view_layer.objects.active = arm_obj
bpy.ops.object.mode_set(mode="EDIT")
eb = arm_data.edit_bones
for name, par, head, tail, _ in BONES:
    b = eb.new(name)
    b.head, b.tail = head, tail
    if par:
        b.parent = eb[par]
bpy.ops.object.mode_set(mode="OBJECT")

for name, _, head, tail, sz in BONES:
    me = bpy.data.meshes.new(f"dragon_{name}")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=sz, verts=bm.verts)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(f"dragon_{name}", me)
    ob.location = tuple((head[i] + tail[i]) * 0.5 for i in range(3))
    ob.parent = arm_obj
    ob.parent_type = "BONE"
    ob.parent_bone = name
    bpy.context.collection.objects.link(ob)

bpy.ops.export_scene.gltf(filepath=str(OUT / "dragon_rig.glb"), export_format="GLB", export_yup=True)
