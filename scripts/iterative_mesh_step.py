import os as _os, pathlib as _pl
STUDIO_ROOT = _pl.Path(_os.environ.get('STUDIO_ROOT', str(_pl.Path(__file__).resolve().parent.parent)))
import pathlib, shutil, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw
import trimesh

ROOT = STUDIO_ROOT
OUT = ROOT / "out"
MODELS = OUT / "assets" / "models"
EXPORTS = OUT / "storyboard_exports"
MODELS.mkdir(parents=True, exist_ok=True)
EXPORTS.mkdir(parents=True, exist_ok=True)

def _find_blender() -> str | None:
    b = shutil.which("blender")
    if b:
        return b
    pf = pathlib.Path(r"C:\Program Files\Blender Foundation")
    hits = sorted(pf.glob('*/blender.exe')) if pf.exists() else []
    return str(hits[-1]) if hits else None

def _render_iso_preview(mesh: trimesh.Trimesh, out_png: pathlib.Path, amber: bool = False) -> None:
    im = Image.new('RGBA', (320, 220), (10, 15, 28, 255))
    dr = ImageDraw.Draw(im)
    vs = np.asarray(mesh.vertices, dtype=np.float64)
    if len(vs) == 0:
        im.save(out_png)
        return
    vs = vs - vs.mean(axis=0)
    span = max(float(np.max(np.abs(vs))), 1e-4)
    vs = vs / span
    ay, ax = 0.65, 0.45
    cy, sy, cx, sx = np.cos(ay), np.sin(ay), np.cos(ax), np.sin(ax)
    x1 = vs[:, 0] * cy - vs[:, 2] * sy
    z1 = vs[:, 0] * sy + vs[:, 2] * cy
    y2 = vs[:, 1] * cx - z1 * sx
    z2 = vs[:, 1] * sx + z1 * cx
    px = 160.0 + x1 * 88.0
    py = 112.0 - y2 * 88.0
    faces = np.asarray(mesh.faces)
    order = np.argsort(z2[faces].mean(axis=1))
    light = np.array([0.45, 0.72, 0.52])
    light /= np.linalg.norm(light)
    fn = np.asarray(mesh.face_normals)
    for fi in order[-2400:]:
        f = faces[fi]
        nd = float(np.clip(np.dot(fn[fi], light) * 0.5 + 0.5, 0.15, 1.0))
        col = (int(245 * nd), int(175 * nd), int(65 * nd), 255) if amber else (int(110 * nd), int(185 * nd), int(235 * nd), 255)
        dr.polygon([(px[f[0]], py[f[0]]), (px[f[1]], py[f[1]]), (px[f[2]], py[f[2]])], fill=col)
    im.save(out_png)

def build_iterative_step(sid: str, img_rel: str = '', prev_glb_rel: str = '', smooth_iters: int = 3, grid: int = 48, amber: bool = False, max_tris: int = 12000) -> dict:
    prev_p = (OUT / prev_glb_rel) if prev_glb_rel else None
    src_p = (OUT / img_rel.split('?')[0]) if img_rel else None
    if prev_p and prev_p.is_file():
        loaded = trimesh.load(prev_p, force='mesh')
        mesh = loaded if isinstance(loaded, trimesh.Trimesh) else trimesh.util.concatenate(loaded.dump())
        trimesh.smoothing.filter_laplacian(mesh, iterations=max(1, smooth_iters))
    elif src_p and src_p.is_file():
        im = Image.open(src_p).convert('RGBA').resize((grid, grid))
        arr = np.asarray(im, dtype=np.float32) / 255.0
        lum = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
        alpha = arr[:, :, 3]
        mask = np.where(alpha < 0.98, alpha, np.where(lum < 0.92, 1.0 - lum, 0.0))
        step = 2.0 / grid
        boxes = []
        for gy in range(grid):
            for gx in range(grid):
                m = float(mask[gy, gx])
                if m < 0.08:
                    continue
                b = trimesh.creation.box(extents=(step * 1.05, step * 1.05, max(0.08, m * 0.65)))
                b.apply_translation(((gx - grid * 0.5) * step, (grid * 0.5 - gy) * step, 0.0))
                boxes.append(b)
        mesh = trimesh.util.concatenate(boxes) if boxes else trimesh.creation.icosphere(subdivisions=2)
        trimesh.smoothing.filter_laplacian(mesh, iterations=max(1, smooth_iters))
    else:
        mesh = trimesh.creation.icosphere(subdivisions=3)
    mesh.fix_normals()
    glb_rel = f'assets/models/{sid}.glb'
    glb_p = OUT / glb_rel
    mesh.export(glb_p)
    blender = _find_blender()
    used_blender = False
    if blender:
        b_py = (
            'import bpy, sys\n'
            'bpy.ops.wm.read_factory_settings(use_empty=True)\n'
            f'bpy.ops.import_scene.gltf(filepath={repr(str(glb_p))})\n'
            'for o in bpy.context.scene.objects:\n'
            '    if o.type == "MESH":\n'
            '        mod = o.modifiers.new("Bevel", "BEVEL")\n'
            '        mod.width = 0.012; mod.segments = 2\n'
            '        bpy.context.view_layer.objects.active = o\n'
            '        bpy.ops.object.modifier_apply(modifier=mod.name)\n'
        f'        if len(o.data.polygons) > {max(1500, min(40000, int(max_tris)))}:\n'
        '            tri = o.modifiers.new("Triangulate", "TRIANGULATE")\n'
        '            bpy.ops.object.modifier_apply(modifier=tri.name)\n'
        '            dec = o.modifiers.new("Decimate", "DECIMATE")\n'
        f'            dec.ratio = max(0.05, min(1.0, {max(1500, min(40000, int(max_tris)))} / max(1, len(o.data.polygons))))\n'
        '            bpy.ops.object.modifier_apply(modifier=dec.name)\n'
            f'bpy.ops.export_scene.gltf(filepath={repr(str(glb_p))}, export_format="GLB")\n'
        )
        rc = subprocess.run([blender, '--background', '--python-expr', b_py], capture_output=True, timeout=45).returncode
        if rc == 0 and glb_p.is_file():
            used_blender = True
            reloaded = trimesh.load(glb_p, force='mesh')
            if isinstance(reloaded, trimesh.Trimesh):
                mesh = reloaded
    img_out_rel = f'storyboard_exports/{sid}_iso.png'
    _render_iso_preview(mesh, OUT / img_out_rel, amber=amber)
    return {'glb': glb_rel, 'img': img_out_rel, 'triangles': int(len(mesh.faces)), 'verts': int(len(mesh.vertices)), 'blender': used_blender}

