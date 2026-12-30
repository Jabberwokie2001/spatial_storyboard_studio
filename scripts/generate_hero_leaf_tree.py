import json, math, os, random, subprocess, sys
from pathlib import Path
import bmesh, bpy
from mathutils import Vector
import os as _os_sr
REPO = Path(_os_sr.environ['STUDIO_ROOT']) if _os_sr.environ.get('STUDIO_ROOT') else Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / 'scripts'))
from blender_rich_tree import add_leaf_blade, add_limb, hex_rgba
from flora_prompt_recipe import DEFAULTS, apply_english_nudge, clamp_recipe
raw_cfg = json.loads(os.environ['FLORA_RECIPE_JSON']) if os.environ.get('FLORA_RECIPE_JSON') else dict(DEFAULTS)
RECIPE = apply_english_nudge(clamp_recipe(raw_cfg), os.environ.get('FLORA_PROMPT', ''))
CROWN_FORM = os.environ.get('FLORA_CROWN', 'dome').strip().lower()
TARGET_LEAVES = RECIPE['leaf_budget']
OUT = REPO / 'out' / 'assets' / 'flora' / 'hero_leaf_tree_12k.glb'
def make_mat(name, hx, rough):
    m = bpy.data.materials.new(name)
    bsdf = m.node_tree.nodes.get('Principled BSDF')
    if bsdf:
        bsdf.inputs['Base Color'].default_value = hex_rgba(hx)
        bsdf.inputs['Roughness'].default_value = rough
    return m
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.unit_settings.system = 'METRIC'
rng = random.Random(42)
bm_wood = bmesh.new()
twigs = []
trunk_len = RECIPE['height_m'] * 0.72
spread_base, density, lower_sc = RECIPE['spread'], RECIPE['branch_density'], RECIPE['lower_limb_scale']
droop = 0.24 if CROWN_FORM == 'weeping' else (0.04 if CROWN_FORM == 'conifer' else (-0.06 if CROWN_FORM == 'upswept' else 0.03))
def grow(p, d, ln, rad, order):
    steps = 6 if order == 0 else (4 if order == 1 else 3)
    cur, cd, cr = p, d.normalized(), rad
    for st in range(steps):
        t = (st + 1) / steps
        step_z = 0.14 if order == 0 else (-droop * (0.6 + 1.4 * t))
        cd = (cd + Vector((rng.uniform(-0.10, 0.10), rng.uniform(-0.10, 0.10), step_z))).normalized()
        nxt = cur + cd * (ln / steps)
        nr = max(0.011, cr * (0.80 if order == 0 else 0.78))
        add_limb(bm_wood, cur, nxt, cr, nr, 7 if order == 0 else 5)
        if order >= 1:
            twigs.append((cur.copy(), nxt.copy(), cd.copy(), nr))
        if order == 0 and st >= 1:
            taper = max(0.32, 1.0 - 0.62 * t) if CROWN_FORM in ('dome', 'conifer') else (0.45 + 0.55 * t if CROWN_FORM == 'upswept' else 1.05 - 0.35 * t)
            for k in range(density):
                az = (st * density + k) * 2.39996 + rng.uniform(-0.24, 0.24)
                sp = spread_base * (1.18 - 0.36 * t)
                lz = 0.42 if CROWN_FORM == 'upswept' else (0.08 if CROWN_FORM == 'conifer' else 0.20 + 0.24 * t)
                nd = Vector((math.cos(az) * sp, math.sin(az) * sp, lz)).normalized()
                grow(cur.lerp(nxt, 0.65), nd, ln * lower_sc * taper, max(0.018, nr * 0.64), 1)
        cur, cr = nxt, nr
    if 0 < order < 3:
        for k in range(density):
            az = (2.0 * math.pi * k / density) + rng.uniform(-0.32, 0.32)
            nd = (cd + Vector((math.cos(az) * spread_base * 0.96, math.sin(az) * spread_base * 0.96, -droop))).normalized()
            grow(cur, nd, ln * 0.64, max(0.012, cr * 0.72), order + 1)
grow(Vector((0.0, 0.0, 0.0)), Vector((0.0, 0.0, 1.0)), trunk_len, 0.36, 0)
bm_leaves = [bmesh.new(), bmesh.new(), bmesh.new()]
per_twig = max(1, TARGET_LEAVES // max(1, len(twigs)))
leaf_count = 0
for a, b, td, tr in twigs:
    for _ in range(per_twig):
        pos = a.lerp(b, rng.random()) + Vector((rng.uniform(-0.22, 0.22), rng.uniform(-0.22, 0.22), rng.uniform(-0.16, 0.18)))
        ld = (td + Vector((rng.uniform(-0.9, 0.9), rng.uniform(-0.9, 0.9), -0.55 if CROWN_FORM == 'weeping' else rng.uniform(-0.4, 0.5)))).normalized()
        bucket = 2 if pos.z > trunk_len * 0.85 else (1 if pos.z > trunk_len * 0.52 else 0)
        llen = rng.uniform(0.11, 0.19)
        add_leaf_blade(bm_leaves[bucket], pos, ld, llen, llen * (0.28 if CROWN_FORM in ('conifer', 'weeping') else 0.54), rng)
        leaf_count += 1
for nm, bm, hx, rg in [('hero_bark', bm_wood, '#4A3423', 0.88)] + [(f'hero_leaves_{i}', bm_leaves[i], c, 0.62) for i, c in enumerate(('#1B4326', '#2D6A3E', '#52944B'))]:
    me = bpy.data.meshes.new(nm)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(nm, me)
    ob.data.materials.append(make_mat(nm + '_mat', hx, rg))
    bpy.context.collection.objects.link(ob)
OUT.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.export_scene.gltf(filepath=str(OUT), export_format='GLB', export_yup=True, export_apply=True)
print('HERO_TREE_OK', CROWN_FORM, 'leaves', leaf_count, 'bytes', OUT.stat().st_size)
if os.environ.get('FLORA_RENDER_8DIR') == '1':
    subprocess.run([bpy.app.binary_path, '--background', '--python', str(REPO / 'scripts' / 'blender_8dir_render.py'), '--', str(OUT), str(REPO / 'out' / 'cards' / 'hero_leaf_tree_12k'), 'hero_leaf_tree_12k'], env=dict(os.environ, SPRITE_LIT='1'), check=True)
