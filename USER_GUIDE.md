# User Guide — Spatial Storyboard Studio

Spatial Storyboard Studio is an open-source local prototype connecting three views over the same assets and placements:

1. **Storyboard Canvas** (`out/spatial_storyboard_studio.html`) — gather images, slice 4x2 contact sheets, clean backgrounds, iterate cards, and approve winners.
2. **Sector Diorama** (`out/sky_mmo_iso_diorama.html`) — paint sparse terrain overrides (`stone`, `grate`, `moss`, `water`) on the single `100x100` Diorama coordinate grid, place objects, and publish to `/api/placements`.
3. **Three.js Cockpit** (`out/simmra_fighter_cockpit.html`) — fly through placed models and slalom hoops with native `THREE.GLTFLoader`, `?sector=` filtering, and proximity `zone()` rule checks.

## What Works Out of the Box vs. Optional Extras

| Capability | Works with Python + browser only? | Extra requirement |
| --- | --- | --- |
| Card canvas, drag/collapse top & bottom bars, `Layer: draft / final / overlay` | Yes | None |
| Border-median white-background `Prep` (`/api/image_prep`) | Yes | `pillow`, `numpy` (in `requirements.txt`) |
| 100x100 Diorama tile editing, `localStorage` persistence, `/api/placements` publish | Yes | None |
| Three.js cockpit flight with bundled `flyer_out/FLY_tech_*.glb` meshes | Yes | None (`three.min.js` and `GLTFLoader.js` are bundled) |
| Headless `blender-freeform` mesh scripts | No | Local Blender install (`BLENDER_EXE`) |
| Local card synthesis and 2D vision briefs | No | Local Ollama server and models |
| Offline image-to-3D (`trellis`) | No | Separate local `C:\tools\trellis_venv` + `C:\tools\trellis_to_glb.py` setup |

## Core Controls

- **Canvas (`http://localhost:8091/spatial_storyboard_studio.html`):**
  - Click any card's `Prep`, `Agent Step`, or `Best Ball` button to branch a child card directly from that card (you can rework any earlier card, not only the newest one). Single generated cards spawn beside the parent in a 3-row column (`+310px` X, `360px` Y step, wrapping every 3 rows, skipping occupied slots), and `sprite-8dir` slices the turntable strip into 8 separate view cards (`0deg` to `315deg` in `45deg` steps) laid out in a `4x2` grid beside the parent.
  - Click `Approve` on a card to mark it ready, then cycle `Layer: draft` -> `final` -> `overlay` in the top bar to hide or dim working drafts.
  - Drag the top or bottom bar by empty space (or click `_` on either bar) to keep the left `LIBRARY` drawer clear.
- **Diorama (`http://localhost:8091/sky_mmo_iso_diorama.html`):**
  - Select `TILE:stone`, `TILE:grate`, `TILE:moss`, or `TILE:water` to paint terrain overrides (saved in `localStorage` under `tile_overrides`).
  - Publish placements to `ledgers/sky_mmo_scene_placements.json` (`POST /api/placements`) and jump directly into `simmra_fighter_cockpit.html?sector=<sector>`.
- **Cockpit (`http://localhost:8091/simmra_fighter_cockpit.html`):**
  - Click the canvas for pointer-lock steering, use `I`/`K` for pitch, `Y`/`U` for roll/bank, `H`/`J` for yaw, `8`/`7` for throttle (`6` zeroes throttle), `T` for rocket, `9` to reset, `0` to toggle cockpit vs. chase camera, and `G` to swap city block sets (OS modifier chords are ignored so `Win+Shift+S` does not interfere).
  - Pass `?glb=<relative-path>` to inspect a specific mesh or `?sector=<sector>` to filter `/api/placements`.

## Prototype Expectations

- This is a local-first experimental workbench bound to `127.0.0.1:8091`, not a hosted multi-user app.
- Shared entity normalization lives in `scripts/scene_schema.py` (`SCENE_VERSION = 1`), while `out/sky_mmo_cockpit.html` remains in the repo as a legacy prototype alongside the native Three.js cockpit.
- Run `python -m pytest tests/test_studio_invariants.py -q` after edits to confirm schema, palette, and ledger invariants remain green.

