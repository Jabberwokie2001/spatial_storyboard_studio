# References & Acknowledgements

## Open-Source Stack & Tooling
- **Pillow** (`pillow==13.0.0`): 2D image slicing, alpha thresholding, contrast enhancement, and sheet export.
- **NumPy** (`numpy==2.5.5`): Vectorized silhouette masks, elevation-pitched projection math (`elev_rad = 0.45`), and mesh metrics.
- **Trimesh** (`trimesh==5.2.5`): GLB loading/export, bounding-box checks, connected-component counts, and degenerate/duplicate face validation.
- **SciPy** (`scipy==1.18.1`): Scientific and spatial support utilities.
- **Blender** (`bpy` / `bmesh`): Headless procedural asset generation (`flyer_forge.py`, `npc_forge.py`) and AST-validated freeform script execution.

- **Three.js & GLTFLoader** (MIT, bundled under `out/assets/vendor/`): WebGL scene rendering, instanced foliage, and glTF/GLB loading in `out/simmra_fighter_cockpit.html`.
- **Microsoft TRELLIS** (optional external installation invoked via `TRELLIS_PYTHON` / `TRELLIS_SCRIPT`; not bundled in this repository): single-image-to-3D `.glb` generation; verify the license terms of any externally installed repository or model weights before redistribution.
- **Open3D** (MIT, optional external dependency in the TRELLIS environment): quadric mesh decimation (`max_tris`).

## Academic, Technical & Design References
- **Konstantinos Georgiou, Maofeng Tang, and Hairong Qi** (ECCV 2026, `arXiv:2606.31201`) — *ExPLoRe: Expert Patch-Level Loss Routing for Multi-Objective Masked Image Modeling* (https://arxiv.org, `aicip/ExPLoRe`): Soft-MoE dispatch weights repurposed as learned per-patch loss coefficients via loss-coupling.
- **Maofeng Tang, Andrei Cozma, Konstantinos Georgiou, and Hairong Qi** (NeurIPS 2023) — *Cross-Scale MAE: A Tale of Multi-Scale Exploitation in Remote Sensing* (https://openreview.net, `aicip/Cross-Scale-MAE`): multi-scale augmentation and cross-scale consistency constraints for self-supervised vision pretraining.
- **Jinzhe Li, Yuan Wu, and Yi Chang** — *Harness Engineering for LLM Agents: A Survey of Harness Component Taxonomy, Evaluation, and Model–Harness Coevolution* (CC BY 4.0): separation of external verification gates, bounded retry loops, and failure trace packets (`out/inbox/failed/<sid>.json`).
- **Taylor Mullen and Christian Gunderman** (Sept. 9, 2026) — *The Anatomy of Harness Engineering: How to Evaluate, Iterate, and Guard AI Coding Agents*: behavioral guideposts and regression invariants (`tests/test_studio_invariants.py`).
- **Kristen M. Edwards, Maxwell Bauer, Claire Jacquillat, A. John Hart, and Faez Ahmed** (March 2026, `arXiv:2604.09633v1`) — *Agentic AI in Engineering and Manufacturing: Industry Perspectives on Utility, Adoption, Challenges, and Opportunities*: tool orchestration and auditability across CAD/3D workflows.
- **Cascade Institute** (Royal Roads University, https://cascadeinstitute.org): framing for interconnected polycrisis shocks and cascading system pressures.
- **Canvas & Editor Design References**: Excalidraw (https://excalidraw.com), tldraw, Bevy (https://bevyengine.org), and Fyrox (https://fyrox.rs).

## Community & Creator Inspiration (X.com / Web)
- **Dr. Kostas Georgiou** (`drkostas`) — open-source 3D verification, mesh soundness, and local-model orchestration patterns (`3d-review`, `3d-base`, `3d-card`, and `ditto-code`).
- **Thariq Shihipar** (`@trq212`, https://thariq.io) — agentic game and workflow iteration inspiration (recalled in project notes as assisting xQc on stream).
- **Daniel White** (`@dwhitedesign`, X.com) — direct visual and design inspiration.
- **Om Patel** (`@om_patel5`, X.com) — direct workflow and tooling inspiration.
- **Kinvert** (`@KinvertOG`, X.com) — direct inspiration.
