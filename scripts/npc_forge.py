import os as _os, pathlib as _pl
STUDIO_ROOT = _pl.Path(_os.environ.get('STUDIO_ROOT', str(_pl.Path(__file__).resolve().parent.parent)))
"""
npc_forge.py - procedural low-poly NPC generator for Blender 3.6 / 4.x

Mints a grid of seeded NPCs (varied proportions, species, gear, biome
palette), renders an isometric sheet PNG, exports one GLB per NPC,
and saves the .blend. No add-ons, no external assets.

Run headless:
  blender --background --python npc_forge.py -- cryo 8 1234 ./out
  blender --background --python npc_forge.py -- desert 8 777 ./out
  blender --background --python npc_forge.py -- volcanic 8 42 ./out

Args after -- : biome (cryo|desert|volcanic), count, seed, out_dir
Same seed + biome + count = same NPCs, every run.
"""
import bpy
import math
import os
import random
import sys
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
BIOME = argv[0] if len(argv) > 0 else "cryo"
COUNT = int(argv[1]) if len(argv) > 1 else 8
SEED = int(argv[2]) if len(argv) > 2 else 1234
OUT = os.path.abspath(argv[3]) if len(argv) > 3 else os.path.abspath("./out")
os.makedirs(OUT, exist_ok=True)

ROLES = {
    "cryo": ["ice_fisher", "sled_mechanic", "field_medic", "radio_operator",
             "fur_trader", "masked_scout", "cook", "weather_keeper"],
    "desert": ["water_broker", "cartographer", "scrap_smith", "caravan_guard",
               "shade_weaver", "potter", "veiled_scout", "well_keeper"],
    "volcanic": ["ash_miner", "glassblower", "heat_engineer", "alchemist",
                 "forge_guard", "vent_farmer", "masked_scout", "furnace_keeper"],
}
# (coat, trim, accent) per palette entry
PALETTES = {
    "cryo": [((0.75, 0.82, 0.88), (0.92, 0.90, 0.84), (0.15, 0.55, 0.85)),
             ((0.20, 0.42, 0.62), (0.85, 0.88, 0.90), (0.95, 0.45, 0.15)),
             ((0.55, 0.68, 0.72), (0.35, 0.25, 0.18), (0.90, 0.75, 0.20)),
             ((0.82, 0.85, 0.86), (0.55, 0.38, 0.26), (0.75, 0.20, 0.25))],
    "desert": [((0.76, 0.62, 0.40), (0.55, 0.32, 0.18), (0.15, 0.65, 0.62)),
               ((0.85, 0.74, 0.52), (0.65, 0.25, 0.15), (0.90, 0.70, 0.20)),
               ((0.62, 0.45, 0.28), (0.30, 0.35, 0.45), (0.85, 0.40, 0.15)),
               ((0.70, 0.55, 0.35), (0.45, 0.20, 0.30), (0.25, 0.55, 0.35))],
    "volcanic": [((0.16, 0.15, 0.17), (0.35, 0.20, 0.14), (0.98, 0.42, 0.08)),
                 ((0.28, 0.22, 0.20), (0.55, 0.45, 0.18), (0.95, 0.75, 0.15)),
                 ((0.22, 0.18, 0.24), (0.45, 0.16, 0.12), (0.90, 0.30, 0.10)),
                 ((0.35, 0.28, 0.22), (0.18, 0.17, 0.18), (0.85, 0.55, 0.12))],
}
SKINS = [(0.85, 0.62, 0.45), (0.62, 0.42, 0.30), (0.42, 0.28, 0.20),
         (0.55, 0.68, 0.55), (0.65, 0.60, 0.78)]
SPECIES = ["human", "tall", "stocky", "horned", "masked", "robot"]


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    for block in (bpy.data.meshes, bpy.data.curves, bpy.data.cameras,
                  bpy.data.lights):
        for item in list(block):
            if item.users == 0:
                block.remove(item)


