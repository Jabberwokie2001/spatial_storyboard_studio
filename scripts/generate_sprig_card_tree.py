# CE-750
import math, os, random, sys
from pathlib import Path
import bmesh, bpy
from mathutils import Vector
import struct, zlib

ROOT = Path(os.environ["STUDIO_ROOT"]) if os.environ.get("STUDIO_ROOT") else Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from blender_rich_tree import add_limb, hex_rgba

TARGET_CARDS = 200
TEX = ROOT / "out" / "assets" / "materials" / "sprig_cluster_diff.png"
OUT = ROOT / "out" / "assets" / "flora" / "sprig_card_tree.glb"

def bake_sprig_rgba(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    n = 128
    buf = bytearray(n * n * 4)
    for y in range(n):
        t = 1.0 - y / float(n - 1)
        half_w = max(2.0, math.sin(min(1.0, t) * math.pi) * 48.0 * (0.65 + 0.35 * math.sin(t * 28.0)))
        for x in range(n):
            dx = abs(x - 64.0)
            i = (y * n + x) * 4
            if dx <= 2.2 and 8 <= y <= 124:
                buf[i:i + 4] = bytes((78, 54, 34, 255))
            elif dx <= half_w and 8 <= y <= 112:
                sh = (x + y * 3) % 3
                buf[i:i + 4] = bytes(((34, 86, 46, 255), (52, 118, 62, 255), (84, 152, 76, 255))[sh])
    raw = b''.join(b'\x00' + bytes(buf[r * n * 4:(r + 1) * n * 4]) for r in range(n))
    chk = lambda tag, data: struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xFFFFFFFF)
    png = b'\x89PNG\r\n\x1a\n' + chk(b'IHDR', struct.pack('>IIBBBBB', n, n, 8, 6, 0, 0, 0)) + chk(b'IDAT', zlib.compress(raw, 6)) + chk(b'IEND', b'')
    path.write_bytes(png)
    return path

def add_crossed_card(bm, uv_layer, ctr: Vector, fwd: Vector, sz: float, rng: random.Random):
    f = fwd.normalized()
    up_ref = Vector((0.0, 0.0, 1.0)) if abs(f.z) < 0.9 else Vector((1.0, 0.0, 0.0))
    side = f.cross(up_ref).normalized()
    up = side.cross(f).normalized()
    for roll in (0.0, 1.15):
        cr, sr = math.cos(roll), math.sin(roll)
        u = (side * cr + up * sr) * (sz * 0.5)
        v = (-side * sr + up * cr) * (sz * 0.5)
        c0 = bm.verts.new(ctr - u - v * 0.2)
        c1 = bm.verts.new(ctr + u - v * 0.2)
        c2 = bm.verts.new(ctr + u + v * 1.6)
        c3 = bm.verts.new(ctr - u + v * 1.6)
        face = bm.faces.new((c0, c1, c2, c3))
        for loop, uv in zip(face.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
            loop[uv_layer].uv = uv

bake_sprig_rgba(TEX)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.unit_settings.system = "METRIC"
rng = random.Random(42)
bm_wood, bm_cards = bmesh.new(), bmesh.new()
uv_layer = bm_cards.loops.layers.uv.new("UVMap")
twigs = []

def grow(p, d, ln, rad, order):
    steps = 5 if order == 0 else 3
    cur, cd, cr = p, d.normalized(), rad
    for st in range(steps):
        t = (st + 1) / steps
        cd = (cd + Vector((rng.uniform(-0.1, 0.1), rng.uniform(-0.1, 0.1), 0.14 if order == 0 else -0.03))).normalized()
        nxt = cur + cd * (ln / steps)
        nr = max(0.015, cr * 0.80)
        add_limb(bm_wood, cur, nxt, cr, nr, 7 if order == 0 else 5)
        if order >= 1:
            twigs.append((cur.copy(), nxt.copy(), cd.copy()))
        if order == 0 and st >= 1:
            taper = max(0.35, 1.0 - 0.58 * t)
            for k in range(3):
                az = (st * 3 + k) * 2.39996 + rng.uniform(-0.2, 0.2)
                nd = Vector((math.cos(az) * 0.82, math.sin(az) * 0.82, 0.24 + 0.22 * t)).normalized()
                grow(cur.lerp(nxt, 0.65), nd, ln * 0.58 * taper, max(0.02, nr * 0.62), 1)
        cur, cr = nxt, nr

grow(Vector((0.0, 0.0, 0.0)), Vector((0.0, 0.0, 1.0)), 4.6, 0.34, 0)
pairs = max(1, TARGET_CARDS // 2)
for i in range(pairs):
    a, b, td = twigs[i % len(twigs)]
    pos = a.lerp(b, rng.random()) + Vector((rng.uniform(-0.22, 0.22), rng.uniform(-0.22, 0.22), rng.uniform(-0.14, 0.18)))
    add_crossed_card(bm_cards, uv_layer, pos, td + Vector((rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), rng.uniform(-0.2, 0.3))), rng.uniform(0.75, 1.15), rng)

mat_bark = bpy.data.materials.new("sprig_bark")
mat_bark.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = hex_rgba("#4A3423")
mat_bark.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.88
mat_leaf = bpy.data.materials.new("sprig_alpha")
nt = mat_leaf.node_tree
bsdf = nt.nodes["Principled BSDF"]
bsdf.inputs["Roughness"].default_value = 0.62
tex_node = nt.nodes.new("ShaderNodeTexImage")
tex_node.image = bpy.data.images.load(str(TEX))
nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])
nt.links.new(tex_node.outputs["Alpha"], bsdf.inputs["Alpha"])

for nm, bm, mat in (("sprig_bark", bm_wood, mat_bark), ("sprig_cards", bm_cards, mat_leaf)):
    me = bpy.data.meshes.new(nm)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(nm, me)
    ob.data.materials.append(mat)
    bpy.context.collection.objects.link(ob)

OUT.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.export_scene.gltf(filepath=str(OUT), export_format="GLB", export_yup=True, export_apply=True)
print("SPRIG_TREE_OK", "cards", pairs * 2, "bytes", OUT.stat().st_size, flush=True)
