import random

def build_neon_viaduct(seed=7):
    random.seed(seed)
    items = []

    # Terraced canyon walls along x=+-260
    for i in range(30):
        for x in [-260, 260]:
            y = i * 20 + random.uniform(-5, 5)
            z = random.uniform(-1000, 1000)
            items.append({
                "id": len(items) + 1,
                "name": f"Wall-{len(items) + 1}",
                "kind": "wall",
                "x": x,
                "y": y,
                "z": z,
                "yaw": 0,
                "scale": 1,
                "rules": "grounded"
            })

    # Elevated sky-rail decks at y=42 and y=78 with support piers every 180 units
    for y in [42, 78]:
        for z in range(-1000, 1000, 180):
            items.append({
                "id": len(items) + 1,
                "name": f"Deck-{len(items) + 1}",
                "kind": "deck",
                "x": random.uniform(-200, 200),
                "y": y,
                "z": z,
                "yaw": 0,
                "scale": 1,
                "rules": "elevated"
            })

    # 6 cross-canyon viaduct arches
    for i in range(6):
        x = random.uniform(-1000, 1000)
        y = random.uniform(30, 80)
        z = random.uniform(-1000, 1000)
        items.append({
            "id": len(items) + 1,
            "name": f"Arch-{len(items) + 1}",
            "kind": "arch",
            "x": x,
            "y": y,
            "z": z,
            "yaw": random.uniform(-10, 10),
            "scale": 1,
            "rules": "arch"
        })

    # 24 grounded flora clusters
    for i in range(24):
        x = random.uniform(-1000, 1000)
        y = 0
        z = random.uniform(-1000, 1000)
        items.append({
            "id": len(items) + 1,
            "name": f"Flora-{len(items) + 1}",
            "kind": "flora",
            "x": x,
            "y": y,
            "z": z,
            "yaw": random.uniform(-30, 30),
            "scale": random.uniform(0.5, 2),
            "rules": "grounded"
        })

    assert len(items) >= 60, "Not enough items generated"
    assert all(-1150 <= item['x'] <= 1150 and -1150 <= item['z'] <= 1150 for item in items), "Coordinates out of bounds"

    return items

if __name__ == '__main__':
    items = build_neon_viaduct()
    print(len(items), "OK")
