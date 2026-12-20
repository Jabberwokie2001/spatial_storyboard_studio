import numpy as np
from PIL import Image
import trimesh

_CORNERS = np.array([[x, y, z] for z in (0, 1) for y in (0, 1) for x in (0, 1)], dtype=np.float32)
_CUBE_EDGES = [
    (0, 1), (2, 3), (4, 5), (6, 7),
    (0, 2), (1, 3), (4, 6), (5, 7),
    (0, 4), (1, 5), (2, 6), (3, 7),
]

def extract_mask(im: Image.Image) -> np.ndarray:
    arr = np.asarray(im.convert("RGBA"), dtype=np.float32) / 255.0
    alpha = arr[:, :, 3]
    if float(alpha.min()) < 0.98:
        return alpha >= 0.12
    rgb = arr[:, :, :3]
    corners = np.concatenate([rgb[:3, :3].reshape(-1, 3), rgb[:3, -3:].reshape(-1, 3), rgb[-3:, :3].reshape(-1, 3), rgb[-3:, -3:].reshape(-1, 3)], axis=0)
    bg = np.median(corners, axis=0)
    dist = np.linalg.norm(rgb - bg, axis=2) / 1.732
    return dist >= 0.09

def carve_visual_hull(masks: list[np.ndarray], yaws_deg: list[float], n: int = 32, min_votes: int | None = None, elev_rad: float = 0.45) -> np.ndarray:
    if min_votes is None:
        min_votes = max(1, len(masks) - 1) if len(masks) >= 4 else len(masks)
    lin = np.linspace(-1.0, 1.0, n, dtype=np.float32)
    gx, gy, gz = np.meshgrid(lin, lin, lin, indexing="ij")
    ca, sa = float(np.cos(elev_rad)), float(np.sin(elev_rad))
    votes = np.zeros((n, n, n), dtype=np.int16)
    for mask, yaw in zip(masks, yaws_deg):
        h, w = mask.shape
        th = np.deg2rad(yaw)
        ct, st = float(np.cos(th)), float(np.sin(th))
        rx = ct * gx + st * gz
        rz = -st * gx + ct * gz
        ry = ca * gy - sa * rz
        u = np.rint((rx * 0.5 + 0.5) * (w - 1)).astype(np.int32)
        v = np.rint((0.5 - ry * 0.5) * (h - 1)).astype(np.int32)
        inside = (u >= 0) & (u < w) & (v >= 0) & (v < h)
        hit = np.zeros((n, n, n), dtype=bool)
        hit[inside] = mask[v[inside], u[inside]] > 0
        votes += hit
    return votes >= min_votes

