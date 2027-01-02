import os as _os, pathlib as _pl
STUDIO_ROOT = _pl.Path(_os.environ.get('STUDIO_ROOT', str(_pl.Path(__file__).resolve().parent.parent)))
import json, pathlib, shutil, sys
import numpy as np
from PIL import Image
import trimesh

ROOT = STUDIO_ROOT
OUT = ROOT / "out"
CIRCLE3 = OUT / "circle3_scratch"
CIRCLE3.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import iterative_mesh_step as ims

def _quality_gate(glb_rel: str, max_tris: int, iou: float | None = None, min_iou: float = 0.35, min_tris: int = 0) -> tuple[bool, str]:
    gp = OUT / glb_rel
    if not gp.is_file():
        return False, 'missing_glb'
    m = trimesh.load(gp, force='mesh')
    if not isinstance(m, trimesh.Trimesh) or len(m.faces) == 0:
        return False, 'empty_mesh'
    if min_tris > 0 and len(m.faces) < min_tris:
        return False, f'under_budget:{len(m.faces)}'
    if len(m.faces) > max_tris:
        return False, f'over_budget:{len(m.faces)}'
    ext = np.asarray(m.bounds[1] - m.bounds[0], dtype=np.float64)
    if float(np.min(ext)) < float(np.max(ext)) * 0.02:
        return False, 'collapsed_flat'
    areas = np.asarray(m.area_faces, dtype=np.float64)
    degen = int(np.sum(~np.isfinite(areas) | (areas <= 1e-10)))
    if degen > 0:
        return False, f'degenerate_faces:{degen}'
    sfaces = np.sort(np.asarray(m.faces, dtype=np.int64), axis=1)
    dups = int(len(sfaces) - len(np.unique(sfaces, axis=0)))
    if dups > 0:
        return False, f'duplicate_faces:{dups}'
    norms = np.asarray(m.face_normals, dtype=np.float64)
    if norms.shape != (len(m.faces), 3) or not bool(np.all(np.isfinite(norms))):
        return False, 'invalid_normals'
    if iou is not None and float(iou) < float(min_iou):
        return False, f'low_iou:{float(iou):.3f}'
    return True, 'ok'

