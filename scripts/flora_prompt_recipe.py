DEFAULTS = {
    "height_m": 6.4,
    "spread": 0.68,
    "branch_density": 3,
    "lower_limb_scale": 0.58,
    "leaf_budget": 18000,
}

LIMITS = {
    "height_m": (1.5, 24.0),
    "spread": (0.28, 1.25),
    "branch_density": (2, 5),
    "lower_limb_scale": (0.25, 1.15),
    "leaf_budget": (1500, 36000),
}

def clamp_recipe(recipe: dict) -> dict:
    out = dict(DEFAULTS)
    out.update(recipe or {})
    for k, (lo, hi) in LIMITS.items():
        v = max(lo, min(hi, out[k]))
        out[k] = int(round(v)) if k in ("branch_density", "leaf_budget") else round(float(v), 3)
    return out

def apply_english_nudge(recipe: dict, prompt: str) -> dict:
    r = clamp_recipe(recipe)
    t = (prompt or "").lower()
    if "broader" in t or "wider" in t or "more outward" in t:
        r["spread"] += 0.16
    if "narrower" in t or "less outward" in t:
        r["spread"] -= 0.14
    if "less height" in t or "shorter tree" in t or "lower height" in t:
        r["height_m"] *= 0.80
    if "more height" in t or "taller" in t:
        r["height_m"] *= 1.25
    if "more branch density" in t or "denser" in t:
        r["branch_density"] += 1
        r["leaf_budget"] += 4000
    if "not enough branch" in t:
        r["branch_density"] += 1
    if "lower branches are too long" in t or "shorter lower" in t:
        r["lower_limb_scale"] *= 0.75
    if "lower branches are too short" in t or "longer lower" in t:
        r["lower_limb_scale"] *= 1.25
    return clamp_recipe(r)

if __name__ == "__main__":
    res = apply_english_nudge(DEFAULTS, "broader branch structure and less height, lower branches are too long, more branch density")
    assert res["spread"] > DEFAULTS["spread"] and res["height_m"] < DEFAULTS["height_m"]
    assert res["lower_limb_scale"] < DEFAULTS["lower_limb_scale"] and res["branch_density"] == 4
    print("RECIPE_OK", res)
