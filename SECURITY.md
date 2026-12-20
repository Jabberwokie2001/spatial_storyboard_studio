# Security Policy

## Threat Model & Local Boundary
- **Loopback-only local tool:** `scripts/storyboard_server.py` is designed for single-user local execution (`127.0.0.1:8090`), not direct public internet exposure.
- **Path & symlink containment:** File reads, writes, `/api/library` scans, and `/api/image_prep` targets are resolved and checked to remain inside `OUT` (skipping symlinks).
- **Defense-in-depth on generated Blender Python:** `_validate_freeform_ast` restricts imports to `bpy`, `bmesh`, `math`, `mathutils`, and `sys`, blocks banned builtins and dunder attributes, and rejects `bpy.ops.wm.*`, `bpy.ops.script.*`, and `bpy.ops.preferences.*`. An AST allowlist is **not** a substitute for an OS sandbox or container when running untrusted prompts or multi-user workloads.

## Reporting a Vulnerability
Please report security issues privately through GitHub Security Advisories on this repository before opening a public issue, including reproduction steps and the commit SHA.
