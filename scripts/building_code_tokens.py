UNIT_SCALE_M = 1.0
BUILDING_CODE_TOKENS = {
    'floor_h_res_m': 3.0,
    'floor_h_comm_m': 4.0,
    'floor_h_attic_m': 2.7,
    'bay_w_min_m': 3.2,
    'bay_w_max_m': 4.0,
    'door_single_m': (0.95, 2.1),
    'door_double_m': (1.8, 2.4),
    'window_sill_m': 0.9,
    'window_lintel_m': 2.1,
    'wall_recess_m': (0.15, 0.25),
    'eaves_overhang_m': (0.45, 0.75),
    'stair_riser_m': 0.175,
    'stair_tread_m': 0.28,
}
STYLE_PRESETS = {
    'timber_alpine': {'floor_h': 2.8, 'bay_w': 3.2, 'roof': 'gable', 'pitch_deg': 52.0, 'eaves_m': 0.8},
    'courtyard_arid': {'floor_h': 3.4, 'bay_w': 3.6, 'roof': 'flat_parapet', 'pitch_deg': 2.0, 'parapet_m': 0.9, 'recess_m': 0.30},
    'industrial_hangar': {'floor_h': 4.5, 'bay_w': 5.0, 'roof': 'low_shed', 'pitch_deg': 14.0},
    'terraced_solarpunk': {'floor_h': 3.3, 'bay_w': 4.0, 'roof': 'stepped_louver', 'pitch_deg': 18.0},
}
DEFAULT_SCALE_M = {'bridge': 18.0, 'tree': 7.5, 'craft': 6.5, 'shrub': 1.4, 'grass': 0.65}

if __name__ == '__main__':
    assert BUILDING_CODE_TOKENS['door_single_m'][1] == BUILDING_CODE_TOKENS['window_lintel_m']
    assert len(STYLE_PRESETS) == 4
    print('OK')
