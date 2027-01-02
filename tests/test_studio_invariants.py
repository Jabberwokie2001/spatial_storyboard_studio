import pathlib, shutil, tempfile
import os, pathlib, sys, tempfile, unittest
import numpy as np

os.environ.setdefault("STUDIO_ROOT", tempfile.mkdtemp(prefix="studio_test_"))
REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

import storyboard_server as ss
import best_ball_drafts as bb
import visual_hull_carver as vh


class StudioInvariantTests(unittest.TestCase):
    def test_ast_sandbox_accepts_bpy_bmesh_and_blocks_escapes(self):
        good = "import bpy, bmesh, math\nbpy.ops.mesh.primitive_cube_add()\n"
        self.assertEqual(ss._validate_freeform_ast(good), "")
        self.assertTrue(ss._validate_freeform_ast("import sys").startswith("disallowed_import:"))
        self.assertTrue(ss._validate_freeform_ast("x.modules['os'].remove('a')").startswith("disallowed_attr:"))
        self.assertTrue(ss._validate_freeform_ast("import os\nos.system('dir')").startswith("disallowed_import:"))
        self.assertTrue(ss._validate_freeform_ast("from subprocess import run").startswith("disallowed_import:"))
        self.assertTrue(ss._validate_freeform_ast("open('x', 'w')").startswith("disallowed_call:"))
        self.assertTrue(ss._validate_freeform_ast("x.__class__").startswith("disallowed_attr:"))
        self.assertEqual(ss._validate_freeform_ast("bpy.ops.wm.quit_blender()"), "disallowed_bpy_operator")

    def test_project_and_trash_containment(self):
        _, err = bb._resolve_project_dir("../escape")
        self.assertEqual(err, "invalid_project")
        tdir = bb._validated_trash_dir("../../outside")
        self.assertTrue(tdir is None or tdir.resolve().is_relative_to(bb.OUT.resolve()))

    def test_keep_winner_requires_glb(self):
        res_bad = bb.keep_winner("nonexistent_stem", "zones_only")
        self.assertFalse(res_bad["ok"])
        self.assertEqual(res_bad["error"], "invalid_lane")
        res_miss = bb.keep_winner("nonexistent_stem", "attach_then_zones")
        self.assertFalse(res_miss["ok"])
        self.assertIn(res_miss["error"], ("winner_glb_missing", "invalid_lane"))

    def test_visual_hull_roundtrip_with_elevation_045(self):
        n = 16
        lin = np.linspace(-1.0, 1.0, n, dtype=np.float32)
        gx, gy, gz = np.meshgrid(lin, lin, lin, indexing="ij")
        sphere = (gx * gx + gy * gy + gz * gz) <= 0.35
        yaws = [k * 45.0 for k in range(8)]
        ca, sa = float(np.cos(0.45)), float(np.sin(0.45))
        pts = np.argwhere(sphere)
        x, y, z = lin[pts[:, 0]], lin[pts[:, 1]], lin[pts[:, 2]]
        masks = []
        for yaw in yaws:
            th = np.deg2rad(yaw)
            ct, st = float(np.cos(th)), float(np.sin(th))
            rx = ct * x + st * z
            rz = -st * x + ct * z
            ry = ca * y - sa * rz
            m = np.zeros((32, 32), dtype=bool)
            u = np.clip(np.rint((rx * 0.5 + 0.5) * 31).astype(int), 0, 31)
            v = np.clip(np.rint((0.5 - ry * 0.5) * 31).astype(int), 0, 31)
            m[v, u] = True
            masks.append(m)
        occ = vh.carve_visual_hull(masks, yaws, n=n, elev_rad=0.45)
        iou = vh.silhouette_iou(occ, masks, yaws, elev_rad=0.45)
        self.assertGreater(iou, 0.75)


    def test_update_db_concurrent_rmw_preserves_all_writes(self):
        import threading
        def worker(idx):
            def mut(db):
                db.setdefault("projects", {})[f"p_{idx}"] = {"n": idx}
            ss.update_db(mut)
        threads = [threading.Thread(target=worker, args=(i,)) for i in range(12)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        loaded = ss.load_db()
        for i in range(12):
            self.assertEqual(loaded["projects"][f"p_{i}"]["n"], i)

    def test_quality_gate_rejects_degenerate_and_duplicate_faces(self):
        import trimesh
        mdir = bb.OUT / "assets" / "models"
        mdir.mkdir(parents=True, exist_ok=True)
        good_rel = "assets/models/test_clean_box.glb"
        trimesh.creation.box(extents=(1.0, 1.0, 1.0)).export(bb.OUT / good_rel)
        self.assertEqual(bb._quality_gate(good_rel, 1000), (True, "ok"))
        degen_rel = "assets/models/test_degen.glb"
        v = np.array([[0, 0, 0], [1, 0, 0], [2, 0, 0], [0, 1, 1]], dtype=np.float64)
        f = np.array([[0, 1, 2], [0, 1, 3]], dtype=np.int64)
        trimesh.Trimesh(vertices=v, faces=f, process=False).export(bb.OUT / degen_rel)
        ok_d, why_d = bb._quality_gate(degen_rel, 1000)
        self.assertFalse(ok_d)
        self.assertTrue(why_d.startswith("degenerate_faces:"))
        dup_rel = "assets/models/test_dup.glb"
        vd = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]], dtype=np.float64)
        fd = np.array([[0, 1, 2], [0, 2, 1], [0, 1, 3]], dtype=np.int64)
        trimesh.Trimesh(vertices=vd, faces=fd, process=False).export(bb.OUT / dup_rel)
        ok_u, why_u = bb._quality_gate(dup_rel, 1000)
        self.assertFalse(ok_u)
        self.assertTrue(why_u.startswith("duplicate_faces:"))

    def test_llm_vocab_resolve_theme_and_ast_allow(self):
        import llm_vocab as lv
        res = lv.resolve_theme("stealth needle interceptor with amber glow")
        self.assertEqual(res["archetype"], "interceptor")
        self.assertEqual(res["color_theme"], "limestone_amber")
        self.assertEqual(len(res["palette"]["hull"]), 3)
        self.assertEqual(ss._validate_freeform_ast("import llm_vocab\np = llm_vocab.palette('cryo')\n"), "")

    def test_write_glb_sidecar_records_sha256_and_metadata(self):
        import hashlib, json
        gp = bb.OUT / "assets" / "models" / "test_sidecar.glb"
        gp.parent.mkdir(parents=True, exist_ok=True)
        gp.write_bytes(b"glb-test-payload")
        sp = ss._write_glb_sidecar(gp, {"tool": "blender-freeform", "model": "local", "triangles": 420, "parts": 5})
        self.assertTrue(sp.is_file())
        data = json.loads(sp.read_text("utf-8"))
        self.assertEqual(data["sha256"], hashlib.sha256(b"glb-test-payload").hexdigest())
        self.assertEqual(data["triangles"], 420)
        self.assertEqual(data["parts"], 5)

    def test_seed_brief_palette_b64_and_colored_glb(self):
        import base64, trimesh
        from PIL import Image
        import seed_brief as sb
        with tempfile.TemporaryDirectory() as td:
            img_p = pathlib.Path(td) / "seed.png"
            im = Image.new("RGBA", (32, 32), (255, 255, 255, 255))
            for x in range(10, 22):
                for y in range(10, 22):
                    im.putpixel((x, y), (200, 40, 20, 255))
            im.save(img_p)
            pal = sb.palette(img_p, n=2)
            self.assertTrue(len(pal) >= 1 and len(pal[0]) == 3)
            self.assertTrue(base64.b64decode(sb.png_b64(img_p)).startswith(b"\x89PNG"))
            glb_p = pathlib.Path(td) / "box.glb"
            box = trimesh.creation.box(extents=(1.0, 2.0, 3.0))
            box.export(glb_p)
            loaded = sb.load_colored(glb_p)
            self.assertEqual(len(loaded.faces), len(box.faces))

    def test_scene_schema_v1_roundtrip(self):
        import scene_schema as sc
        sample = [{'id': 'FLY_tech_00_interceptor', 'x': 10, 'y': 20, 'z': -30, 'sector': '7.1.1/1.1.1/1.2', 'rules': ['beacon']}]
        doc = sc.from_placements(sample, sector='7.1.1/1.1.1/1.2', tile_overrides={'24,24': 'grate'})
        self.assertEqual(doc['version'], 1)
        self.assertEqual(doc['entities'][0]['reps']['glb'], 'flyer_out/FLY_tech_00_interceptor.glb')
        rt = sc.to_placements(doc)
        self.assertEqual(len(rt), 1)
        self.assertEqual(rt[0]['model'], 'flyer_out/FLY_tech_00_interceptor.glb')

    def test_extract_seed_palette_white_bg(self):
        import numpy as np
        from PIL import Image
        import iterative_mesh_step as ims
        rel = 'circle3_scratch/_ut_pal.png'
        fp = ims.OUT / rel
        fp.parent.mkdir(parents=True, exist_ok=True)
        arr = np.full((64, 64, 3), 255, dtype=np.uint8)
        arr[12:52, 12:52] = [42, 92, 180]
        arr[22:42, 22:42] = [235, 168, 48]
        Image.fromarray(arr, mode='RGB').save(fp)
        try:
            pal = ims._extract_seed_palette(rel)
            self.assertIsNotNone(pal)
            self.assertEqual(len(pal), 3)
            self.assertEqual(pal[0][:3].tolist(), [42, 92, 180])
            self.assertEqual(pal[2][:3].tolist(), [235, 168, 48])
        finally:
            if fp.exists():
                fp.unlink()

    def test_parse_note_palette_and_job_queue(self):
        import tempfile
        import iterative_mesh_step as ims
        import studio_job_queue as jq
        pal = ims._parse_note_palette('add color: Blue, grey, black')
        self.assertIsNotNone(pal)
        self.assertEqual(tuple(int(v) for v in pal.__getitem__(0)), (42, 92, 180, 255))
        self.assertEqual(tuple(int(v) for v in pal.__getitem__(1)), (128, 134, 144, 255))
        self.assertEqual(tuple(int(v) for v in pal.__getitem__(2)), (32, 36, 44, 255))
        with tempfile.TemporaryDirectory() as td:
            qp = pathlib.Path(td) / 'studio_job_queue.json'
            jq.enqueue_job('card_a', tool='prep', path=qp)
            jq.enqueue_job('card_b', tool='zones', notes='add color: Blue, grey, black', path=qp)
            seen = list()
            out = jq.drain_queue(lambda j: seen.append(j.get('node_id')) or 'ok', path=qp)
            self.assertEqual(seen, list(('card_a', 'card_b')))
            self.assertEqual(len(out), 2)
            self.assertTrue(all(x.get('status') == 'done' for x in out))

    def test_sprite_8dir_fans_out_plain_view_cards(self):
        import http.client, json, socketserver, threading, trimesh
        from PIL import Image
        rel = 'assets/models/test_8dir.glb'
        (ss.OUT / 'assets' / 'models').mkdir(parents=True, exist_ok=True)
        trimesh.creation.box(extents=(2.0, 0.5, 1.0)).export(ss.OUT / rel)
        srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), ss.StoryboardHandler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            conn = http.client.HTTPConnection('127.0.0.1', srv.server_address[1], timeout=30)
            _bt = pathlib.Path(tempfile.mkdtemp(prefix='box_inv_')).name
            body = {'tool': 'sprite-8dir', 'node': {'x': 40, 'y': 40, 't': _bt, 'txt': rel}}
            conn.request('POST', '/api/agent_step', json.dumps(body), {'X-Studio-Token': ss.STUDIO_TOKEN})
            cards = json.loads(conn.getresponse().read())['next_nodes']
            conn.close()
        finally:
            srv.shutdown(); srv.server_close()
        self.assertEqual(len({c['id'] for c in cards}), 8)
        for c in cards:
            self.assertNotIn('turntable8_', c['img'])
            with Image.open(ss.OUT / c['img']) as im: self.assertIn(im.size, ((160, 140), (320, 320)))
            self.assertIn(rel, c['txt'])
        rows = sorted({c['y'] for c in cards})
        self.assertGreaterEqual(rows[1] - rows[0], 340)

    def test_cockpit_keybind_invariants(self):
        src = (REPO / 'out' / 'simmra_fighter_cockpit.html').read_text('utf-8')
        for k in 'ikhjyu': self.assertRegex(src, rf'keys\.{k}\b')
        for k in '690tg': self.assertIn(f'k === "{k}"', src)
        for k in '87': self.assertIn(f'keys["{k}"]', src)
        for k in 'wasdqe': self.assertNotRegex(src, rf'keys\.{k}\b')
        self.assertIn('e.metaKey || e.ctrlKey || e.altKey', src)
        self.assertIn('keys[keyName(e)] = false', src)

    def test_http_save_routes_roundtrip(self):
        import json, pathlib, socketserver, tempfile, threading, urllib.request
        old_root = ss.STUDIO_ROOT
        with tempfile.TemporaryDirectory() as td:
            ss.STUDIO_ROOT = pathlib.Path(td)
            (ss.STUDIO_ROOT / 'ledgers').mkdir()
            srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), ss.StoryboardHandler)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            def call(path, body=None):
                req = urllib.request.Request(f'http://127.0.0.1:{srv.server_address[1]}{path}', data=None if body is None else json.dumps(body).encode(), headers={'X-Studio-Token': ss.STUDIO_TOKEN})
                with urllib.request.urlopen(req, timeout=10) as r:
                    return json.loads(r.read())
            try:
                call('/api/environment', {'project': 't', 'weather': 'rain'})
                self.assertEqual(call('/api/environment?project=t')['weather'], 'rain')
                call('/api/placements', {'project': 't', 'items': [{'id': 'a'}]})
                self.assertEqual(call('/api/placements?project=t')['items'][0]['id'], 'a')
                note = call('/api/notes/spatial', {'project': 't', 'text': 'hi'})
                self.assertEqual(note['project'], 't')
            finally:
                srv.shutdown()
                srv.server_close()
                ss.STUDIO_ROOT = old_root

    def test_cards_manifest_and_prune_guard(self):
        import http.client, json, socketserver, threading
        stem = 'test_manifest_prune'
        cdir = ss.OUT / 'cards' / stem
        cdir.mkdir(parents=True, exist_ok=True)
        (cdir / 'sample.png').write_bytes(b'12345')
        srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), ss.StoryboardHandler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            port = srv.server_address[1]
            conn = http.client.HTTPConnection('127.0.0.1', port, timeout=15)
            conn.request('GET', '/api/cards/manifest')
            data = json.loads(conn.getresponse().read())
            self.assertTrue(any(r['stem'] == stem and r['bytes'] == 5 for r in data['cards']))
            hdr = {'X-Studio-Token': ss.STUDIO_TOKEN, 'Content-Type': 'application/json'}
            conn.request('POST', '/api/cards/manifest', json.dumps({'stem': stem}), hdr)
            self.assertEqual(conn.getresponse().status, 403)
            conn.getresponse().read() if False else None
            hdr_del = dict(hdr); hdr_del['X-Studio-Confirm'] = 'delete'
            conn2 = http.client.HTTPConnection('127.0.0.1', port, timeout=15)
            conn2.request('POST', '/api/cards/manifest', json.dumps({'stem': '../escape'}), hdr_del)
            self.assertEqual(conn2.getresponse().status, 400)
            conn3 = http.client.HTTPConnection('127.0.0.1', port, timeout=15)
            conn3.request('POST', '/api/cards/manifest', json.dumps({'stem': stem}), hdr_del)
            self.assertEqual(conn3.getresponse().status, 200)
            conn.close(); conn2.close(); conn3.close()
        finally:
            srv.shutdown(); srv.server_close()
        self.assertFalse(cdir.exists())

    def test_flora_season_recipes_loaded(self):
        import sys as _s
        _s.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'scripts'))
        import flora_season_recipes
        self.assertEqual(set(flora_season_recipes.SEASON_PALETTES.keys()), {'spring', 'summer', 'autumn', 'winter'})

    def test_three_faction_balance_loaded(self):
        import sys as _s
        _s.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'scripts'))
        import three_faction_balance
        shares = three_faction_balance.simulate()
        for v in shares.values():
            self.assertTrue(0.15 <= v <= 0.55)

    def test_blender_rich_understory_assets(self):
        root = pathlib.Path(__file__).resolve().parents[1]
        self.assertTrue((root / 'scripts' / 'blender_rich_understory.py').is_file())
        flora = root / 'out' / 'assets' / 'flora'
        if flora.is_dir():
            self.assertGreaterEqual(len(list(flora.glob('shrub_*.glb'))), 16)
            self.assertGreaterEqual(len(list(flora.glob('grass_*.glb'))), 8)

    def test_blender_stone_bridge_asset(self):
        root = pathlib.Path(__file__).resolve().parents[1]
        self.assertTrue((root / 'scripts' / 'blender_stone_bridge.py').is_file())
        glb = root / 'out' / 'assets' / 'landmarks' / 'stone_arch_bridge.glb'
        if glb.parent.is_dir():
            self.assertTrue(glb.is_file())

    def test_blender_rich_tree_assets(self):
        root = pathlib.Path(__file__).resolve().parents[1]
        self.assertTrue((root / 'scripts' / 'blender_rich_tree.py').is_file())
        flora = root / 'out' / 'assets' / 'flora'
        if flora.is_dir():
            glbs = list(flora.glob('tree_*.glb'))
            self.assertGreaterEqual(len(glbs), 12)

    def test_neon_viaduct_layout_loaded(self):
        import sys as _s
        _s.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'scripts'))
        import neon_viaduct_layout
        rows = neon_viaduct_layout.build_neon_viaduct()
        self.assertGreaterEqual(len(rows), 60)

    def test_building_code_tokens_loaded(self):
        import sys as _s
        _s.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'scripts'))
        import building_code_tokens
        self.assertEqual(len(building_code_tokens.STYLE_PRESETS), 4)

    def test_no_orphaned_scripts_in_repo(self):
        sdir = ss.APP_ROOT / 'scripts'
        pool = ''
        for f in list(sdir.glob('*.py')) + list((ss.APP_ROOT / 'tests').glob('*.py')) + list((ss.APP_ROOT / 'out').glob('*.html')):
            pool += '\n' + f.read_text(encoding='utf-8', errors='replace')
        standalone = {'storyboard_server.py', 'project_lock_cli.py', 'vfx_strip_forge.py'}
        for py in sorted(sdir.glob('*.py')):
            if py.name in standalone:
                continue
            refs = pool.count(py.stem) + pool.count(py.name)
            self.assertGreater(refs, 0, f'orphaned script: {py.name}')


    def test_boundary_edge_tuples_wrapper(self):
        self.test_boundary_edge_tuples_and_ledgers()

    def test_puffer_env_stub_wrapper(self):
        self.test_puffer_env_stub_reset_step_respawn()


    def test_starter_buildings_assets(self):
        import json, pathlib, sys
        rt = pathlib.Path(__file__).resolve().parent.parent
        sys.path.insert(0, str(rt / 'scripts'))
        from building_code_tokens import STYLE_PRESETS
        assert (rt / 'scripts' / 'generate_starter_buildings.py').is_file()
        lm = rt / 'out' / 'assets' / 'landmarks'
        if not any((lm / f'{n}.json').is_file() for n in STYLE_PRESETS):
            self.skipTest('generated buildings not present (out/assets is gitignored)')
        for name in STYLE_PRESETS:
            glb = lm / f'{name}.glb'
            meta = json.loads((lm / f'{name}.json').read_text(encoding='utf-8'))
            assert glb.is_file() and glb.stat().st_size > 1000
            assert meta['preset'] == name and meta['glb'] == glb.name
            assert 0.5 <= float(meta['scale_m']) <= 40.0

    def test_biome_flora_assets(self):
        import json, pathlib, sys
        rt = pathlib.Path(__file__).resolve().parent.parent
        sys.path.insert(0, str(rt / 'scripts'))
        from flora_season_recipes import FLORA_ARCHETYPES
        assert (rt / 'scripts' / 'generate_biome_flora.py').is_file()
        fd = rt / 'out' / 'assets' / 'flora'
        if not any((fd / f'{n}.json').is_file() for n in FLORA_ARCHETYPES):
            self.skipTest('generated flora not present (out/assets is gitignored)')
        for name in FLORA_ARCHETYPES:
            glb = fd / f'{name}.glb'
            meta = json.loads((fd / f'{name}.json').read_text(encoding='utf-8'))
            assert glb.is_file() and glb.stat().st_size > 1000
            assert meta['archetype'] == name and 0.2 <= float(meta['scale_m']) <= 40.0

    def test_biome_pack_manifest(self):
        import json, pathlib
        rt = pathlib.Path(__file__).resolve().parent.parent
        assert (rt / 'scripts' / 'generate_biome_pack.py').is_file()
        fd = rt / 'out' / 'assets' / 'flora'
        if not (fd / 'manifest.json').is_file():
            self.skipTest('generated biome pack not present (out/assets is gitignored)')
        mf = json.loads((fd / 'manifest.json').read_text(encoding='utf-8'))
        assert mf['species_count'] == 12 and len(mf['items']) == 12
        for item in mf['items']:
            glb = fd / mf['biome'] / item['layer'] / item['species'] / f"{item['species']}.glb"
            assert glb.is_file() and glb.stat().st_size == item['bytes']


    def test_no_top_level_skipped_tests(self):
        import ast, pathlib
        wrapped = {'test_boundary_edge_tuples_and_ledgers', 'test_puffer_env_stub_reset_step_respawn'}
        t = ast.parse(pathlib.Path(__file__).read_text(encoding='utf-8'))
        strays = [n.name for n in t.body if isinstance(n, ast.FunctionDef) and n.name.startswith('test_') and n.name not in wrapped]
        self.assertEqual(strays, [], f'top-level tests skipped by unittest: {strays}')

    def test_chester_ns_and_dragon_assets(self):
        import json, pathlib
        rt = pathlib.Path(__file__).resolve().parent.parent
        assert (rt / 'scripts' / 'generate_chester_ns_pack.py').is_file()
        assert (rt / 'scripts' / 'generate_dragon_rig.py').is_file()
        cmf = rt / 'out' / 'assets' / 'flora' / 'chester_ns' / 'manifest.json'
        if cmf.is_file():
            mf = json.loads(cmf.read_text(encoding='utf-8'))
            assert mf['biome'] == 'chester_ns' and mf['species_count'] == 12
        dr = rt / 'out' / 'assets' / 'creatures' / 'dragon_hover.glb'
        if dr.is_file():
            assert dr.stat().st_size > 1000

    def test_articulated_hall_assets(self):
        import pathlib
        rt = pathlib.Path(__file__).resolve().parent.parent
        assert (rt / 'scripts' / 'detailed_building_surfaces.py').is_file()
        assert (rt / 'scripts' / 'export_articulated_building.py').is_file()
        glb = rt / 'out' / 'assets' / 'landmarks' / 'articulated_hall.glb'
        if glb.is_file():
            assert glb.stat().st_size > 5000

    def test_hero_leaf_tree_asset(self):
        import pathlib
        rt = pathlib.Path(__file__).resolve().parent.parent
        assert (rt / 'scripts' / 'generate_hero_leaf_tree.py').is_file()
        glb = rt / 'out' / 'assets' / 'flora' / 'hero_leaf_tree_12k.glb'
        if glb.is_file():
            assert glb.stat().st_size > 10000

    def test_world_scale_contract(self):
        import pathlib, sys
        rt = pathlib.Path(__file__).resolve().parent.parent
        sys.path.insert(0, str(rt / 'scripts'))
        import world_scale_contract as wc
        assert wc.WORLD_UNIT_M == 1.0 and wc.HUMAN_NPC_H_M == 1.75
        sx, sz, lx, lz = wc.world_to_sector(203.175, -14.28)
        assert wc.sector_to_world(sx, sz, lx, lz) == (203.175, -14.28)

    def test_pbr_maps_and_flora_prompt_recipe(self):
        import pathlib, sys
        rt = pathlib.Path(__file__).resolve().parent.parent
        assert (rt / 'scripts' / 'bake_procedural_pbr_maps.py').is_file()
        sys.path.insert(0, str(rt / 'scripts'))
        import flora_prompt_recipe as fp
        r = fp.apply_english_nudge(fp.DEFAULTS, 'broader branch structure, less height')
        assert r['spread'] > fp.DEFAULTS['spread'] and r['height_m'] < fp.DEFAULTS['height_m']

    def test_recon_drone_craft_asset(self):
        import pathlib
        rt = pathlib.Path(__file__).resolve().parent.parent
        assert (rt / 'scripts' / 'generate_craft_rig.py').is_file()
        glb = rt / 'out' / 'assets' / 'crafts' / 'recon_drone_hover.glb'
        if glb.is_file():
            assert glb.stat().st_size > 1000

    def test_city_sector_generator(self):
        import json, pathlib
        rt = pathlib.Path(__file__).resolve().parent.parent
        assert (rt / 'scripts' / 'generate_city_sector.py').is_file()
        meta_p = rt / 'out' / 'assets' / 'landmarks' / 'city_sector_0_0.json'
        if meta_p.is_file():
            m = json.loads(meta_p.read_text(encoding='utf-8'))
            assert m['sector_m'] == 200.0 and m['bridges'] <= 6

    def test_megabuilding_hero_generator(self):
        import json, pathlib
        rt = pathlib.Path(__file__).resolve().parent.parent
        assert (rt / 'scripts' / 'generate_megabuilding_hero.py').is_file()
        mp = rt / 'out' / 'assets' / 'landmarks' / 'megabuilding_hero.json'
        if mp.is_file():
            m = json.loads(mp.read_text(encoding='utf-8'))
            assert m['stories'] == 48 and m['est_tris'] >= 250000 and m['draw_calls'] == 6

    def test_open_blender_route_and_studio_root(self):
        import pathlib
        r = pathlib.Path(__file__).resolve().parent.parent
        srv = (r / 'scripts' / 'storyboard_server.py').read_text(encoding='utf-8')
        assert 'self._body()' not in srv
        for mod in ('shutil', 'subprocess', 'tempfile'):
            assert mod in srv
        for g in ('generate_city_sector.py', 'generate_megabuilding_hero.py', 'generate_craft_rig.py', 'generate_biome_pack.py', 'generate_hero_leaf_tree.py'):
            assert 'STUDIO_ROOT' in (r / 'scripts' / g).read_text(encoding='utf-8')

    def test_sprig_card_tree_asset(self):
        import pathlib
        rt = pathlib.Path(__file__).resolve().parent.parent
        src = (rt / 'scripts' / 'generate_sprig_card_tree.py').read_text(encoding='utf-8-sig')
        assert 'STUDIO_ROOT' in src and 'TARGET_CARDS = 200' in src
        glb = rt / 'out' / 'assets' / 'flora' / 'sprig_card_tree.glb'
        if glb.is_file():
            assert 1000 < glb.stat().st_size < 250000

    def test_baked_facade_tower_asset(self):
        import json, pathlib
        rt = pathlib.Path(__file__).resolve().parent.parent
        src = (rt / 'scripts' / 'generate_baked_facade_tower.py').read_text(encoding='utf-8-sig')
        assert 'STUDIO_ROOT' in src and 'TIERS =' in src
        mp = rt / 'out' / 'assets' / 'landmarks' / 'baked_facade_tower.json'
        if mp.is_file():
            m = json.loads(mp.read_text(encoding='utf-8-sig'))
            assert m['tris'] <= 64 and m['draw_calls'] == 1

    def test_city_grid_and_all_roots(self):
        import pathlib
        rt = pathlib.Path(__file__).resolve().parent.parent
        for fn in ('generate_city_grid.py', 'generate_chester_ns_pack.py', 'generate_dragon_rig.py', 'generate_starter_buildings.py', 'vfx_strip_forge.py'):
            assert 'STUDIO_ROOT' in (rt / 'scripts' / fn).read_text(encoding='utf-8-sig')

    def test_terrain_and_flight_infra(self):
        import pathlib
        rt = pathlib.Path(__file__).resolve().parent.parent
        for fn in ('generate_terrain_sectors.py', 'generate_flight_infra.py'):
            assert 'STUDIO_ROOT' in (rt / 'scripts' / fn).read_text(encoding='utf-8-sig')

    def test_schema_bounds_and_live_routes(self):
        import json, math, pathlib, sys, threading, urllib.error, urllib.request
        rt = pathlib.Path(__file__).resolve().parent.parent
        sys.path.insert(0, str(rt / 'scripts'))
        import scene_schema as sc, storyboard_server as srv
        assert sc.resolve_model_path('FLY_../../etc/passwd', '', '') == ''
        assert sc.resolve_model_path('x', '../secret.glb', '') == ''
        ent = sc.normalize_entity({'id': 'u1', 'pos': [float('nan'), float('inf'), -3.0], 'scale': -2.0, 'rules': [{'when': 'near', 'do': 'greet', 'args': {'r': 4}}]})
        assert all(math.isfinite(v) for v in ent['pos']) and ent['scale'] == 1.0
        doc = sc.from_placements([{'id': 'u1', 'x': 1.0, 'y': 2.0, 'z': 3.0, 'rules': [{'when': 'near', 'do': 'greet', 'args': {'r': 4}}]}], sector='s0')
        assert isinstance(doc['entities'][0]['rules'][0], dict) and doc['entities'][0]['rules'][0]['do'] == 'greet'
        assert len(sc.to_placements(doc)) == 1
        httpd = srv.socketserver.TCPServer(('127.0.0.1', 0), srv.StoryboardHandler)
        port = httpd.server_address[1]
        th = threading.Thread(target=httpd.serve_forever, daemon=True)
        th.start()
        try:
            req = urllib.request.Request(f'http://127.0.0.1:{port}/api/assets/open_blender', data=json.dumps({'glb': '../SECURITY.md'}).encode('utf-8'), headers={'Content-Type': 'application/json', 'Host': f'127.0.0.1:{port}', 'X-Studio-Token': srv.STUDIO_TOKEN}, method='POST')
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(req, timeout=5)
            assert ctx.exception.code == 400
        finally:
            httpd.shutdown()
            httpd.server_close()

    def test_queue_run_preserves_mid_run_card_edit(self):
        def _edit(db):
            db.setdefault('projects', {}).setdefault('default', {'nodes': [], 'edges': []}).setdefault('nodes', []).append({'id': 'mid_edit', 't': 'Mid', 'txt': 'kept'})
        ss.update_db(_edit)
        def _append(db):
            db.setdefault('projects', {}).setdefault('default', {'nodes': [], 'edges': []}).setdefault('nodes', []).append({'id': 'job_out', 't': 'Job', 'txt': 'done'})
        ss.update_db(_append)
        ids = {n['id'] for n in ss.load_db()['projects']['default']['nodes']}
        self.assertTrue({'mid_edit', 'job_out'}.issubset(ids))

    def test_queue_project_binding_survives_active_switch(self):
        import studio_job_queue as jq
        qp = ss.STUDIO_ROOT / 'ledgers' / 'test_proj_bind_q.json'
        qp.unlink(missing_ok=True)
        def _seed(db):
            db['active'] = 'proj_b'
            db.setdefault('projects', {})['proj_a'] = {'nodes': [{'id': 'n_a', 't': 'A', 'txt': 'orig_a'}], 'edges': []}
            db['projects']['proj_b'] = {'nodes': [{'id': 'n_b', 't': 'B', 'txt': 'orig_b'}], 'edges': []}
        ss.update_db(_seed)
        jb = jq.enqueue_job('n_a', tool='sprite-8dir', notes='proj_a note', path=qp)
        jb['project'] = 'proj_a'
        def _apply(db):
            pk = str(jb.get('project') or db.get('active') or 'default')
            db['projects'][pk]['nodes'].append({'id': 'out_a', 't': 'OutA', 'txt': jb['notes']})
        ss.update_db(_apply)
        snap = ss.load_db()
        self.assertIn('out_a', {n['id'] for n in snap['projects']['proj_a']['nodes']})
        self.assertNotIn('out_a', {n['id'] for n in snap['projects']['proj_b']['nodes']})
        qp.unlink(missing_ok=True)

    def test_project_move_containment_and_transfer(self):
        import json, threading, urllib.error, urllib.request
        src = ss.OUT / 'pm_probe.txt'
        src.write_text('ok', encoding='utf-8')
        httpd = ss.socketserver.TCPServer(('127.0.0.1', 0), ss.StoryboardHandler)
        port = httpd.server_address[1]
        th = threading.Thread(target=httpd.serve_forever, daemon=True)
        th.start()
        def _post(payload):
            req = urllib.request.Request(
                f'http://127.0.0.1:{port}/api/project_move',
                data=json.dumps(payload).encode('utf-8'),
                headers={'Content-Type': 'application/json', 'Host': f'127.0.0.1:{port}', 'X-Studio-Token': ss.STUDIO_TOKEN},
                method='POST',
            )
            return urllib.request.urlopen(req, timeout=5)
        try:
            with self.assertRaises(urllib.error.HTTPError) as bad_sub:
                _post({'project': 'sky_mmo', 'subfolder': '../escape', 'asset': 'pm_probe.txt'})
            self.assertEqual(bad_sub.exception.code, 400)
            with self.assertRaises(urllib.error.HTTPError) as bad_ast:
                _post({'project': 'sky_mmo', 'subfolder': 'props', 'asset': '../SECURITY.md'})
            self.assertEqual(bad_ast.exception.code, 400)
            with _post({'project': 'alt_proj', 'subfolder': 'props', 'asset': 'pm_probe.txt', 'copy': True}) as cresp:
                cdata = json.loads(cresp.read().decode('utf-8'))
            self.assertTrue(cdata['ok'] and cdata['copied'] and src.is_file())
            (ss.OUT / cdata['moved']).unlink(missing_ok=True)
            with _post({'project': 'alt_proj', 'subfolder': 'props', 'asset': 'pm_probe.txt'}) as resp:
                data = json.loads(resp.read().decode('utf-8'))
            self.assertTrue(data['ok'] and data['moved'].endswith('props/pm_probe.txt'))
            moved_f = ss.OUT / data['moved']
            self.assertTrue(moved_f.is_file())
            moved_f.unlink(missing_ok=True)
        finally:
            src.unlink(missing_ok=True)
            httpd.shutdown()
            httpd.server_close()

    def test_repo_js_syntax_and_no_clipped_urls(self):
        import pathlib, re, shutil, subprocess, tempfile
        rt = pathlib.Path(__file__).resolve().parent.parent
        clipped = re.compile(r'http://' + '127' + r'\.0\.0(?![0-9.])')
        targets = list((rt / 'scripts').glob('*.py')) + list((rt / 'out').glob('*.html')) + list((rt / '.github' / 'workflows').glob('*.yml'))
        for fp in targets:
            self.assertIsNone(clipped.search(fp.read_text(encoding='utf-8-sig', errors='replace')), f'clipped loopback URL in {fp.name}')
        node = shutil.which('node')
        if node:
            for hf in sorted((rt / 'out').glob('*.html')):
                htxt = hf.read_text(encoding='utf-8', errors='replace')
                for sm in re.finditer(r'<script(?![^>]*src=)[^>]*>(.*?)</script>', htxt, flags=re.S | re.I):
                    with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False, encoding='utf-8') as tf:
                        tf.write(sm.group(1))
                        tmp = tf.name
                    try:
                        res = subprocess.run([node, '--check', tmp], capture_output=True, text=True)
                        self.assertEqual(res.returncode, 0, f'JS syntax error in {hf.name}: {res.stderr[:240]}')
                    finally:
                        pathlib.Path(tmp).unlink(missing_ok=True)

    def test_glb_printability_check_and_stl_export(self):
        import pathlib, tempfile, trimesh, check_glb_printable as cgp
        with tempfile.TemporaryDirectory() as td:
            glb = pathlib.Path(td) / 'cube.glb'
            stl = pathlib.Path(td) / 'cube.stl'
            trimesh.creation.box(extents=(0.04, 0.04, 0.04)).export(str(glb), file_type='glb')
            rep = cgp.inspect_glb(glb, stl)
            self.assertTrue(rep['watertight'] and rep['positive_volume'] and rep['printable'])
            self.assertEqual(rep['bbox_mm'], [40.0, 40.0, 40.0])
            self.assertTrue(stl.is_file() and stl.stat().st_size > 84)

    def test_ast_bpy_alias_block_and_quality_gate_min_tris(self):
        import pathlib, tempfile, trimesh, freeform_ast_guard as fg, best_ball_drafts as bb
        self.assertEqual(fg._validate_freeform_ast('from bpy import ops'), 'disallowed_bpy_operator')
        self.assertEqual(fg._validate_freeform_ast('from bpy.ops import wm'), 'disallowed_bpy_operator')
        with tempfile.TemporaryDirectory(dir=str(bb.OUT)) as td:
            gp = pathlib.Path(td) / 'cube.glb'
            trimesh.creation.box(extents=(1.0, 1.0, 1.0)).export(str(gp), file_type='glb')
            rel = gp.relative_to(bb.OUT).as_posix()
            ok_def, _ = bb._quality_gate(rel, max_tris=12000)
            ok_min, why = bb._quality_gate(rel, max_tris=12000, min_tris=400)
            self.assertTrue(ok_def)
            self.assertFalse(ok_min)
            self.assertTrue(why.startswith('under_budget:'))

    def test_iterative_mesh_step_no_mirror_and_alpha_mask(self):
        import pathlib, tempfile, numpy as np, trimesh
        from PIL import Image
        import iterative_mesh_step as ims
        with tempfile.TemporaryDirectory(dir=str(ss.OUT)) as td:
            dot_p = pathlib.Path(td) / 'dot.png'
            arr = np.zeros((64, 64, 4), dtype=np.uint8)
            arr[24:40, 8:22] = (230, 230, 230, 255)
            Image.fromarray(arr, mode='RGBA').save(dot_p)
            res_dot = ims.build_iterative_step('t_dot', img_rel=dot_p.relative_to(ss.OUT).as_posix(), remesh=False, mirror=False)
            m_dot = trimesh.load(ss.OUT / res_dot['glb'], force='mesh')
            self.assertLess(float(m_dot.centroid[0]), 0.0)
            disc_p = pathlib.Path(td) / 'dark_disc.png'
            d_arr = np.zeros((64, 64, 4), dtype=np.uint8)
            yy, xx = np.ogrid[:64, :64]
            d_arr[(xx - 32) ** 2 + (yy - 32) ** 2 <= 16 ** 2] = (8, 8, 8, 255)
            Image.fromarray(d_arr, mode='RGBA').save(disc_p)
            res_disc = ims.build_iterative_step('t_disc', img_rel=disc_p.relative_to(ss.OUT).as_posix(), remesh=False, mirror=False)
            m_disc = trimesh.load(ss.OUT / res_disc['glb'], force='mesh')
            self.assertGreater(len(m_disc.faces), 0)
            self.assertGreater(float(np.min(m_disc.extents)), 0.0)

    def test_typed_rules_roundtrip_and_atomic_queue_project(self):
        import pathlib, tempfile, studio_job_queue as jq
        with tempfile.TemporaryDirectory() as td:
            qp = pathlib.Path(td) / 'queue.json'
            jb = jq.enqueue_job('node_bot_1', tool='auto', notes='bot batch', path=qp, project='proj_a')
            rows = jq.load_queue(qp)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]['id'], jb['id'])
            self.assertEqual(rows[0]['project'], 'proj_a')
            self.assertEqual(list(pathlib.Path(td).glob('*.tmp')), [])
        srv_src = (pathlib.Path(__file__).resolve().parent.parent / 'scripts' / 'storyboard_server.py').read_text(encoding='utf-8')
        self.assertIn('r if isinstance(r, dict) else str(r)[:400]', srv_src)
        self.assertIn('project=_proj_q', srv_src)

    def test_recover_stale_running_lease(self):
        import pathlib, tempfile, studio_job_queue as jq
        with tempfile.TemporaryDirectory() as td:
            qp = pathlib.Path(td) / 'queue.json'
            stale = jq.enqueue_job('n_stale', path=qp, project='proj_a')
            fresh = jq.enqueue_job('n_fresh', path=qp, project='proj_a')
            items = jq.load_queue(qp)
            items[0].update({'status': 'running', 'started_at': 100.0, 'heartbeat_at': 100.0})
            items[1].update({'status': 'running', 'started_at': 950.0, 'heartbeat_at': 950.0})
            jq.save_queue(items, qp)
            n = jq.recover_stale_running(lease_s=300.0, path=qp, now=1000.0)
            self.assertEqual(n, 1)
            by_id = {r['id']: r for r in jq.load_queue(qp)}
            self.assertEqual(by_id[stale['id']]['status'], 'pending')
            self.assertEqual(by_id[stale['id']]['error'], 'lease_expired_recovered')
            self.assertEqual(by_id[fresh['id']]['status'], 'running')

    def test_ast_probes_and_ops_apply_revision(self):
        import pathlib, freeform_ast_guard as fg
        self.assertEqual(fg._validate_freeform_ast('x = bpy.path._os.environ'), 'disallowed_attr:_os')
        self.assertEqual(fg._validate_freeform_ast("__builtins__.eval('1')"), 'disallowed_call:__builtins__')
        self.assertEqual(fg._validate_freeform_ast('f = open'), 'disallowed_call:open')
        srv_src = (pathlib.Path(__file__).resolve().parent.parent / 'scripts' / 'storyboard_server.py').read_text(encoding='utf-8')
        self.assertIn("/api/ops/apply", srv_src)
        self.assertIn("'rev_conflict'", srv_src)

    def test_ops_apply_end_to_end_rev_conflict(self):
        import http.server, json, threading, urllib.error, urllib.request
        tok = getattr(ss, 'TOKEN', None) or getattr(ss, 'STUDIO_TOKEN', None) or getattr(ss, 'SESSION_TOKEN', '')
        srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), ss.StoryboardHandler)
        port = srv.server_address[1]
        th = threading.Thread(target=srv.serve_forever, daemon=True)
        th.start()
        def _post(path, payload):
            data = json.dumps(payload).encode('utf-8')
            req = urllib.request.Request(f'http://127.0.0.1:{port}{path}', data=data, headers={'Content-Type': 'application/json', 'Host': f'127.0.0.1:{port}', 'X-Studio-Token': str(tok)}, method='POST')
            try:
                with urllib.request.urlopen(req, timeout=5) as r:
                    return r.status, json.loads(r.read().decode('utf-8'))
            except urllib.error.HTTPError as e:
                return e.code, json.loads(e.read().decode('utf-8'))
        try:
            pk = '_t_ops_e2e'
            c0, _ = _post('/api/state', {'project': pk, 'state': {'nodes': [{'id': 'n1', 'x': 1, 'y': 2, 'txt': 'a'}, {'id': 'n2', 'x': 5, 'y': 6, 'txt': 'b'}], 'edges': [['n1', 'n2']]}})
            self.assertEqual(c0, 200)
            with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/state?project={pk}', timeout=5) as rg:
                r0 = int(json.loads(rg.read().decode('utf-8'))['state']['rev'])
            self.assertGreaterEqual(r0, 1)
            c1, d1 = _post('/api/ops/apply', {'project': pk, 'expected_rev': r0, 'op': {'type': 'set_text', 'node_id': 'n1', 'txt': 'updated'}})
            self.assertEqual((c1, d1.get('rev')), (200, r0 + 1))
            c_cf, d_cf = _post('/api/ops/apply', {'project': pk, 'expected_rev': r0, 'op': {'type': 'move_node', 'node_id': 'n1', 'x': 9, 'y': 9}})
            self.assertEqual((c_cf, d_cf.get('error')), (409, 'rev_conflict'))
            c2, d2 = _post('/api/ops/apply', {'project': pk, 'expected_rev': r0 + 1, 'op': {'type': 'move_node', 'node_id': 'n1', 'x': 10.5, 'y': 20.25}})
            self.assertEqual((c2, d2.get('rev')), (200, r0 + 2))
            c3, d3 = _post('/api/ops/apply', {'project': pk, 'expected_rev': r0 + 2, 'op': {'type': 'delete_node', 'node_id': 'n1'}})
            self.assertEqual((c3, d3.get('deleted'), d3.get('rev')), (200, True, r0 + 3))
            with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/state?project={pk}', timeout=5) as rg2:
                self.assertEqual(json.loads(rg2.read().decode('utf-8'))['state'].get('edges'), [])
        finally:
            srv.shutdown()
            srv.server_close()

    def test_capabilities_endpoint_portable(self):
        import http.server, json, threading, urllib.request
        srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), ss.StoryboardHandler)
        port = srv.server_address[1]
        th = threading.Thread(target=srv.serve_forever, daemon=True)
        th.start()
        try:
            with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/capabilities', timeout=6) as r:
                d = json.loads(r.read().decode('utf-8'))
            self.assertEqual(r.status, 200)
            self.assertTrue(d.get('ok'))
            for k in ('ollama', 'blender', 'trellis'):
                self.assertIn(k, d)
                self.assertIsInstance(d[k], dict)
                self.assertIn('ok', d[k])
        finally:
            srv.shutdown()
            srv.server_close()

    def test_helpers_defined_above_main(self):
        import ast as _a, pathlib as _p
        src = (_p.Path(__file__).resolve().parent.parent / 'scripts' / 'storyboard_server.py').read_text(encoding='utf-8')
        tree = _a.parse(src)
        main_ln = next(n.lineno for n in tree.body if isinstance(n, _a.If) and '__main__' in _a.unparse(n.test))
        defs = {n.name: n.lineno for n in _a.walk(tree) if isinstance(n, _a.FunctionDef)}
        for fn in ('_find_blender_exe', '_ollama_base_url', '_list_ollama_models', '_pick_installed_ollama_model'):
            self.assertIn(fn, defs)
            self.assertLess(defs[fn], main_ln, f'{fn} must be defined before __main__')

    def test_closed_t4_chains_behavioral(self):
        import http.server, json, shutil, tempfile, threading, urllib.error, urllib.request
        import studio_job_queue as jq
        with tempfile.TemporaryDirectory() as td:
            qp = pathlib.Path(td) / 'q.json'
            j1 = jq.enqueue_job('n1', tool='auto', path=qp, project='p1', linked='lk1')
            j2 = jq.enqueue_job('n2', tool='auto', path=qp, project='p2', linked='lk2')
            self.assertEqual(jq.remove_job(j2['id'], path=qp), 1)
            done = jq.drain_queue(lambda _j: {'ok': False, 'error': 'sim_fail'}, path=qp, max_jobs=4, project='p1')
            self.assertEqual(len(done), 1)
            self.assertEqual(done[0]['status'], 'failed')
            self.assertEqual(done[0]['id'], j1['id'])
        tok = getattr(ss, 'TOKEN', None) or getattr(ss, 'STUDIO_TOKEN', None) or getattr(ss, 'SESSION_TOKEN', '')
        srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), ss.StoryboardHandler)
        port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        seal_dir = ss.STUDIO_ROOT / 'projects' / '_t_sealed_proj'
        def _post(path, payload):
            req = urllib.request.Request(f'http://127.0.0.1:{port}{path}', data=json.dumps(payload).encode('utf-8'), headers={'Content-Type': 'application/json', 'Host': f'127.0.0.1:{port}', 'X-Studio-Token': str(tok)}, method='POST')
            try:
                with urllib.request.urlopen(req, timeout=5) as r:
                    return r.status, json.loads(r.read().decode('utf-8'))
            except urllib.error.HTTPError as e:
                return e.code, json.loads(e.read().decode('utf-8'))
        try:
            c_ok, d_ok = _post('/api/state', {'project': '_t_rev_snap', 'state': {'nodes': [], 'edges': []}})
            self.assertEqual(c_ok, 200)
            c_st, d_st = _post('/api/state', {'project': '_t_rev_snap', 'expected_rev': int(d_ok['rev']) - 1, 'state': {'nodes': [{'id': 'bad'}], 'edges': []}})
            self.assertEqual((c_st, d_st.get('error')), (409, 'rev_conflict'))
            seal_dir.mkdir(parents=True, exist_ok=True)
            (seal_dir / 'project_lock.json').write_text(json.dumps({'sealed': True}), encoding='utf-8')
            c_lk, d_lk = _post('/api/state', {'project': '_t_sealed_proj', 'state': {'nodes': [], 'edges': []}})
            self.assertEqual((c_lk, d_lk.get('error')), (423, 'project_sealed'))
        finally:
            shutil.rmtree(seal_dir, ignore_errors=True)
            srv.shutdown()
            srv.server_close()

    def test_boundary_edge_tuples_and_ledgers(self):
        import json, pathlib, re
        rt = pathlib.Path(__file__).resolve().parent.parent
        html = (rt / 'out' / 'spatial_storyboard_studio.html').read_text(encoding='utf-8')
        assert not re.search(r'edges\.push\(\s*\{\s*a\s*:', html), 'edges must use [from, to] tuples'
        assert (rt / 'scripts' / 'trellis_batch.py').is_file()
        assert (rt / 'scripts' / 'trellis_stub_example.py').is_file()
        assert (rt / 'scripts' / 'blender_motion_clip.py').is_file()
        sf = rt / 'ledgers' / 'storyboard_state.json'
        if sf.is_file():
            db = json.loads(sf.read_text(encoding='utf-8-sig'))
            for pk, pv in (db.get('projects') or {}).items():
                for e in (pv.get('edges') or []):
                    assert isinstance(e, list) and len(e) == 2, f'bad edge in {pk}: {e!r}'
        qf = rt / 'ledgers' / 'studio_job_queue.json'
        if qf.is_file():
            for row in json.loads(qf.read_text(encoding='utf-8-sig')):
                for k in ('id', 'node_id', 'tool', 'status'):
                    assert k in row, f'missing queue key {k}: {row!r}'


    def test_puffer_env_stub_reset_step_respawn(self):
        import puffer_env_stub as pe
        env = pe.StoryboardUnitEnv({'hp': 10.0, 'respawn_s': 0.5}, dt=0.25)
        obs0, _ = env.reset(7)
        assert len(obs0) == 7
        obs1, _, _, _, info1 = env.step((0.1, 0.2, 1.0, 12.0))
        assert info1.get('respawning') is True and obs1[6] == 1.0
        env.step((0.0, 0.0, 0.0, 0.0))
        obs3, _, _, _, _ = env.step((0.0, 0.0, 0.0, 0.0))
        assert obs3[6] == 0.0








if __name__ == "__main__":
    unittest.main()