def bake_8dir_strip(glb_rel: str, out_name: str = '', amber: bool = False) -> str:
    glb_p = OUT / glb_rel
    loaded = trimesh.load(glb_p, force='mesh')
    mesh = loaded if isinstance(loaded, trimesh.Trimesh) else trimesh.util.concatenate(loaded.dump())
    vs0 = np.asarray(mesh.vertices, dtype=np.float64)
    vs0 = vs0 - vs0.mean(axis=0)
    span = max(float(np.max(np.abs(vs0))), 1e-4)
    vs0 = vs0 / span
    faces = np.asarray(mesh.faces)
    fn0 = np.asarray(mesh.face_normals, dtype=np.float64)
    cw, ch = 160, 140
    strip = Image.new('RGBA', (cw * 8, ch), (10, 15, 28, 255))
    dr = ImageDraw.Draw(strip)
    light = np.array([0.45, 0.72, 0.52])
    light /= np.linalg.norm(light)
    ax = 0.45
    cx, sx = np.cos(ax), np.sin(ax)
    for slot in range(8):
        ay = slot * (np.pi / 4.0)
        cy, sy = np.cos(ay), np.sin(ay)
        x1 = vs0[:, 0] * cy - vs0[:, 2] * sy
        z1 = vs0[:, 0] * sy + vs0[:, 2] * cy
        y2 = vs0[:, 1] * cx - z1 * sx
        z2 = vs0[:, 1] * sx + z1 * cx
        nx1 = fn0[:, 0] * cy - fn0[:, 2] * sy
        nz1 = fn0[:, 0] * sy + fn0[:, 2] * cy
        ny2 = fn0[:, 1] * cx - nz1 * sx
        nz2 = fn0[:, 1] * sx + nz1 * cx
        px = slot * cw + cw * 0.5 + x1 * 56.0
        py = ch * 0.52 - y2 * 56.0
        order = np.argsort(z2[faces].mean(axis=1))
        for fi in order[-1600:]:
            f = faces[fi]
            nd = float(np.clip((nx1[fi] * light[0] + ny2[fi] * light[1] + nz2[fi] * light[2]) * 0.5 + 0.5, 0.16, 1.0))
            col = (int(245 * nd), int(175 * nd), int(65 * nd), 255) if amber else (int(110 * nd), int(185 * nd), int(235 * nd), 255)
            dr.polygon([(px[f[0]], py[f[0]]), (px[f[1]], py[f[1]]), (px[f[2]], py[f[2]])], fill=col)
    stem = out_name or f'turntable8_{glb_p.stem}.png'
    dst = EXPORTS / stem
    strip.save(dst)
    rel = f'storyboard_exports/{stem}'
    print('TURNTABLE_8DIR_OK:', rel, 'size=', strip.size)
    return rel
