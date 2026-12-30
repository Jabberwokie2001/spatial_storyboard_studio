import math, pathlib, random, sys
import bpy, bmesh
from mathutils import Matrix, Vector
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from flora_season_recipes import SEASON_PALETTES

def hex_rgba(h):
    h = h.lstrip('#')
    c = [int(h[i:i+2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
    return (lin[0], lin[1], lin[2], 1.0)

def add_limb(bm, p0, p1, r0, r1, segs=6):
    vec = p1 - p0
    if vec.length < 1e-4:
        return
    q = Vector((0, 0, 1)).rotation_difference(vec.normalized()).to_matrix().to_4x4()
    ring0, ring1 = [], []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        d = Vector((math.cos(a), math.sin(a), 0.0))
        ring0.append(bm.verts.new(p0 + (q @ (d * r0))))
        ring1.append(bm.verts.new(p1 + (q @ (d * r1))))
    for i in range(segs):
        j = (i + 1) % segs
        bm.faces.new((ring0[i], ring0[j], ring1[j], ring1[i]))

def add_leaf_blade(bm, origin, direction, length, width, rng):
    fwd = direction.normalized()
    up = Vector((0, 0, 1)) if abs(fwd.z) < 0.9 else Vector((1, 0, 0))
    side = fwd.cross(up).normalized()
    norm = side.cross(fwd).normalized()
    twist = Matrix.Rotation(rng.uniform(-0.7, 0.7), 3, fwd)
    side, norm = twist @ side, twist @ norm
    v0 = bm.verts.new(origin)
    v1 = bm.verts.new(origin + fwd * (length * 0.42) + side * (width * 0.5) + norm * (length * 0.08))
    v2 = bm.verts.new(origin + fwd * length - norm * (length * 0.12))
    v3 = bm.verts.new(origin + fwd * (length * 0.42) - side * (width * 0.5) + norm * (length * 0.08))
    bm.faces.new((v0, v1, v2, v3))

ARCHETYPES = (
    ('broad_oak', 0.44, 0.78, -0.06, 1.0, 0.34),
    ('weeping_drape', 0.46, 0.88, -0.34, 0.88, 0.24),
    ('vase_elm', 0.50, 0.48, -0.10, 1.08, 0.30),
)

def build_tree(season='autumn', variant=0, seed=7, out_path=None):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rng = random.Random(seed)
    _, start_t, base_spread, drape_z, l_scale, w_scale = ARCHETYPES[variant % len(ARCHETYPES)]
    bm_wood, bm_leaves = bmesh.new(), [bmesh.new(), bmesh.new(), bmesh.new()]
    def dress_twig(a, b, d, count):
        for i in range(count):
            pos = a.lerp(b, (i + rng.random()) / max(1, count))
            ld = (d + Vector((rng.uniform(-0.85, 0.85), rng.uniform(-0.85, 0.85), drape_z + rng.uniform(-0.35, 0.45)))).normalized()
            add_leaf_blade(bm_leaves[rng.randrange(3)], pos, ld, rng.uniform(0.32, 0.56) * l_scale, rng.uniform(0.18, 0.32) * (w_scale / 0.3), rng)
    def grow_twig(p, d, length, rad, depth):
        tip = p + (d + Vector((0, 0, drape_z))).normalized() * length
        add_limb(bm_wood, p, tip, rad, max(0.012, rad * 0.62), 4)
        dress_twig(p, tip, d, 5 if depth == 0 else 7)
        if depth < 1:
            for sgn in (-1.0, 1.0):
                nd = (d + Vector((sgn * rng.uniform(0.35, 0.7), rng.uniform(-0.5, 0.5), drape_z))).normalized()
                grow_twig(p.lerp(tip, rng.uniform(0.45, 0.95)), nd, length * 0.74, rad * 0.66, depth + 1)
    def grow(p, d, length, rad, order):
        mid = p + d * (length * 0.5) + Vector((rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12), 0.04)) * length
        tip = p + d * length
        add_limb(bm_wood, p, mid, rad, rad * 0.84, 7 if order == 0 else 5)
        add_limb(bm_wood, mid, tip, rad * 0.84, rad * 0.68, 6 if order == 0 else 4)
        if order >= 2:
            dress_twig(mid, tip, d, 4)
        if order >= 3:
            for k in range(3):
                ang = rng.uniform(0.0, 2.0 * math.pi)
                td = (d + Vector((math.cos(ang) * 0.65, math.sin(ang) * 0.65, drape_z))).normalized()
                grow_twig(p.lerp(tip, 0.44 + 0.26 * k), td, length * 0.68, rad * 0.58, 0)
            return
        kids = 6 if order == 0 else 3
        for k in range(kids):
            az = (2.0 * math.pi * k / kids) + rng.uniform(-0.42, 0.42)
            spread = base_spread + rng.uniform(-0.16, 0.18)
            nd = (d * math.cos(spread) + Vector((math.cos(az), math.sin(az), 0.22 + drape_z * 0.4)) * math.sin(spread)).normalized()
            anchor = p.lerp(tip, start_t + (1.0 - start_t) * (k / max(1, kids - 1))) if order == 0 else tip
            grow(anchor, nd, length * rng.uniform(0.64, 0.78), rad * 0.62, order + 1)
    grow(Vector((0, 0, 0)), Vector((0, 0, 1)), 2.65, 0.29, 0)
    def finish(bm, name, rgba, rough):
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me); bm.free()
        ob = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(ob)
        mat = bpy.data.materials.new(name + '_mat')
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get('Principled BSDF')
        bsdf.inputs['Base Color'].default_value = rgba
        bsdf.inputs['Roughness'].default_value = rough
        ob.data.materials.append(mat)
        return len(me.polygons)
    tris = finish(bm_wood, 'TrunkAndLimbs', (0.14, 0.09, 0.06, 1.0), 0.9)
    pal = SEASON_PALETTES[season]['trees'][variant % 3]
    for i, hx in enumerate(pal):
        tris += finish(bm_leaves[i], f'Foliage_{i}', hex_rgba(hx), 0.62)
    out = pathlib.Path(out_path or f'tree_{season}_{variant}.glb')
    out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(out), export_format='GLB')
    print(f'exported={out.name} quads={tris} bytes={out.stat().st_size}')

if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    s = args[0] if len(args) > 0 else 'autumn'
    v = int(args[1]) if len(args) > 1 else 0
    out = args[2] if len(args) > 2 else str(pathlib.Path(__file__).resolve().parents[1] / 'out' / 'assets' / 'flora' / f'tree_{s}_{v}.glb')
    build_tree(s, v, 7 + v * 13, out)
