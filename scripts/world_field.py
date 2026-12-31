# CE-750
import json, math, os
from pathlib import Path

ROOT = Path(os.environ["STUDIO_ROOT"]) if os.environ.get("STUDIO_ROOT") else Path(__file__).resolve().parent.parent
SECTOR_M = 200.0

def hash2(ix: int, iz: int, seed: int = 1337) -> float:
    n = (ix * 374761393 + iz * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFFFF) / float(0x1000000)

def elevation_m(wx: float, wz: float) -> float:
    h = 9.5 * math.sin(wx * 0.011) * math.cos(wz * 0.011)
    h += 4.2 * math.sin((wx * 0.023 + wz * 0.019) + 0.7)
    h += 1.6 * math.cos(wx * 0.053 - wz * 0.047)
    return h

def biome_weights(wx: float, wz: float) -> dict:
    elev = elevation_m(wx, wz)
    moist = 0.5 + 0.5 * math.sin(wx * 0.0065 - wz * 0.0055 + 1.2)
    shore = max(0.0, 1.0 - max(0.0, elev + 2.5) / 4.0)
    rock = max(0.0, (elev - 7.5) / 6.0)
    boreal = max(0.0, (1.0 - shore - rock) * moist)
    meadow = max(0.0, (1.0 - shore - rock) * (1.0 - moist))
    tot = max(1e-6, shore + rock + boreal + meadow)
    return {
        "shore": round(shore / tot, 4),
        "meadow": round(meadow / tot, 4),
        "boreal": round(boreal / tot, 4),
        "rock": round(rock / tot, 4),
    }

def scatter_slots(sx: int, sz: int, deltas: dict | None = None, count: int = 36, seed: int = 1337) -> list:
    key = f"{sx},{sz}"
    removed = set((deltas or {}).get(key, {}).get("removed", []))
    out = []
    for i in range(count):
        if i in removed:
            continue
        rx = hash2(sx * 97 + i, sz * 53 + 11, seed)
        rz = hash2(sx * 41 + 7, sz * 89 + i, seed)
        wx = sx * SECTOR_M + rx * SECTOR_M
        wz = sz * SECTOR_M + rz * SECTOR_M
        elev = elevation_m(wx, wz)
        if elev < -1.5:
            continue
        bw = biome_weights(wx, wz)
        kind = "pine" if bw["boreal"] >= bw["meadow"] else "broadleaf"
        out.append({"slot": i, "sector": [sx, sz], "wx": round(wx, 3), "wy": round(elev, 3), "wz": round(wz, 3), "kind": kind})
    return out

def record_removed(deltas: dict, sx: int, sz: int, slot: int) -> dict:
    key = f"{sx},{sz}"
    bucket = deltas.setdefault(key, {"removed": []})
    if slot not in bucket["removed"]:
        bucket["removed"].append(int(slot))
    return deltas

def save_deltas(deltas: dict, path: Path | None = None) -> Path:
    fp = path or (ROOT / "ledgers" / "world_field_deltas.json")
    fp.parent.mkdir(parents=True, exist_ok=True)
    fp.write_text(json.dumps(deltas, indent=2, sort_keys=True), encoding="utf-8")
    return fp

def load_deltas(path: Path | None = None) -> dict:
    fp = path or (ROOT / "ledgers" / "world_field_deltas.json")
    return json.loads(fp.read_text(encoding="utf-8")) if fp.is_file() else {}