def material(name, rgb, rough=0.85, metallic=0.0, emission=None):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
    if emission:
        key = "Emission Color" if "Emission Color" in bsdf.inputs else "Emission"
        bsdf.inputs[key].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = 2.0
    return mat


def finish(obj, root, mat, smooth=False):
    if mat:
        obj.data.materials.append(mat)
    if smooth:
        for poly in obj.data.polygons:
            poly.use_smooth = True
    obj.parent = root
    return obj


def box(root, name, loc, dims, mat, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(location=loc, rotation=rot)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(obj, root, mat)


def sphere(root, name, loc, scale, mat):
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=16, ring_count=12, radius=1.0, location=loc)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(obj, root, mat, smooth=True)


def cone(root, name, loc, r_bottom, r_top, depth, mat, rot=(0, 0, 0), verts=10):
    bpy.ops.mesh.primitive_cone_add(
        vertices=verts, radius1=r_bottom, radius2=r_top, depth=depth,
        location=loc, rotation=rot)
    obj = bpy.context.object
    obj.name = name
    return finish(obj, root, mat)


def cyl(root, name, loc, radius, depth, mat, rot=(0, 0, 0), verts=12):
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=verts, radius=radius, depth=depth, location=loc, rotation=rot)
    obj = bpy.context.object
    obj.name = name
    return finish(obj, root, mat)


def torus(root, name, loc, major, minor, mat, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(
        major_radius=major, minor_radius=minor, major_segments=16,
        minor_segments=8, location=loc, rotation=rot)
    obj = bpy.context.object
    obj.name = name
    return finish(obj, root, mat, smooth=True)


def limb(root, name, p1, p2, radius, mat):
    a, b = Vector(p1), Vector(p2)
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=10, radius=radius, depth=(b - a).length,
        location=(a + b) / 2)
    obj = bpy.context.object
    obj.name = name
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(
        (b - a).normalized())
    return finish(obj, root, mat)


