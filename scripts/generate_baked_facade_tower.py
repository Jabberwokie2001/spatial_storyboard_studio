# CE-750
import json, os, random, struct, zlib
from pathlib import Path
import bmesh, bpy

ROOT = Path(os.environ["STUDIO_ROOT"]) if os.environ.get("STUDIO_ROOT") else Path(__file__).resolve().parent.parent
MAT_DIR = ROOT / "out" / "assets" / "materials"
OUT_DIR = ROOT / "out" / "assets" / "landmarks"
TIERS = ((46.0, 42.0, 0.0, 62.0), (34.0, 32.0, 62.0, 118.0), (22.0, 22.0, 118.0, 168.0))

def write_rgba_png(path: Path, n: int, buf: bytearray) -> None:
    raw = b"".join(b"\x00" + bytes(buf[r * n * 4:(r + 1) * n * 4]) for r in range(n))
    chk = lambda tag, data: struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    png = b"\x89PNG\r\n\x1a\n" + chk(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 6, 0, 0, 0)) + chk(b"IDAT", zlib.compress(raw, 6)) + chk(b"IEND", b"")
    path.write_bytes(png)

def bake_window_grid(alb_p: Path, emi_p: Path, n: int = 256) -> None:
    alb_p.parent.mkdir(parents=True, exist_ok=True)
    rng = random.Random(73)
    lit = [[rng.random() < 0.58 for _ in range(8)] for _ in range(16)]
    alb, emi = bytearray(n * n * 4), bytearray(n * n * 4)
    for y in range(n):
        row, ry = y // 16, y % 16
        for x in range(n):
            col, rx = x // 32, x % 32
            i = (y * n + x) * 4
            in_win = (3 <= ry <= 12) and (4 <= rx <= 27) and (rx not in (15, 16))
            if in_win and lit[row][col]:
                alb[i:i + 4] = bytes((250, 204, 122, 255))
                emi[i:i + 4] = bytes((255, 198, 108, 255))
            elif in_win:
                alb[i:i + 4] = bytes((30, 38, 48, 255))
                emi[i:i + 4] = bytes((0, 0, 0, 255))
            else:
                v = 48 if (ry in (0, 15) or rx in (0, 31)) else 36
                alb[i:i + 4] = bytes((v, v + 2, v + 6, 255))
                emi[i:i + 4] = bytes((0, 0, 0, 255))
    write_rgba_png(alb_p, n, alb)
    write_rgba_png(emi_p, n, emi)

alb_p, emi_p = MAT_DIR / "facade_grid_diff.png", MAT_DIR / "facade_grid_emit.png"
bake_window_grid(alb_p, emi_p)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.unit_settings.system = "METRIC"
bm = bmesh.new()
uv = bm.loops.layers.uv.new("UVMap")
for w, d, z0, z1 in TIERS:
    hw, hd = w * 0.5, d * 0.5
    quads = (
        ((-hw, -hd, z0), (hw, -hd, z0), (hw, -hd, z1), (-hw, -hd, z1), w / 24.0, (z1 - z0) / 48.0),
        ((hw, hd, z0), (-hw, hd, z0), (-hw, hd, z1), (hw, hd, z1), w / 24.0, (z1 - z0) / 48.0),
        ((hw, -hd, z0), (hw, hd, z0), (hw, hd, z1), (hw, -hd, z1), d / 24.0, (z1 - z0) / 48.0),
        ((-hw, hd, z0), (-hw, -hd, z0), (-hw, -hd, z1), (-hw, hd, z1), d / 24.0, (z1 - z0) / 48.0),
    )
    for p0, p1, p2, p3, us, vs in quads:
        f = bm.faces.new([bm.verts.new(pt) for pt in (p0, p1, p2, p3)])
        for lp, uvc in zip(f.loops, ((0.0, 0.0), (us, 0.0), (us, vs), (0.0, vs))):
            lp[uv].uv = uvc
    rf = bm.faces.new([bm.verts.new(pt) for pt in ((-hw, -hd, z1), (hw, -hd, z1), (hw, hd, z1), (-hw, hd, z1))])
    for lp in rf.loops:
        lp[uv].uv = (0.02, 0.02)

mat = bpy.data.materials.new("baked_facade_mat")
nt = mat.node_tree
bsdf = nt.nodes["Principled BSDF"]
bsdf.inputs["Roughness"].default_value = 0.42
bsdf.inputs["Metallic"].default_value = 0.35
t_alb = nt.nodes.new("ShaderNodeTexImage")
t_alb.image = bpy.data.images.load(str(alb_p))
nt.links.new(t_alb.outputs["Color"], bsdf.inputs["Base Color"])
if "Emission Color" in bsdf.inputs:
    t_emi = nt.nodes.new("ShaderNodeTexImage")
    t_emi.image = bpy.data.images.load(str(emi_p))
    nt.links.new(t_emi.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.6

me = bpy.data.meshes.new("baked_facade_tower")
bm.to_mesh(me)
tris = sum(max(0, len(f.verts) - 2) for f in bm.faces)
bm.free()
ob = bpy.data.objects.new("baked_facade_tower", me)
ob.data.materials.append(mat)
bpy.context.collection.objects.link(ob)

OUT_DIR.mkdir(parents=True, exist_ok=True)
glb = OUT_DIR / "baked_facade_tower.glb"
bpy.ops.export_scene.gltf(filepath=str(glb), export_format="GLB", export_yup=True, export_apply=True)
(OUT_DIR / "baked_facade_tower.json").write_text(json.dumps({"id": "baked_facade_tower", "tris": tris, "draw_calls": 1, "bytes": glb.stat().st_size}, indent=2), encoding="utf-8")
print("BAKED_TOWER_OK", "tris", tris, "bytes", glb.stat().st_size, flush=True)
