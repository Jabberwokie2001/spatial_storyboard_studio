import pathlib
import numpy as np
from PIL import Image
import trimesh
from trimesh.visual.material import PBRMaterial
from trimesh.visual.texture import TextureVisuals

def project_image_to_glb(glb_path, img_path, out_path=None, plane='top'):
    mesh = trimesh.load(str(glb_path), force='mesh')
    verts = np.asarray(mesh.vertices, dtype=np.float64)
    axes = (0, 2) if plane == 'top' else ((2, 1) if plane == 'side' else (0, 1))
    u_raw, v_raw = verts[:, axes[0]], verts[:, axes[1]]
    u_span = max(1e-6, float(u_raw.max() - u_raw.min()))
    v_span = max(1e-6, float(v_raw.max() - v_raw.min()))
    uv = np.column_stack([(u_raw - u_raw.min()) / u_span, (v_raw - v_raw.min()) / v_span])
    im = Image.open(str(img_path)).convert('RGBA')
    mat = PBRMaterial(baseColorTexture=im, baseColorFactor=[255, 255, 255, 255], metallicFactor=0.0, roughnessFactor=1.0)
    mesh.visual = TextureVisuals(uv=uv, material=mat)
    dst = pathlib.Path(out_path) if out_path else pathlib.Path(glb_path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    mesh.export(str(dst))
    return dst
