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
    import os
    env_b = os.environ.get('BLENDER_EXE', '').strip()
    if env_b and pathlib.Path(env_b).is_file():
        return env_b
    b = shutil.which("blender")
    if b:
        return b
    mac_b = pathlib.Path('/Applications/Blender.app/Contents/MacOS/Blender')
    if mac_b.is_file():
        return str(mac_b)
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
    for fi in order:
        f = faces[fi]
        nd = float(np.clip(np.dot(fn[fi], light) * 0.5 + 0.5, 0.15, 1.0))
        if getattr(mesh.visual, 'kind', None) == 'face' and len(mesh.visual.face_colors) == len(faces):
            fc_rgba = mesh.visual.face_colors[fi]
            col = (int(fc_rgba[0] * nd), int(fc_rgba[1] * nd), int(fc_rgba[2] * nd), 255)
        else:
            col = (int(245 * nd), int(175 * nd), int(65 * nd), 255) if amber else (int(110 * nd), int(185 * nd), int(235 * nd), 255)
        dr.polygon([(px[f[0]], py[f[0]]), (px[f[1]], py[f[1]]), (px[f[2]], py[f[2]])], fill=col)
    im.save(out_png)

def _lint_weld_islands(mesh: trimesh.Trimesh, min_ratio: float = 0.05) -> trimesh.Trimesh:
    parts = [pt for pt in mesh.split(only_watertight=False) if len(pt.faces) > 0]
    if len(parts) <= 1:
        return mesh
    parts.sort(key=lambda pt: len(pt.faces), reverse=True)
    main = parts[0]
    cutoff = max(12, int(len(main.faces) * min_ratio))
    kept = [main]
    struts = []
    for sub in parts[1:]:
        if len(sub.faces) < cutoff:
            continue
        kept.append(sub)
        p0 = np.asarray(main.vertices[np.argmin(np.linalg.norm(main.vertices - sub.centroid, axis=1))], dtype=np.float64)
        p1 = np.asarray(sub.centroid, dtype=np.float64)
        if float(np.linalg.norm(p1 - p0)) > 1e-4:
            struts.append(trimesh.creation.cylinder(radius=0.014, segment=np.vstack([p0, p1]), sections=6))
    merged = trimesh.util.concatenate(kept + struts)
    merged.fix_normals()
    return merged
def _apply_secondary_attachments(mesh: trimesh.Trimesh) -> trimesh.Trimesh:
    if len(mesh.faces) == 0:
        return mesh
    bmin, bmax = mesh.bounds
    ctr = 0.5 * (bmin + bmax)
    ext = np.maximum(bmax - bmin, 1e-3)
    ex, ey, ez = float(ext[0]), float(ext[1]), float(ext[2])
    parts = [mesh]
    crest = trimesh.creation.box(extents=(max(0.02, ex * 0.08), max(0.03, ey * 0.24), max(0.04, ez * 0.36)))
    crest.apply_translation((ctr[0], bmax[1] + ey * 0.06, ctr[2] - ez * 0.06))
    parts.append(crest)
    for side in (-1.0, 1.0):
        port = trimesh.creation.cylinder(radius=max(0.015, min(ex, ey) * 0.075), height=max(0.03, ez * 0.14), sections=10)
        port.apply_transform(trimesh.transformations.rotation_matrix(np.pi * 0.5, [1.0, 0.0, 0.0]))
        port.apply_translation((ctr[0] + side * ex * 0.22, ctr[1], bmin[2] - ez * 0.03))
        parts.append(port)
        tab = trimesh.creation.box(extents=(max(0.02, ex * 0.10), max(0.015, ey * 0.06), max(0.03, ez * 0.18)))
        tab.apply_translation((ctr[0] + side * (ex * 0.50), ctr[1], ctr[2] - ez * 0.04))
        parts.append(tab)
    out = trimesh.util.concatenate(parts)
    out.fix_normals()
    return out

_NAMED_HEX = {
    'blue': '2a5cb4', 'cobalt': '1e4696', 'cyan': '56f0dc', 'teal': '2dafa5',
    'grey': '808690', 'gray': '808690', 'silver': 'bac2ce',
    'black': '20242c', 'white': 'ebeef2',
    'red': 'c82c2c', 'crimson': 'a81e30', 'orange': 'e4802c',
    'amber': 'e0ac5c', 'gold': 'e6bc44', 'yellow': 'f2da56',
    'green': '3aa05a', 'purple': '945cd4',
}

