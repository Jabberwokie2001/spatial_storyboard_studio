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
        good = "import bpy, bmesh, sys\nbpy.ops.mesh.primitive_cube_add()\n"
        self.assertEqual(ss._validate_freeform_ast(good), "")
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


if __name__ == "__main__":
    unittest.main()
