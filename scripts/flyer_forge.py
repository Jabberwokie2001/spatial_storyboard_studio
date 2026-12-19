import os as _os, pathlib as _pl
STUDIO_ROOT = _pl.Path(_os.environ.get('STUDIO_ROOT', str(_pl.Path(__file__).resolve().parent.parent)))
"""
flyer_forge.py - procedural low-poly NPC flyer generator for Blender 3.6 / 4.x

Mints seeded NPC flyers in three families (tech craft, UFO/exotic,
biological fauna), renders an isometric sheet PNG with alpha, exports
one GLB per flyer, and saves the .blend. No add-ons, no external assets.
Forward is -Y, wings span X, up is Z.

Run headless:
  blender --background --python flyer_forge.py -- tech 8 1234 ./out
  blender --background --python flyer_forge.py -- ufo 8 777 ./out
  blender --background --python flyer_forge.py -- bio 8 42 ./out

Args after -- : family (tech|ufo|bio), count, seed, out_dir
Same seed + family + count = same flyers, every run.
"""
import bmesh
import bpy
import math
import os
import random
import sys
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
FAMILY = argv[0] if len(argv) > 0 else "tech"
COUNT = int(argv[1]) if len(argv) > 1 else 8
SEED = int(argv[2]) if len(argv) > 2 else 1234
OUT = os.path.abspath(argv[3]) if len(argv) > 3 else os.path.abspath("./out")
os.makedirs(OUT, exist_ok=True)

ROLES = {
    "tech": ["interceptor", "scout_drone", "bomber", "gun_drone",
             "tiltrotor_gunship", "awacs", "stealth_wing", "carrier"],
    "ufo": ["saucer", "ring_ship", "crescent", "wedge",
            "orb_pods", "jelly_ship", "crystal_ship", "mothership"],
    "bio": ["raptor", "sky_manta", "dragonfly", "wyvern",
            "feathered_serpent", "armored_beetle", "balloon_jelly", "giant_moth"],
}
# (hull/body, trim/wing, accent)
PALETTES = {
    "tech": [((0.30, 0.42, 0.58), (0.18, 0.20, 0.24), (0.95, 0.45, 0.12)),
             ((0.45, 0.52, 0.55), (0.25, 0.35, 0.40), (0.15, 0.75, 0.85)),
             ((0.35, 0.40, 0.32), (0.20, 0.22, 0.20), (0.90, 0.75, 0.20)),
             ((0.55, 0.58, 0.62), (0.30, 0.32, 0.38), (0.80, 0.20, 0.25))],
    "ufo": [((0.75, 0.82, 0.85), (0.35, 0.70, 0.72), (0.55, 0.35, 0.95)),
            ((0.65, 0.60, 0.80), (0.30, 0.55, 0.65), (0.20, 0.95, 0.85)),
            ((0.82, 0.85, 0.88), (0.55, 0.45, 0.75), (0.95, 0.55, 0.85)),
            ((0.40, 0.55, 0.62), (0.25, 0.35, 0.55), (0.65, 0.95, 0.45))],
    "bio": [((0.45, 0.32, 0.20), (0.65, 0.50, 0.32), (0.90, 0.70, 0.20)),
            ((0.30, 0.55, 0.60), (0.55, 0.75, 0.72), (0.95, 0.55, 0.35)),
            ((0.35, 0.55, 0.30), (0.70, 0.80, 0.45), (0.85, 0.35, 0.30)),
            ((0.55, 0.35, 0.55), (0.80, 0.60, 0.70), (0.95, 0.80, 0.35))],
}


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    for block in (bpy.data.meshes, bpy.data.curves, bpy.data.cameras,
                  bpy.data.lights):
        for item in list(block):
            if item.users == 0:
                block.remove(item)


def material(name, rgb, rough=0.8, metallic=0.0, emission=None):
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
    if smooth and hasattr(obj.data, "polygons"):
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
        segments=20, ring_count=14, radius=1.0, location=loc)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(obj, root, mat, smooth=True)


