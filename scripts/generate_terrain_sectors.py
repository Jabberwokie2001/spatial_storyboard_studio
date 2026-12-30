# CE-750
import json, math, os, random, subprocess
from pathlib import Path
import bmesh, bpy

ROOT = Path(os.environ["STUDIO_ROOT"]) if os.environ.get("STUDIO_ROOT") else Path(__file__).resolve().parent.parent
OUT = ROOT / "out" / "assets" / "terrain"
CARDS = ROOT / "out" / "cards"
SECTOR_M = 200.0
GRID = 40

BIOMES = {
    "meadow_patch": (14.0, 0.0, (0.28, 0.46, 0.19, 1.0), (0.48, 0.42, 0.30, 1.0), None, None),
    "volcanic_ridge": (42.0, 2.0, (0.20, 0.18, 0.17, 1.0), (0.36, 0.31, 0.28, 1.0), (0.98, 0.30, 0.05, 1.0), None),
    "alpine_peak": (52.0, 0.0, (0.34, 0.38, 0.36, 1.0), (0.92, 0.95, 0.99, 1.0), None, None),
    "desert_dunes": (22.0, 0.0, (0.76, 0.58, 0.34, 1.0), (0.86, 0.72, 0.48, 1.0), None, None),
    "redrock_canyon": (34.0, 1.5, (0.58, 0.27, 0.16, 1.0), (0.74, 0.42, 0.26, 1.0), (0.14, 0.38, 0.48, 1.0), None),
    "boreal_river": (24.0, 1.0, (0.18, 0.34, 0.18, 1.0), (0.42, 0.44, 0.42, 1.0), (0.12, 0.36, 0.54, 1.0), None),
    "wetland_delta": (9.0, 1.8, (0.24, 0.40, 0.20, 1.0), (0.42, 0.44, 0.28, 1.0), (0.14, 0.42, 0.44, 1.0), None),
    "glacial_floe": (8.0, 1.2, (0.76, 0.88, 0.98, 1.0), (0.94, 0.98, 1.00, 1.0), (0.10, 0.30, 0.58, 1.0), None),
    "coastal_ruins": (16.0, 1.2, (0.42, 0.40, 0.32, 1.0), (0.58, 0.54, 0.46, 1.0), (0.12, 0.38, 0.54, 1.0), (0.56, 0.54, 0.48, 1.0)),
    "archipelago_bay": (18.0, 2.2, (0.30, 0.46, 0.26, 1.0), (0.74, 0.68, 0.52, 1.0), (0.10, 0.40, 0.62, 1.0), None),
    "citadel_terrace": (26.0, 0.0, (0.28, 0.34, 0.24, 1.0), (0.48, 0.48, 0.46, 1.0), None, (0.50, 0.52, 0.54, 1.0)),
    "crystal_crater": (30.0, 0.0, (0.22, 0.20, 0.28, 1.0), (0.38, 0.34, 0.44, 1.0), None, (0.58, 0.22, 0.96, 1.0)),
}

def height_at(name: str, u: float, v: float, amp: float) -> float:
    r = math.hypot(u, v)
    wave = 0.5 * math.sin(u * 4.2) * math.cos(v * 3.8) + 0.25 * math.sin((u + v) * 8.5)
    if name == "desert_dunes":
        return amp * (0.55 + 0.45 * math.sin(u * 9.0 + math.sin(v * 3.0) * 1.4))
    if name == "redrock_canyon":
        raw = amp * (0.65 - 0.55 * math.exp(-((u * 3.6) ** 2)) + 0.25 * wave)
        return round(raw / 6.5) * 6.5
    if name in ("alpine_peak", "volcanic_ridge"):
        cone = max(0.0, 1.0 - r * 1.15)
        crater = -0.28 * max(0.0, 1.0 - r * 4.5) if name == "volcanic_ridge" else 0.0
        return amp * max(0.0, cone + crater + 0.16 * wave)
    if name == "crystal_crater":
        rim = math.exp(-(((r - 0.52) * 4.2) ** 2))
        return amp * (0.18 + 0.72 * rim + 0.12 * wave)
    if name in ("boreal_river", "wetland_delta"):
        ch = math.exp(-(((u - 0.18 * math.sin(v * 4.0)) * 5.2) ** 2))
        return amp * (0.45 + 0.35 * wave - 0.75 * ch)
    if name in ("glacial_floe", "archipelago_bay", "coastal_ruins"):
        return amp * (0.52 * wave + 0.28 * math.cos(r * 4.8))
    return amp * (0.38 + 0.42 * wave)