def _parse_note_palette(notes: str):
    import re as _re_np
    found = []
    for w in _re_np.findall(r'[a-z]+', str(notes or '').lower()):
        if w in _NAMED_HEX and w not in dict(found):
            found.append((w, _NAMED_HEX.get(w)))
    if not found:
        return None
    cols = tuple(np.array(tuple(bytes.fromhex(hx)) + (255,), dtype=np.uint8) for _, hx in found)
    primary = cols.__getitem__(0)
    recess = cols.__getitem__(1) if len(cols) > 1 else np.array((48, 56, 72, 255), dtype=np.uint8)
    accent = cols.__getitem__(2) if len(cols) > 2 else cols.__getitem__(-1)
    return (primary, recess, accent)

def _extract_seed_palette(img_rel: str):
    if not img_rel:
        return None
    rel = str(img_rel).split('?', 1)[0].lstrip('/')
    roots = [OUT]
    import os as _os_sp
    sr = _os_sp.environ.get('STUDIO_ROOT', '').strip()
    if sr:
        roots.insert(0, pathlib.Path(sr) / 'out')
    fp = next(((r / rel).resolve() for r in roots if (r / rel).is_file()), None)
    if fp is None:
        return None
    im = Image.open(fp).convert('RGBA').resize((64, 64))
    arr = np.asarray(im, dtype=np.uint8).reshape(-1, 4)
    fg = arr[(arr[:, 3] > 24) & (arr[:, :3].min(axis=1) < 242)][:, :3]
    if len(fg) < 8:
        return None
    luma = 0.299 * fg[:, 0] + 0.587 * fg[:, 1] + 0.114 * fg[:, 2]
    order = fg[np.argsort(luma)]
    recess = np.append(np.median(order[:max(1, len(order) // 4)], axis=0), 255).astype(np.uint8)
    primary = np.append(np.median(order[len(order) // 4:max(2, (3 * len(order)) // 4)], axis=0), 255).astype(np.uint8)
    accent = np.append(np.median(order[max(1, (3 * len(order)) // 4):], axis=0), 255).astype(np.uint8)
    return (primary, recess, accent)

def _apply_surface_zones(mesh: trimesh.Trimesh, amber: bool = False, seed_palette=None) -> trimesh.Trimesh:
    if len(mesh.faces) == 0:
        return mesh
    bmin, bmax = mesh.bounds
    span = np.maximum(bmax - bmin, 1e-4)
    fc = np.asarray(mesh.triangles_center, dtype=np.float64)
    fn = np.asarray(mesh.face_normals, dtype=np.float64)
    rel = (fc - bmin) / span
    if seed_palette is not None:
        primary, recess, accent = seed_palette
    else:
        primary = np.array([224, 172, 92, 255], dtype=np.uint8) if amber else np.array([156, 196, 224, 255], dtype=np.uint8)
        recess = np.array([48, 56, 72, 255], dtype=np.uint8)
        accent = np.array([255, 226, 110, 255], dtype=np.uint8) if amber else np.array([86, 240, 220, 255], dtype=np.uint8)
    colors = np.repeat(primary[None, :], len(mesh.faces), axis=0)
    recess_mask = (fn[:, 1] < -0.25) | (np.abs(fn[:, 0]) > 0.85)
    accent_mask = (rel[:, 2] < 0.12) | ((rel[:, 1] > 0.86) & (rel[:, 2] < 0.55))
    colors[recess_mask] = recess
    colors[accent_mask] = accent
    ctr = 0.5 * (bmin + bmax)
    rad = np.linalg.norm(fc - ctr, axis=1)
    rn = np.clip(rad / max(float(np.max(rad)), 1e-4), 0.0, 1.0)
    ao = np.clip(0.58 + 0.42 * (0.55 * rn + 0.45 * np.clip(fn[:, 1] * 0.5 + 0.5, 0.0, 1.0)), 0.48, 1.0)
    colors[:, :3] = np.clip(colors[:, :3].astype(np.float32) * ao[:, None], 0, 255).astype(np.uint8)
    mesh.visual = trimesh.visual.ColorVisuals(mesh=mesh, face_colors=colors)
    return mesh
def _apply_surface_markers(mesh: trimesh.Trimesh, max_count: int = 8) -> trimesh.Trimesh:
    if len(mesh.faces) == 0:
        return mesh
    fn = np.asarray(mesh.face_normals, dtype=np.float64)
    up_idx = np.where(fn[:, 1] > 0.72)[0]
    if len(up_idx) == 0:
        return mesh
    bmin, bmax = mesh.bounds
    unit = max(float(np.min(np.maximum(bmax - bmin, 1e-3))) * 0.045, 0.012)
    pick = up_idx[np.linspace(0, len(up_idx) - 1, min(max_count, len(up_idx)), dtype=int)]
    nodes = [mesh]
    for fi in pick:
        pt = mesh.triangles_center[fi]
        nod = trimesh.creation.box(extents=(unit * 1.4, unit * 0.65, unit * 1.4))
        nod.apply_translation((float(pt[0]), float(pt[1]) + unit * 0.25, float(pt[2])))
        nodes.append(nod)
    out = trimesh.util.concatenate(nodes)
    out.fix_normals()
    return out
import re as _re_sid
_SID_RE = _re_sid.compile(r'^[A-Za-z0-9_-]{1,80}$')

def _safe_out_path(rel: str):
    if not rel:
        return None
    raw = str(rel).split('?', 1)[0].strip().replace('\\', '/')
    if not raw or raw.startswith(('data:', '/')) or ':' in raw:
        raise ValueError(f'unsafe_input_path:{raw[:40]}')
    out_root = OUT.resolve()
    cand = (out_root / raw).resolve()
    if not cand.is_relative_to(out_root):
        raise ValueError(f'input_path_outside_out:{raw[:40]}')
    return cand

def build_iterative_step(sid: str, img_rel: str = '', prev_glb_rel: str = '', smooth_iters: int = 3, grid: int = 48, amber: bool = False, notes: str = '', max_tris: int = 12000, passes: int = 3, voxel_size: float = 0.024, remesh: bool = True, stage: str = 'auto', allow_primitive: bool = False, mirror: bool = False) -> dict:
    if not prev_glb_rel and img_rel:
        _stem = pathlib.Path(img_rel.split('?')[0]).stem
        for _pref in ('turntable8_', 'card_'):
            if _stem.startswith(_pref):
                _cand = MODELS / (_stem[len(_pref):] + '.glb')
                if _cand.is_file():
                    prev_glb_rel = 'assets/models/' + _cand.name
                break
    prev_p = _safe_out_path(prev_glb_rel)
    src_p = _safe_out_path(img_rel)
    if not allow_primitive and not ((prev_p and prev_p.is_file()) or (src_p and src_p.is_file())):
        raise ValueError('missing_source_input')
    if prev_p and prev_p.is_file():
        loaded = trimesh.load(prev_p, force='mesh')
        mesh = loaded if isinstance(loaded, trimesh.Trimesh) else trimesh.util.concatenate(loaded.dump())
        trimesh.smoothing.filter_laplacian(mesh, iterations=max(1, smooth_iters), volume_constraint=False)
    elif src_p and src_p.is_file():
        im = Image.open(src_p).convert('RGBA').resize((grid, grid))
        arr = np.asarray(im, dtype=np.float32) / 255.0
        lum = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
        alpha = arr[:, :, 3]
        rgb = arr[:, :, :3]
        corners = np.concatenate([rgb[:3, :3].reshape(-1, 3), rgb[:3, -3:].reshape(-1, 3), rgb[-3:, :3].reshape(-1, 3), rgb[-3:, -3:].reshape(-1, 3)], axis=0)
        bg = np.median(corners, axis=0)
        dist = np.linalg.norm(rgb - bg, axis=2) / 1.732
        fg = np.clip((dist - 0.09) / 0.45, 0.0, 1.0) * (0.45 + 0.55 * lum)
        mask = alpha if float(alpha.min()) < 0.98 else fg
        mask = 0.65 * mask + 0.35 * mask[:, ::-1] if mirror else mask
        from scipy.ndimage import distance_transform_edt
        edt = distance_transform_edt(mask >= 0.08).astype(np.float32)
        edt = edt / max(float(edt.max()), 1.0)
        step = 2.0 / grid
        boxes = []
        for gy in range(grid):
            for gx in range(grid):
                m = float(mask[gy, gx])
                if m < 0.08:
                    continue
                depth = max(0.08, (0.35 * m + 0.65 * float(edt[gy, gx])) * 0.95)
                b = trimesh.creation.box(extents=(step * 1.05, step * 1.05, depth))
                b.apply_translation(((gx - grid * 0.5) * step, (grid * 0.5 - gy) * step, 0.0))
                boxes.append(b)
        if not boxes:
            if not locals().get('allow_primitive_fallback'):
                raise ValueError('empty_foreground_mask')
            mesh = trimesh.creation.icosphere(subdivisions=2)
        else:
            mesh = trimesh.util.concatenate(boxes)
        trimesh.smoothing.filter_laplacian(mesh, iterations=max(1, smooth_iters))
    else:
        mesh = trimesh.creation.icosphere(subdivisions=3)
    _is_param = pathlib.Path(prev_glb_rel).stem.startswith(('FLY_', 'NPC_')) if prev_glb_rel else False
    if not _is_param:
        mesh = _lint_weld_islands(mesh)
    if stage == 'attachments':
        mesh = _apply_secondary_attachments(mesh)
        mesh = _apply_surface_markers(mesh)
    if stage in ('auto', 'zones'):
        mesh = _apply_surface_zones(mesh, amber=amber, seed_palette=_parse_note_palette(notes) or _extract_seed_palette(img_rel))
    mesh.fix_normals()
    if not _SID_RE.match(str(sid)):
        raise ValueError(f'invalid artifact sid: {sid}')
    glb_rel = f'assets/models/{sid}.glb'
    glb_p = OUT / glb_rel
    glb_p.parent.mkdir(parents=True, exist_ok=True)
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
            '        bpy.context.view_layer.objects.active = o\n'
        f'        for _pi in range({max(1, min(6, int(passes)))}):\n'
        f'            if _pi == 0 and {bool(remesh) and not (bool(prev_glb_rel) and pathlib.Path(prev_glb_rel).stem.startswith(("FLY_", "NPC_")))}:\n'
        '                _m = o.modifiers.new("Remesh", "REMESH")\n'
        f'                _m.mode = "VOXEL"; _m.voxel_size = {max(0.010, min(0.09, float(voxel_size))):.4f}; _m.use_smooth_shade = True\n'
        '            elif _pi % 2 == 1:\n'
        '                _m = o.modifiers.new("Smooth", "CORRECTIVE_SMOOTH")\n'
        '                _m.iterations = 4; _m.factor = 0.5\n'
        '            else:\n'
        '                _m = o.modifiers.new("Bevel", "BEVEL")\n'
        '                _m.width = 0.01; _m.segments = 2\n'
        '            bpy.ops.object.modifier_apply(modifier=_m.name)\n'
        '        _tris = sum(len(p.vertices) - 2 for p in o.data.polygons)\n'
        f'        if _tris > {max(1500, min(40000, int(max_tris)))}:\n'
        '            tri = o.modifiers.new("Triangulate", "TRIANGULATE")\n'
        '            bpy.ops.object.modifier_apply(modifier=tri.name)\n'
        '            dec = o.modifiers.new("Decimate", "DECIMATE")\n'
        f'            dec.ratio = max(0.05, min(1.0, {max(1500, min(40000, int(max_tris)))} / max(1, _tris)))\n'
        '            bpy.ops.object.modifier_apply(modifier=dec.name)\n'
            f'bpy.ops.export_scene.gltf(filepath={repr(str(glb_p))}, export_format="GLB")\n'
        )
        rc = subprocess.run([blender, '--background', '--python-expr', b_py], capture_output=True, timeout=45).returncode
        if rc == 0 and glb_p.is_file():
            used_blender = True
            reloaded = trimesh.load(glb_p, force='mesh')
            if stage in ('auto', 'zones'):
                reloaded = _apply_surface_zones(reloaded, amber=amber, seed_palette=_parse_note_palette(notes) or _extract_seed_palette(img_rel))
                reloaded.export(glb_p)
            if isinstance(reloaded, trimesh.Trimesh):
                mesh = reloaded
    img_out_rel = f'storyboard_exports/{sid}_iso.png'
    _render_iso_preview(mesh, OUT / img_out_rel, amber=amber)
    _comps = len(mesh.split(only_watertight=False)) if len(mesh.faces) else 0
    _area = round(float(mesh.area), 3) if len(mesh.faces) else 0.0
    return {'glb': glb_rel, 'img': img_out_rel, 'triangles': int(len(mesh.faces)), 'verts': int(len(mesh.vertices)), 'components': int(_comps), 'area': _area, 'blender': used_blender}

def bake_8dir_strip(glb_rel: str, out_name: str = '', amber: bool = False) -> str:
    glb_p = _safe_out_path(glb_rel)
    if glb_p is None or not glb_p.is_file():
        raise ValueError('missing_source_input')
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
