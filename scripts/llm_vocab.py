ARCHETYPES = {
    "interceptor": {"span": 2.6, "length": 3.4, "height": 0.75, "parts": ["fuselage", "swept_wings", "twin_tails", "canopy", "nacelles"]},
    "heavy_hauler": {"span": 3.2, "length": 4.2, "height": 1.35, "parts": ["hull_core", "cargo_pods", "stub_wings", "quad_thrusters", "bridge"]},
    "awacs_disc": {"span": 3.0, "length": 3.2, "height": 1.15, "parts": ["fuselage", "straight_wings", "radome_disc", "pylon", "tail_fin"]},
    "tiltrotor": {"span": 3.1, "length": 2.9, "height": 1.10, "parts": ["fuselage", "high_wing", "rotor_pods", "tail_boom", "skids"]},
    "exotic_ring": {"span": 2.8, "length": 2.8, "height": 0.85, "parts": ["core_sphere", "outer_ring", "struts", "beacon_cap"]},
    "biped_rig": {"span": 1.1, "length": 0.65, "height": 1.85, "parts": ["torso", "head", "arms", "legs", "pack"]},
}

COLOR_THEMES = {
    "limestone_amber": {"hull": (0.82, 0.79, 0.72), "trim": (0.20, 0.23, 0.28), "glass": (0.14, 0.28, 0.36), "glow": (0.98, 0.64, 0.14)},
    "cryo_slate": {"hull": (0.68, 0.78, 0.86), "trim": (0.18, 0.25, 0.34), "glass": (0.12, 0.36, 0.48), "glow": (0.32, 0.86, 0.98)},
    "volcanic_basalt": {"hull": (0.24, 0.23, 0.25), "trim": (0.12, 0.11, 0.12), "glass": (0.32, 0.16, 0.12), "glow": (0.98, 0.34, 0.08)},
    "desert_ochre": {"hull": (0.76, 0.61, 0.42), "trim": (0.28, 0.22, 0.16), "glass": (0.16, 0.30, 0.32), "glow": (0.95, 0.76, 0.24)},
    "stealth_graphite": {"hull": (0.19, 0.21, 0.24), "trim": (0.10, 0.11, 0.13), "glass": (0.10, 0.18, 0.26), "glow": (0.26, 0.78, 0.68)},
}

SHAPE_THEMES = {
    "swept_wedge": {"sweep": 0.55, "taper": 0.45, "bevel": 0.03},
    "blocky_industrial": {"sweep": 0.12, "taper": 0.85, "bevel": 0.02},
    "sleek_needle": {"sweep": 0.68, "taper": 0.28, "bevel": 0.025},
    "twin_boom": {"sweep": 0.24, "taper": 0.62, "bevel": 0.03},
    "faceted_stealth": {"sweep": 0.60, "taper": 0.35, "bevel": 0.012},
}

def palette(name: str = "limestone_amber") -> dict[str, tuple[float, float, float]]:
    key = str(name or "").strip().lower().replace("-", "_").replace(" ", "_")
    if key in COLOR_THEMES:
        return dict(COLOR_THEMES[key])
    for k, val in COLOR_THEMES.items():
        if any(tok in key for tok in k.split("_")):
            return dict(val)
    return dict(COLOR_THEMES["limestone_amber"])

def resolve_theme(text: str, overrides: dict | None = None) -> dict:
    blob = str(text or "").lower().replace("-", " ")
    arch = next((k for k in ARCHETYPES if any(tok in blob for tok in k.split("_"))), "interceptor")
    col = next((k for k in COLOR_THEMES if any(tok in blob for tok in k.split("_"))), "limestone_amber")
    shp = next((k for k in SHAPE_THEMES if any(tok in blob for tok in k.split("_"))), "swept_wedge")
    ov = overrides or {}
    arch = ov.get("archetype") if ov.get("archetype") in ARCHETYPES else arch
    col = ov.get("color_theme") if ov.get("color_theme") in COLOR_THEMES else col
    shp = ov.get("shape_theme") if ov.get("shape_theme") in SHAPE_THEMES else shp
    return {"archetype": arch, "spec": dict(ARCHETYPES[arch]), "color_theme": col, "palette": palette(col), "shape_theme": shp, "shape": dict(SHAPE_THEMES[shp])}