def build_biome(name: str, spec: tuple) -> Path:
    amp, water_z, low_c, high_c, water_c, prop_c = spec
    rng = random.Random(sum(ord(ch) for ch in name) * 37)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bm = bmesh.new()
    vcol = bm.loops.layers.color.new("Col")
    verts = [[None] * (GRID + 1) for _ in range(GRID + 1)]
    zs = []
    for ix in range(GRID + 1):
        u = (ix / GRID) * 2.0 - 1.0
        for iy in range(GRID + 1):
            v = (iy / GRID) * 2.0 - 1.0
            z = height_at(name, u, v, amp)
            zs.append(z)
            verts[ix][iy] = bm.verts.new((u * SECTOR_M * 0.5, v * SECTOR_M * 0.5, z))
    zmin, zmax = min(zs), max(zs)
    span = max(1.0, zmax - zmin)
    for ix in range(GRID):
        for iy in range(GRID):
            f = bm.faces.new((verts[ix][iy], verts[ix + 1][iy], verts[ix + 1][iy + 1], verts[ix][iy + 1]))
            for lp in f.loops:
                t = max(0.0, min(1.0, (lp.vert.co.z - zmin) / span))
                lp[vcol] = tuple(low_c[k] * (1.0 - t) + high_c[k] * t for k in range(4))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    tris = sum(max(0, len(f.verts) - 2) for f in bm.faces)
    bm.free()
    mat = bpy.data.materials.new(name + "_mat")
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.84
    ca = nt.nodes.new("ShaderNodeVertexColor")
    ca.layer_name = "Col"
    nt.links.new(ca.outputs["Color"], bsdf.inputs["Base Color"])
    ob = bpy.data.objects.new(name, me)
    ob.data.materials.append(mat)
    bpy.context.collection.objects.link(ob)

    if water_c is not None:
        wb = bmesh.new()
        ret = bmesh.ops.create_cube(wb, size=1.0)
        bmesh.ops.scale(wb, vec=(SECTOR_M * 0.99, SECTOR_M * 0.99, 0.6), verts=ret["verts"])
        bmesh.ops.translate(wb, vec=(0.0, 0.0, water_z - 0.3), verts=ret["verts"])
        wm = bpy.data.meshes.new(name + "_water")
        wb.to_mesh(wm)
        wb.free()
        wmat = bpy.data.materials.new(name + "_water_mat")
        wb_bsdf = wmat.node_tree.nodes["Principled BSDF"]
        wb_bsdf.inputs["Base Color"].default_value = water_c
        wb_bsdf.inputs["Roughness"].default_value = 0.14
        if name == "volcanic_ridge" and "Emission Color" in wb_bsdf.inputs:
            wb_bsdf.inputs["Emission Color"].default_value = water_c
            wb_bsdf.inputs["Emission Strength"].default_value = 2.6
        wob = bpy.data.objects.new(name + "_water", wm)
        wob.data.materials.append(wmat)
        bpy.context.collection.objects.link(wob)

    if prop_c is not None:
        pb = bmesh.new()
        for _ in range(18):
            pu, pv = rng.uniform(-0.72, 0.72), rng.uniform(-0.72, 0.72)
            pz = height_at(name, pu, pv, amp)
            sx, sy, sz = (rng.uniform(3.0, 6.0), rng.uniform(3.0, 6.0), rng.uniform(12.0, 26.0)) if name == "crystal_crater" else (rng.uniform(8.0, 16.0), rng.uniform(8.0, 16.0), rng.uniform(6.0, 14.0))
            ret = bmesh.ops.create_cube(pb, size=1.0)
            bmesh.ops.scale(pb, vec=(sx, sy, sz), verts=ret["verts"])
            bmesh.ops.translate(pb, vec=(pu * SECTOR_M * 0.5, pv * SECTOR_M * 0.5, pz + sz * 0.42), verts=ret["verts"])
        pm = bpy.data.meshes.new(name + "_props")
        pb.to_mesh(pm)
        pb.free()
        pmat = bpy.data.materials.new(name + "_props_mat")
        pb_bsdf = pmat.node_tree.nodes["Principled BSDF"]
        pb_bsdf.inputs["Base Color"].default_value = prop_c
        pb_bsdf.inputs["Roughness"].default_value = 0.25 if name == "crystal_crater" else 0.80
        if name == "crystal_crater" and "Emission Color" in pb_bsdf.inputs:
            pb_bsdf.inputs["Emission Color"].default_value = prop_c
            pb_bsdf.inputs["Emission Strength"].default_value = 2.2
        pob = bpy.data.objects.new(name + "_props", pm)
        pob.data.materials.append(pmat)
        bpy.context.collection.objects.link(pob)

    OUT.mkdir(parents=True, exist_ok=True)
    glb = OUT / f"sector_{name}.glb"
    bpy.ops.export_scene.gltf(filepath=str(glb), export_format="GLB", export_yup=True, export_apply=True)
    meta = {"id": f"sector_{name}", "sector_m": SECTOR_M, "tris": tris, "height_range_m": [round(zmin, 2), round(zmax, 2)], "bytes": glb.stat().st_size}
    (OUT / f"sector_{name}.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    if os.environ.get("AUTO_THUMBS", "1") == "1":
        env = dict(os.environ, SPRITE_LIT="1")
        subprocess.run([bpy.app.binary_path, "--background", "--python", str(ROOT / "scripts" / "blender_8dir_render.py"), "--", str(glb), str(CARDS / f"sector_{name}"), f"sector_{name}"], env=env, check=True)
    print(f"TERRAIN_OK sector_{name} tris={tris} bytes={glb.stat().st_size}", flush=True)
    return glb

if __name__ == "__main__":
    for bname, bspec in BIOMES.items():
        build_biome(bname, bspec)
