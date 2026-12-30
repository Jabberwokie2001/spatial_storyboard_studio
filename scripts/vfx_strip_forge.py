# CE-750
import json, sys
from pathlib import Path
import numpy as np
from PIL import Image

import os as _os_sr
ROOT = Path(_os_sr.environ['STUDIO_ROOT']) if _os_sr.environ.get('STUDIO_ROOT') else Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "out" / "vfx_out"
KINDS = ("thruster_plume", "muzzle_flash", "shield_ripple", "impact_burst")

def build_vfx_strip(kind: str = "thruster_plume", frames: int = 8, fw: int = 96, fh: int = 96, seed: int = 7) -> dict:
    k = kind if kind in KINDS else "thruster_plume"
    n = max(2, min(16, int(frames)))
    rng = np.random.default_rng(int(seed))
    yy, xx = np.mgrid[0:fh, 0:fw].astype(np.float32)
    nx = (xx - fw * 0.5) / (fw * 0.5)
    ny = (yy - fh * 0.5) / (fh * 0.5)
    strip = Image.new("RGBA", (fw * n, fh), (0, 0, 0, 0))
    for i in range(n):
        t = i / float(n)
        pulse = 0.78 + 0.22 * np.sin(2.0 * np.pi * t)
        if k == "thruster_plume":
            y0 = (ny + 0.72) / 1.55
            w = np.clip(0.36 * (1.0 - 0.65 * y0) * pulse, 0.04, 0.5)
            core = np.clip(1.0 - np.abs(nx) / w, 0.0, 1.0) * np.clip(1.0 - np.abs(y0 - 0.42) / 0.52, 0.0, 1.0)
            flicker = 0.88 + 0.12 * rng.random((fh, fw), dtype=np.float32)
            a = np.clip(core * flicker * 255.0, 0, 255).astype(np.uint8)
            rgb = np.stack([np.clip(80 + 175 * core, 0, 255), np.clip(180 + 75 * core, 0, 255), np.full_like(core, 255)], axis=-1).astype(np.uint8)
        elif k == "shield_ripple":
            rad = np.sqrt(nx * nx + ny * ny)
            ring = np.exp(-((rad - (0.2 + 0.68 * t)) / 0.08) ** 2) * (1.0 - 0.55 * t)
            a = np.clip(ring * 255.0, 0, 255).astype(np.uint8)
            rgb = np.stack([np.full_like(ring, 56), np.clip(170 + 85 * ring, 0, 255), np.full_like(ring, 255)], axis=-1).astype(np.uint8)
        else:
            rad = np.sqrt(nx * nx + ny * ny)
            burst = np.clip(1.0 - rad / (0.25 + 0.65 * (1.0 - t if k == "muzzle_flash" else t)), 0.0, 1.0)
            a = np.clip(burst * 255.0, 0, 255).astype(np.uint8)
            rgb = np.stack([np.full_like(burst, 255), np.clip(120 + 135 * burst, 0, 255), np.clip(30 + 180 * (burst ** 2), 0, 255)], axis=-1).astype(np.uint8)
        strip.paste(Image.fromarray(np.dstack([rgb, a]), mode="RGBA"), (i * fw, 0))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    png_p = OUT_DIR / f"vfx_{k}_strip.png"
    meta_p = OUT_DIR / f"vfx_{k}_strip.json"
    strip.save(png_p)
    meta = {"kind": k, "frames": n, "frame_w": fw, "frame_h": fh, "fps": 12, "loop": k in ("thruster_plume", "shield_ripple"), "strip": f"vfx_out/{png_p.name}"}
    meta_p.write_text(json.dumps(meta, separators=(",", ":")), encoding="utf-8")
    return meta

if __name__ == "__main__":
    print(json.dumps(build_vfx_strip(sys.argv[1] if len(sys.argv) > 1 else "thruster_plume"), separators=(",", ":")))