def cone(root, name, loc, r_bottom, r_top, depth, mat, rot=(0, 0, 0), verts=12):
    bpy.ops.mesh.primitive_cone_add(
        vertices=verts, radius1=r_bottom, radius2=r_top, depth=depth,
        location=loc, rotation=rot)
    obj = bpy.context.object
    obj.name = name
    return finish(obj, root, mat)


def cyl(root, name, loc, radius, depth, mat, rot=(0, 0, 0), verts=14):
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=verts, radius=radius, depth=depth, location=loc, rotation=rot)
    obj = bpy.context.object
    obj.name = name
    return finish(obj, root, mat)


def torus(root, name, loc, major, minor, mat, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(
        major_radius=major, minor_radius=minor, major_segments=28,
        minor_segments=10, location=loc, rotation=rot)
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


def wing(root, name, side, span, chord_root, chord_tip, sweep, dihedral,
         mat, root_x=0.14, y0=0.0, z0=0.0, thickness=0.05):
    """Tapered flat wing prism. side=+1 right (+X), -1 left."""
    x0, x1 = side * root_x, side * (root_x + span)
    top = [(x0, y0 - chord_root / 2, z0),
           (x0, y0 + chord_root / 2, z0),
           (x1, y0 + sweep + chord_tip / 2, z0 + dihedral),
           (x1, y0 + sweep - chord_tip / 2, z0 + dihedral)]
    verts = top + [(x, y, z - thickness) for x, y, z in top]
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 4, 7, 3),
             (3, 7, 6, 2), (2, 6, 5, 1), (1, 5, 4, 0)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return finish(obj, root, mat)


def both_wings(root, span, chord_root, chord_tip, sweep, dihedral, mat,
               **kw):
    for side in (-1, 1):
        wing(root, "wing", side, span, chord_root, chord_tip, sweep,
             dihedral, mat, **kw)


def make_root(index, role, rng):
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0, 0, 0))
    root = bpy.context.object
    root.name = f"FLY_{FAMILY}_{index:02d}_{role}"
    root["family"], root["role"] = FAMILY, role
    root["seed"] = SEED + index * 101
    hull_c, trim_c, accent_c = rng.choice(PALETTES[FAMILY])
    tag = f"{FAMILY}_{index:02d}"
    metallic = 0.55 if FAMILY != "bio" else 0.0
    mats = {
        "hull": material(tag + "_hull", hull_c, rough=0.55, metallic=metallic),
        "trim": material(tag + "_trim", trim_c, rough=0.65, metallic=metallic),
        "accent": material(tag + "_accent", accent_c, rough=0.45),
        "dark": material(tag + "_dark", (0.08, 0.09, 0.11), rough=0.5),
        "glow": material(tag + "_glow", accent_c, emission=accent_c),
        "eye": material(tag + "_eye", (0.05, 0.05, 0.06), rough=0.3),
    }
    return root, mats


# ---------------- technological craft ----------------

