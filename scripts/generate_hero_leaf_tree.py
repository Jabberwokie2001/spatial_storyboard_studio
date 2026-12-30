import json, math, os, random, subprocess, sys
from pathlib import Path
import bmesh, bpy
from mathutils import Vector

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
from blender_rich_tree import add_leaf_blade, add_limb, hex_rgba
from flora_prompt_recipe import DEFAULTS, apply_english_nudge, clamp_recipe

raw_cfg = json.loads(os.environ["FLORA_RECIPE_JSON"]) if os.environ.get("FLORA_RECIPE_JSON") else dict(DEFAULTS)
RECIPE = apply_english_nudge(clamp_recipe(raw_cfg), os.environ.get("FLORA_PROMPT", ""))
TARGET_LEAVES = RECIPE["leaf_budget"]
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
trunk_len = RECIPE["height_m"] * 0.72
spread_base = RECIPE["spread"]
density = RECIPE["branch_density"]
lower_sc = RECIPE["lower_limb_scale"]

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
            for k in range(density):
                az = st * 2.1 + (2.0 * math.pi * k / density) + rng.uniform(-0.3, 0.3)
                sp = spread_base * (1.28 - 0.32 * t)
                nd = Vector((math.cos(az) * sp, math.sin(az) * sp, 0.22 + 0.35 * t)).normalized()
                grow(cur.lerp(nxt, 0.65), nd, ln * lower_sc * (1.0 - 0.22 * t), max(0.02, nr * 0.62), 1)
        cur, cr = nxt, nr
    if order < 3:
        n_kids = density + 1 if order == 0 else density
        for k in range(n_kids):
            az = (2.0 * math.pi * k / n_kids) + rng.uniform(-0.35, 0.35)
            sp = spread_base * (0.84 if order == 0 else 1.08)
            nd = (cd + Vector((math.cos(az) * sp, math.sin(az) * sp, 0.22 - 0.10 * order))).normalized()
            grow(cur, nd, ln * 0.66, max(0.013, cr * 0.72), order + 1)

grow(Vector((0.0, 0.0, 0.0)), Vector((0.0, 0.0, 1.0)), trunk_len, 0.36, 0)
bm_leaves = [bmesh.new(), bmesh.new(), bmesh.new()]
per_twig = max(1, TARGET_LEAVES // max(1, len(twigs)))
leaf_count = 0
for a, b, td, tr in twigs:
    for _ in range(per_twig):
        pos = a.lerp(b, rng.random()) + Vector((rng.uniform(-0.26, 0.26), rng.uniform(-0.26, 0.26), rng.uniform(-0.18, 0.22)))
        ld = (td + Vector((rng.uniform(-0.95, 0.95), rng.uniform(-0.95, 0.95), rng.uniform(-0.45, 0.55)))).normalized()
        bucket = 2 if pos.z > trunk_len * 1.05 else (1 if pos.z > trunk_len * 0.65 else 0)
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
print("HERO_TREE_OK", RECIPE, "leaves", leaf_count, "bytes", OUT.stat().st_size)
if os.environ.get("FLORA_RENDER_8DIR") == "1":
    env = dict(os.environ, SPRITE_LIT="1")
    subprocess.run([bpy.app.binary_path, "--background", "--python", str(REPO / "scripts" / "blender_8dir_render.py"), "--", str(OUT), str(REPO / "out" / "cards" / "hero_leaf_tree_12k"), "hero_leaf_tree_12k"], env=env, check=True)
