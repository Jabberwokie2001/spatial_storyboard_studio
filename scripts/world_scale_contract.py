WORLD_UNIT_M = 1.0
SECTOR_CELL_M = 200.0
NAV_CELL_M = 1.0
SUBPART_STEP_M = 0.01
HUMAN_NPC_H_M = 1.75
PLACEMENT_DECIMALS = 3

def snap_placement_m(x: float, y: float, z: float) -> tuple[float, float, float]:
    d = PLACEMENT_DECIMALS
    return (round(float(x), d), round(float(y), d), round(float(z), d))

def world_to_sector(x_m: float, z_m: float) -> tuple[int, int, float, float]:
    sx = int(x_m // SECTOR_CELL_M)
    sz = int(z_m // SECTOR_CELL_M)
    lx = round(float(x_m) - sx * SECTOR_CELL_M, PLACEMENT_DECIMALS)
    lz = round(float(z_m) - sz * SECTOR_CELL_M, PLACEMENT_DECIMALS)
    return (sx, sz, lx, lz)

def sector_to_world(sx: int, sz: int, lx_m: float, lz_m: float) -> tuple[float, float]:
    return (
        round(int(sx) * SECTOR_CELL_M + float(lx_m), PLACEMENT_DECIMALS),
        round(int(sz) * SECTOR_CELL_M + float(lz_m), PLACEMENT_DECIMALS),
    )

if __name__ == "__main__":
    p = snap_placement_m(203.1754, 1.7504, -14.2804)
    assert p == (203.175, 1.75, -14.28)
    sx, sz, lx, lz = world_to_sector(p[0], p[2])
    assert (sx, sz, lx, lz) == (1, -1, 3.175, 185.72)
    assert sector_to_world(sx, sz, lx, lz) == (p[0], p[2])
    print("SCALE_CONTRACT_OK")