def build_tech(root, mats, role, rng):
    if role == "gun_drone":
        sphere(root, "body", (0, 0, 0), (0.40, 0.50, 0.24), mats["hull"])
        sphere(root, "sensor", (0, -0.42, -0.14), (0.16, 0.16, 0.16),
               mats["glow"])
        box(root, "gun", (0, -0.55, -0.22), (0.10, 0.45, 0.10), mats["dark"])
        for sx in (-1, 1):
            for sy in (-1, 1):
                hub = (0.78 * sx, 0.58 * sy, 0.16)
                limb(root, "arm", (0.25 * sx, 0.25 * sy, 0.05), hub, 0.06,
                     mats["trim"])
                torus(root, "rotor_ring", hub, 0.34, 0.035, mats["trim"])
                box(root, "rotor_blade", hub, (0.62, 0.07, 0.02), mats["dark"],
                    rot=(0, 0, rng.uniform(0, 3.14)))
                cyl(root, "hub", hub, 0.07, 0.12, mats["accent"])
        return

    # role -> body radius, body length, span, chord, sweep, engines
    spec = {
        "interceptor":     (0.26, 1.7, 0.85, 0.55, 0.45, 1),
        "scout_drone":     (0.24, 1.2, 1.25, 0.34, 0.05, 1),
        "bomber":          (0.40, 1.6, 1.15, 0.95, 0.55, 2),
        "tiltrotor_gunship": (0.36, 1.4, 1.05, 0.38, 0.0, 0),
        "awacs":           (0.34, 1.6, 1.20, 0.45, 0.25, 2),
        "stealth_wing":    (0.20, 0.9, 1.35, 1.05, 0.80, 2),
        "carrier":         (0.44, 1.8, 1.25, 0.60, 0.30, 4),
    }[role]
    r, length, span, chord, sweep, engines = spec
    jitter = rng.uniform(0.94, 1.08)
    span *= jitter

    cyl(root, "fuselage", (0, 0.15, 0), r, length, mats["hull"],
        rot=(math.radians(90), 0, 0))
    cone(root, "nose", (0, 0.15 - length / 2 - 0.32, 0), r, 0.0, 0.65,
         mats["hull"], rot=(math.radians(90), 0, 0))
    if role != "scout_drone":
        sphere(root, "canopy", (0, -0.28, r * 0.85), (0.20, 0.40, 0.17),
               mats["glow"])
    else:
        sphere(root, "sensor", (0, -0.55, -0.22), (0.17, 0.17, 0.17),
               mats["glow"])
        limb(root, "sensor_strut", (0, -0.45, -0.05), (0, -0.55, -0.18),
             0.04, mats["dark"])

    both_wings(root, span, chord, chord * 0.45, sweep, 0.10, mats["trim"],
               root_x=r * 0.7, y0=0.25, z0=-0.02)
    if role == "interceptor":  # canards
        both_wings(root, 0.42, 0.30, 0.16, 0.18, 0.04, mats["accent"],
                   root_x=r * 0.7, y0=-0.55, z0=0.02)
    if role != "stealth_wing":  # tailplane and fin
        both_wings(root, 0.48, 0.34, 0.20, 0.16, 0.05, mats["trim"],
                   root_x=r * 0.6, y0=0.15 + length / 2 - 0.12, z0=0.06)
        box(root, "fin", (0, 0.15 + length / 2 - 0.10, 0.30),
            (0.06, 0.42, 0.52), mats["accent"],
            rot=(math.radians(-18), 0, 0))

    offsets = {1: [0], 2: [-0.62, 0.62],
               4: [-0.95, -0.45, 0.45, 0.95]}.get(engines, [])
    for x in offsets:
        cyl(root, "engine", (x, 0.45, -0.16), 0.15, 0.75, mats["dark"],
            rot=(math.radians(90), 0, 0))
        cyl(root, "exhaust_glow", (x, 0.84, -0.16), 0.11, 0.04, mats["glow"],
            rot=(math.radians(90), 0, 0))

    if role == "bomber":
        for side in (-1, 1):
            cyl(root, "bomb_pod", (0.72 * side, 0.30, -0.28), 0.13, 0.85,
                mats["accent"], rot=(math.radians(90), 0, 0))
    elif role == "tiltrotor_gunship":
        for side in (-1, 1):
            x = (span + 0.14) * side
            cyl(root, "nacelle", (x, 0.20, 0.05), 0.17, 0.85, mats["hull"],
                rot=(math.radians(90), 0, 0))
            torus(root, "prop_ring", (x, -0.28, 0.05), 0.44, 0.035,
                  mats["trim"], rot=(math.radians(90), 0, 0))
            box(root, "prop_blade", (x, -0.28, 0.05), (0.05, 0.03, 0.82),
                mats["dark"])
            box(root, "prop_blade", (x, -0.28, 0.05), (0.82, 0.03, 0.05),
                mats["dark"])
    elif role == "awacs":
        for side in (-1, 1):
            limb(root, "disc_strut", (0.18 * side, 0.25, r),
                 (0.30 * side, 0.25, r + 0.34), 0.04, mats["dark"])
        cyl(root, "radar_disc", (0, 0.25, r + 0.42), 0.58, 0.09,
            mats["accent"])
    elif role == "carrier":
        for side in (-1, 1):
            x = 1.05 * side
            sphere(root, "mini_drone", (x, 0.25, 0.22), (0.16, 0.22, 0.10),
                   mats["accent"])
            torus(root, "mini_rotor", (x, 0.25, 0.36), 0.20, 0.025,
                  mats["dark"])
    elif role == "scout_drone":
        for side in (-1, 1):
            cyl(root, "tail_boom", (0.48 * side, 0.65, 0.02), 0.05, 1.0,
                mats["trim"], rot=(math.radians(90), 0, 0))


