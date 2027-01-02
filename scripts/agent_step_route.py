def handle_agent_step(self, body, ns):
    for _k, _v in ns.items():
        if _k not in globals() and not _k.startswith('__'):
            globals()[_k] = _v
        nd = body.get('node', {})
        md = _pick_installed_ollama_model(body.get('model') or os.environ.get('STUDIO_MODEL', ''))
        linked = str(body.get('linked', ''))[:1200]
        world = f' | Linked rules/story to respect: {linked}' if linked else ''
        title_s = str(nd.get('t', '')).strip()
        notes_s = str(nd.get('txt', '')).strip()
        blob = (title_s + ' ' + notes_s).lower()
        sid = 'step_' + __import__('uuid').uuid4().hex[:12]
        img_rel, extra = '', ''
        _explicit_tool = str(body.get('tool', '') or '').strip().lower() not in ('', 'auto')
        if _explicit_tool or any(k in blob for k in ('3d', 'mesh', 'triangle', 'fidelity', 'glb', 'model', 'hull')):
            import sys as _sys
            _sdir = str(APP_ROOT / 'scripts')
            if _sdir not in _sys.path:
                _sys.path.insert(0, _sdir)
            import re as _re
            from iterative_mesh_step import build_iterative_step
            _pm = _re.search(r'(assets/models/[A-Za-z0-9_.-]+\.glb)', notes_s)
            _nmt = _re.search(r'\b(?:max_tris|tris)\s*=\s*(\d+)', notes_s, _re.I)
            _mt = max(1500, min(40000, int(body.get('max_tris') or (_nmt.group(1) if _nmt else 12000))))
            _req_tool = str(body.get('tool', '') or '').strip().lower()
            _stg = _req_tool if _req_tool in ('cleanup', 'attachments', 'zones', 'auto') else (('cleanup' if any(w in blob for w in ('clean', 'island', 'float', 'weld', 'bridge', 'lint', 'solid')) else ('zones' if any(w in blob for w in ('crevice', 'paint', 'zone', 'color', 'contrast', 'ao', 'shade')) else ('attachments' if any(w in blob for w in ('top', 'detail', 'fin', 'attach', 'socket', 'greeble', 'marker')) else 'auto'))))
            _raw_img = str(nd.get('img', '') or '')
            _img_arg = '' if _raw_img.startswith('data:') else _raw_img
            if _req_tool == 'best-ball':
                from best_ball_drafts import run_best_ball as _rbb
                _bb_glb = str(body.get('glb') or (_pm.group(1) if _pm else ''))
                _bb_img = str(body.get('img') or _img_arg or '')
                _bb_rep = _rbb(_bb_glb, img_rel=_bb_img, max_tris=int(body.get('max_tris', 10000) or 10000), amber=('amber' in blob), project=str(body.get('project', '')))
                return self._json(200, {'ok': True, 'tool': 'best-ball', 'best_ball': _bb_rep})
            _adv = ''
            if _req_tool == 'trellis' and '[prep]' not in blob and 'prep_' not in str(_img_arg):
                _adv = ' [advisory: run Prep first for an 8% white border]'
            if _req_tool == 'trellis':
                import subprocess as _sp_tr
                from iterative_mesh_step import _render_iso_preview as _rip_tr
                from seed_brief import load_colored as _lc_tr
                _src_img = resolve_out_file(OUT, _img_arg) if _img_arg else None
                if not _src_img:
                    return self._json(422, {'ok': False, 'error': 'trellis_requires_image'})
                import numpy as _np_tr
                from PIL import Image as _PIL_tr
                _im_tr = _PIL_tr.open(_src_img).convert('RGBA')
                _arr_tr = _np_tr.asarray(_im_tr, dtype=_np_tr.float32)
                _c_tr = _np_tr.concatenate([_arr_tr[0, :, :3], _arr_tr[-1, :, :3], _arr_tr[:, 0, :3], _arr_tr[:, -1, :3]], axis=0)
                _bg_tr = _np_tr.median(_c_tr, axis=0)
                from scipy import ndimage as _nd_tr
                _d_tr = _np_tr.linalg.norm(_arr_tr[:, :, :3] - _bg_tr, axis=2)
                _fg_tr = (_arr_tr[:, :, 3] >= 16) & (_d_tr >= 26.0)
                _lbl_tr, _n_tr = _nd_tr.label(_fg_tr)
                if _n_tr > 1:
                    _sz_tr = _nd_tr.sum(_fg_tr, _lbl_tr, range(1, _n_tr + 1))
                    _keep_tr = _np_tr.isin(_lbl_tr, [i + 1 for i, s in enumerate(_sz_tr) if s >= max(_sz_tr) * 0.015])
                    _fg_tr = _fg_tr & _keep_tr
                _a_tr = _np_tr.where(_fg_tr, _arr_tr[:, :, 3], 0.0) / 255.0
                _comp_tr = _np_tr.clip(_arr_tr[:, :, :3] * _a_tr[:, :, None] + 255.0 * (1.0 - _a_tr[:, :, None]), 0, 255).astype(_np_tr.uint8)
                _prep_tr = OUT / 'circle3_scratch' / f'{sid}_trellis_in.png'
                _prep_tr.parent.mkdir(parents=True, exist_ok=True)
                _PIL_tr.fromarray(_comp_tr, mode='RGB').save(_prep_tr)
                _src_img = _prep_tr
                _glb_rel = f'assets/models/{sid}_trellis.glb'
                _glb_abs = OUT / _glb_rel
                _glb_abs.parent.mkdir(parents=True, exist_ok=True)
                _tseed = int(body.get('seed', 1) or 1)
                _tr_env = dict(os.environ, HF_HUB_OFFLINE='1')
                _tr_res = _run_trellis_warm(os.environ.get('TRELLIS_PYTHON', r'C:\tools\trellis_venv\Scripts\python.exe'), _src_img, _glb_abs, _tseed, _mt, _tr_env)
                if _tr_res.returncode != 0 or not _glb_abs.is_file() or _glb_abs.stat().st_size == 0:
                    return self._json(500, {'ok': False, 'error': 'trellis_failed', 'detail': (_tr_res.stderr or _tr_res.stdout)[-240:]})
                import iterative_mesh_step as _ims_tr, trimesh as _tm_tr
                _np_tr = _ims_tr._parse_note_palette(notes_s)
                if _np_tr is not None and 'zones' in blob:
                    _m_tr = _tm_tr.load(_glb_abs, force='mesh')
                    _ims_tr._apply_surface_zones(_m_tr, amber=('amber' in blob), seed_palette=_np_tr).export(_glb_abs)
                _tmesh = _lc_tr(_glb_abs)
                _write_glb_sidecar(_glb_abs, {'tool': 'trellis', 'seed': _tseed, 'source_img': _img_arg, 'max_tris': _mt, 'triangles': int(len(_tmesh.faces))})
                _iso_rel = f'storyboard_exports/{sid}_trellis_iso.png'
                _rip_tr(_tmesh, OUT / _iso_rel, amber=('amber' in blob))
                _nxt = {'id': sid, 'x': int(nd.get('x', 100)) + 310, 'y': int(nd.get('y', 100)), 't': (title_s or 'Trellis') + ' [trellis]', 'img': _iso_rel, 'txt': f'[GLB {len(_tmesh.faces)} tris trellis=True -> {_glb_rel}]', 'st': ''}
                return self._json(200, {'ok': True, 'next_node': _nxt})
            if _req_tool in ('', 'auto', 'cleanup', 'attachments', 'stencil-lock') and re.search(r'assets/(?!models/)[A-Za-z0-9_./-]+\.glb', str(body.get('notes') or '')):
                return self._json(400, {'error': 'Scenery GLB outside assets/models/ refuses vehicle-shaped Agent Step; use sprite-8dir.'})
            if _req_tool in ('blender-freeform', 'stencil-lock'):
                import re as _re_ff, subprocess as _sp, tempfile as _tf
                from iterative_mesh_step import _find_blender, _render_iso_preview
                _bl = _find_blender() or 'blender'
                _glb_rel = f'assets/models/{sid}.glb'
                _glb_abs = OUT / _glb_rel
                _glb_abs.parent.mkdir(parents=True, exist_ok=True)
                from llm_vocab import resolve_theme as _rt_vocab
                _ov = body.get('overrides') if isinstance(body.get('overrides'), dict) else None
                _tv = _rt_vocab(title_s + ' ' + notes_s, overrides=_ov)
                _seed_glb_abs = None
                if _req_tool == 'stencil-lock' and _pm:
                    _cand = (OUT / _pm.group(1)).resolve()
                    if _cand.is_relative_to(OUT.resolve()) and _cand.is_file():
                        _seed_glb_abs = _cand
                elif _req_tool == 'blender-freeform' and _img_arg:
                    try:
                        from iterative_mesh_step import build_iterative_step as _bis_seed
                        _sr = _bis_seed(f'{sid}_seed', img_rel=_img_arg, stage='auto')
                        if _sr.get('glb') and (OUT / _sr['glb']).is_file():
                            _seed_glb_abs = (OUT / _sr['glb']).resolve()
                    except Exception as _se:
                        _seed_glb_abs = None
                        _seed_err = f'seed_mesh_err: {type(_se).__name__}: {str(_se)[:60]}'
                _brief, _brief_note = '', locals().get('_seed_err', 'seed: none (text only)')
                _seed_img = (OUT / _img_arg.split('?', 1)[0]).resolve() if _img_arg else None
                if _req_tool == 'blender-freeform' and _seed_img and _seed_img.is_relative_to(OUT.resolve()) and _seed_img.is_file():
                    import seed_brief as _sb
                    _brief = f'Match these image colors (RGB 0..1): {_sb.palette(_seed_img)}. '
                    if _seed_glb_abs:
                        _brief += f'Seed bounds xyz: {[round(float(v), 2) for v in _sb.load_colored(_seed_glb_abs).extents]}. '
                    _vm = str(body.get('vision_model') or os.environ.get('STUDIO_VISION_MODEL', 'qwen3.5:4b'))
                    try:
                        _seen = json.loads(ask_ollama(_vm, _sb.vision_prompt(title_s, notes_s), images=[_sb.png_b64(_seed_img)]))
                        _brief += 'Build every part in this reading of the image, including hidden sides: ' + json.dumps(_seen)[:2400] + ' '
                        _brief_note = f"seen by {_vm}: {_seen.get('object', '?')} / {', '.join(str(x.get('name', '?')) for x in _seen.get('parts', []))}"
                    except Exception as _ve:
                        _brief_note = f'vision failed ({_vm}): {str(_ve)[:80]}; colors + bounds only'
                _theme = f"Archetype={_tv['archetype']} {_tv['spec']} Theme={_tv['color_theme']} {_tv['palette']} Shape={_tv['shape_theme']} {_tv['shape']}. "
                if _brief and not _ov:
                    _theme = ''
                _base_pr = (
                    'Write ONLY Python for headless Blender 4.x (bpy, bmesh, math). '
                    'Clear the scene and design an original, multi-part 3D model with cohesive RGB Principled BSDF materials (hull, dark trim, glass, emissive glow â€” use numeric (r,g,b) tuples 0..1, never color name strings). '
                    'Build connected parts using primitive add ops or bmesh, bevel key edges, join mesh objects, and export GLB to OUT_GLB (predefined string path). '
                    'Subject: '
                    + (f'SEED BASE: import base GLB {str(_seed_glb_abs)} via bpy.ops.import_scene.gltf(filepath=...), keep its outer silhouette bounds, and refine parts + materials. ' if _seed_glb_abs else '')
                    + _brief + _theme
                    + title_s + ' | ' + notes_s + world
                    + f'. Target 400..{_mt} triangles.'
                )
                _code, _last_err, _ok = '', '', False
                for _try in range(2):
                    _ask = _base_pr if _try == 0 else (_base_pr + ' Previous script failed with stderr: ' + _last_err[-320:] + '. Fix it and output ONLY Python code.')
                    _raw = ask_ollama(md, _ask)
                    _m = _re_ff.search(r'```(?:python|py)?\s*(.*?)```', _raw, _re_ff.S | _re_ff.I)
                    _code = (_m.group(1) if _m else _raw).strip()
                    _code = normalize_blender4_script(_code)
                    _ast_err = _validate_freeform_ast(_code)
                    if _ast_err:
                        _last_err = f'sandbox_rejected:{_ast_err}'
                        continue
                    with _tf.TemporaryDirectory() as _td:
                        _sp_py = pathlib.Path(_td) / f'{sid}.py'
                        _sp_py.write_text('OUT_GLB = ' + repr(str(_glb_abs)) + '\n' + _code, encoding='utf-8')
                        _pr = _sp.run([_bl, '--background', '--factory-startup', '--python', str(_sp_py), '--', str(_glb_abs)], capture_output=True, text=True, timeout=90, cwd=_td)
                    if _pr.returncode == 0 and _glb_abs.is_file() and _glb_abs.stat().st_size > 0:
                        import trimesh as _tm_chk
                        _ld_chk = _tm_chk.load(_glb_abs, force='mesh')
                        _m_chk = _ld_chk if isinstance(_ld_chk, _tm_chk.Trimesh) else _tm_chk.util.concatenate(_ld_chk.dump())
                        _parts = len(_m_chk.split(only_watertight=False))
                        _ext = _m_chk.extents
                        import numpy as _np_chk
                        _nrm_ok = bool(_np_chk.all(_np_chk.isfinite(_m_chk.face_normals)))
                        _deg_n = int(_np_chk.sum(_np_chk.asarray(_m_chk.area_faces, dtype=_np_chk.float64) <= 1e-12))
                        _dup_n = int(len(_m_chk.faces) - len(_np_chk.unique(_np_chk.sort(_np_chk.asarray(_m_chk.faces), axis=1), axis=0)))
                        if len(_m_chk.faces) > 0 and _nrm_ok and _deg_n <= max(4, int(len(_m_chk.faces) * 0.02)) and float(_ext.min()) > 1e-4:
                            _write_glb_sidecar(_glb_abs, {'tool': _req_tool, 'model': md, 'overrides': _ov, 'triangles': int(len(_m_chk.faces)), 'parts': int(_parts)})
                            _ok = True
                            break
                        _last_err = f'weak_structure:tris={len(_m_chk.faces)},parts={_parts},span_ratio={float(_ext[0])/max(float(_ext[2]),1e-4):.2f} (need >=400 tris, >=4 distinct parts, wingspan >= 1.4x height)'
                    else:
                        _last_err = (_pr.stderr or _pr.stdout or f'rc={_pr.returncode}')[-500:]
                if not _ok:
                    _ib = OUT / 'inbox' / 'failed'
                    _ib.mkdir(parents=True, exist_ok=True)
                    _pkt = {'sid': sid, 'project': str(body.get('project', '')), 'tool': _req_tool, 'title': title_s, 'notes': notes_s, 'max_tris': _mt, 'error': _last_err, 'script': _code}
                    (_ib / f'{sid}.json').write_text(json.dumps(_pkt, indent=2) + '\n', encoding='utf-8')
                    return self._json(422, {'ok': False, 'error': 'freeform_failed_logged_to_inbox', 'inbox': f'inbox/failed/{sid}.json', 'detail': _last_err[-180:]})
                import trimesh as _tm
                from seed_brief import load_colored as _lc
                _mesh = _lc(_glb_abs)
                _img_rel = f'storyboard_exports/{sid}_iso.png'
                _render_iso_preview(_mesh, OUT / _img_rel, amber=('amber' in blob))
                _nxt = {'id': sid, 'x': int(nd.get('x', 100)) + 310, 'y': int(nd.get('y', 100)), 't': (title_s or 'Freeform') + ' [freeform]', 'img': _img_rel, 'txt': f'[GLB {len(_mesh.faces)} tris blender=True -> {_glb_rel}]\n{_brief_note}', 'st': ''}
                return self._json(200, {'ok': True, 'next_node': _nxt})
            if _req_tool == 'zones':
                _gm_z = _re_card.search(r'([A-Za-z0-9_./-]+\.glb)', notes_s + ' ' + str(body.get('linked', '')))
                _g_z = resolve_out_file(OUT, _pm.group(1) if _pm else (_gm_z.group(1) if _gm_z else ''))
                if _g_z:
                    import numpy as _npz, trimesh as _tmz
                    _pal = {'purple': (148, 72, 224), 'violet': (138, 82, 232), 'yellow': (236, 206, 56), 'gold': (218, 174, 54), 'amber': (217, 138, 43), 'green': (58, 186, 108), 'teal': (46, 138, 142), 'blue': (64, 132, 224), 'cyan': (56, 189, 248), 'red': (214, 68, 68), 'orange': (228, 122, 46), 'slate': (62, 74, 88), 'grey': (112, 124, 138), 'gray': (112, 124, 138), 'black': (28, 34, 42)}
                    _picked = [_pal[w] for w in _re_card.findall(r'[a-z]+', blob) if w in _pal]
                    _uniq = list(dict.fromkeys(_picked)) or ([(64, 132, 224), (217, 138, 43), (46, 138, 142)])
                    _mz = _tmz.load(str(_g_z), force='mesh')
                    _vz = _npz.asarray(_mz.vertices, dtype=_npz.float64)
                    _lo, _hi = _vz.min(axis=0), _vz.max(axis=0)
                    _spn = _npz.maximum(1e-6, _hi - _lo)
                    _wing = _npz.abs((_vz[:, 0] - (_lo[0] + _hi[0]) * 0.5) / (_spn[0] * 0.5))
                    _nose = (_vz[:, 2] - _lo[2]) / _spn[2]
                    _cols = _npz.tile(_npz.array(_uniq[0], dtype=_npz.uint8), (len(_vz), 1))
                    if len(_uniq) > 1:
                        _cols[_wing > 0.48] = _npz.array(_uniq[1], dtype=_npz.uint8)
                    if len(_uniq) > 2:
                        _cols[_nose > 0.66] = _npz.array(_uniq[2], dtype=_npz.uint8)
                    _mz.visual.vertex_colors = _npz.column_stack([_cols, _npz.full((len(_vz), 1), 255, dtype=_npz.uint8)])
                    _cs_z = _card_stem(title_s or _g_z.stem)
                    _out_z = f'cards/{_cs_z}/{sid}_zones.glb'
                    (OUT / _out_z).parent.mkdir(parents=True, exist_ok=True)
                    _mz.export(str(OUT / _out_z))
                    _record_card_artifact(_cs_z, _out_z, _req_tool)
                    _nxt = {'id': sid, 'x': int(nd.get('x', 100)) + 310, 'y': int(nd.get('y', 100)), 't': (title_s or 'Asset') + f' [{_req_tool}]', 'img': _img_arg, 'txt': f'Zone colors ({len(_uniq)}) preserving mesh -> {_out_z}', 'st': ''}
                    return self._json(200, {'ok': True, 'next_node': _nxt})
            if _req_tool == 'bake-8dir':
                from bake_8dir_to_glb import bake_8views_to_glb as _bk8
                _gm_b = _re_card.search(r'([A-Za-z0-9_./-]+\.glb)', notes_s + ' ' + str(body.get('linked', '')))
                _g_b = resolve_out_file(OUT, _pm.group(1) if _pm else (_gm_b.group(1) if _gm_b else ''))
                _i_b = resolve_out_file(OUT, _img_arg) if _img_arg else None
                if not _g_b or not _i_b:
                    return self._json(422, {'ok': False, 'error': 'bake_8dir_requires_glb_and_view'})
                _v_base = _re_card.sub(r'_v[0-7]\.png$', '', _i_b.name)
                _v_list = [_i_b.parent / f'{_v_base}_v{k}.png' for k in range(8)]
                if not all(vp.is_file() for vp in _v_list):
                    from PIL import Image as _ImB8
                    _st_im = _ImB8.open(_i_b).convert('RGBA')
                    if _st_im.width >= _st_im.height * 6:
                        _fw = _st_im.width // 8
                        _td = OUT / 'circle3_scratch' / f'bake8_src_{sid}'
                        _td.mkdir(parents=True, exist_ok=True)
                        _v_list = []
                        for k in range(8):
                            _vp = _td / f'v{k}.png'
                            _st_im.crop((k * _fw, 0, (k + 1) * _fw, _st_im.height)).save(_vp)
                            _v_list.append(_vp)
                    else:
                        _edirs = sorted((OUT / 'circle3_scratch').glob('eevee8_*'), key=lambda d: d.stat().st_mtime, reverse=True)
                        _v_list = sorted(_edirs[0].glob('*_v[0-7].png'))[:8] if _edirs else []
                if len(_v_list) != 8 or not all(vp.is_file() for vp in _v_list):
                    return self._json(422, {'ok': False, 'error': 'bake_8dir_requires_8_views'})
                _cs_b = _card_stem(title_s or _g_b.stem)
                _out_b = f'cards/{_cs_b}/{sid}_baked8.glb'
                _bk8(_g_b, _v_list, OUT / _out_b)
                _record_card_artifact(_cs_b, _out_b, 'bake-8dir')
                _nxt = {'id': sid, 'x': int(nd.get('x', 100)) + 310, 'y': int(nd.get('y', 100)), 't': (title_s or 'Asset') + ' [baked8]', 'img': _img_arg, 'txt': f'Baked 8-view -> {_out_b}', 'st': ''}
                return self._json(200, {'ok': True, 'next_node': _nxt})
            if _req_tool == 'sprite-8dir':
                from iterative_mesh_step import bake_8dir_strip as _b8, build_iterative_step as _bis8
                _gm8 = _re_card.search(r'([A-Za-z0-9_./-]+\.glb)', notes_s + ' ' + str(body.get('linked', '')))
                _grel = _pm.group(1) if _pm else (_gm8.group(1) if _gm8 else '')
                if not _grel and _img_arg:
                    _grel = str(_bis8(f'{sid}_src', img_rel=_img_arg, stage='auto').get('glb', ''))
                if not _grel:
                    return self._json(422, {'ok': False, 'error': 'missing_glb_or_img'})
                _strip_rel = ''
                _g8_abs = resolve_out_file(OUT, _grel)
                if _g8_abs:
                    try:
                        import subprocess as _sp8
                        from PIL import Image as _ImS8
                        from iterative_mesh_step import _find_blender as _fb8
                        _bl8 = _fb8()
                        _tmp8 = OUT / 'circle3_scratch' / f'eevee8_{sid}'
                        if _bl8:
                            _sp8.run([_bl8, '--background', '--python', str(APP_ROOT / 'scripts' / 'blender_8dir_render.py'), '--', str(_g8_abs), str(_tmp8), sid], check=True, capture_output=True, timeout=120)
                            _frames = [_ImS8.open(_tmp8 / f'{sid}_v{k}.png').convert('RGBA') for k in range(8)]
                            _st = _ImS8.new('RGBA', (320 * 8, 320))
                            for k, _fr in enumerate(_frames):
                                _st.paste(_fr, (k * 320, 0))
                            _strip_rel = f'storyboard_exports/turntable8_{sid}.png'
                            (OUT / _strip_rel).parent.mkdir(parents=True, exist_ok=True)
                            _st.save(OUT / _strip_rel)
                    except (OSError, ValueError, _sp8.SubprocessError):
                        _strip_rel = ''
                if not _strip_rel:
                    _strip_rel = _b8(_grel, out_name=f'turntable8_{sid}.png', amber=('amber' in blob))
                _ascii = ''
                try:
                    from PIL import Image as _ImA
                    _im_a = _ImA.open(OUT / _strip_rel).convert('L').resize((32, 8))
                    _ramp = ' .:-=+*#%@'
                    _px = list(_im_a.get_flattened_data())
                    _ascii = '\n'.join(''.join(_ramp[min(9, v * 10 // 256)] for v in _px[r*32:(r+1)*32]) for r in range(8))
                except (OSError, ValueError):
                    _ascii = '(ascii preview unavailable)'
                _nxt = {'id': sid, 'x': int(nd.get('x', 100)) + 310, 'y': int(nd.get('y', 100)), 't': (title_s or 'Asset') + ' [8dir+ascii]', 'img': _strip_rel, 'txt': f'8-dir strip -> {_strip_rel} (from {_grel})\n{_ascii}', 'st': ''}
                _views = []
                try:
                    from PIL import Image as _ImV
                    _st_im = _ImV.open(OUT / _strip_rel)
                    _sw, _sh = _st_im.size
                    _fw = max(1, _sw // 8)
                    _bx, _by = int(nd.get('x', 100)) + 310, int(nd.get('y', 100))
                    _cs8 = _card_stem(title_s or pathlib.Path(_grel).stem)
                    (OUT / 'cards' / _cs8).mkdir(parents=True, exist_ok=True)
                    for _vi in range(8):
                        _vrel = f'cards/{_cs8}/card_{sid}_v{_vi}.png'
                        _st_im.crop((_vi * _fw, 0, _sw if _vi == 7 else (_vi + 1) * _fw, _sh)).save(OUT / _vrel)
                        _record_card_artifact(_cs8, _vrel, 'sprite-8dir')
                        _views.append({'id': f'{sid}_v{_vi}', 'x': _bx + (_vi % 4) * 290, 'y': _by + (_vi // 4) * 360, 't': f'{title_s or "Asset"} [{_vi * 45}deg]', 'img': _vrel, 'txt': f'8dir view {_vi * 45}deg -> {_grel}', 'st': ''})
                except (OSError, ValueError):
                    _views = []
                return self._json(200, {'ok': True, 'next_node': _views[0] if _views else _nxt, 'next_nodes': _views or [_nxt]})
            if _req_tool in ('forge-flyer', 'forge-npc'):
                import subprocess as _sp
                from iterative_mesh_step import _find_blender
                _bl = _find_blender() or 'blender'
                _is_npc = _req_tool == 'forge-npc'
                _fam = next((k for k in ('cryo', 'desert', 'volcanic') if k in blob), 'cryo') if _is_npc else next((k for k in ('tech', 'ufo', 'bio') if k in blob), 'tech')
                return self._json(410, {'ok': False, 'error': 'forge_removed'})
            _prev_arg = _pm.group(1) if _pm else ''
            if _req_tool == 'crop-right' and _img_arg:
                _src_f = (OUT / _img_arg.split('?', 1)[0]).resolve()
                if _src_f.is_relative_to(OUT.resolve()) and _src_f.is_file():
                    from PIL import Image as _PILIm
                    _im = _PILIm.open(_src_f).convert('RGBA')
                    _cw, _ch = _im.size
                    _cdir = OUT / 'circle3_scratch'
                    _cdir.mkdir(parents=True, exist_ok=True)
                    _cname = f'{sid}_crop.png'
                    import numpy as _np_cr
                    _arr = _np_cr.asarray(_im, dtype=_np_cr.float32)
                    _corners = _np_cr.concatenate([_arr[:8, :8, :3].reshape(-1, 3), _arr[:8, -8:, :3].reshape(-1, 3), _arr[-8:, :8, :3].reshape(-1, 3), _arr[-8:, -8:, :3].reshape(-1, 3)], axis=0)
                    _bg = _np_cr.median(_corners, axis=0)
                    _fg = (_arr[:, :, 3] > 24) & (_np_cr.linalg.norm(_arr[:, :, :3] - _bg, axis=2) > 22.0)
                    _cols = _np_cr.where(_fg.sum(axis=0) >= max(3, int(_ch * 0.015)))[0]
                    _spans = []
                    for _x in _cols:
                        if not _spans or int(_x) - _spans[-1][1] > max(6, int(_cw * 0.01)):
                            _spans.append([int(_x), int(_x)])
                        else:
                            _spans[-1][1] = int(_x)
                    _spans = [s for s in _spans if (s[1] - s[0]) >= max(16, int(_cw * 0.03))]
                    if _spans:
                        _x0, _x1 = max(0, _spans[-1][0] - 6), min(_cw, _spans[-1][1] + 7)
                        _ys = _np_cr.where(_fg[:, _x0:_x1].any(axis=1))[0]
                        _y0 = max(0, int(_ys.min()) - 6) if len(_ys) else 0
                        _y1 = min(_ch, int(_ys.max()) + 7) if len(_ys) else _ch
                        _im.crop((_x0, _y0, _x1, _y1)).save(_cdir / _cname)
                    else:
                        _im.crop((int(_cw * 0.78), 0, _cw, _ch)).save(_cdir / _cname)
                    _img_arg = f'circle3_scratch/{_cname}'
            _use_amber = 'amber' in blob
            try:
                res = build_iterative_step(sid, notes=notes_s, img_rel=_img_arg, prev_glb_rel=_prev_arg, amber=_use_amber, max_tris=_mt, stage=_stg, allow_primitive=not (_img_arg or _prev_arg))
                img_rel = res['img']
                extra = f" [GLB {res['triangles']} tris blender={res['blender']} -> {res['glb']}]"
            except ValueError as _ve:
                return self._json(400, {'ok': False, 'error': str(_ve)})
        pr = 'Propose ONE concrete NEXT engineering step (do NOT repeat input text). Card: ' + title_s + ' | Notes: ' + notes_s + world + ' | Return ONLY JSON {"title":"...","text":"..."} (under 200 chars).'
        out = ask_ollama(md, pr)
        s, e = out.find('{'), out.rfind('}')
        parsed = json.loads(out[s:e+1]) if (s != -1 and e > s) else {'title': md + ' Build Step', 'text': out[:200]}
        nt = str(parsed.get('title', 'Build Step')).strip()
        nx = str(parsed.get('text', '')).strip()
        if not nx or nx.lower() == notes_s.lower():
            nx = 'No model reply received; inspect card notes or run sprite-8dir explicitly.'
        nxt = {'id': sid, 'x': int(nd.get('x', 100)) + 310, 'y': int(nd.get('y', 100)), 't': nt, 'img': img_rel, 'txt': (nx + extra)[:260], 'st': ''}
        return self._json(200, {'ok': True, 'next_node': nxt})
