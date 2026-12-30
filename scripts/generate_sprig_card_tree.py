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
    def put(px, py, rgba):
        ix, iy = int(px), int(py)
        if 0 <= ix < n and 0 <= iy < n:
            i = (iy * n + ix) * 4
            buf[i:i + 4] = bytes(rgba)
    def draw_seg(x0, y0, x1, y1, r, rgba):
        steps = max(2, int(max(abs(x1 - x0), abs(y1 - y0)) * 2))
        for s in range(steps + 1):
            t = s / float(steps)
            cx, cy = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            for oy in range(-r, r + 1):
                for ox in range(-r, r + 1):
                    if ox * ox + oy * oy <= r * r:
                        put(cx + ox, cy + oy, rgba)
    def stamp_leaf(cx, cy, ang, ln, wid, rgba):
        ca, sa = math.cos(ang), math.sin(ang)
        for u in range(int(-ln), int(ln) + 1):
            q = u / max(1.0, ln)
            hw = wid * max(0.0, 1.0 - q * q)
            for v in range(int(-hw), int(hw) + 1):
                put(cx + u * ca - v * sa, cy + u * sa + v * ca, rgba)
    draw_seg(64, 122, 64, 22, 1, (76, 52, 33, 255))
    cols = ((28, 78, 40, 255), (46, 114, 56, 255), (82, 152, 74, 255))
    for k in range(9):
        side = -1.0 if k % 2 == 0 else 1.0
        sy = 108.0 - k * 9.5
        ang = -math.pi * 0.5 + side * (0.55 + 0.12 * (k % 3))
        ex, ey = 64.0 + math.cos(ang) * 34.0, sy + math.sin(ang) * 28.0
        draw_seg(64.0, sy, ex, ey, 1, (72, 50, 32, 255))
        for j, frac in enumerate((0.42, 0.72, 1.0)):
            lx, ly = 64.0 + (ex - 64.0) * frac, sy + (ey - sy) * frac
            stamp_leaf(lx, ly, ang + side * (0.45 - 0.25 * j), 8.5, 4.0, cols[(k + j) % 3])
    stamp_leaf(64.0, 16.0, -math.pi * 0.5, 9.0, 4.2, cols[2])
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
    base_roll = rng.uniform(0.0, math.pi)
    for off in (0.0, rng.uniform(0.68, 1.28)):
        roll = base_roll + off
        cr, sr = math.cos(roll), math.sin(roll)
        rake = rng.uniform(0.45, 0.88)
        u = (side * cr + up * sr) * (sz * 0.5 * rng.uniform(0.82, 1.18))
        v_axis = ((-side * sr + up * cr) * (1.0 - rake) + f * rake).normalized()
        v = v_axis * (sz * 0.55 * rng.uniform(0.80, 1.22))
        c0 = bm.verts.new(ctr - u - v * 0.25)
        c1 = bm.verts.new(ctr + u - v * 0.25)
        c2 = bm.verts.new(ctr + u + v * 1.55)
        c3 = bm.verts.new(ctr - u + v * 1.55)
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
    add_crossed_card(bm_cards, uv_layer, pos, td + Vector((rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), rng.uniform(-0.2, 0.3))), (1.38 - 0.82 * ((i % 7) / 6.0)) * rng.uniform(0.72, 1.16), rng)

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
m_cut = nt.nodes.new("ShaderNodeMath")
m_cut.operation = "GREATER_THAN"
m_cut.inputs[1].default_value = 0.5
nt.links.new(tex_node.outputs["Alpha"], m_cut.inputs[0])
nt.links.new(m_cut.outputs["Value"], bsdf.inputs["Alpha"])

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