# ---------------- UFO / exotic craft ----------------

def rim_lights(root, mats, radius, z, count=8, size=0.06):
    for i in range(count):
        a = 2 * math.pi * i / count
        sphere(root, "rim_light",
               (radius * math.cos(a), radius * math.sin(a), z),
               (size, size, size), mats["glow"])


def build_ufo(root, mats, role, rng):
    if role == "saucer":
        sphere(root, "disc", (0, 0, 0), (1.05, 1.05, 0.30), mats["hull"])
        sphere(root, "dome", (0, 0, 0.24), (0.46, 0.46, 0.36), mats["glow"])
        torus(root, "rim", (0, 0, -0.05), 1.02, 0.07, mats["trim"])
        rim_lights(root, mats, 0.98, -0.16)
    elif role == "ring_ship":
        torus(root, "ring", (0, 0, 0), 0.85, 0.19, mats["hull"])
        sphere(root, "core", (0, 0, 0), (0.40, 0.40, 0.40), mats["glow"])
        for i in range(4):
            a = math.pi / 2 * i + 0.4
            limb(root, "spoke", (0, 0, 0),
                 (0.85 * math.cos(a), 0.85 * math.sin(a), 0), 0.06,
                 mats["trim"])
        rim_lights(root, mats, 0.85, 0.20, count=6)
    elif role == "crescent":
        sphere(root, "pod", (0, 0.15, 0), (0.34, 0.55, 0.26), mats["hull"])
        sphere(root, "canopy", (0, -0.05, 0.20), (0.20, 0.30, 0.16),
               mats["glow"])
        for side in (-1, 1):  # forward-swept crescent arms
            wing(root, "crescent_arm", side, 1.05, 0.55, 0.14, -0.85, 0.16,
                 mats["trim"], root_x=0.20, y0=0.30, thickness=0.09)
            sphere(root, "tip_glow", (1.28 * side, -0.55, 0.16),
                   (0.09, 0.09, 0.09), mats["glow"])
    elif role == "wedge":
        both_wings(root, 1.15, 1.45, 0.30, 0.85, 0.05, mats["hull"],
                   root_x=0.05, y0=0.05, thickness=0.14)
        sphere(root, "canopy", (0, -0.35, 0.14), (0.22, 0.42, 0.15),
               mats["glow"])
        rim_lights(root, mats, 0.55, -0.10, count=5)
    elif role == "orb_pods":
        sphere(root, "orb", (0, 0, 0), (0.58, 0.58, 0.58), mats["hull"])
        sphere(root, "eye", (0, -0.50, 0.08), (0.20, 0.14, 0.20),
               mats["glow"])
        torus(root, "orbit_ring", (0, 0, 0), 0.95, 0.035, mats["trim"],
              rot=(math.radians(24), 0, math.radians(12)))
        for i in range(4):
            a = math.pi / 2 * i + 0.5
            sphere(root, "pod",
                   (0.95 * math.cos(a), 0.95 * math.sin(a),
                    0.38 * math.sin(a + 0.5)),
                   (0.19, 0.19, 0.19), mats["accent"])
    elif role == "jelly_ship":
        sphere(root, "bell", (0, 0, 0.28), (0.78, 0.78, 0.55), mats["hull"])
        sphere(root, "core", (0, 0, 0.05), (0.34, 0.34, 0.30), mats["glow"])
        for i in range(7):
            a = 2 * math.pi * i / 7
            x, y = 0.55 * math.cos(a), 0.55 * math.sin(a)
            mid = (x * 1.15, y * 1.15 + 0.25, -0.45)
            end = (x * 0.9, y * 0.9 + 0.65, -0.95)
            limb(root, "tendril", (x, y, -0.05), mid, 0.05, mats["trim"])
            limb(root, "tendril", mid, end, 0.035, mats["accent"])
            sphere(root, "tendril_tip", end, (0.06, 0.06, 0.06), mats["glow"])
    elif role == "crystal_ship":
        cone(root, "crystal_top", (0, 0, 0.42), 0.34, 0.0, 0.95, mats["glow"],
             verts=6)
        cone(root, "crystal_bottom", (0, 0, -0.42), 0.0, 0.34, 0.95,
             mats["trim"], verts=6)
        for i in range(5):
            a = 2 * math.pi * i / 5
            x, y = 0.62 * math.cos(a), 0.62 * math.sin(a)
            cone(root, "shard", (x, y, 0.10), 0.13, 0.0, 0.62, mats["accent"],
                 rot=(math.radians(28) * math.sin(a),
                      -math.radians(28) * math.cos(a), 0), verts=6)
        torus(root, "halo", (0, 0, 0), 0.62, 0.03, mats["dark"])
    elif role == "mothership":
        sphere(root, "disc_low", (0, 0, -0.28), (1.20, 1.20, 0.26),
               mats["trim"])
        sphere(root, "disc_mid", (0, 0, 0.02), (0.92, 0.92, 0.24),
               mats["hull"])
        sphere(root, "disc_top", (0, 0, 0.30), (0.58, 0.58, 0.20),
               mats["hull"])
        cone(root, "spire", (0, 0, 0.72), 0.16, 0.0, 0.65, mats["accent"],
             verts=8)
        sphere(root, "spire_tip", (0, 0, 1.08), (0.08, 0.08, 0.08),
               mats["glow"])
        rim_lights(root, mats, 1.12, -0.40, count=10)


