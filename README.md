# Spatial Storyboard Studio

A local workspace to gather, slice, generate, iterate, and inspect visual assets on an infinite card canvas.
Built for game asset workflows (2D concept sheets, 8-direction pre-rendered sprite strips, and procedural `.glb` meshes), and general enough for interactive scenes, storyboards, and visual prototyping outside games.

## Dependencies
- **Python 3.12+** and packages (`requirements.txt`): `pillow`, `numpy`, `trimesh`, `scipy`
- External tools (installed via `setup_deps.ps1`, not bundled as binaries): Blender (`BlenderFoundation.Blender` via `winget`) and optional local Ollama models for text/card synthesis

## Quick Start
1. Run `./setup_deps.ps1` (Windows) or `./setup_deps.sh` (macOS/POSIX) to install Python packages and Blender.
2. Optionally set `STUDIO_ROOT` (defaults to the repository root), `BLENDER_EXE` (path to the Blender binary if not on `PATH` or in the default Windows install folder), `TRELLIS_PYTHON` / `TRELLIS_SCRIPT` (optional overrides for offline TRELLIS; kept warm across batches by `scripts/trellis_batch.py --serve 300`, with the adapter contract shown in `scripts/trellis_stub_example.py`), and `STUDIO_VISION_MODEL` (Ollama vision model used by `scripts/seed_brief.py` for 2D seed briefs; defaults to `qwen3.5:4b`).
3. Start `python scripts/storyboard_server.py` and open `http://127.0.0.1:8091/spatial_storyboard_studio.html`.


See [USER_GUIDE.md](USER_GUIDE.md) for a newcomer walkthrough of the Canvas, Diorama, and Three.js Cockpit views, controls, and optional dependencies.

## End-to-End Asset Workflow
1. Upload or slice 2D asset sheets into per-card PNGs, then run `Prep` and `trellis` (or `blender-freeform`) to generate `.glb` meshes.
2. Click **Slice 4x2** on `flyer_tech_sheet.png` or `npc_cryo_sheet.png` to split the sheet into 8 individual cards mapped to their matching `.glb` paths.
3. Select a card operation (`auto`, `trellis` (offline image-to-3D via `C:\tools\trellis_to_glb.py` with optional `max_tris` Open3D quadric decimation), `blender-freeform` — which reads attached 2D seed images via `scripts/seed_brief.py` for dominant RGB palette, bounds, and JSON part briefs — `sprite-8dir` (`320x320` headless Blender EEVEE turntable views via `scripts/blender_8dir_render.py`), `bake-8dir` (normal-weighted 8-view bake via `scripts/bake_8dir_to_glb.py`), `stencil-lock`, `cleanup`, `attachments`, `zones`, or `amber-zones`) and run **Agent Step** (AST-allowlisted before Blender execution; unresolved failures log to `out/inbox/failed/<sid>.json`).
4. Run **Best Ball** to evaluate candidate lanes against `_quality_gate` (triangle budget, flatness, degenerate/duplicate faces, finite normals, and `min_iou=0.35` on pitched `elev_rad=0.45` `visual_hull` strips), then promote the winner.

## User Guide: Feature Intent & Input Paths
### Three Ways to Bring Assets In
- **Cloud LLM seed assets & guidance:** Generate concept sheets, turnaround references, or JSON rule tables in a cloud chat window, save them into `out/library/<group>/` (or use `+ Upload`), and refine them locally. You can also share `out/inbox/failed/<sid>.json` packets or card text with a cloud LLM when tuning prompts or themes.
- **Text-to-asset on disk with local weights:** Describe a subject on a card, optionally pick `arch`, `color`, and `shape` overrides in the `LIBRARY` drawer (`scripts/llm_vocab.py`), and run **Agent Step** (`blender-freeform` or `stencil-lock`) with local Ollama weights plus headless Blender to produce `.glb` meshes and `<stem>.meta.json` sidecars.
- **Personal art, sketches, and photos:** Drop `.png`, `.jpg`, `.jpeg`, `.webp`, or `.glb` files into `out/library/<group>/` via File Explorer or upload them from the `LIBRARY` drawer, then use per-card **Prep** to boost contrast, threshold backgrounds to alpha, and crop tightly before iterating.

