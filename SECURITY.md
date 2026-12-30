# Security Policy

## Threat Model & Local Boundary
- **Loopback-only local tool:** `scripts/storyboard_server.py` is designed for single-user local execution (`127.0.0.1:8091`), not direct public internet exposure.
- **Path & symlink containment:** File reads, writes, `/api/library` scans, and `/api/image_prep` targets are resolved and checked to remain inside `OUT` (skipping symlinks).
- **Defense-in-depth on generated Blender Python:** `_validate_freeform_ast` restricts imports to `bpy`, `bmesh`, `math`, `mathutils`, and `llm_vocab`, blocks banned builtins and dunder attributes, and rejects `bpy.ops.wm.*`, `bpy.ops.script.*`, and `bpy.ops.preferences.*`. Treat `_validate_freeform_ast` as a static lint rather than a sandbox: indirect bindings (such as aliasing `open` or indexing `__builtins__`) can bypass AST node checks, so it is **not** a substitute for an OS sandbox or container.
- **Upload & project-folder bounds:** `/api/image_prep` restricts inline `data:image/` inputs to `png`, `jpg`, and `webp` up to `8 MB` and `40,000,000` decoded pixels before NumPy allocation, and `/api/project_move` resolves all targets inside `OUT/projects/<project>/`.
- **Loopback request binding:** Requests must match `Host: 127.0.0.1:<port>` or `localhost:<port>`, and `POST` routes require the per-launch `X-Studio-Token` header injected into served HTML pages.

- **Declarative unit mechanics (no promotion-time code execution):** Cockpit unit behaviors (`role`, `domain`, `max_slope`, `speed`, `patrol`, `group`, `react_group`, `react`, `idle_sep`, `chase_sep`, `leash_r`) are parsed strictly as allowlisted `key=value` data fields rather than executing model-generated code on promotion.
- **Confirmed artifact pruning:** `POST /api/cards/manifest` deletes a folder under `out/cards/<stem>/` only after resolving it inside `OUT/cards/` and verifying `X-Studio-Confirm: delete`.
- **Recommended container isolation:** When testing untrusted prompts, external repos, or automated screenshot audits, run `scripts/storyboard_server.py` inside a rootless container with only `./out` and `./ledgers` mounted, `--cap-drop=ALL`, `--security-opt=no-new-privileges`, and `--network=none` whenever outbound calls are unnecessary.

## Three-Tier Bot & Workspace Boundary
- **Promoted repository (`spatial-storyboard-studio`):** Public/canonical checkout updated only after review, invariant checks (`python tests/test_studio_invariants.py`), and explicit promotion.
- **Bot sandbox worktree (`studio-bot-wt`, branch `bot/sandbox`):** Mounted as `/workspace` inside the `studio_worker` container; automated builders write candidate code here (capped at 2 retry attempts per task) and read task cards from read-only `/queue`, writing review notes to `/outbox/`.
- **Host governance & triage root (outside git export):** Intake sieving strips ANSI escapes and UTF-8 BOMs, limits queued cards to `.json`, `.md`, and `.txt` at `<= 64 KB`, and quarantines rejected inputs separately from both git trees. Because a separate folder alone does not isolate host processes, untrusted execution runs inside `studio_worker` and host-side task runners must verify `target` resolves strictly inside the bot worktree.

## Recent Endpoint, Schema & Worker Container Hardening
- **Blender launch containment (`POST /api/assets/open_blender`):** Rejects non-`.glb` suffixes, symlinks, and any path that does not resolve inside `OUT/assets/`, launching Blender with a generated loader file under the OS temp directory rather than inline shell strings.
- **Bounded log tail (`GET /api/bot_tail`):** Skips symlinks and reads at most the trailing `4,096` bytes (`28` lines) of `STUDIO_BOT_LOG` (defaulting to `out/live_clankers.log`).
- **Canonical model-path & placement checks (`scripts/scene_schema.py`):** `resolve_model_path()` clears leading `/`, drive colons (`:`), and `..` segments, and `POST /api/placements` normalizes submitted items through `from_placements()` / `to_placements()`.
- **Safe filename rendering & persisted request token:** `showSavedSlices()` in `out/spatial_storyboard_studio.html` builds DOM nodes with `textContent` rather than interpolating filenames into `innerHTML`, and `STUDIO_TOKEN` persists at `ledgers/.studio_token` (`0600`).
- **Worker container resource & mount ceiling:** Run untrusted generation inside `studio_worker` with `--network=none --read-only --cap-drop=ALL --security-opt=no-new-privileges --pids-limit=256 --memory=4g`, binding only the candidate worktree and scratch output (never `ledgers/.studio_token`).

## Reporting a Vulnerability
Please report security issues privately through GitHub Security Advisories on this repository before opening a public issue, including reproduction steps and the commit SHA.
