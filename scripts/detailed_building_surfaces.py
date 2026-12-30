def build_articulated_building(preset='timber_alpine', stories=4, bays_x=6, bays_y=5):
    fh, bw = 3.0, 3.2
    w, d, h = bays_x * bw, bays_y * bw, stories * fh
    s = []
    add = lambda part, mat, cx, cy, cz, sx, sy, sz: s.append({'part': part, 'mat': mat, 'center': [cx, cy, cz], 'size': [sx, sy, sz]})
    add('core', 'timber', 0.0, 0.0, 0.6 + h * 0.5, w - 0.3, d - 0.3, h)
    for k in range(3):
        add(f'plinth_{k}', 'stone', 0.0, 0.0, k * 0.2 + 0.1, w + 0.5 - k * 0.14, d + 0.5 - k * 0.14, 0.2)
    for k in range(6):
        add(f'step_{k}', 'stone', 0.0, -d * 0.5 - 0.3 - (5 - k) * 0.28, k * 0.1 + 0.05, 2.8, 0.28, 0.1)
    for st in range(stories + 1):
        z = 0.6 + st * fh
        add(f'belt_{st}', 'stone', 0.0, 0.0, z, w + 0.24, d + 0.24, 0.18)
    for sx in (-1, 1):
        for sy in (-1, 1):
            for q in range(stories * 4):
                add('quoin', 'stone', sx * w * 0.5, sy * d * 0.5, 0.6 + (q + 0.5) * 0.75, 0.46 if q % 2 else 0.34, 0.34 if q % 2 else 0.46, 0.68)
    for st in range(stories):
        zb = 0.6 + st * fh
        for axis, span, depth in (('x', bays_x, d), ('y', bays_y, w)):
            for side in (-1, 1):
                for bi in range(span):
                    u = (bi + 0.5 - span * 0.5) * bw
                    for dx, dy, szx, szy, dz, szz, mt in (
                        (0.0, 0.0, 1.48, 0.10, 1.50, 1.32, 'glass'),
                        (0.0, 0.06, 1.68, 0.22, 0.86, 0.12, 'stone'),
                        (0.0, 0.06, 1.72, 0.24, 2.20, 0.14, 'stone'),
                        (-0.76, 0.04, 0.12, 0.18, 1.50, 1.34, 'timber'),
                        (0.76, 0.04, 0.12, 0.18, 1.50, 1.34, 'timber'),
                        (0.0, 0.05, 0.06, 0.12, 1.50, 1.30, 'metal'),
                        (0.0, 0.05, 1.44, 0.12, 1.62, 0.06, 'metal'),
                        (-0.36, 0.05, 0.04, 0.10, 1.50, 1.28, 'metal'),
                        (0.36, 0.05, 0.04, 0.10, 1.50, 1.28, 'metal'),
                        (0.0, 0.14, 1.82, 0.24, 2.34, 0.08, 'metal'),
                    ):
                        if axis == 'x':
                            add('win', mt, u + dx, side * (depth * 0.5 + dy), zb + dz, szx, szy, szz)
                        else:
                            add('win', mt, side * (depth * 0.5 + dy), u + dx, zb + dz, szy, szx, szz)
    for rx in range(bays_x * 4 + 1):
        u = (rx / 4.0 - bays_x * 0.5) * bw
        for side in (-1, 1):
            add('rafter', 'timber', u, side * (d * 0.5 + 0.36), 0.6 + h + 0.08, 0.12, 0.72, 0.16)
            add('coping', 'metal', u, side * (d * 0.5 + 0.08), 0.6 + h + 0.62, 0.72, 0.26, 0.10)
    add('roof_deck', 'roof', 0.0, 0.0, 0.6 + h + 0.26, w + 0.9, d + 0.9, 0.22)
    mz = min(x['center'][2] - x['size'][2] * 0.5 for x in s)
    for x in s:
        x['center'][2] -= mz
    return {'preset': preset, 'surfaces': s, 'materials': ['stone', 'timber', 'metal', 'glass', 'roof']}

if __name__ == '__main__':
    r = build_articulated_building()
    print('SURFACES', len(r['surfaces']), 'EST_TRIS', len(r['surfaces']) * 12)
