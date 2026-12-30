import json, math, sys
from pathlib import Path
import bmesh, bpy
from mathutils import Matrix

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
from flora_season_recipes import FLORA_ARCHETYPES, resolve_flora_form

OUT_DIR = REPO / "out" / "assets" / "flora"

def mat(name, rgba):
    m = bpy.data.materials.new(name)
    bsdf = m.node_tree.nodes.get("Principled BSDF") if m.use_nodes else None
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = 0.72
    return m

def cone(name, r1, r2, h, ctr, m, segs=8):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=h)
    bmesh.ops.translate(bm, vec=ctr, verts=bm.verts)
    bm.to_mesh(mesh)
    bm.free()
    obj.data.materials.append(m)
    return obj

def build_flora(name, soil_m, wind):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    f = resolve_flora_form(name, soil_m, wind)
    h, r, lean = f["scale_m"], f["trunk_r_m"], math.tan(math.radians(f["lean_deg"]))
    tiers = FLORA_ARCHETYPES[name]["tiers"]
    m_bark = mat(name + "_bark", (0.28, 0.19, 0.12, 1.0))
    m_leaf = mat(name + "_leaf", (0.12, 0.30, 0.17, 1.0) if "pine" in name else (0.19, 0.42, 0.18, 1.0))
    objs = [cone(name + "_trunk", r * 1.35, r * 0.35, h * 0.72, (h * 0.22 * lean, 0.0, h * 0.36), m_bark)]
    for i in range(tiers):
        t = (i + 1) / (tiers + 1)
        z = h * (0.28 + 0.66 * t)
        x = z * lean * 0.65 + f["flag_bias"] * h * 0.12
        rad = h * (0.28 if "pine" in name else 0.34) * (1.0 - 0.58 * t)
        objs.append(cone(f"{name}_tier_{i}", rad, rad * 0.14, h * 0.26, (x, 0.0, z), m_leaf))
    if f["blossom"]:
        m_fl = mat(name + "_blossom", (0.95, 0.74, 0.82, 1.0) if "fruit" in name else (0.94, 0.80, 0.24, 1.0))
        for j in range(4):
            ang = j * math.pi * 0.5
            objs.append(cone(f"{name}_bloom_{j}", h * 0.08, h * 0.03, h * 0.10, (h * 0.14 * math.cos(ang), h * 0.14 * math.sin(ang), h * 0.68), m_fl, 6))
    mins = [min((o.matrix_world @ Matrix.Translation(c).translation)[k] for o in objs for c in o.bound_box) for k in range(3)]
    maxs = [max((o.matrix_world @ Matrix.Translation(c).translation)[k] for o in objs for c in o.bound_box) for k in range(2)]
    shift = Matrix.Translation((-0.5 * (mins[0] + maxs[0]), -0.5 * (mins[1] + maxs[1]), -mins[2]))
    for o in objs:
        o.matrix_world = shift @ o.matrix_world
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    glb = OUT_DIR / f"{name}.glb"
    bpy.ops.export_scene.gltf(filepath=str(glb), export_format="GLB", export_yup=True, export_apply=True)
    (OUT_DIR / f"{name}.json").write_text(json.dumps(f, indent=2), encoding="utf-8")

SAMPLES = [
    ("pine_tall", 1.2, 0.12),
    ("pine_thick", 1.1, 0.25),
    ("pine_krummholz", 0.14, 0.90),
    ("fruit_blossom", 0.95, 0.20),
    ("shrub_flowering", 0.45, 0.55),
    ("grass_wildflower", 0.35, 0.40),
]
for spec in SAMPLES:
    build_flora(*spec)
