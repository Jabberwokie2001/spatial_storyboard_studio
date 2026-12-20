# Contributing

## Local Setup
1. Install Python dependencies from `requirements.txt` (`pillow==13.0.0`, `numpy==2.5.5`, `trimesh==5.2.5`, `scipy==1.18.1`).
2. Install Blender (`bpy` / `bmesh`) on Windows via `./setup_deps.ps1`, or on macOS/Linux install Blender from your package manager and set `BLENDER_EXE` if it is not on `PATH`.
3. Start `python scripts/storyboard_server.py` and open `http://127.0.0`.

## Checks Before Opening a Pull Request
```powershell
python -m py_compile scripts/storyboard_server.py scripts/best_ball_drafts.py scripts/iterative_mesh_step.py scripts/visual_hull_carver.py
python tests/test_studio_invariants.py -v
```

## Scope & Conventions
- Keep the core studio (`out/spatial_storyboard_studio.html`, `scripts/storyboard_server.py`) project-agnostic; place game-specific schemas or assets under `out/library/<group>/`.
- Any new import or operator permitted in generated Blender scripts must be reviewed in `_validate_freeform_ast` and covered by a unit test in `tests/test_studio_invariants.py`.
