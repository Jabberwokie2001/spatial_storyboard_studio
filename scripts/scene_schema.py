import copy, json, pathlib

SCENE_VERSION = 0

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
    raw_pos = out.get('pos')
    if isinstance(raw_pos, (list, tuple)) and len(raw_pos) == 3:
        out['pos'] = [float(raw_pos[0]), float(raw_pos[1]), float(raw_pos[2])]
    else:
        out['pos'] = [float(out.get('x', 0.0)), float(out.get('y', 0.0)), float(out.get('z', 0.0))]
    out['yaw'] = float(out.get('yaw', 0.0))
    out['scale'] = float(out.get('scale', 1.0))
    reps = copy.deepcopy(out.get('reps')) if isinstance(out.get('reps'), dict) else {}
    reps.setdefault('glb', str(out.get('model', '') or ''))
    reps.setdefault('sprite8', '')
    reps.setdefault('ascii', '')
    out['reps'] = reps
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
    out.setdefault('version', SCENE_VERSION)
    ents = out.get('entities')
    out['entities'] = [normalize_entity(e) for e in ents] if isinstance(ents, list) else []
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
