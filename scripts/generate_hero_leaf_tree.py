import math, random, sys
from pathlib import Path
import bmesh, bpy
from mathutils import Vector

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
from blender_rich_tree import add_leaf_blade, add_limb, hex_rgba

TARGET_LEAVES = 18000
OUT = REPO / "out" / "assets" / "flora" / "hero_leaf_tree_12k.glb"

def make_mat(name, hx, rough):
    m = bpy.data.materials.new(name)
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = hex_rgba(hx)
        bsdf.inputs["Roughness"].default_value = rough
    return m

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.unit_settings.system = "METRIC"
rng = random.Random(42)
bm_wood = bmesh.new()
twigs = []

def grow(p, d, ln, rad, order):
    steps = 5 if order == 0 else (3 if order == 1 else 2)
    cur, cd, cr = p, d.normalized(), rad
    for st in range(steps):
        cd = (cd + Vector((rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12), 0.12 if order == 0 else -0.02))).normalized()
        nxt = cur + cd * (ln / steps)
        nr = max(0.011, cr * (0.86 if order == 0 else 0.78))
        add_limb(bm_wood, cur, nxt, cr, nr, 7 if order == 0 else 5)
        if order >= 1:
            twigs.append((cur.copy(), nxt.copy(), cd.copy(), nr))
        if order == 0 and st >= 1:
            t = (st + 1) / steps
            for k in range(3):
                az = st * 2.1 + (2.0 * math.pi * k / 3.0) + rng.uniform(-0.3, 0.3)
                sp = 0.92 - 0.25 * t
                nd = Vector((math.cos(az) * sp, math.sin(az) * sp, 0.22 + 0.35 * t)).normalized()
                grow(cur.lerp(nxt, 0.65), nd, ln * (0.58 - 0.16 * t), max(0.02, nr * 0.62), 1)
        cur, cr = nxt, nr
    if order < 3:
        n_kids = 4 if order == 0 else 3
        for k in range(n_kids):
            az = (2.0 * math.pi * k / n_kids) + rng.uniform(-0.35, 0.35)
            sp = 0.56 if order == 0 else 0.74
            nd = (cd + Vector((math.cos(az) * sp, math.sin(az) * sp, 0.22 - 0.10 * order))).normalized()
            grow(cur, nd, ln * 0.66, max(0.013, cr * 0.72), order + 1)

grow(Vector((0.0, 0.0, 0.0)), Vector((0.0, 0.0, 1.0)), 4.6, 0.36, 0)
bm_leaves = [bmesh.new(), bmesh.new(), bmesh.new()]
per_twig = max(1, TARGET_LEAVES // max(1, len(twigs)))
leaf_count = 0
for a, b, td, tr in twigs:
    for _ in range(per_twig):
        pos = a.lerp(b, rng.random()) + Vector((rng.uniform(-0.26, 0.26), rng.uniform(-0.26, 0.26), rng.uniform(-0.18, 0.22)))
        ld = (td + Vector((rng.uniform(-0.95, 0.95), rng.uniform(-0.95, 0.95), rng.uniform(-0.45, 0.55)))).normalized()
        bucket = 2 if pos.z > 5.0 else (1 if pos.z > 3.1 else 0)
        llen = rng.uniform(0.11, 0.19)
        add_leaf_blade(bm_leaves[bucket], pos, ld, llen, llen * 0.54, rng)
        leaf_count += 1

specs = [("hero_bark", bm_wood, "#4A3423", 0.88)]
for idx, (bm_l, hx) in enumerate(zip(bm_leaves, ("#1B4326", "#2D6A3E", "#52944B"))):
    specs.append((f"hero_leaves_{idx}", bm_l, hx, 0.62))
for nm, bm, hx, rg in specs:
    me = bpy.data.meshes.new(nm)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(nm, me)
    ob.data.materials.append(make_mat(nm + "_mat", hx, rg))
    bpy.context.collection.objects.link(ob)

OUT.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.export_scene.gltf(filepath=str(OUT), export_format="GLB", export_yup=True, export_apply=True)
print("HERO_TREE_OK", "twigs", len(twigs), "leaves", leaf_count, "bytes", OUT.stat().st_size)
