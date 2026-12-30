import copy, json, math, pathlib

SCENE_VERSION = 1

def _safe_num(v, default=0.0):
    try:
        n = float(v)
    except (TypeError, ValueError):
        return default
    return n if math.isfinite(n) else default

def _clean_rel(s):
    c = str(s or '').replace('\\', '/').strip().lstrip('/')
    if not c or ':' in c or '..' in c.split('/'):
        return ''
    return c[4:] if c.startswith('out/') else c

def resolve_model_path(entity_id='', model='', kind=''):
    _raw = str(model or '').replace('\\', '/').strip()
    if _raw.startswith('/') or ':' in _raw or '..' in _raw.split('/'):
        model = ''
    raw = str(model or '').strip().replace('\\', '/').lstrip('/')
    if raw.startswith('out/'):
        raw = raw[4:]
    if raw:
        return raw
    eid = str(entity_id or '').strip()
    if eid.startswith('FLY_'):
        return _guard_resolved(f'flyer_out/{eid}.glb')
    if any(k in f'{eid} {kind}'.lower() for k in ('cryo', 'desert', 'volcanic')):
        return _guard_resolved(f'assets/models/{eid}.glb')
    return ''

def _guard_resolved(res):
    return _clean_rel(res)

def normalize_rule(rule):
    if isinstance(rule, dict):
        out = copy.deepcopy(rule)
        out.setdefault('when', '')
        out.setdefault('do', '')
        out.setdefault('args', {})
        return out
    return {'when': 'near', 'do': 'note', 'args': {'text': str(rule)}}

def normalize_entity(ent):
    out = copy.deepcopy(ent) if isinstance(ent, dict) else {}
    out['id'] = str(out.get('id', ''))
    out['name'] = str(out.get('name', out['id']))
    out['sector'] = str(out.get('sector', ''))
    out['kind'] = str(out.get('kind', ''))
    out['color'] = str(out.get('color', ''))
    raw_pos = out.get('pos')
    if isinstance(raw_pos, (list, tuple)) and len(raw_pos) == 3:
        out['pos'] = [_safe_num(raw_pos[0]), _safe_num(raw_pos[1]), _safe_num(raw_pos[2])]
    else:
        out['pos'] = [_safe_num(out.get('x', 0.0)), _safe_num(out.get('y', 0.0)), _safe_num(out.get('z', 0.0))]
    out['yaw'] = _safe_num(out.get('yaw', 0.0))
    _sc = _safe_num(out.get('scale', 1.0), 1.0)
    out['scale'] = _sc if _sc > 0.0 else 1.0
    reps = copy.deepcopy(out.get('reps')) if isinstance(out.get('reps'), dict) else {}
    reps['glb'] = resolve_model_path(out['id'], reps.get('glb') or out.get('model', ''), out['kind'])
    reps.setdefault('sprite8', '')
    reps.setdefault('ascii', '')
    out['reps'] = reps
    out.setdefault('asset_id', out['id'])
    audio = copy.deepcopy(out.get('audio')) if isinstance(out.get('audio'), dict) else {}
    audio.setdefault('file', '')
    audio.setdefault('trigger', 'near')
    audio.setdefault('radius', 8.0)
    out['audio'] = audio
    raw_rules = out.get('rules')
    out['rules'] = [normalize_rule(r) for r in raw_rules] if isinstance(raw_rules, list) else []
    return out

def normalize_scene(doc):
    out = copy.deepcopy(doc) if isinstance(doc, dict) else {}
    out['version'] = int(out.get('version', SCENE_VERSION) or SCENE_VERSION)
    out.setdefault('sector', '')
    raw_ov = out.get('tile_overrides')
    out['tile_overrides'] = {str(k): str(v) for k, v in raw_ov.items()} if isinstance(raw_ov, dict) else {}
    ents = out.get('entities')
    out['entities'] = [normalize_entity(e) for e in ents] if isinstance(ents, list) else []
    return out

def from_placements(items, sector='', tile_overrides=None):
    return normalize_scene({'version': SCENE_VERSION, 'sector': sector, 'tile_overrides': tile_overrides or {}, 'entities': list(items or [])})

def to_placements(doc):
    norm = normalize_scene(doc)
    out = []
    for e in norm['entities']:
        out.append({
            'id': e['id'], 'name': e['name'], 'sector': e['sector'] or norm['sector'],
            'kind': e['kind'], 'color': e['color'],
            'x': e['pos'][0], 'y': e['pos'][1], 'z': e['pos'][2],
            'yaw': e['yaw'], 'scale': e['scale'], 'model': e['reps']['glb'], 'sprite8': e['reps'].get('sprite8', ''), 'audio': e.get('audio'), 'rules': e['rules'],
        })
    return out

def save_scene(path, doc):
    p = pathlib.Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    norm = normalize_scene(doc)
    p.write_text(json.dumps(norm, indent=2) + '\n', encoding='utf-8')
    return norm

def load_scene(path):
    p = pathlib.Path(path)
    return normalize_scene(json.loads(p.read_text(encoding='utf-8')))