## 3D Extrusion, Refinement & Multi-View Baking
- **Prep (`/api/image_prep`):** Cleans backgrounds and enhances contrast while keeping the original canvas framing and enforcing an `8%` minimum white border floor for downstream image-to-3D extraction.
- **2D-to-3D mesh generation:** Run `trellis` (external image-to-3D via `TRELLIS_PYTHON` / `TRELLIS_SCRIPT` kept warm across batches by `scripts/trellis_batch.py --serve 300`, adapter contract in `scripts/trellis_stub_example.py`, optional `max_tris` decimation; static `.glb` outputs can also feed headless Blender for keyframe or armature animation export), `blender-freeform`, or `stencil-lock` to build `.glb` meshes.
- **Texture & multi-view round-trip:** Run `sprite-8dir` to render 8 lit `320x320` headless Blender EEVEE views (`scripts/blender_8dir_render.py`), edit any view card in 2D, and run `bake-8dir` (`scripts/bake_8dir_to_glb.py`) to bake normal-weighted colors back onto the `.glb`.
- **Per-card artifact folders:** Outputs under `out/cards/<stem>/` are tracked in `manifest.json` and inspected or pruned via `GET/POST /api/cards/manifest` (`X-Studio-Confirm: delete`).

## Declarative Mechanics Cards & Cockpit Controls
- **Per-card rule fields (data-only, no code execution on promotion):** Link a plain `key=value` rules card to any visual card before clicking **Approve** and **Promote to Diorama**: `role=building|craft`, `domain=air|ground|water|amphibious`, `max_slope`, `speed`, `patrol=hoops|orbit`, `home_x`, `home_z`, `zone_r`, `min_alt`, `max_alt`, `group`, `react_group`, `react=flee|chase|avoid`, `react_r`, `idle_sep`, `chase_sep`, `leash_r`, `fire_r`, `lock_s`, `cooldown_s`, `frag_r`, `hp`, and `plume` (`amber`, `cyan`, or `violet`).
- **Independent copies:** Each dropped copy of a promoted card tracks its own position, velocity, `mode` (`patrol`, `chase`, `targeting`, `launching`, `flee`, `avoid`, `frag`), `hp`, and observation vector (`obs`), spreading out by `idle_sep`, grouping to `chase_sep` during pursuit, and returning home past `leash_r`.
- **Cockpit overlays:** Press `P` for the world/asset editor (`Water+/-`, `Day/Dusk/Moon/Night`, `Overcast/Rain/Snow/Clear` weather saved via `/api/environment`, terrain height slider, `+Tree`, `X/Z/Yaw/Scale/Up/Dn`, `+Note` to `POST /api/notes/spatial`, `Save` to `POST /api/placements`), `D` to pause/resume autonomous units, `M` for live `FPS`, frame `ms`, draw calls, triangles, geometries/textures, and agent count, or click any object in the viewport to inspect its live `mode`, `hp`, and parsed rules (locked target units also show a billboarded 3D reticle from an 8-ring pool).

## Seed Asset Sourcing & Rights Note
_Practical workflow note, not legal advice._
- **Personal study vs. redistribution:** Local private exploration carries different constraints than publishing or selling a game or asset pack; verify rights on every input before distributing outputs (rules vary by jurisdiction, including Canada's *Copyright Act* fair-dealing provisions and U.S. fair-use factors).
- **2D inputs derived into 3D:** Extruding or projecting a protected 2D image onto a `.glb` (via `trellis` or `bake-8dir`) does not automatically clear rights in the underlying work, especially when recognizable expression or pixel textures carry over. Original sketches, public-domain / CC0 sources, and explicitly licensed packs avoid that ambiguity.
- **Provider folders instead of manual per-card tags:** Drop cloud downloads directly into `out/library/google_free/`, `out/library/chatgpt_free/`, or `out/library/grok_free/` (and keep own sketches or CC0 packs in separate folders such as `out/library/own/` or `out/library/cc0/`). The folder name records the source tier and the file timestamp records the date automatically, with downstream `Prep`, `sprite-8dir`, and `bake-8dir` outputs tracing back to the seed card.
- **Recorded terms checks (2026-12-26):** SpaceXSI Consumer Terms extract (`https://spacexsi.com`, updated Oct 27, 2026) retains user ownership of `User Content` while requiring permission/attribution per Brand Guidelines and allowing AI-generated disclosures (logged-in accounts include a training opt-out); pasted ChatGPT summary notes commercial output use on Free and paid tiers and prohibits representing AI output as human-generated. Re-check live provider terms before commercial distribution.

- **Optional terrain PBR maps (`out/assets/materials/`):** Drop tileable `<stem>_diff.png`, `<stem>_nor_gl.png`, and `<stem>_rough.png` (`forest_floor` default, `rock_face` on `map=chester_ns`) baked via `xirtus/Mapsynth` (`MPL-2.0`, `cargo run --release -- gen --out out/ --mats rock_face,forest_floor`) or CC0 Poly Haven scans; Cockpit tiles them `24x24` automatically and falls back to vertex colors + bump when absent.
- **Seasonal flora palettes:** `scripts/flora_season_recipes.py` defines `SEASON_PALETTES` (`spring`, `summer`, `autumn`, `winter`) across 3 trees, 4 shrubs, and 2 grasses.