# ---------------- biological flying fauna ----------------

def feather_fingers(root, mats, y_base=0.42, z_base=0.16):
    for side in (-1, 1):
        for i in range(4):
            box(root, "primary_feather",
                (side * (0.82 + i * 0.17), y_base + i * 0.06,
                 z_base + i * 0.03),
                (0.46, 0.11, 0.03), mats["trim"],
                rot=(0, 0, side * (0.22 + i * 0.13)))


def build_bio(root, mats, role, rng):
    if role == "sky_manta":
        sphere(root, "body", (0, 0, 0), (0.55, 0.80, 0.20), mats["hull"])
        both_wings(root, 1.05, 1.05, 0.22, 0.35, 0.38, mats["trim"],
                   root_x=0.30, y0=0.05, thickness=0.07)
        for side in (-1, 1):
            sphere(root, "eye", (0.24 * side, -0.62, 0.14),
                   (0.07, 0.07, 0.07), mats["eye"])
            cone(root, "cephalic_fin", (0.34 * side, -0.78, 0.02),
                 0.10, 0.0, 0.42, mats["accent"],
                 rot=(math.radians(90), 0, 0), verts=8)
        limb(root, "tail", (0, 0.75, 0), (0.10, 1.55, -0.12), 0.035,
             mats["trim"])
        limb(root, "tail", (0.10, 1.55, -0.12), (0.28, 2.15, -0.05), 0.02,
             mats["trim"])
        return
    if role == "balloon_jelly":
        sphere(root, "bell", (0, 0, 0.35), (0.72, 0.72, 0.62), mats["hull"])
        sphere(root, "core", (0, 0, 0.02), (0.30, 0.30, 0.28), mats["glow"])
        for side in (-1, 1):
            sphere(root, "eye", (0.28 * side, -0.58, 0.42),
                   (0.08, 0.08, 0.08), mats["eye"])
        for i in range(8):
            a = 2 * math.pi * i / 8
            x, y = 0.50 * math.cos(a), 0.50 * math.sin(a)
            mid = (x * 1.2, y * 1.2 + 0.18, -0.42)
            end = (x * 0.85, y * 0.85 + 0.42, -0.92)
            limb(root, "tentacle", (x, y, -0.08), mid, 0.045, mats["trim"])
            limb(root, "tentacle", mid, end, 0.03, mats["accent"])
        return
    if role == "feathered_serpent":
        for i in range(9):
            t = i / 8
            y = -0.85 + t * 1.9
            x = 0.34 * math.sin(t * 5.2)
            r = 0.24 * (1 - t * 0.55)
            sphere(root, "segment", (x, y, 0.10 * math.sin(t * 5.2)),
                   (r, r * 1.25, r), mats["hull"] if i % 2 else mats["trim"])
        sphere(root, "head", (0, -1.05, 0.05), (0.26, 0.34, 0.24),
               mats["hull"])
        cone(root, "snout", (0, -1.38, 0.0), 0.14, 0.0, 0.36, mats["accent"],
             rot=(math.radians(90), 0, 0), verts=8)
        for side in (-1, 1):
            sphere(root, "eye", (0.15 * side, -1.18, 0.16),
                   (0.06, 0.06, 0.06), mats["eye"])
            cone(root, "crest", (0.14 * side, -0.88, 0.34), 0.07, 0.0, 0.42,
                 mats["accent"], rot=(math.radians(-30), 0, 0), verts=6)
        both_wings(root, 0.85, 0.55, 0.18, 0.35, 0.30, mats["accent"],
                   root_x=0.18, y0=-0.45, z0=0.12, thickness=0.04)
        feather_fingers(root, mats, y_base=-0.05, z_base=0.34)
        return

    # shared body plan: raptor, dragonfly, wyvern, beetle, moth
    body_r = 0.34 if role == "armored_beetle" else 0.28
    sphere(root, "body", (0, 0.05, 0), (body_r, 0.72, body_r * 0.95),
           mats["hull"])
    sphere(root, "head", (0, -0.72, 0.10), (0.24, 0.28, 0.24), mats["hull"])
    for side in (-1, 1):
        eye_r = 0.13 if role == "dragonfly" else 0.065
        sphere(root, "eye", (0.16 * side, -0.88, 0.18),
               (eye_r, eye_r, eye_r), mats["eye"] if role != "dragonfly"
               else mats["glow"])

    if role == "raptor":
        cone(root, "beak", (0, -1.05, 0.04), 0.13, 0.0, 0.42, mats["accent"],
             rot=(math.radians(102), 0, 0), verts=8)
        both_wings(root, 1.10, 0.72, 0.34, 0.28, 0.22, mats["trim"],
                   root_x=0.20, y0=-0.05, z0=0.12, thickness=0.05)
        feather_fingers(root, mats)
        for i in range(-2, 3):
            box(root, "tail_feather", (i * 0.13, 0.95, 0.02),
                (0.13, 0.58, 0.03), mats["trim"], rot=(0, 0, i * 0.16))
        for side in (-1, 1):
            limb(root, "leg", (0.14 * side, 0.35, -0.22),
                 (0.18 * side, 0.62, -0.34), 0.055, mats["accent"])
    elif role == "dragonfly":
        for i in range(6):  # segmented abdomen trailing back
            r = 0.15 * (1 - i * 0.11)
            sphere(root, "abdomen", (0, 0.72 + i * 0.30, -0.02 * i),
                   (r, r * 1.3, r), mats["accent"] if i % 2 else mats["hull"])
        for y0, span in ((-0.38, 1.25), (0.02, 1.10)):
            both_wings(root, span, 0.26, 0.10, 0.22, 0.16, mats["glow"],
                       root_x=0.14, y0=y0, z0=0.20, thickness=0.02)
    elif role == "wyvern":
        cone(root, "snout", (0, -1.02, 0.04), 0.15, 0.0, 0.48, mats["hull"],
             rot=(math.radians(90), 0, 0), verts=8)
        for side in (-1, 1):
            cone(root, "horn", (0.16 * side, -0.62, 0.36), 0.06, 0.0, 0.40,
                 mats["trim"], rot=(math.radians(-42), 0, 0), verts=6)
            wing(root, "membrane", side, 1.20, 0.95, 0.16, 0.62, 0.30,
                 mats["trim"], root_x=0.20, y0=0.0, z0=0.14, thickness=0.03)
            limb(root, "wing_finger", (0.20 * side, -0.42, 0.16),
                 (1.42 * side, 0.55, 0.44), 0.04, mats["hull"])
            limb(root, "leg", (0.16 * side, 0.42, -0.20),
                 (0.26 * side, 0.72, -0.36), 0.06, mats["hull"])
        limb(root, "tail", (0, 0.72, 0), (0.08, 1.65, 0.10), 0.07,
             mats["hull"])
        cone(root, "tail_spade", (0.10, 1.82, 0.12), 0.16, 0.0, 0.38,
             mats["accent"], rot=(math.radians(-90), 0, 0), verts=4)
    elif role == "armored_beetle":
        sphere(root, "shell", (0, 0.22, 0.16), (0.42, 0.62, 0.30),
               mats["trim"])
        box(root, "shell_split", (0, 0.22, 0.44), (0.05, 1.05, 0.06),
            mats["dark"])
        cone(root, "horn", (0, -1.12, 0.22), 0.09, 0.0, 0.62, mats["dark"],
             rot=(math.radians(72), 0, 0), verts=8)
        both_wings(root, 1.05, 0.55, 0.20, 0.55, 0.34, mats["glow"],
                   root_x=0.28, y0=0.05, z0=0.30, thickness=0.02)
        for side in (-1, 1):
            for i in range(3):
                y = -0.35 + i * 0.38
                limb(root, "leg", (0.30 * side, y, -0.18),
                     (0.58 * side, y + 0.22, -0.42), 0.045, mats["dark"])
    elif role == "giant_moth":
        cyl(root, "fuzzy_body", (0, 0.05, 0), 0.24, 1.15, mats["trim"],
            rot=(math.radians(90), 0, 0))
        both_wings(root, 1.05, 0.95, 0.55, 0.30, 0.18, mats["accent"],
                   root_x=0.16, y0=-0.05, z0=0.14, thickness=0.03)
        both_wings(root, 0.80, 0.70, 0.42, 0.45, 0.08, mats["trim"],
                   root_x=0.16, y0=0.42, z0=0.08, thickness=0.03)
        for side in (-1, 1):
            sphere(root, "wing_spot", (0.78 * side, 0.05, 0.34),
                   (0.17, 0.17, 0.04), mats["glow"])
            limb(root, "antenna", (0.10 * side, -0.88, 0.26),
                 (0.38 * side, -1.28, 0.48), 0.025, mats["dark"])
            sphere(root, "antenna_tip", (0.40 * side, -1.30, 0.50),
                   (0.06, 0.06, 0.06), mats["accent"])