def surface_nets_mesh(occ: np.ndarray, span: float = 2.0) -> trimesh.Trimesh:
    g = np.pad(occ.astype(bool), 1, mode="constant", constant_values=False)
    nx = g.shape[0]
    step = span / (nx - 2)
    origin = -0.5 * span - step
    c_vals = np.stack([g[dx:nx - 1 + dx, dy:nx - 1 + dy, dz:nx - 1 + dz] for dz in (0, 1) for dy in (0, 1) for dx in (0, 1)], axis=-1)
    total = c_vals.sum(axis=-1)
    active = (total > 0) & (total < 8)
    cell_coords = np.argwhere(active)
    if len(cell_coords) == 0:
        return trimesh.Trimesh()
    cell_to_vid = np.full(active.shape, -1, dtype=np.int32)
    cell_to_vid[active] = np.arange(len(cell_coords), dtype=np.int32)
    act_bits = c_vals[active]
    pos_sum = np.zeros((len(cell_coords), 3), dtype=np.float32)
    edge_cnt = np.zeros((len(cell_coords), 1), dtype=np.float32)
    for a, b in _CUBE_EDGES:
        cross = act_bits[:, a] ^ act_bits[:, b]
        pos_sum[cross] += 0.5 * (_CORNERS[a] + _CORNERS[b])
        edge_cnt[cross] += 1.0
    verts = origin + (cell_coords.astype(np.float32) + pos_sum / np.maximum(edge_cnt, 1.0)) * step
    faces: list[list[int]] = []
    for i, j, k in np.argwhere(g[:-1, 1:-1, 1:-1] ^ g[1:, 1:-1, 1:-1]):
        q = [cell_to_vid[i, j, k], cell_to_vid[i, j + 1, k], cell_to_vid[i, j + 1, k + 1], cell_to_vid[i, j, k + 1]]
        if min(q) >= 0:
            faces.extend([[q[0], q[1], q[2]], [q[0], q[2], q[3]]] if g[i, j + 1, k + 1] else [[q[2], q[1], q[0]], [q[3], q[2], q[0]]])
    for i, j, k in np.argwhere(g[1:-1, :-1, 1:-1] ^ g[1:-1, 1:, 1:-1]):
        q = [cell_to_vid[i, j, k], cell_to_vid[i, j, k + 1], cell_to_vid[i + 1, j, k + 1], cell_to_vid[i + 1, j, k]]
        if min(q) >= 0:
            faces.extend([[q[0], q[1], q[2]], [q[0], q[2], q[3]]] if g[i + 1, j, k + 1] else [[q[2], q[1], q[0]], [q[3], q[2], q[0]]])
    for i, j, k in np.argwhere(g[1:-1, 1:-1, :-1] ^ g[1:-1, 1:-1, 1:]):
        q = [cell_to_vid[i, j, k], cell_to_vid[i + 1, j, k], cell_to_vid[i + 1, j + 1, k], cell_to_vid[i, j + 1, k]]
        if min(q) >= 0:
            faces.extend([[q[0], q[1], q[2]], [q[0], q[2], q[3]]] if g[i + 1, j + 1, k] else [[q[2], q[1], q[0]], [q[3], q[2], q[0]]])
    mesh = trimesh.Trimesh(vertices=verts, faces=np.asarray(faces, dtype=np.int64), process=True)
    trimesh.repair.fix_normals(mesh)
    return mesh

def silhouette_iou(occ: np.ndarray, masks: list[np.ndarray], yaws_deg: list[float], elev_rad: float = 0.45) -> float:
    lin = np.linspace(-1.0, 1.0, occ.shape[0], dtype=np.float32)
    pts = np.argwhere(occ)
    if len(pts) == 0:
        return 0.0
    x, y, z = lin[pts[:, 0]], lin[pts[:, 1]], lin[pts[:, 2]]
    ca, sa = float(np.cos(elev_rad)), float(np.sin(elev_rad))
    scores = []
    for mask, yaw in zip(masks, yaws_deg):
        h, w = mask.shape
        th = np.deg2rad(yaw)
        ct, st = float(np.cos(th)), float(np.sin(th))
        rx = ct * x + st * z
        rz = -st * x + ct * z
        ry = ca * y - sa * rz
        u = np.clip(np.rint((rx * 0.5 + 0.5) * (w - 1)).astype(np.int32), 0, w - 1)
        v = np.clip(np.rint((0.5 - ry * 0.5) * (h - 1)).astype(np.int32), 0, h - 1)
        proj = np.zeros((h, w), dtype=bool)
        proj[v, u] = True
        tgt = mask > 0
        scores.append(float(np.logical_and(proj, tgt).sum()) / max(1, int(np.logical_or(proj, tgt).sum())))
    return round(float(np.mean(scores)), 4)

def carve_strip_to_mesh(strip_path, n: int = 32) -> tuple[trimesh.Trimesh, float]:
    im = Image.open(strip_path).convert("RGBA")
    w, h = im.size
    fw = max(1, w // 8)
    masks = [extract_mask(im.crop((k * fw, 0, (k + 1) * fw, h))) for k in range(8)]
    yaws = [k * 45.0 for k in range(8)]
    occ = carve_visual_hull(masks, yaws, n=n)
    return surface_nets_mesh(occ), silhouette_iou(occ, masks, yaws)
