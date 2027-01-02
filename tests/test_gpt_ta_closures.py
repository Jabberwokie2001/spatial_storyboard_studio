import pathlib, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
class TestGptTaClosures(unittest.TestCase):
    def test_seal_routes_and_queue_exec_guard(self):
        srv = (ROOT / 'scripts' / 'storyboard_server.py').read_text(encoding='utf-8')
        for route in ('/api/queue/remove', '/api/environment', '/api/notes/spatial', '/api/placements', '/api/project_move', '/api/slice_disk', '/api/agent_step', '/api/best_ball', '/api/draft_winner', '/api/draft_delete'):
            self.assertIn(route, srv)
        self.assertIn("'error': 'project_sealed'", srv)
        self.assertIn("'project': _pk_q", srv)
    def test_diorama_no_legacy_global_promo_fallback(self):
        dio = (ROOT / 'out' / 'sky_mmo_iso_diorama.html').read_text(encoding='utf-8')
        self.assertNotIn("|| localStorage.getItem('aether_storyboard_promoted_v1')", dio)
    def test_allow_primitive_param_checked(self):
        msh = (ROOT / 'scripts' / 'iterative_mesh_step.py').read_text(encoding='utf-8')
        self.assertIn('if not allow_primitive:', msh)
        self.assertNotIn('allow_primitive_fallback', msh)
    def test_cockpit_typed_rules_fail_closed_and_rescale_plume(self):
        ckp = (ROOT / 'out' / 'simmra_fighter_cockpit.html').read_text(encoding='utf-8')
        self.assertIn("wh !== 'always' && wh !== 'near_player'", ckp)
        self.assertIn('m._unsupported_rules', ckp)
        self.assertIn('window._attachPlume(ag.obj, m.plume, m.plume_scale)', ckp)
if __name__ == '__main__':
    unittest.main()
