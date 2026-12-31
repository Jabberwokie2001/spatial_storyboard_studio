"""Convert a grayscale DEM PNG into a bilinear heightmap JSON for _th(x, z)."""
import json, pathlib, sys
from PIL import Image

def convert_png(png_path, out_json, size=128, min_y=-4.0, max_y=26.0, span=960.0):
    im = Image.open(png_path).convert("L").resize((size, size), Image.Resampling.BILINEAR)
    px = list(im.get_flattened_data())
    heights = [round(min_y + (v / 255.0) * (max_y - min_y), 3) for v in px]
    out = pathlib.Path(out_json)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"size": size, "span": span, "heights": heights}), encoding="utf-8")
    return out

if __name__ == "__main__":
    convert_png(sys.argv[1], sys.argv[2])