### Controls at a Glance
- **`LIBRARY` drawer (`+ Group`, `+ Table`, opacity & resize):** Drag the right edge to resize, adjust panel opacity, manage folder-backed groups under `out/library/`, and add project-agnostic `key=value` JSON cards.
- **Spawn & `Slice 4x2`:** Generate 8-asset contact sheets (`4` columns by `2` rows) for `tech`, `ufo`, `bio`, `cryo`, `desert`, or `volcanic` families and split them into 8 cards linked to their matching `.glb` paths.
- **Per-card `Prep`, `3D`, and `Agent Step`:** Clean up a card's image (`Prep`), toggle an interactive preview on `.glb` cards (`3D`), or run an AST-gated step (`Agent Step`) with automatic failure logging to `out/inbox/failed/`.

## Design Intent & Care
This tool is built to stay calm, legible, and forgiving during long creative sessions:
- **Explicit pacing:** Generation and prep steps run only when triggered—no surprise background daemons mutating files on disk.
- **Non-destructive iteration:** Per-card `Prep` and `Slice 4x2` spawn child cards while keeping source assets untouched, and unresolved runs log to `out/inbox/failed/<sid>.json`.
- **Plain error reporting:** Failed steps surface error details directly on the card note instead of stalling silently.
- **Comfortable workspace controls:** Resizable drawers, adjustable opacity, `:focus-visible` outlines, `aria-label` attributes, and inline inputs support varied setups without forced pop-up dialogs.

- **Compute & token efficiency:** Favor reusable offline recipes (`llm_vocab.py`), small local models, and 2D sheet slicing before spending extra inference or GPU cycles.
- **Human-in-the-loop pacing:** Keep deliberate checkpoints between steps so exploration stays legible, fast to fail softly, and easy to steer.
- **Shared openly (`MIT`):** Published so others can reuse the scaffolding, customize visual assets and worlds at low cost, and build from working pieces instead of starting over—be safe and have fun.

## Scope & External Adapters
- This MIT repository is an intentional clean-room export of the standalone local workbench (`storyboard_server.py`, Canvas, Diorama, and Three.js Cockpit).
- Project-specific and cross-system integrations—including multi-node task routing, formal verification harnesses (`Lean 4` / `Z3`), regional GIS/digital-twin adapters, and native `Rust`/C-ABI simulation kernels—live in a separate workspace and connect only through local files or HTTP routes.

## Running Tests
```powershell
python tests/test_studio_invariants.py -v
```

## Per-Card Folders, Cockpit Controls & Third-Party Credits
- **Per-card artifact folders:** `Prep` and `bake-8dir` write under `out/cards/<stem>/` with `manifest.json`, inspected and pruned via `GET/POST /api/cards/manifest`.
- **Three.js Cockpit (`out/simmra_fighter_cockpit.html`):** Procedural terrain/water/instanced trees, `P` world/asset editor (`Water+/-`, `Day/Dusk/Moon/Night`, `Overcast/Rain/Snow/Clear` weather persisted via `/api/environment`, terrain slider, `+Tree`, `X/Z/Yaw/Scale/Up/Dn`, `+Note`, `Save` to `POST /api/placements`), `D` autonomous group and combat behaviors driven by declarative card `key=value` fields (`role`, `domain`, `patrol`, `group`, `react_group`, `react`, `idle_sep`, `chase_sep`, `leash_r`, `fire_r`, `lock_s`, `cooldown_s`, `frag_r`, `hp`, `plume`) with pooled bolts/sparks/rings and target-side 3D lock-on reticles, click raycast inspection, and `M` performance readout.
- **Third-party attributions:** See [REFERENCES.md](REFERENCES.md) for bundled Three.js/`GLTFLoader` and optional external dependencies (Blender, Ollama, Microsoft TRELLIS, and Open3D).

