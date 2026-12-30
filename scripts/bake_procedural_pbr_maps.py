import pathlib
import numpy as np
from PIL import Image

REPO = pathlib.Path(__file__).resolve().parent.parent
OUT = REPO / "out" / "assets" / "materials"

def tileable_noise(n: int, seed: int, freqs=(4, 8, 16)) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((n, n), dtype=np.float32)
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) / float(n)
    for f in freqs:
        ph_x, ph_y = rng.uniform(0, 2 * np.pi, 2)
        acc += (1.0 / f) * np.sin(2 * np.pi * f * xx + ph_x) * np.cos(2 * np.pi * f * yy + ph_y)
    acc += 0.08 * rng.standard_normal((n, n)).astype(np.float32)
    lo, hi = float(acc.min()), float(acc.max())
    return (acc - lo) / max(1e-5, hi - lo)

def height_to_normal_gl(h: np.ndarray, strength: float = 2.2) -> np.ndarray:
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * strength
    nx, ny, nz = -dx, dy, np.ones_like(h)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    rgb = np.stack([(nx * inv * 0.5 + 0.5), (ny * inv * 0.5 + 0.5), (nz * inv * 0.5 + 0.5)], axis=-1)
    return np.clip(rgb * 255.0, 0, 255).astype(np.uint8)

def bake_material_set(stem: str, base_rgb, r_lo: float, r_hi: float, seed: int, size: int = 256) -> list[pathlib.Path]:
    OUT.mkdir(parents=True, exist_ok=True)
    h = tileable_noise(size, seed)
    if stem == "hall_stone":
        rows = (np.arange(size)[:, None] % 32) < 2
        h = np.clip(h * (1.0 - 0.65 * rows), 0.0, 1.0)
    elif stem == "hall_timber":
        grain = 0.5 + 0.5 * np.sin(np.linspace(0, 28 * np.pi, size)[None, :] + h * 3.2)
        h = np.clip(0.55 * grain + 0.45 * h, 0.0, 1.0)
    else:
        streak = h.mean(axis=1, keepdims=True)
        h = np.clip(0.65 * streak + 0.35 * h, 0.0, 1.0)
    tone = (0.78 + 0.36 * h)[..., None] * np.array(base_rgb, dtype=np.float32)
    diff = np.clip(tone * 255.0, 0, 255).astype(np.uint8)
    rough = np.clip((r_lo + (r_hi - r_lo) * (1.0 - h)) * 255.0, 0, 255).astype(np.uint8)
    nor = height_to_normal_gl(h)
    paths = [OUT / f"{stem}_diff.png", OUT / f"{stem}_rough.png", OUT / f"{stem}_nor_gl.png"]
    Image.fromarray(diff, "RGB").save(paths[0])
    Image.fromarray(rough, "L").save(paths[1])
    Image.fromarray(nor, "RGB").save(paths[2])
    return paths

if __name__ == "__main__":
    made = []
    made += bake_material_set("hall_stone", (0.42, 0.40, 0.38), 0.78, 0.94, 11)
    made += bake_material_set("hall_timber", (0.45, 0.27, 0.15), 0.58, 0.78, 22)
    made += bake_material_set("hall_metal", (0.28, 0.31, 0.36), 0.24, 0.44, 33)
    print("PBR_MAPS_OK", len(made))
