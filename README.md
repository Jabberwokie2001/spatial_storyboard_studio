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

## End-to-End Asset Workflow
1. Spawn a seeded 8-asset sheet from the top **Spawn** control (`Spawn: Flyer 8-pack` or `Spawn: NPC 8-pack`), which runs `scripts/flyer_forge.py` or `scripts/npc_forge.py` headless in Blender and saves the sheet PNG and `.glb` meshes under `out/flyer_out/` or `out/npc_out/`.
2. Click **Slice 4x2** on `flyer_tech_sheet.png` or `npc_cryo_sheet.png` to split the sheet into 8 individual cards mapped to their matching `.glb` paths.
3. Select a card operation (`auto`, `blender-freeform`, `stencil-lock`, `crop-right`, `cleanup`, `attachments`, `zones`, or `amber-zones`) and run **Agent Step** (AST-allowlisted before Blender execution; unresolved failures log to `out/inbox/failed/<sid>.json`).
4. Run **Best Ball** to evaluate candidate lanes against `_quality_gate` (triangle budget, flatness, degenerate/duplicate faces, finite normals, and `min_iou=0.35` on pitched `elev_rad=0.45` `visual_hull` strips), then promote the winner.

## Running Tests
```powershell
python tests/test_studio_invariants.py -v
```