def build_npc(index):
    rng = random.Random(SEED + index * 101 + sum(map(ord, BIOME)))
    role = ROLES[BIOME][index % len(ROLES[BIOME])]
    species = SPECIES[(index + rng.randrange(2)) % len(SPECIES)]
    coat_c, trim_c, accent_c = rng.choice(PALETTES[BIOME])
    tag = f"{BIOME}_{index:02d}"
    mats = {
        "coat": material(tag + "_coat", coat_c),
        "trim": material(tag + "_trim", trim_c),
        "accent": material(tag + "_accent", accent_c, rough=0.5),
        "skin": material(tag + "_skin", rng.choice(SKINS), rough=0.7),
        "dark": material(tag + "_dark", (0.08, 0.08, 0.10), rough=0.6),
        "metal": material(tag + "_metal", (0.55, 0.58, 0.62),
                          rough=0.35, metallic=0.8),
        "glow": material(tag + "_glow", accent_c, emission=accent_c),
    }

    h = rng.uniform(0.92, 1.10)
    bulk = rng.uniform(0.9, 1.15)
    if species == "tall":
        h, bulk = h * 1.18, bulk * 0.78
    elif species == "stocky":
        h, bulk = h * 0.86, bulk * 1.30

    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0, 0, 0))
    root = bpy.context.object
    root.name = f"NPC_{BIOME}_{index:02d}_{role}"
    root["biome"], root["role"], root["species"] = BIOME, role, species
    root["seed"] = SEED + index * 101

    leg = 0.78 * h
    torso = 0.72 * h
    hip = leg
    shoulder = hip + torso
    head_z = shoulder + 0.36 * h

    # legs and boots (front of character faces -Y)
    for side in (-1, 1):
        limb(root, "leg", (0.16 * bulk * side, 0, hip),
             (0.20 * bulk * side, 0, 0.10), 0.13 * bulk, mats["trim"])
        box(root, "boot", (0.20 * bulk * side, -0.06, 0.06),
            (0.20, 0.34, 0.12), mats["dark"])

    # coat skirt, torso, belt, chest panel
    cone(root, "coat_skirt", (0, 0, hip + 0.16), 0.44 * bulk, 0.31 * bulk,
         0.56, mats["coat"])
    cone(root, "torso", (0, 0, hip + torso / 2), 0.34 * bulk, 0.26 * bulk,
         torso, mats["coat"])
    cyl(root, "belt", (0, 0, hip + 0.30), 0.355 * bulk, 0.10, mats["dark"])
    box(root, "chest_panel", (0, -0.27 * bulk, hip + torso * 0.62),
        (0.34 * bulk, 0.08, 0.40), mats["accent"])

    # arms: shoulder -> elbow -> hand, plus shoulder pads and hands
    hands = {}
    for side in (-1, 1):
        sh = (0.34 * bulk * side, 0, shoulder - 0.06)
        el = (0.54 * bulk * side, -0.04, shoulder - 0.40 * h)
        ha = (0.47 * bulk * side, -0.20, shoulder - 0.74 * h)
        hands[side] = ha
        sphere(root, "shoulder_pad", sh, (0.17, 0.17, 0.14), mats["trim"])
        limb(root, "upper_arm", sh, el, 0.115 * bulk, mats["coat"])
        limb(root, "forearm", el, ha, 0.09 * bulk, mats["trim"])
        sphere(root, "hand", ha, (0.10, 0.10, 0.11), mats["skin"])

    # backpack and biome tank / bedroll
    box(root, "backpack", (0, 0.34, hip + torso * 0.55),
        (0.48 * bulk, 0.24, 0.62), mats["trim"])
    if BIOME == "cryo":
        cyl(root, "bedroll", (0, 0.36, shoulder + 0.02), 0.13, 0.55,
            mats["accent"], rot=(0, math.radians(90), 0))
    else:
        for side in (-1, 1):
            cyl(root, "tank", (0.15 * side, 0.50, hip + torso * 0.55),
                0.09, 0.55, mats["metal"])

    # head by species
    if species == "robot":
        box(root, "head", (0, 0, head_z), (0.52, 0.48, 0.58), mats["metal"])
        box(root, "visor", (0, -0.25, head_z + 0.04), (0.38, 0.04, 0.12),
            mats["glow"])
        limb(root, "antenna", (0.18, 0, head_z + 0.29),
             (0.24, 0, head_z + 0.62), 0.02, mats["dark"])
        sphere(root, "antenna_tip", (0.24, 0, head_z + 0.65),
               (0.05, 0.05, 0.05), mats["glow"])
    else:
        sphere(root, "head", (0, 0, head_z), (0.30, 0.28, 0.36), mats["skin"])
        cone(root, "nose", (0, -0.30, head_z - 0.02), 0.06, 0.0, 0.16,
             mats["skin"], rot=(math.radians(90), 0, 0), verts=8)
        for side in (-1, 1):
            sphere(root, "eye", (0.11 * side, -0.255, head_z + 0.05),
                   (0.035, 0.035, 0.045), mats["dark"])
        if species == "horned":
            for side in (-1, 1):
                cone(root, "horn", (0.30 * side, 0, head_z + 0.22),
                     0.07, 0.0, 0.38, mats["trim"],
                     rot=(0, math.radians(55) * side, 0), verts=8)
        if species == "masked" or BIOME == "volcanic":
            box(root, "mask", (0, -0.24, head_z - 0.08), (0.36, 0.10, 0.30),
                mats["dark"])
            cyl(root, "respirator", (0, -0.32, head_z - 0.14), 0.09, 0.12,
                mats["accent"], rot=(math.radians(90), 0, 0))

    # biome headwear
    if species != "robot":
        if BIOME == "cryo":
            sphere(root, "hood", (0, 0.10, head_z + 0.04),
                   (0.38, 0.36, 0.43), mats["coat"])
            torus(root, "fur_ring", (0, -0.20, head_z), 0.30, 0.09,
                  mats["trim"], rot=(math.radians(90), 0, 0))
        elif BIOME == "desert":
            cyl(root, "hat_brim", (0, 0, head_z + 0.30), 0.48, 0.05,
                mats["trim"])
            cone(root, "hat_crown", (0, 0, head_z + 0.42), 0.28, 0.18, 0.24,
                 mats["coat"])
            torus(root, "scarf", (0, 0, shoulder + 0.06), 0.24, 0.09,
                  mats["accent"])
        else:
            sphere(root, "helmet", (0, 0.03, head_z + 0.16),
                   (0.34, 0.32, 0.26), mats["metal"])

    # prop by index: staff, crate, lantern, scanner
    gear = index % 4
    if gear == 0:
        x = hands[1][0] + 0.10
        limb(root, "staff", (x, -0.20, 0.0), (x, -0.20, shoulder + 0.35),
             0.035, mats["dark"])
        sphere(root, "staff_tip", (x, -0.20, shoulder + 0.42),
               (0.09, 0.09, 0.12), mats["glow"])
    elif gear == 1:
        box(root, "crate", (0, -0.44, hip + 0.28), (0.46, 0.34, 0.36),
            mats["trim"])
        box(root, "crate_lid", (0, -0.44, hip + 0.49), (0.50, 0.38, 0.07),
            mats["accent"])
    elif gear == 2:
        lx, ly, lz = hands[-1]
        limb(root, "lantern_chain", (lx, ly, lz), (lx, ly, lz - 0.16),
             0.015, mats["dark"])
        box(root, "lantern", (lx, ly, lz - 0.28), (0.16, 0.16, 0.22),
            mats["glow"])
    else:
        hx, hy, hz = hands[1]
        box(root, "scanner", (hx, hy - 0.08, hz + 0.06), (0.24, 0.08, 0.32),
            mats["dark"])
        box(root, "scanner_screen", (hx, hy - 0.13, hz + 0.10),
            (0.17, 0.02, 0.20), mats["glow"])

    col, row = index % 4, index // 4
    root.location = ((col - 1.5) * 1.7, row * 1.9, 0)
    return root


