import math, pathlib
import numpy as np
from PIL import Image, ImageDraw
import trimesh

def bake_8views_to_glb(glb_path, view_paths, out_path=None):
    mesh = trimesh.load(str(glb_path), force='mesh')
    verts = np.asarray(mesh.vertices, dtype=np.float64)
    norms = np.asarray(mesh.vertex_normals, dtype=np.float64)
    # trimesh loads glTF as Y-up; the views are rendered in Blender, which is Z-up: (x, y, z) -> (x, -z, y)
    verts = verts[:, [0, 2, 1]] * [1, -1, 1]
    norms = norms[:, [0, 2, 1]] * [1, -1, 1]
    ctr = (verts.min(axis=0) + verts.max(axis=0)) * 0.5
    span = max(1e-6, float(np.linalg.norm(verts.max(axis=0) - verts.min(axis=0))))
    rel = (verts - ctr) / (span * 0.55)
    acc = np.zeros((len(verts), 3), dtype=np.float64)
    wsum = np.full((len(verts), 1), 1e-6, dtype=np.float64)
    for i, vp in enumerate(view_paths[:8]):
        im = np.asarray(Image.open(str(vp)).convert('RGBA'), dtype=np.float64)
        im, alpha = im[..., :3], im[..., 3] / 255.0
        h, w, _ = im.shape
        ang = math.radians(i * 45.0)
        vdir = np.array([math.sin(ang), -math.cos(ang), 0.25], dtype=np.float64)
        vdir /= np.linalg.norm(vdir)
        right = np.array([math.cos(ang), math.sin(ang), 0.0], dtype=np.float64)
        up = np.cross(vdir, right)
        wt = np.clip(norms @ vdir, 0.0, 1.0) ** 2
        u = np.clip(((rel @ right) * 0.45 + 0.5) * (w - 1), 0, w - 1).astype(np.int32)
        v = np.clip((0.5 - (rel @ up) * 0.45) * (h - 1), 0, h - 1).astype(np.int32)
        wt = wt * alpha[v, u]  # skip background pixels
        depth = rel @ vdir
        face_depth = depth[mesh.faces].mean(axis=1)
        ids = Image.new('I', (w, h), 0)
        draw = ImageDraw.Draw(ids)
        px = ((rel @ right) * 0.45 + 0.5) * (w - 1)
        py = (0.5 - (rel @ up) * 0.45) * (h - 1)
        for fi in np.argsort(face_depth):
            draw.polygon([(float(px[j]), float(py[j])) for j in mesh.faces[fi]], fill=int(fi) + 1)
        front = np.asarray(ids)[v, u] - 1
        seen = (front < 0) | (face_depth[front] <= depth + 0.04)
        wt = wt * seen
        acc += im[v, u] * wt[:, None]
        wsum += wt[:, None]
    srgb = np.clip(acc / wsum / 255.0, 0, 1)
    lin = np.where(srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4)  # glTF vertex colours are linear
    rgb = np.round(lin * 255).astype(np.uint8)
    unseen = (wsum[:, 0] <= 1e-5)
    if np.any(unseen) and hasattr(mesh.visual, 'to_color'):
        prev = np.asarray(mesh.visual.to_color().vertex_colors, dtype=np.uint8)
        if len(prev) == len(verts):
            old = prev[unseen, :3]
            if mesh.visual.kind == 'texture':
                c = old / 255.0
                old = np.round(np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4) * 255).astype(np.uint8)
            rgb[unseen] = old
    rgba = np.column_stack([rgb, np.full((len(verts), 1), 255, dtype=np.uint8)])
    mesh.visual = trimesh.visual.ColorVisuals(mesh, vertex_colors=rgba)
    dst = pathlib.Path(out_path) if out_path else pathlib.Path(glb_path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    mesh.export(str(dst))
    return dst
