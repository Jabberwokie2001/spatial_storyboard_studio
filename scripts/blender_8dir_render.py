import math, os, pathlib, sys
import bpy
from mathutils import Vector

glb_path, out_dir, prefix = sys.argv[-3], pathlib.Path(sys.argv[-2]), sys.argv[-1]
out_dir.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb_path)
meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
ctr = (lo + hi) * 0.5
rad = max(0.25, (hi - lo).length * 0.5)
for o in meshes:
    o.location -= ctr
# some Blender versions import bare vertex colours with no material, which renders plain white
for o in meshes:
    if not o.data.materials and o.data.color_attributes:
        m = bpy.data.materials.new('vcol')
        m.use_nodes = True
        nt = m.node_tree
        a = nt.nodes.new('ShaderNodeVertexColor')
        a.layer_name = o.data.color_attributes[0].name
        bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
        nt.links.new(a.outputs['Color'], bsdf.inputs['Base Color'])
        o.data.materials.append(m)
sc = bpy.context.scene
sc.render.engine = 'BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items.keys() else 'BLENDER_EEVEE'
_ssz = max(128, min(1024, int(os.environ.get('SPRITE_SIZE') or 320)))
sc.render.resolution_x = _ssz
sc.render.resolution_y = _ssz
sc.render.film_transparent = True
w = bpy.data.worlds.new('W')
w.use_nodes = True
bg = w.node_tree.nodes.get('Background')
if bg:
    bg.inputs[0].default_value = (0.04, 0.06, 0.10, 1.0)
    bg.inputs[1].default_value = 0.8
sc.world = w
for nm, loc, en in (('Key', (2.6, -2.6, 2.8), 4.0), ('Fill', (-2.4, 2.0, 1.4), 2.2), ('Rim', (0.0, 3.0, 2.2), 2.5)):
    ld = bpy.data.lights.new(nm, type='SUN')
    ld.energy = en
    lo_obj = bpy.data.objects.new(nm, ld)
    lo_obj.location = Vector(loc) * rad
    lo_obj.rotation_euler = (Vector((0, 0, 0)) - lo_obj.location).to_track_quat('-Z', 'Y').to_euler()
    sc.collection.objects.link(lo_obj)
cd = bpy.data.cameras.new('Cam')
cd.type = 'ORTHO'
cd.ortho_scale = (hi - lo).length * 0.55 / 0.45
cam = bpy.data.objects.new('Cam', cd)
sc.collection.objects.link(cam)
sc.camera = cam
# paint templates are unlit so bake-8dir gets pure colour, not baked-in light. SPRITE_LIT=1 keeps the old lit look.
if not os.environ.get('SPRITE_LIT'):
    sc.view_settings.view_transform = 'Standard'
    for m in bpy.data.materials:
        nt = m.node_tree
        bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None) if nt else None
        out = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'), None) if nt else None
        if bsdf and out:
            src = bsdf.inputs['Base Color']
            em = nt.nodes.new('ShaderNodeEmission')
            if src.is_linked:
                nt.links.new(src.links[0].from_socket, em.inputs['Color'])
            else:
                em.inputs['Color'].default_value = src.default_value
            nt.links.new(em.outputs[0], out.inputs['Surface'])
dist = rad * 2.9
for i in range(8):
    ang = math.radians(i * 45.0)
    cam.location = Vector((math.sin(ang) * dist, -math.cos(ang) * dist, rad * 0.72))
    cam.rotation_euler = (Vector((0, 0, 0)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = str(out_dir / f'{prefix}_v{i}.png')
    bpy.ops.render.render(write_still=True)
