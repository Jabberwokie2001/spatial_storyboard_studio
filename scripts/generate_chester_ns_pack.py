import json, sys
from pathlib import Path
import os as _os_sr
REPO = Path(_os_sr.environ['STUDIO_ROOT']) if _os_sr.environ.get('STUDIO_ROOT') else Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
from generate_biome_pack import build_species

CHESTER_NS = [
    ("trees", "picea_rubens_coastal", "pine_thick", 0.68, 0.52, 4, 0.56, 0.04, True, "#1E4631"),
    ("trees", "abies_balsamea_spire", "pine_tall", 0.82, 0.38, 5, 0.48, 0.08, True, "#1A422D"),
    ("trees", "picea_glauca_flag", "pine_krummholz", 0.14, 0.94, 4, 0.72, -0.08, True, "#2B5B43"),
    ("trees", "larix_laricina_bog", "pine_tall", 0.55, 0.46, 4, 0.62, -0.06, True, "#6A8E3D"),
    ("trees", "betula_cordifolia", "fruit_blossom", 0.62, 0.48, 3, 0.58, -0.10, False, "#5D9140"),
    ("trees", "acer_rubrum_headland", "pine_thick", 0.72, 0.42, 2, 0.60, -0.04, False, "#8C4332"),
    ("trees", "sorbus_americana", "fruit_blossom", 0.58, 0.50, 3, 0.64, -0.06, False, "#D96B43"),
    ("trees", "amelanchier_bloom", "fruit_blossom", 0.64, 0.44, 3, 0.66, -0.08, False, "#F5E6EC"),
    ("shrubs", "morella_bayberry", "shrub_flowering", 0.24, 0.76, 4, 0.76, -0.10, False, "#4F774B"),
    ("shrubs", "kalmia_lambkill", "shrub_flowering", 0.28, 0.66, 3, 0.68, -0.04, False, "#E684AE"),
    ("grasses", "ammophila_marram", "grass_wildflower", 0.20, 0.88, 5, 0.44, 0.08, False, "#9EB268"),
    ("grasses", "solidago_seaside", "grass_wildflower", 0.36, 0.62, 5, 0.46, 0.14, False, "#F1C40F"),
]
rows = [build_species("chester_ns", *row, 200 + idx) for idx, row in enumerate(CHESTER_NS)]
by_layer = {}
for r in rows:
    by_layer[r["layer"]] = by_layer.get(r["layer"], 0) + 1
mf = {"biome": "chester_ns", "species_count": len(rows), "by_layer": by_layer, "total_bytes": sum(r["bytes"] for r in rows), "items": rows}
out = REPO / "out" / "assets" / "flora" / "chester_ns" / "manifest.json"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(mf, indent=2), encoding="utf-8")
print("CHESTER_NS_OK", len(rows), mf["total_bytes"])
