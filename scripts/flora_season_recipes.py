SEASON_PALETTES = {
    "spring": {
        "trees": (
            ("#4A708B", "#00A896", "#F8B400"),
            ("#7AAB9E", "#34495E", "#1ABC9C"),
            ("#8E44AD", "#C39BD3", "#D35400")
        ),
        "shrubs": (
            ("#3498DB", "#2ECC71", "#9B59B6", "#1ABC9C"),
            ("#E74C3C", "#9B59B6", "#34495E", "#2C3E50"),
            ("#F1C40F", "#1ABC9C", "#3498DB", "#2ECC71"),
            ("#F39C12", "#D35400", "#E74C3C", "#2C3E50")
        ),
        "grasses": (
            ("#2ECC71", "#1ABC9C"),
            ("#F1C40F", "#F39C12")
        )
    },
    "summer": {
        "trees": (
            ("#1ABC9C", "#34495E", "#2ECC71"),
            ("#2980B9", "#34495E", "#1ABC9C"),
            ("#9B59B6", "#C39BD3", "#3498DB")
        ),
        "shrubs": (
            ("#3498DB", "#2ECC71", "#1ABC9C", "#34495E"),
            ("#E74C3C", "#9B59B6", "#34495E", "#2C3E50"),
            ("#F1C40F", "#1ABC9C", "#3498DB", "#2ECC71"),
            ("#F39C12", "#D35400", "#E74C3C", "#2C3E50")
        ),
        "grasses": (
            ("#2ECC71", "#1ABC9C"),
            ("#F1C40F", "#F39C12")
        )
    },
    "autumn": {
        "trees": (
            ("#E74C3C", "#C0392B", "#D35400"),
            ("#F1C40F", "#F39C12", "#E67E22"),
            ("#9B59B6", "#8E44AD", "#BDC3C7")
        ),
        "shrubs": (
            ("#E74C3C", "#C0392B", "#D35400", "#E67E22"),
            ("#F1C40F", "#F39C12", "#E67E22", "#D35400"),
            ("#9B59B6", "#8E44AD", "#BDC3C7", "#34495E"),
            ("#3498DB", "#2ECC71", "#1ABC9C", "#34495E")
        ),
        "grasses": (
            ("#E74C3C", "#C0392B"),
            ("#F1C40F", "#F39C12")
        )
    },
    "winter": {
        "trees": (
            ("#34495E", "#2C3E50", "#BDC3C7"),
            ("#2980B9", "#34495E", "#2ECC71"),
            ("#9B59B6", "#C39BD3", "#3498DB")
        ),
        "shrubs": (
            ("#3498DB", "#2ECC71", "#1ABC9C", "#34495E"),
            ("#E74C3C", "#9B59B6", "#34495E", "#2C3E50"),
            ("#F1C40F", "#1ABC9C", "#3498DB", "#2ECC71"),
            ("#F39C12", "#D35400", "#E74C3C", "#2C3E50")
        ),
        "grasses": (
            ("#2ECC71", "#1ABC9C"),
            ("#F1C40F", "#F39C12")
        )
    }
}

FLORA_ARCHETYPES = {
    "pine_tall": {"layer": "trees", "evergreen": True, "h_range_m": (9.0, 24.0), "trunk_r_m": (0.28, 0.58), "tiers": 6, "blossom": None},
    "pine_thick": {"layer": "trees", "evergreen": True, "h_range_m": (8.0, 17.5), "trunk_r_m": (0.48, 0.92), "tiers": 5, "blossom": None},
    "pine_krummholz": {"layer": "trees", "evergreen": True, "h_range_m": (1.6, 5.2), "trunk_r_m": (0.16, 0.34), "tiers": 4, "blossom": None},
    "fruit_blossom": {"layer": "trees", "evergreen": False, "h_range_m": (3.2, 6.8), "trunk_r_m": (0.14, 0.28), "tiers": 3, "blossom": "#F7C6D4"},
    "shrub_flowering": {"layer": "shrubs", "evergreen": False, "h_range_m": (0.8, 2.1), "trunk_r_m": (0.04, 0.08), "tiers": 2, "blossom": "#F4D03F"},
    "grass_wildflower": {"layer": "grasses", "evergreen": False, "h_range_m": (0.35, 0.95), "trunk_r_m": (0.01, 0.02), "tiers": 1, "blossom": "#9B59B6"},
}

def resolve_flora_form(name, soil_depth_m=0.8, wind_exposure=0.2):
    spec = FLORA_ARCHETYPES[name]
    soil = max(0.0, min(1.0, soil_depth_m / 1.2))
    wind = max(0.0, min(1.0, wind_exposure))
    lo, hi = spec["h_range_m"]
    vigor = max(0.0, min(1.0, soil * (1.0 - 0.65 * wind)))
    r0, r1 = spec["trunk_r_m"]
    return {
        "archetype": name,
        "scale_m": round(lo + (hi - lo) * vigor, 2),
        "trunk_r_m": round(r0 + (r1 - r0) * (0.35 + 0.65 * soil), 3),
        "lean_deg": round(28.0 * wind * (1.15 - 0.55 * soil), 1),
        "flag_bias": round(0.85 * wind, 2),
        "blossom": spec["blossom"],
    }

def test_season_palettes():
    assert len(SEASON_PALETTES["spring"]["trees"]) == 3
    assert len(SEASON_PALETTES["summer"]["shrubs"]) == 4
    assert len(SEASON_PALETTES["autumn"]["grasses"]) == 2
    assert len(SEASON_PALETTES["winter"]["trees"][0]) == 3

if __name__ == '__main__':
    test_season_palettes()
    print("OK")
