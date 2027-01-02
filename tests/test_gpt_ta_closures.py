import pathlib, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
class TestGptTaClosures(unittest.TestCase):
    maxDiff = 200
    def test_seal_routes_and_queue_exec_guard(self):
        combined = '\n'.join((ROOT / 'scripts' / f).read_text(encoding='utf-8') for f in ('storyboard_server.py', 'project_seal.py', 'queue_routes.py'))
        for route in ('/api/queue/remove', '/api/environment', '/api/notes/spatial', '/api/placements', '/api/project_move', '/api/slice_disk', '/api/agent_step', '/api/best_ball', '/api/draft_winner', '/api/draft_delete'):
            self.assertTrue(route in combined, f'missing route: {route}')
        self.assertTrue("'error': 'project_sealed'" in combined, 'missing project_sealed error')
        qr = (ROOT / 'scripts' / 'queue_routes.py').read_text(encoding='utf-8')
        self.assertTrue("'project': pk" in qr, 'missing resolved project in queue_routes.py')
    def test_diorama_no_legacy_global_promo_fallback(self):
        dio = (ROOT / 'out' / 'sky_mmo_iso_diorama.html').read_text(encoding='utf-8')
        self.assertFalse("|| localStorage.getItem('aether_storyboard_promoted_v1')" in dio, 'global fallback still present')
    def test_allow_primitive_param_checked(self):
        msh = (ROOT / 'scripts' / 'iterative_mesh_step.py').read_text(encoding='utf-8')
        self.assertTrue('if not allow_primitive:' in msh and 'allow_primitive_fallback' not in msh, 'allow_primitive mismatch')
    def test_cockpit_typed_rules_fail_closed_and_rescale_plume(self):
        ckp = (ROOT / 'out' / 'simmra_fighter_cockpit.html').read_text(encoding='utf-8')
        self.assertTrue("wh !== 'always' && wh !== 'near_player'" in ckp and 'm._unsupported_rules' in ckp, 'missing fail-closed when guard')
        self.assertTrue('window._attachPlume(ag.obj, m.plume, m.plume_scale)' in ckp, 'missing live plume rescale')
if __name__ == '__main__':
    unittest.main()
