import math, pathlib, random, sys
import bpy, bmesh
from mathutils import Matrix

def add_box(bm, cx, cy, cz, sx, sy, sz, rot_y=0.0):
    xf = Matrix.Translation((cx, cy, cz)) @ Matrix.Rotation(rot_y, 4, 'Y') @ Matrix.Diagonal((sx, sy, sz, 1.0))
    bmesh.ops.create_cube(bm, size=1.0, matrix=xf)

def finish_mesh(bm, name, rgba, rough):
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

def build_bridge(span=18.0, width=4.6, arch_r=6.4, deck_h=4.6, seed=11, out_path=None):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rng = random.Random(seed)
    bm_main, bm_trim = bmesh.new(), bmesh.new()
    segs = 28
    half = span * 0.5
    for i in range(segs):
        t0, t1 = i / segs, (i + 1) / segs
        x = -half + (t0 + t1) * 0.5 * span
        dx = span / segs
        camber = 0.65 * (1.0 - (x / half) ** 2)
        top_z = deck_h + camber
        arch_z = math.sqrt(max(0.0, arch_r * arch_r - x * x)) - (arch_r - 3.35) if abs(x) < arch_r else -1.8
        base_z = max(-2.2, arch_z)
        wall_h = max(0.55, top_z - base_z)
        add_box(bm_main, x, 0.0, base_z + wall_h * 0.5, dx * 1.04, width, wall_h)
        add_box(bm_trim, x, 0.0, top_z + 0.08, dx * 1.03, width + 0.24, 0.16)
        for side in (-1.0, 1.0):
            ph = 0.85 + rng.uniform(-0.04, 0.04)
            add_box(bm_trim, x, side * (width * 0.5 - 0.18), top_z + 0.16 + ph * 0.5, dx * 0.96, 0.36, ph)
    voussoirs = 21
    for k in range(voussoirs):
        ang = -1.18 + 2.36 * (k / (voussoirs - 1))
        vx = math.sin(ang) * arch_r
        vz = math.cos(ang) * arch_r - (arch_r - 3.35)
        for side in (-1.0, 1.0):
            add_box(bm_trim, vx, side * (width * 0.5 + 0.06), vz, 0.72, 0.28, 0.56, rot_y=ang)
    for side in (-1.0, 1.0):
        add_box(bm_main, side * (half + 1.3), 0.0, 1.0, 2.8, width + 0.7, 6.2)
    quads = finish_mesh(bm_main, 'BridgeMasonry', (0.24, 0.23, 0.21, 1.0), 0.92)
    quads += finish_mesh(bm_trim, 'BridgeVoussoirs', (0.36, 0.34, 0.30, 1.0), 0.86)
    out = pathlib.Path(out_path or pathlib.Path(__file__).resolve().parents[1] / 'out' / 'assets' / 'landmarks' / 'stone_arch_bridge.glb')
    out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(out), export_format='GLB')
    print(f'exported={out.name} quads={quads} bytes={out.stat().st_size}')

if __name__ == '__main__':
    build_bridge()
