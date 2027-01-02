import json
import pathlib

SEALED_POST_ROUTES = (
    '/api/state',
    '/api/ops/apply',
    '/api/ops/propose',
    '/api/queue',
    '/api/queue/run',
    '/api/queue/remove',
    '/api/environment',
    '/api/notes/spatial',
    '/api/placements',
    '/api/project_move',
    '/api/slice_disk',
    '/api/agent_step',
    '/api/best_ball',
    '/api/draft_winner',
    '/api/draft_delete',
)

def resolve_seal_project(route: str, body: dict) -> str:
    clean = str(route or '').split('?', 1)[0]
    default_proj = 'sky_mmo' if clean != '/api/queue/run' else ''
    return str(body.get('project') or body.get('target_project') or default_proj).strip()

def is_project_sealed(studio_root: pathlib.Path, project: str) -> bool:
    pk = str(project or '').strip()
    if not pk:
        return False
    root = pathlib.Path(studio_root)
    for cand in (root / 'projects' / pk / 'project_lock.json', root / 'out' / 'projects' / pk / 'project_lock.json'):
        if cand.is_file():
            try:
                d = json.loads(cand.read_text(encoding='utf-8-sig'))
                if d.get('sealed') is True or str(d.get('mode') or '').lower() == 'readonly' or d.get('sealed_ts'):
                    return True
            except Exception:
                return True
    return False
