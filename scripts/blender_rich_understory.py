import math, pathlib, random, sys
import bpy, bmesh
from mathutils import Vector
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from flora_season_recipes import SEASON_PALETTES
from blender_rich_tree import add_leaf_blade, add_limb, hex_rgba

def finish_part(bm, name, rgba, rough):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    mat = bpy.data.materials.new(name + '_mat')
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = rgba
    bsdf.inputs['Roughness'].default_value = rough
    ob.data.materials.append(mat)
    return len(me.polygons)

def build_understory(kind='shrub', season='autumn', variant=0, seed=31, out_path=None):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rng = random.Random(seed)
    tris = 0
    if kind == 'shrub':
        pal = SEASON_PALETTES[season]['shrubs'][variant % 4]
        bm_wood = bmesh.new()
        bm_leaves = [bmesh.new() for _ in pal]
        stems = 7 + (variant % 3) * 2
        for s in range(stems):
            az = (2.0 * math.pi * s / stems) + rng.uniform(-0.32, 0.32)
            tilt = rng.uniform(0.38, 0.92)
            p0 = Vector((math.cos(az) * 0.08, math.sin(az) * 0.08, 0.0))
            d = Vector((math.cos(az) * math.sin(tilt), math.sin(az) * math.sin(tilt), math.cos(tilt))).normalized()
            p1 = p0 + d * rng.uniform(0.55, 0.95)
            add_limb(bm_wood, p0, p1, 0.045, 0.016, 5)
            for k in range(3):
                sub_a = az + rng.uniform(-0.75, 0.75)
                sd = Vector((math.cos(sub_a) * 0.72, math.sin(sub_a) * 0.72, rng.uniform(0.28, 0.78))).normalized()
                a0 = p0.lerp(p1, 0.35 + 0.3 * k)
                a1 = a0 + sd * rng.uniform(0.32, 0.56)
                add_limb(bm_wood, a0, a1, 0.02, 0.009, 4)
                for i in range(10):
                    lp = a0.lerp(a1, (i + rng.random()) / 10.0)
                    ld = (sd + Vector((rng.uniform(-0.85, 0.85), rng.uniform(-0.85, 0.85), rng.uniform(-0.25, 0.55)))).normalized()
                    add_leaf_blade(bm_leaves[rng.randrange(len(pal))], lp, ld, rng.uniform(0.18, 0.32), rng.uniform(0.11, 0.2), rng)
        tris += finish_part(bm_wood, 'ShrubStems', (0.15, 0.10, 0.07, 1.0), 0.9)
        for i, hx in enumerate(pal):
            tris += finish_part(bm_leaves[i], f'ShrubLeaves_{i}', hex_rgba(hx), 0.64)
    else:
        pal = SEASON_PALETTES[season]['grasses'][variant % 2]
        bm_blades = [bmesh.new() for _ in pal]
        tufts = 42 + variant * 14
        for i in range(tufts):
            az = rng.uniform(0.0, 2.0 * math.pi)
            rad = rng.uniform(0.0, 0.52)
            org = Vector((math.cos(az) * rad, math.sin(az) * rad, 0.0))
            lean = rng.uniform(0.18, 0.62)
            bd = Vector((math.cos(az) * math.sin(lean), math.sin(az) * math.sin(lean), math.cos(lean))).normalized()
            add_leaf_blade(bm_blades[i % len(pal)], org, bd, rng.uniform(0.45, 0.92), rng.uniform(0.05, 0.09), rng)
        for i, hx in enumerate(pal):
            tris += finish_part(bm_blades[i], f'GrassBlades_{i}', hex_rgba(hx), 0.68)
    out = pathlib.Path(out_path or f'{kind}_{season}_{variant}.glb')
    out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(out), export_format='GLB')
    print(f'exported={out.name} quads={tris} bytes={out.stat().st_size}')

if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    k = args[0] if len(args) > 0 else 'shrub'
    s = args[1] if len(args) > 1 else 'autumn'
    v = int(args[2]) if len(args) > 2 else 0
    out = args[3] if len(args) > 3 else str(pathlib.Path(__file__).resolve().parents[1] / 'out' / 'assets' / 'flora' / f'{k}_{s}_{v}.glb')
    build_understory(k, s, v, 31 + v * 17, out)
