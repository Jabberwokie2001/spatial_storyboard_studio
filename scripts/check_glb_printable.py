# CE-750
import argparse, json, os
from pathlib import Path
import trimesh

ROOT = Path(os.environ["STUDIO_ROOT"]) if os.environ.get("STUDIO_ROOT") else Path(__file__).resolve().parent.parent

def inspect_glb(glb_path: Path, export_stl: Path | None = None) -> dict:
    loaded = trimesh.load(str(glb_path), force="scene")
    if isinstance(loaded, trimesh.Scene):
        geoms = [g for g in loaded.geometry.values() if isinstance(g, trimesh.Trimesh) and len(g.faces) > 0]
        mesh = trimesh.util.concatenate(geoms) if geoms else trimesh.Trimesh()
    else:
        mesh = loaded
    watertight = bool(mesh.is_watertight) if len(mesh.faces) > 0 else False
    vol_m3 = float(mesh.volume) if watertight else 0.0
    ext_mm = [round(float(v) * 1000.0, 2) for v in mesh.extents] if len(mesh.vertices) > 0 else [0.0, 0.0, 0.0]
    stl_out = ""
    if export_stl is not None and len(mesh.faces) > 0:
        export_stl.parent.mkdir(parents=True, exist_ok=True)
        scaled = mesh.copy()
        scaled.apply_scale(1000.0)
        scaled.export(str(export_stl), file_type="stl")
        stl_out = str(export_stl)
    return {
        "glb": str(glb_path),
        "tris": int(len(mesh.faces)),
        "watertight": watertight,
        "volume_mm3": round(vol_m3 * 1e9, 2),
        "positive_volume": vol_m3 > 0.0,
        "bbox_mm": ext_mm,
        "printable": bool(watertight and vol_m3 > 0.0),
        "stl": stl_out,
    }

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("glb")
    ap.add_argument("--stl", default="")
    args = ap.parse_args()
    gp = Path(args.glb)
    sp = Path(args.stl) if args.stl else None
    print(json.dumps(inspect_glb(gp, sp), indent=2))
