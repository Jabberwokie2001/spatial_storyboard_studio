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

def test_season_palettes():
    assert len(SEASON_PALETTES["spring"]["trees"]) == 3
    assert len(SEASON_PALETTES["summer"]["shrubs"]) == 4
    assert len(SEASON_PALETTES["autumn"]["grasses"]) == 2
    assert len(SEASON_PALETTES["winter"]["trees"][0]) == 3

if __name__ == '__main__':
    test_season_palettes()
    print("OK")
