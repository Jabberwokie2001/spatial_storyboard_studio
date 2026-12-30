import json, math, sys
from pathlib import Path
import bmesh, bpy
from mathutils import Matrix

import os as _os_sr
REPO = Path(_os_sr.environ['STUDIO_ROOT']) if _os_sr.environ.get('STUDIO_ROOT') else Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
from building_code_tokens import BUILDING_CODE_TOKENS, STYLE_PRESETS, UNIT_SCALE_M

OUT_DIR = REPO / "out" / "assets" / "landmarks"

def mat(name, rgba):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = 0.68
    return m

def box(name, sz, ctr, m):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=sz, verts=bm.verts)
    bmesh.ops.translate(bm, vec=ctr, verts=bm.verts)
    bm.to_mesh(mesh)
    bm.free()
    obj.data.materials.append(m)
    return obj

def wedge_roof(name, w, d, z0, pitch_deg, over, shed, m):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bm = bmesh.new()
    hx, hy = w * 0.5 + over, d * 0.5 + over
    rise = math.tan(math.radians(pitch_deg)) * (d + 2 * over if shed else hy)
    v0, v1 = bm.verts.new((-hx, -hy, z0)), bm.verts.new((hx, -hy, z0))
    v2, v3 = bm.verts.new((hx, hy, z0)), bm.verts.new((-hx, hy, z0))
    if shed:
        v4, v5 = bm.verts.new((-hx, hy, z0 + rise)), bm.verts.new((hx, hy, z0 + rise))
        bm.faces.new((v0, v1, v5, v4))
        bm.faces.new((v4, v5, v2, v3))
        bm.faces.new((v0, v4, v3))
        bm.faces.new((v1, v2, v5))
    else:
        v4, v5 = bm.verts.new((-hx, 0.0, z0 + rise)), bm.verts.new((hx, 0.0, z0 + rise))
        bm.faces.new((v0, v1, v5, v4))
        bm.faces.new((v2, v3, v4, v5))
        bm.faces.new((v3, v0, v4))
        bm.faces.new((v1, v2, v5))
    bm.faces.new((v3, v2, v1, v0))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj.data.materials.append(m)
    return obj

def build_preset(name, p):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = UNIT_SCALE_M
    fh, bw = p["floor_h"], p["bay_w"]
    over = p.get("eaves_m", BUILDING_CODE_TOKENS["eaves_overhang_m"][0])
    recess = p.get("recess_m", BUILDING_CODE_TOKENS["wall_recess_m"][0])
    dw, dh = BUILDING_CODE_TOKENS["door_double_m"]
    w, d, stories = bw * 3.0, bw * 2.0, 2
    h = fh * stories
    m_wall = mat(name + "_wall", (0.72, 0.66, 0.58, 1.0))
    m_trim = mat(name + "_trim", (0.28, 0.24, 0.20, 1.0))
    m_roof = mat(name + "_roof", (0.18, 0.23, 0.29, 1.0))
    objs = [
        box(name + "_body", (w, d, h), (0.0, 0.0, h * 0.5), m_wall),
        box(name + "_door", (dw, recess * 2.0, dh), (0.0, -d * 0.5, dh * 0.5), m_trim),
    ]
    if p["roof"] == "gable":
        objs.append(wedge_roof(name + "_roof", w, d, h, p["pitch_deg"], over, False, m_roof))
    elif p["roof"] == "flat_parapet":
        ph = p["parapet_m"]
        objs.append(box(name + "_parapet", (w + 0.2, d + 0.2, ph), (0.0, 0.0, h + ph * 0.5), m_trim))
    elif p["roof"] == "low_shed":
        objs.append(wedge_roof(name + "_roof", w, d, h, p["pitch_deg"], over, True, m_roof))
    else:
        for i in range(3):
            lw = w - i * bw * 0.55
            objs.append(box(name + "_tier_" + str(i), (lw, d - i * 0.7, fh * 0.55), (-i * 0.5, 0.0, h + i * fh * 0.5 + fh * 0.275), m_roof))
    mins = [min((o.matrix_world @ Matrix.Translation(c).translation)[k] for o in objs for c in o.bound_box) for k in range(3)]
    maxs = [max((o.matrix_world @ Matrix.Translation(c).translation)[k] for o in objs for c in o.bound_box) for k in range(2)]
    shift = Matrix.Translation((-0.5 * (mins[0] + maxs[0]), -0.5 * (mins[1] + maxs[1]), -mins[2]))
    for o in objs:
        o.matrix_world = shift @ o.matrix_world
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    glb = OUT_DIR / (name + ".glb")
    bpy.ops.export_scene.gltf(filepath=str(glb), export_format="GLB", export_yup=True, export_apply=True)
    total_h = round(max((o.matrix_world @ Matrix.Translation(c).translation).z for o in objs for c in o.bound_box), 2)
    (OUT_DIR / (name + ".json")).write_text(json.dumps({"preset": name, "glb": glb.name, "scale_m": total_h}, indent=2), encoding="utf-8")

for k, v in STYLE_PRESETS.items():
    build_preset(k, v)