## Legend / Stylus Accessibility & Evidence Tiers
- **Canvas `Legend / Stylus` pill (`Alt+L`):** Fixed bottom-left control across every project (never stored in `state.nodes`) with stylus/pointer reminders and persisted toggles (`Large text`, `High-contrast outlines`, `Reduce motion`).
- **Scoped goals:** Separate checks for the outer harness, the studio maker (`tests/test_studio_invariants.py`, `node --check`, `max_tris` clamping, `(project, map/sector)` binning), and exported projects/maps (`scripts/puffer_env_stub.py`, `out/tree_study_001.html`).
- **Evidence classes:** Tag claims as `src` (external docs/references), `obs` (measured test/benchmark outputs), or `ass` (untested hypotheses pending runtime verification).

- **Optional terrain PBR maps (`out/assets/materials/`):** Drop tileable `<stem>_diff.png`, `<stem>_nor_gl.png`, and `<stem>_rough.png` (`forest_floor` default, `rock_face` on `map=chester_ns`) baked via `xirtus/Mapsynth` (`MPL-2.0`, `cargo run --release -- gen --out out/ --mats rock_face,forest_floor`) or CC0 Poly Haven scans; Cockpit tiles them `24x24` automatically and falls back to vertex colors + bump when absent.

## Local Procedural Generators, Scale Contract & Live Bot Tail
- **Coordinate contract (`scripts/world_scale_contract.py`):** `1.0 u = 1.0 m` float world coordinates (`0.001 m` saved precision), `200.0 m` macro sectors, `1.0 m` nav/terrain samples, and `1.75 m` human NPC reference height.
- **Buildings & PBR maps:** `scripts/generate_starter_buildings.py` (4 presets), `scripts/detailed_building_surfaces.py` + `scripts/export_articulated_building.py` (`1,060` boxes / `~12.7k` tris across `5` PBR buckets), and `scripts/bake_procedural_pbr_maps.py` (tileable `_diff`, `_rough`, `_nor_gl` maps under `out/assets/materials/`).
- **Flora, rigs & craft:** `scripts/generate_biome_pack.py` (`georgian_bay`, 12 species), `scripts/generate_chester_ns_pack.py` (`chester_ns`, 12 species), `scripts/generate_hero_leaf_tree.py` (`18,000`-leaf open-grown crown), `scripts/flora_prompt_recipe.py` (slider & plain-English nudges), `scripts/generate_dragon_rig.py`, and `scripts/generate_craft_rig.py` (local spacecraft/drone PBR generator paired with `scripts/blender_motion_clip.py`).
- **Live Canvas bot feed (`Alt+B`):** Bottom-right `Bots done/total` pill polls `GET /api/bot_tail` for queue counts and the last `4 KB` / `28` lines of `STUDIO_BOT_LOG` (defaults to `out/live_clankers.log`).

## Portable Backend Detection & Code-Only / macOS Options

- **Live capability probe (`GET /api/capabilities`):** Reports availability for `ollama` (installed tags via `OLLAMA_HOST`, default `http://127.0.0.1:11434`, timeout via `OLLAMA_TIMEOUT`, default `120` s), `blender` (including `/Applications/Blender.app/Contents/MacOS/Blender` on macOS), and `trellis` (`TRELLIS_SCRIPT`). The Canvas model selector populates from installed local tags and attaches missing-backend tooltips when optional tools are absent.
- **Code-only and macOS 3D adapters:** Core Canvas, `Slice 4x2`, `Prep`, Diorama, Three.js Cockpit, and procedural `trimesh` / `numpy` / `scipy` generators run on CPU without a GPU or local LLM. On Apple Silicon macOS, point `TRELLIS_SCRIPT` at a lightweight CLI wrapper (such as TripoSR on PyTorch `mps`) matching `<py> <script> <src_img> <out_glb> <seed> <max_tris>`.
- **Fresh-clone assets:** Binary `.glb` meshes and generated contact sheets are produced locally (not tracked in git); start from **Spawn** / **+ Upload** or run the local generators under `scripts/`.