def _collapse_8strip_to_2d(strip_rel: str, out_name: str) -> str:
    im = Image.open(OUT / strip_rel).convert('RGBA')
    w, h = im.size
    fw = max(1, w // 8)
    acc = np.zeros((h, fw, 4), dtype=np.float32)
    for i in range(8):
        crop = np.asarray(im.crop((i * fw, 0, (i + 1) * fw, h)), dtype=np.float32)
        acc = np.maximum(acc, crop)
    CIRCLE3.mkdir(parents=True, exist_ok=True)
    dst = CIRCLE3 / out_name
    Image.fromarray(acc.astype(np.uint8)).save(dst)
    return f'circle3_scratch/{out_name}'

def _safe_input_rel(rel: str) -> str:
    if not rel:
        return ''
    fp = (OUT / str(rel).lstrip('/\\')).resolve()
    if OUT.resolve() not in fp.parents:
        raise ValueError(f'input escaped OUT: {rel}')
    return str(fp.relative_to(OUT.resolve())).replace('\\', '/')
def run_best_ball(glb_rel: str, img_rel: str = '', max_tris: int = 10000, amber: bool = False, project: str = '') -> dict:
    pdir = None
    if project:
        pdir, err = _resolve_project_dir(project)
        if err:
            return {'ok': False, 'error': err}
    glb_rel = _safe_input_rel(glb_rel)
    img_rel = _safe_input_rel(img_rel)
    stem = pathlib.Path(glb_rel or img_rel).stem or 'asset'
    promoted, circle3 = [], []
    routes = [
        ('attach_then_zones', glb_rel, '', 'auto', 1),
        ('attachments_only', glb_rel, '', 'attachments', 1),
        ('zones_only', glb_rel, '', 'zones', 1),
    ]
    if img_rel and (OUT / img_rel).is_file():
        routes.append(('flat_direct', '', img_rel, 'cleanup', 2))
        if 'turntable8_' in img_rel:
            proj_rel = _collapse_8strip_to_2d(img_rel, f'{stem}_8frame_proj.png')
            routes.append(('8frame_proj', '', proj_rel, 'cleanup', 2))
    for lane, g_in, i_in, stg, ps in routes:
        sid = f'draft_{stem}_{lane}'
        try:
            res = ims.build_iterative_step(sid, img_rel=i_in, prev_glb_rel=g_in, max_tris=max_tris, passes=ps, remesh=False, stage=stg, amber=amber)
            _min_t = max(24, min(120, int(max_tris) // 20)); ok, reason = _quality_gate(res['glb'], max_tris, min_tris=_min_t)
            entry = {'lane': lane, 't': f'{stem} [{lane}]', 'glb': res['glb'], 'img': res['img'], 'tris': res['triangles'], 'gate': reason, 'advisory_gate': {'passed': bool(ok), 'reason': reason, 'tris': res['triangles']}}
        except Exception as exc:
            circle3.append({'lane': lane, 't': f'{stem} [{lane}]', 'glb': '', 'img': '', 'tris': 0, 'gate': f'lane_error:{type(exc).__name__}:{str(exc)[:60]}'})
            continue
        if ok:
            if project:
                p_models = PROJECTS / project / 'models'
                p_models.mkdir(parents=True, exist_ok=True)
                for key in ('glb', 'img'):
                    fp = OUT / entry[key]
                    if fp.is_file():
                        dst = p_models / fp.name
                        shutil.move(str(fp), str(dst))
                        entry[key] = f'projects/{project}/models/{dst.name}'
            promoted.append(entry)
        else:
            c3_dir = (pdir / 'circle3_scratch') if pdir else CIRCLE3
            c3_dir.mkdir(parents=True, exist_ok=True)
            rel_prefix = f'projects/{project}/circle3_scratch' if pdir else 'circle3_scratch'
            for key in ('glb', 'img'):
                fp = OUT / entry[key]
                if fp.is_file():
                    dst = c3_dir / fp.name
                    shutil.move(str(fp), str(dst))
                    entry[key] = f'{rel_prefix}/{dst.name}'
            circle3.append(entry)
    if img_rel and 'turntable8_' in img_rel and (OUT / img_rel).is_file():
        from visual_hull_carver import carve_strip_to_mesh
        vh_mesh, vh_iou = carve_strip_to_mesh(OUT / img_rel, n=32)
        vh_sid = f'draft_{stem}_visual_hull'
        vh_glb_rel = f'assets/models/{vh_sid}.glb'
        vh_img_rel = f'storyboard_exports/{vh_sid}_iso.png'
        vh_mesh.export(OUT / vh_glb_rel)
        ims._render_iso_preview(vh_mesh, OUT / vh_img_rel, amber=amber)
        _min_t = max(24, min(120, int(max_tris) // 20)); vh_ok, vh_reason = _quality_gate(vh_glb_rel, max_tris, iou=vh_iou, min_tris=_min_t)
        vh_entry = {'lane': 'visual_hull', 't': f'{stem} [visual_hull]', 'glb': vh_glb_rel, 'img': vh_img_rel, 'tris': int(len(vh_mesh.faces)), 'iou': vh_iou, 'gate': vh_reason, 'advisory_gate': {'passed': bool(vh_ok), 'reason': vh_reason, 'tris': int(len(vh_mesh.faces)), 'iou': vh_iou}}
        if vh_ok:
            if pdir:
                p_models = pdir / 'models'
                p_models.mkdir(parents=True, exist_ok=True)
                for key in ('glb', 'img'):
                    fp = OUT / vh_entry[key]
                    if fp.is_file():
                        dst = p_models / fp.name
                        shutil.move(str(fp), str(dst))
                        vh_entry[key] = f'projects/{project}/models/{dst.name}'
            promoted.append(vh_entry)
        else:
            c3_dir = (pdir / 'circle3_scratch') if pdir else CIRCLE3
            c3_dir.mkdir(parents=True, exist_ok=True)
            rel_pref = f'projects/{project}/circle3_scratch' if pdir else 'circle3_scratch'
            for key in ('glb', 'img'):
                fp = OUT / vh_entry[key]
                if fp.is_file():
                    dst = c3_dir / fp.name
                    shutil.move(str(fp), str(dst))
                    vh_entry[key] = f'{rel_pref}/{dst.name}'
            circle3.append(vh_entry)
    promoted.sort(key=lambda e: float(e.get('iou', -1.0)), reverse=True)
    report = {'source': glb_rel, 'project': project, 'promoted': promoted, 'circle3': circle3}
    rep_dir = (pdir / 'circle3_scratch') if pdir else CIRCLE3
    rep_dir.mkdir(parents=True, exist_ok=True)
    (rep_dir / f'report_{stem}.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print('BEST_BALL_REPORT:', json.dumps(report))
    return report

if __name__ == '__main__':
    t_glb = sys.argv[1] if len(sys.argv) > 1 else 'assets/models/FLY_tech_05_awacs.glb'
    t_img = sys.argv[2] if len(sys.argv) > 2 else 'storyboard_exports/turntable8_draft_FLY_tech_05_awacs_turntable.png'
    run_best_ball(t_glb, img_rel=t_img)

import re as _re
_DRAFT_RE = _re.compile(r'^draft_[A-Za-z0-9_.-]+\.(?:glb|png)$')
_TRASH = CIRCLE3 / 'trash'
_ALLOWED_DIRS = (OUT / 'assets' / 'models', OUT / 'storyboard_exports', CIRCLE3)

PROJECTS = OUT / 'projects'

def _resolve_project_dir(project: str):
    if not _re.match(r'^[A-Za-z0-9_-]+$', project):
        return None, 'invalid_project'
    raw = PROJECTS / project
    if raw.is_symlink():
        return None, 'project_symlink_rejected'
    proj_base = PROJECTS.resolve()
    pdir = raw.resolve()
    if not pdir.is_relative_to(proj_base) or pdir == proj_base:
        return None, 'project_outside_root'
    if _is_project_readonly(pdir):
        return None, 'project_readonly'
    return pdir, ''

def _validated_trash_dir(ns: str):
    t_dir = (_TRASH / ns).resolve()
    if not t_dir.is_relative_to(OUT.resolve()):
        return None
    t_dir.mkdir(parents=True, exist_ok=True)
    return t_dir

def _project_root_for(fp: pathlib.Path):
    proj_base = PROJECTS.resolve()
    try:
        rel = fp.resolve().relative_to(proj_base)
    except ValueError:
        return None
    return proj_base / rel.parts[0] if rel.parts else None

def _is_project_readonly(project_dir) -> bool:
    if project_dir is None:
        return False
    lock_p = pathlib.Path(project_dir) / 'project_lock.json'
    if not lock_p.is_file():
        return True
    try:
        return bool(json.loads(lock_p.read_text('utf-8-sig')).get('readonly') is True)
    except Exception:
        return True
def safe_quarantine_draft(rel_path: str, confirm: str = '') -> dict:
    if confirm != 'delete-draft':
        return {'ok': False, 'error': 'missing_confirm_header'}
    fp = (OUT / str(rel_path).lstrip('/\\')).resolve()
    if _is_project_readonly(_project_root_for(fp)):
        return {'ok': False, 'error': 'project_readonly'}
    if not _DRAFT_RE.match(fp.name):
        return {'ok': False, 'error': 'not_a_draft_artifact'}
    _out_root = OUT.resolve()
    _proj_dir = _project_root_for(fp)
    _proj_allowed = tuple((_proj_dir / sub).resolve() for sub in ('models', 'exports', 'circle3_scratch')) if _proj_dir else ()
    _trusted = tuple(d.resolve() for d in _ALLOWED_DIRS + _proj_allowed if d.resolve().is_relative_to(_out_root))
    if fp.parent not in _trusted:
        return {'ok': False, 'error': 'outside_allowed_dir'}
    if not fp.is_file():
        return {'ok': False, 'error': 'not_found'}
    _ns = _proj_dir.name if _proj_dir else 'global'
    _trash_ns = (_TRASH / _ns).resolve()
    if not _trash_ns.is_relative_to(_out_root):
        return {'ok': False, 'error': 'trash_outside_out'}
    _trash_ns.mkdir(parents=True, exist_ok=True)
    dst = _trash_ns / fp.name
    shutil.move(str(fp), str(dst))
    return {'ok': True, 'moved_to': f'circle3_scratch/trash/{_ns}/{dst.name}'}

def keep_winner(stem: str, winner_lane: str, project: str = '') -> dict:
    pdir = None
    if project:
        pdir, err = _resolve_project_dir(project)
        if err:
            return {'ok': False, 'error': err}
    if not _re.match(r'^[A-Za-z0-9_-]+$', stem):
        return {'ok': False, 'error': 'invalid_stem'}
    if not _re.match(r'^[A-Za-z0-9-]+$', winner_lane):
        return {'ok': False, 'error': 'invalid_lane'}
    keep_tag = f'draft_{stem}_{winner_lane}'
    cand_re = _re.compile(rf'^draft_{_re.escape(stem)}_([A-Za-z0-9-]+)(?:_iso)?\.(?:glb|png)$')
    _scan_dirs = tuple((PROJECTS / project / sub) for sub in ('models', 'exports', 'circle3_scratch')) if project else _ALLOWED_DIRS
    winners, losers = [], []
    for folder in _scan_dirs:
        if not folder.exists():
            continue
        for fp in list(folder.iterdir()):
            if not fp.is_file() or not _DRAFT_RE.match(fp.name):
                continue
            m = cand_re.match(fp.name)
            if not m:
                continue
            (winners if m.group(1) == winner_lane else losers).append(fp)
    if not any(w.suffix.lower() == '.glb' for w in winners):
        return {'ok': False, 'error': 'winner_glb_missing', 'kept': keep_tag}
    trash_dir = _validated_trash_dir(project or 'global')
    if trash_dir is None:
        return {'ok': False, 'error': 'trash_outside_out'}
    moved = []
    for fp in losers:
        shutil.move(str(fp), str(trash_dir / fp.name))
        moved.append(fp.name)
    return {'ok': True, 'kept': keep_tag, 'moved_count': len(moved), 'moved': moved}