BUILDERS = {"tech": build_tech, "ufo": build_ufo, "bio": build_bio}


def build_flyer(index):
    rng = random.Random(SEED + index * 101 + sum(map(ord, FAMILY)))
    role = ROLES[FAMILY][index % len(ROLES[FAMILY])]
    root, mats = make_root(index, role, rng)
    BUILDERS[FAMILY](root, mats, role, rng)
    col, row = index % 4, index // 4
    root.location = ((col - 1.5) * 3.1, row * 3.1, 0)
    root.rotation_euler = (0, 0, rng.uniform(-0.06, 0.06))
    return root


def main():
    if FAMILY not in ROLES:
        raise SystemExit(f"family must be one of {list(ROLES)}")
    clear_scene()
    roots = [build_flyer(i) for i in range(COUNT)]

    bpy.ops.object.light_add(type="SUN", location=(6, -7, 11))
    bpy.context.object.data.energy = 4.0
    bpy.context.object.rotation_euler = (math.radians(50), 0,
                                         math.radians(35))
    bpy.ops.object.camera_add(location=(9.5, -12.5, 8.5))
    cam = bpy.context.object
    direction = Vector((0, 1.4, 0)) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 13.5
    bpy.context.scene.camera = cam

    scene = bpy.context.scene
    try:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    except TypeError:
        scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1280
    scene.render.film_transparent = True  # alpha sheet, keying not needed
    scene.render.filepath = os.path.join(OUT, f"flyer_{FAMILY}_sheet.png")
    bpy.ops.render.render(write_still=True)

    for root in roots:  # one GLB per flyer, exported at origin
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
        filepath=os.path.join(OUT, f"flyer_{FAMILY}.blend"))
    print(f"flyer_forge: {COUNT} {FAMILY} flyers, seed {SEED} -> {OUT}")


if __name__ == "__main__":
    main()
