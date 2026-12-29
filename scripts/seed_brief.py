"""Turn a 2D seed image into facts the code model can build from."""
import base64, io, json
import numpy as np
import trimesh
from PIL import Image

def palette(path, n=4):
    """Dominant foreground colors (0..1), background taken from the corners."""
    im = Image.open(path).convert('RGBA'); im.thumbnail((128, 128))
    a = np.asarray(im, dtype=np.float32)
    bg = np.median([a[0, 0, :3], a[0, -1, :3], a[-1, 0, :3], a[-1, -1, :3]], axis=0)
    px = a[(a[:, :, 3] > 24) & (np.linalg.norm(a[:, :, :3] - bg, axis=2) > 22)][:, :3]
    if not len(px):
        return []
    q = Image.fromarray(px.astype(np.uint8)[None]).quantize(n)
    pal = q.getpalette()
    return [tuple(round(v / 255, 2) for v in pal[i * 3:i * 3 + 3]) for _, i in sorted(q.getcolors(), reverse=True)]

def vision_prompt(title, notes):
    return ('Look at this 2D concept image and infer the 3D object it depicts. Card: ' + title + ' | ' + notes +
            '. Return ONLY JSON: {"object":"","view":"top|front|side|three_quarter","symmetry":"",'
            '"parts":[{"name":"","primitive":"","position":"","size_vs_whole":"","color":""}],'
            '"hidden_sides":"what the unseen faces most plausibly look like"}. 4 to 9 parts.')

def png_b64(path):
    im = Image.open(path).convert('RGBA')
    flat = Image.new('RGB', im.size, (255, 255, 255)); flat.paste(im, mask=im.split()[3])
    flat.thumbnail((768, 768))
    buf = io.BytesIO(); flat.save(buf, 'PNG')
    return base64.b64encode(buf.getvalue()).decode('ascii')

def load_colored(path):
    """Load a GLB keeping each material's base color, so card previews show it."""
    out = []
    for g in trimesh.load(path, force='scene').dump():
        textured = getattr(g.visual, 'kind', None) == 'texture' and g.visual.uv is not None
        color = getattr(getattr(g.visual, 'material', None), 'main_color', None)
        if textured:
            sampled = trimesh.visual.ColorVisuals(g, vertex_colors=g.visual.to_color().vertex_colors)
            g.visual = trimesh.visual.ColorVisuals(g, face_colors=sampled.face_colors)
        elif color is not None:
            g.visual = trimesh.visual.ColorVisuals(g, face_colors=np.tile(color, (len(g.faces), 1)))
        out.append(g)
    return trimesh.util.concatenate(out)
