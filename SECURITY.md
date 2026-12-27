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

## Reporting a Vulnerability
Please report security issues privately through GitHub Security Advisories on this repository before opening a public issue, including reproduction steps and the commit SHA.
