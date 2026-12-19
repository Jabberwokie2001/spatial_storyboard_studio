# Spatial Storyboard Studio

A local workspace to gather, slice, generate, iterate, and inspect visual assets on an infinite card canvas.
Built for game asset workflows (2D concept sheets, 8-direction pre-rendered sprite strips, and procedural `.glb` meshes), and general enough for interactive scenes, storyboards, and visual prototyping outside games.

## Dependencies
- Python packages (`requirements.txt`): `pillow`, `numpy`, `trimesh`, `scipy`
- External tools (installed via `setup_deps.ps1`, not bundled as binaries): Blender (`BlenderFoundation.Blender` via `winget`) and optional local Ollama models for text/card synthesis

## Quick Start
1. Run `./setup_deps.ps1` to install Python packages and Blender.
2. Optionally set `STUDIO_ROOT` (defaults to the repository root) and `BLENDER_EXE` (path to the Blender binary if not on `PATH` or in the default Windows install folder).
3. Start `python scripts/storyboard_server.py` and open `http://127.0.0.1:8090/spatial_storyboard_studio.html`.
