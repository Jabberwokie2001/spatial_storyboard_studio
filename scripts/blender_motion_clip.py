import math, sys
import bpy

def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    if len(argv) < 2:
        raise SystemExit('usage: blender --background --python blender_motion_clip.py -- <in.glb> <out.glb> [hover|bank|spin] [frames] [part_match]')
    src_glb, dst_glb = argv[0], argv[1]
    clip = (argv[2] if len(argv) > 2 else 'hover').strip().lower()
    valid_clips = ('hover', 'bank', 'spin')
    if clip not in valid_clips:
        raise SystemExit(f'unknown clip {clip!r}; expected one of {valid_clips}')
    frames = max(12, int(argv[3])) if len(argv) > 3 else 48
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=src_glb)
    part_match = (argv[4] if len(argv) > 4 else '').strip().lower()
    matched = [o for o in bpy.context.scene.objects if part_match and part_match in o.name.lower()]
    roots = matched if matched else [o for o in bpy.context.scene.objects if o.parent is None]
    rig = bpy.data.objects.new('MotionRig', None)
    bpy.context.scene.collection.objects.link(rig)
    for o in roots:
        o.parent = rig
    sc = bpy.context.scene
    sc.render.fps = 24
    sc.frame_start = 1
    sc.frame_end = frames + 1
    rig.rotation_mode = 'XYZ'
    zs = [v.co.z for o in roots if o.type == 'MESH' for v in o.data.vertices]
    hover_amp = max(0.02, (max(zs) - min(zs)) * 0.08) if len(zs) >= 2 else 0.1
    for step in range(frames + 1):
        fr = 1 + step
        ph = (2.0 * math.pi * step) / float(frames)
        rig.location = (0.0, 0.0, hover_amp * math.sin(ph) if clip == 'hover' else 0.0)
        rig.rotation_euler = (0.0, 0.28 * math.sin(ph) if clip == 'bank' else 0.0, ph if clip == 'spin' else 0.0)
        rig.keyframe_insert(data_path='location', frame=fr)
        rig.keyframe_insert(data_path='rotation_euler', frame=fr)
    if rig.animation_data and rig.animation_data.action:
        rig.animation_data.action.name = clip
    bpy.ops.export_scene.gltf(filepath=dst_glb, export_format='GLB', export_animations=True)

if __name__ == '__main__':
    main()