def main():
    if BIOME not in ROLES:
        raise SystemExit(f"biome must be one of {list(ROLES)}")
    clear_scene()
    roots = [build_npc(i) for i in range(COUNT)]

    # ground, sun, isometric ortho camera for the sheet render
    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, -0.01))
    ground = bpy.context.object
    ground.name = "ground"
    ground.data.materials.append(material("ground", (0.10, 0.11, 0.13)))

    bpy.ops.object.light_add(type="SUN", location=(5, -6, 10))
    bpy.context.object.data.energy = 4.0
    bpy.context.object.rotation_euler = (math.radians(50), 0, math.radians(35))

    bpy.ops.object.camera_add(location=(7.5, -9.5, 6.5))
    cam = bpy.context.object
    direction = Vector((0, 0.8, 0.9)) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 9.0
    bpy.context.scene.camera = cam

    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new("world")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (
        0.05, 0.06, 0.08, 1.0)
    try:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    except TypeError:
        scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1280
    scene.render.filepath = os.path.join(OUT, f"npc_{BIOME}_sheet.png")
    bpy.ops.render.render(write_still=True)

    # one GLB per NPC, exported at origin, then restored to grid slot
    for root in roots:
        bpy.ops.object.select_all(action="DESELECT")
        root.select_set(True)
        for child in root.children_recursive:
            child.select_set(True)
        slot = root.location.copy()
        root.location = (0, 0, 0)
        bpy.context.view_layer.update()
        bpy.ops.export_scene.gltf(
            filepath=os.path.join(OUT, root.name + ".glb"),
            export_format="GLB", use_selection=True)
        root.location = slot

    bpy.ops.wm.save_as_mainfile(
        filepath=os.path.join(OUT, f"npc_{BIOME}.blend"))
    print(f"npc_forge: {COUNT} {BIOME} NPCs, seed {SEED} -> {OUT}")


if __name__ == "__main__":
    main()
