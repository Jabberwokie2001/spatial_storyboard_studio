import pathlib
import numpy as np
import trimesh

def image_to_glb(img, out_glb, seed=1, max_tris=12000, yaw_deg=0.0):
    _ = (img, seed, max_tris)
    box = trimesh.creation.box(extents=(1.0, 0.4, 1.6))
    if yaw_deg:
        ang = float(np.deg2rad(float(yaw_deg)))
        box.apply_transform(trimesh.transformations.rotation_matrix(ang, [0, 1, 0]))
    dst = pathlib.Path(out_glb)
    dst.parent.mkdir(parents=True, exist_ok=True)
    box.export(str(dst))
    return str(dst)
