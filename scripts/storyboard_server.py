import os as _os, pathlib as _pl
STUDIO_ROOT = _pl.Path(_os.environ['STUDIO_ROOT']) if _os.environ.get('STUDIO_ROOT') else _pl.Path(__file__).resolve().parent.parent
import pathlib, re
import base64, contextlib, http.server, json, os, shutil, socketserver, subprocess, sys, tempfile, time, urllib.parse, urllib.request
import secrets as _sec_tok
_TOK_F = STUDIO_ROOT / 'ledgers' / '.studio_token'
_TOK_F.parent.mkdir(parents=True, exist_ok=True)
if not (_TOK_F.is_file() and len(_TOK_F.read_text(encoding='ascii').strip()) >= 24):
    _TOK_F.write_text(_sec_tok.token_urlsafe(24), encoding='ascii')
    _TOK_F.chmod(0o600)
STUDIO_TOKEN = _TOK_F.read_text(encoding='ascii').strip()
_TOK_TAG = f'<script>(function(){{const T={STUDIO_TOKEN!r},F=window.fetch;window.fetch=function(u,o){{o=Object.assign({{}},o||{{}});if(String(o.method||"GET").toUpperCase()==="POST"){{const h=new Headers(o.headers||{{}});h.set("X-Studio-Token",T);o.headers=h;}}return F.call(this,u,o);}};}})();</script>'
msvcrt = __import__('msvcrt') if os.name == 'nt' else None
fcntl = __import__('fcntl') if os.name != 'nt' else None
PROJECT_SUBDIRS = ('inbox', 'refs', 'models', 'strips', 'audio', 'scratch')
def ensure_project_tree(slug: str):
    import re as _re_pt
    safe = _re_pt.sub(r'[^A-Za-z0-9_-]+', '_', str(slug or 'sky_mmo')).strip('_') or 'sky_mmo'
    base = OUT / 'projects' / safe
    for sub in PROJECT_SUBDIRS:
        (base / sub).mkdir(parents=True, exist_ok=True)
    return base
fcntl = None if os.name == 'nt' else __import__('fcntl')
from pathlib import Path
APP_ROOT = Path(__file__).resolve().parent.parent
ROOT = STUDIO_ROOT
OUT = ROOT / 'out'
LEDGER = ROOT / 'ledgers' / 'storyboard_state.json'
LOCK_F = ROOT / 'ledgers' / 'storyboard_state.lock'
OUT.mkdir(parents=True, exist_ok=True)
LEDGER.parent.mkdir(parents=True, exist_ok=True)
import threading as _db_threading
_DB_THREAD_LOCK = _db_threading.RLock()

@contextlib.contextmanager
def db_lock():
    with _DB_THREAD_LOCK:
        with _db_file_lock():
            yield

@contextlib.contextmanager
def _db_file_lock():
    LOCK_F.parent.mkdir(parents=True, exist_ok=True)
    with open(LOCK_F, 'a+b') as fh:
        if msvcrt:
            msvcrt.locking(fh.fileno(), msvcrt.LK_LOCK, 1)
        elif fcntl:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        try: yield
        finally:
            fh.seek(0)
            if msvcrt:
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
            elif fcntl:
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
TOOL_REGISTRY = [
    {'verb': 'COMPILE', 'noun': 'MESH_HIGHPOLY', 'params': ['variant=A|B', 'palette=Ottawa Limestone|Amber Beacon'], 'out': 'storyboard_exports/<id>.glb + _iso.png'},
    {'verb': 'SLICE', 'noun': 'SHEET_GRID', 'params': ['cols=4', 'rows=2'], 'out': 'assets/slices/<id>.webp'},
    {'verb': 'SPEC', 'noun': 'CARD_SPEC', 'params': ['max_chars=200', 'no_echo=true'], 'out': 'next card node + edge'},
]
def load_db():
    with db_lock():
        return json.loads(LEDGER.read_text(encoding='utf-8')) if LEDGER.exists() else {'projects': {}}
def _write_db_unlocked(db):
    import threading as _th
    tmp = LEDGER.with_suffix(f'.{os.getpid()}.{_th.get_ident()}.tmp')
    tmp.write_text(json.dumps(db, indent=2), encoding='utf-8')
    os.replace(tmp, LEDGER)

def save_db(db):
    with db_lock():
        _write_db_unlocked(db)

def update_db(mutator):
    with db_lock():
        db = json.loads(LEDGER.read_text(encoding='utf-8')) if LEDGER.exists() else {'projects': {}}
        res = mutator(db)
        _write_db_unlocked(db)
        return res
DISK_TOOLS_LEGEND = (
    'Disk tools: scripts/gen_3d_glb.py (mesh->GLB), '
    'scripts/iso_sprite_baker.py (sheet->iso sprites), '
    'sky_mmo/client_builder.py (rebuild out/sky_mmo_cockpit.html with ledgers/sky_mmo_scene_placements.json), '
    'scripts/build_simmra_cockpit.py (Three.js GLTFLoader cockpit). '
    'Note: Blender and UE5 are not installed on this host.'
)
def _jit_context(prompt_txt):
    import re
    toks = {w for w in re.findall(r'[a-z0-9_]{3,}', str(prompt_txt).lower())}
    scored = []
    for item in (TOOL_REGISTRY if isinstance(TOOL_REGISTRY, list) else []):
        blob = json.dumps(item).lower()
        hits = sum(1 for t in toks if t in blob)
        if hits > 0:
            scored.append((hits, json.dumps(item)[:180]))
    scored.sort(key=lambda x: x[0], reverse=True)
    picked = [s[1] for s in scored[:2]]
    ldg_p = STUDIO_ROOT / 'ledgers' / 'logic_structure_ledger.json'
    hubs = {}
    if ldg_p.exists():
        try:
            hubs = json.loads(ldg_p.read_text('utf-8-sig')).get('top_hubs') or {}
        except (OSError, ValueError):
            hubs = {}
    matched_hubs = {k: int(v) for k, v in hubs.items() if k.lower() in str(prompt_txt).lower()}
    max_c = max(matched_hubs.values(), default=0)
    gate = 'HOLD_HUB' if max_c >= 2 else 'AUTO_STAGE'
    return f'JIT_GATE={gate} max_callers={max_c} hubs={matched_hubs} tools={picked}'
def _write_glb_sidecar(glb_path: pathlib.Path, meta: dict) -> pathlib.Path:
    import hashlib as _hl
    rec = dict(meta)
    rec['sha256'] = _hl.sha256(glb_path.read_bytes()).hexdigest()
    sp = glb_path.with_suffix('.meta.json')
    sp.write_text(json.dumps(rec, indent=2, sort_keys=True), encoding='utf-8')
    return sp

from freeform_ast_guard import normalize_blender4_script, _validate_freeform_ast
from workspace_paths import resolve_out_file
import re as _re_card
def _card_stem(raw):
    s = _re_card.sub(r'[^A-Za-z0-9_-]+', '_', str(raw or 'asset')).strip('_')
    return (s[:48] or 'asset')
def _record_card_artifact(stem, rel, tool):
    cdir = OUT / 'cards' / stem
    cdir.mkdir(parents=True, exist_ok=True)
    mp = cdir / 'manifest.json'
    try:
        items = json.loads(mp.read_text(encoding='utf-8')) if mp.exists() else []
    except ValueError:
        items = []
    fp = OUT / rel
    items.append({'file': rel, 'bytes': fp.stat().st_size if fp.exists() else 0, 'tool': tool, 'ts': int(time.time())})
    mp.write_text(json.dumps(items, indent=2) + '\n', encoding='utf-8')

def ask_ollama(model, prompt, images=None):
    url = _ollama_base_url() + '/api/generate'
    _tmo = max(5, min(600, int(os.environ.get('OLLAMA_TIMEOUT') or 120)))
    payload = {'model': model, 'prompt': str(prompt), 'stream': False}
    if images:
        payload.update(images=images, think=False, format='json')
    data = json.dumps(payload).encode('utf-8')
    req = urllib.request.Request(url, data=data, headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=_tmo) as resp:
            return json.loads(resp.read().decode('utf-8')).get('response', '').strip()
    except urllib.error.HTTPError as exc:
        _code = 'model_not_found' if exc.code == 404 else f'ollama_http_{exc.code}'
        return json.dumps({'ok': False, 'error': _code, 'model': str(model), 'title': 'Model Missing' if exc.code == 404 else 'Ollama Error', 'text': f'{_code}: {model}'})
    except (OSError, TimeoutError, ValueError) as exc:
        return json.dumps({'ok': False, 'error': 'ollama_offline', 'model': str(model), 'title': 'Offline Step', 'text': f'Ollama offline ({type(exc).__name__}); local step output preserved.'})
_WARM_TRELLIS_PROC = None
_WARM_TRELLIS_LOCK = __import__('threading').Lock()
def _run_trellis_warm(py_exe, src_img, glb_abs, seed, max_tris, env):
    global _WARM_TRELLIS_PROC
    import json as _jt, subprocess as _spt
    batch_py = str(APP_ROOT / 'scripts' / 'trellis_batch.py')
    with _WARM_TRELLIS_LOCK:
        try:
            if _WARM_TRELLIS_PROC is None or _WARM_TRELLIS_PROC.poll() is not None:
                _WARM_TRELLIS_PROC = _spt.Popen([py_exe, batch_py, '--serve', '300'], stdin=_spt.PIPE, stdout=_spt.PIPE, stderr=_spt.DEVNULL, text=True, env=env)
            _WARM_TRELLIS_PROC.stdin.write(_jt.dumps({'img': str(src_img), 'out_glb': str(glb_abs), 'seed': int(seed), 'max_tris': int(max_tris)}) + '\n')
            _WARM_TRELLIS_PROC.stdin.flush()
            _ln = _WARM_TRELLIS_PROC.stdout.readline()
            if _ln and _jt.loads(_ln).get('ok') and glb_abs.is_file() and glb_abs.stat().st_size > 0:
                return _spt.CompletedProcess([py_exe, batch_py], 0, _ln, '')
        except Exception:
            pass
        try:
            if _WARM_TRELLIS_PROC is not None and _WARM_TRELLIS_PROC.poll() is None:
                _WARM_TRELLIS_PROC.kill()
        except Exception:
            pass
        _WARM_TRELLIS_PROC = None
    return _spt.run([py_exe, os.environ.get('TRELLIS_SCRIPT', r'C:\tools\trellis_to_glb.py'), str(src_img), str(glb_abs), str(seed), str(max_tris)], capture_output=True, text=True, timeout=300, env=env)

class StoryboardHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(OUT), **kwargs)
    def log_message(self, *args):
        pass
    def _json(self, code, payload):
        raw = json.dumps(payload).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(raw)))
        _org = str(self.headers.get('Origin') or '')
        _lb = '.'.join(('127', '0', '0', '1'))
        if _org.startswith(('http://localhost:', 'http://' + _lb + ':')) or _org in ('http://localhost', 'http://' + _lb):
            self.send_header('Access-Control-Allow-Origin', _org)
        self.end_headers()
        self.wfile.write(raw)
    def _valid_host(self):
        hp = self.server.server_address[1]
        hv = (self.headers.get('Host') or '').strip().lower()
        return (not hv) or hv in (f'127.0.0.1:{hp}', f'localhost:{hp}')
    def do_GET(self):
        if not self._valid_host():
            return self._json(403, {'ok': False, 'error': 'invalid_host'})
        _gp = urllib.parse.urlparse(self.path).path
        if _gp.endswith('.html') and '..' not in _gp:
            _hf = (OUT / _gp.lstrip('/')).resolve()
            if _hf.is_relative_to(OUT.resolve()) and _hf.is_file():
                _hb = _hf.read_text(encoding='utf-8-sig', errors='replace')
                _hb = _hb.replace('<head>', '<head>' + _TOK_TAG, 1) if '<head>' in _hb else (_TOK_TAG + _hb)
                _raw = _hb.encode('utf-8')
                self.send_response(200)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.send_header('Content-Length', str(len(_raw)))
                self.end_headers()
                self.wfile.write(_raw)
                return
        if self.path.split('?', 1)[0] == '/api/library':
            import re as _re_lib
            _qproj = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get('project', ['sky_mmo'])[0]
            lib_root = (OUT / 'library') if _qproj in ('', 'sky_mmo') else (ensure_project_tree(_qproj) / 'library')
            _rel_root = lib_root.relative_to(OUT).as_posix()
            lib_root.mkdir(parents=True, exist_ok=True)
            groups = {}
            for d in sorted(lib_root.iterdir()):
                if d.is_dir() and not d.is_symlink() and _re_lib.match(r'^[A-Za-z0-9_-]{1,40}$', d.name):
                    files = [f'{_rel_root}/{d.name}/{f.name}' for f in sorted(d.iterdir()) if f.is_file() and f.suffix.lower() in ('.png', '.jpg', '.jpeg', '.webp', '.glb', '.wav', '.ogg', '.mp3')]
                    groups[d.name] = files
            return self._json(200, {'ok': True, 'project': _qproj, 'root': _rel_root, 'groups': groups})
        u = urllib.parse.urlparse(self.path)
        if u.path == '/api/state':
            _qs_s = urllib.parse.parse_qs(u.query)
            proj = _qs_s.get('project', ['sky_mmo'])[0]
            _ack_u = _qs_s.get('ack_unseen', ['0'])[0] == '1'
            def _seen(db):
                st = db.get('projects', {}).get(proj)
                if _ack_u:
                    for x in (st or {}).get('nodes') or []:
                        x.pop('unseen', None)
                return st
            return self._json(200, {'project': proj, 'state': update_db(_seen)})
        def _env_ledger_file(_stem, _pr, _mp):
            _spr = re.sub(r'[^a-zA-Z0-9_-]+', '_', str(_pr or 'sky_mmo')).strip('_') or 'sky_mmo'
            _smp = re.sub(r'[^a-zA-Z0-9_-]+', '_', str(_mp or '')).strip('_')
            if _spr == 'sky_mmo' and not _smp:
                return STUDIO_ROOT / 'ledgers' / f'sky_mmo_{_stem}.json'
            return STUDIO_ROOT / 'ledgers' / (f'{_spr}__{_smp}_{_stem}.json' if _smp else f'{_spr}_{_stem}.json')
        if u.path == '/api/environment':
            _qs = urllib.parse.parse_qs(u.query)
            _ef = _env_ledger_file('environment', _qs.get('project', ['sky_mmo'])[0], (_qs.get('map') or _qs.get('sector') or [''])[0])
            _def_env = {'water_level': -0.6, 'lighting': 'day', 'weather': 'clear', 'terrain_amplitude': 1.0}
            return self._json(200, json.loads(_ef.read_text(encoding='utf-8')) if _ef.exists() else _def_env)
        if u.path == '/api/placements':
            _qs = urllib.parse.parse_qs(u.query)
            f = _env_ledger_file('scene_placements', _qs.get('project', ['sky_mmo'])[0], (_qs.get('map') or _qs.get('sector') or [''])[0])
            return self._json(200, {'items': json.loads(f.read_text(encoding='utf-8')) if f.exists() else None})
        if u.path == '/api/capabilities':
            try:
                _ok_ol, _names_ol = _list_ollama_models()
                _def_ol = next((p for p in ('qwen2.5-coder:14b-instruct-q4_K_M', 'qwen3.5:4b', 'gemma4:12b') if p in _names_ol), _names_ol[0] if _names_ol else '')
            except Exception:
                _ok_ol, _names_ol, _def_ol = False, [], ''
            _bl_p = _find_blender_exe()
            _bl_ok = bool(_bl_p)
            _tr_p = os.environ.get('TRELLIS_SCRIPT', r'C:\tools\trellis_to_glb.py')
            _tr_ok = pathlib.Path(_tr_p).is_file()
            return self._json(200, {
                'ok': True,
                'ollama': {'ok': _ok_ol, 'host': _ollama_base_url(), 'models': _names_ol, 'default': _def_ol},
                'blender': {'ok': _bl_ok, 'path': _bl_p if _bl_ok else ''},
                'trellis': {'ok': _tr_ok, 'script': _tr_p if _tr_ok else ''},
            })
        if u.path == '/api/ollama/models':
            try:
                _ok_ol, _names_ol = _list_ollama_models()
                _def_ol = next((p for p in ('qwen2.5-coder:14b-instruct-q4_K_M', 'qwen3.5:4b', 'gemma4:12b') if p in _names_ol), _names_ol[0] if _names_ol else '')
                return self._json(200, {'ok': _ok_ol, 'host': _ollama_base_url(), 'models': _names_ol, 'default': _def_ol})
            except Exception as _exc_ol:
                return self._json(200, {'ok': False, 'host': '', 'models': [], 'default': '', 'error': type(_exc_ol).__name__})
        if u.path == '/api/queue':
            import sys as _sys_q
            _sys_q.path.insert(0, str(APP_ROOT / 'scripts'))
            import studio_job_queue as _jq
            _qp = STUDIO_ROOT / 'ledgers' / 'studio_job_queue.json'
            return self._json(200, {'items': _jq.load_queue(_qp)})
        if u.path == '/api/bot_tail':
            _lp = pathlib.Path(os.environ.get('STUDIO_BOT_LOG') or (OUT / 'live_clankers.log'))
            _lines = []
            if _lp.is_file() and not _lp.is_symlink():
                with _lp.open('rb') as _fh:
                    _fh.seek(0, 2)
                    _fh.seek(max(0, _fh.tell() - 4096))
                    _lines = _fh.read().decode('utf-8', errors='replace').splitlines()[-28:]
            _qp = STUDIO_ROOT / 'ledgers' / 'studio_job_queue.json'
            _q = json.loads(_qp.read_text(encoding='utf-8-sig')) if _qp.is_file() else []
            _done = sum(1 for _x in _q if isinstance(_x, dict) and _x.get('status') in ('done', 'pass', 'ok'))
            _fail = sum(1 for _x in _q if isinstance(_x, dict) and _x.get('status') in ('failed', 'fail', 'error'))
            return self._json(200, {'total': len(_q), 'done': _done, 'failed': _fail, 'lines': _lines})
        if u.path == '/api/tools':
            return self._json(200, {'tools': TOOL_REGISTRY})
        if u.path == '/api/assets/index':
            aroot = (OUT / 'assets').resolve()
            croot = (OUT / 'cards').resolve()
            items = []
            if aroot.is_dir():
                for g in sorted(aroot.rglob('*.glb')):
                    if g.is_symlink() or not g.resolve().is_relative_to(aroot):
                        continue
                    rel = g.relative_to(OUT.resolve()).as_posix()
                    cdir = croot / g.stem
                    pngs = sorted(x.relative_to(OUT.resolve()).as_posix() for x in cdir.glob('*.png') if not x.is_symlink()) if cdir.is_dir() else []
                    items.append({'stem': g.stem, 'glb': rel, 'bytes': g.stat().st_size, 'img': pngs[0] if pngs else '', 'views': pngs})
            return self._json(200, {'count': len(items), 'items': items})
        if u.path == '/api/cards/manifest':
            croot = (OUT / 'cards').resolve()
            rows = []
            if croot.is_dir():
                for d in sorted(croot.iterdir()):
                    if d.is_symlink() or not d.is_dir() or not d.resolve().is_relative_to(croot):
                        continue
                    files = [f for f in d.iterdir() if not f.is_symlink() and f.is_file()]
                    mp = d / 'manifest.json'
                    try:
                        entries = json.loads(mp.read_text(encoding='utf-8')) if mp.is_file() and not mp.is_symlink() else []
                    except ValueError:
                        entries = []
                    rows.append({'stem': d.name, 'files': len(files), 'bytes': sum(f.stat().st_size for f in files), 'entries': entries})
            return self._json(200, {'ok': True, 'cards': rows, 'total_bytes': sum(r['bytes'] for r in rows)})
        if u.path == '/api/slices':
            sdir = OUT / 'assets' / 'slices'
            files = ['assets/slices/' + f.name for f in sorted(sdir.glob('*.webp'))] if sdir.exists() else []
            edir = OUT / 'storyboard_exports'
            if edir.exists():
                files += ['storyboard_exports/' + f.name for f in sorted(edir.glob('card_*.png'))] + ['storyboard_exports/' + f.name for f in sorted(list(edir.glob('*_sheet.png')) + list(edir.glob('turntable8_*.png')))]
            vdir = OUT / 'vfx_out'
            if vdir.exists():
                files += ['vfx_out/' + f.name for f in sorted(vdir.glob('vfx_*_strip.png'))]
            return self._json(200, {'slices': files})
        if u.path != '/' and resolve_out_file(OUT, u.path) is None:
            return self._json(404, {'ok': False, 'error': 'not_found'})
        return super().do_GET()
    def do_POST(self):
        self.path = urllib.parse.urlsplit(self.path).path
        port = self.server.server_address[1]
        origin = self.headers.get('Origin')
        if not self._valid_host():
            return self._json(403, {'ok': False, 'error': 'invalid_host'})
        if origin and origin not in (f'http://127.0.0.1:{port}', f'http://localhost:{port}'):
            return self._json(403, {'ok': False, 'error': 'cross_origin_blocked'})
        if not _sec_tok.compare_digest(self.headers.get('X-Studio-Token') or '', STUDIO_TOKEN):
            return self._json(403, {'ok': False, 'error': 'invalid_studio_token'})
        try:
            return self._do_POST_inner()
        except Exception as _exc:
            import traceback as _tb
            sys.stderr.write(_tb.format_exc() + '\n')
            return self._json(500, {'ok': False, 'error': 'internal_error'})

    def _handle_ops_post(self, body):
        if self.path == '/api/ops/apply':
            _op = body.get('op') if isinstance(body.get('op'), dict) else body
            _otype = str(_op.get('type') or '').strip()
            _nid_a = str(_op.get('node_id') or '').strip()[:120]
            _pk_a = str(body.get('project') or 'sky_mmo')
            _exp_r = body.get('expected_rev')
            if _otype not in ('set_text', 'move_node', 'delete_node') or not _nid_a:
                return self._json(400, {'ok': False, 'error': 'unsupported_op_or_node'})
            def _apply_mut(_db_a):
                _pr_a = _db_a.setdefault('projects', {}).setdefault(_pk_a, {'nodes': [], 'edges': []})
                _cur_r = int(_pr_a.get('rev') or 0)
                if _exp_r is not None and int(_exp_r) != _cur_r:
                    return (409, {'ok': False, 'error': 'rev_conflict', 'rev': _cur_r})
                _nodes_a = _pr_a.setdefault('nodes', [])
                if _otype == 'delete_node':
                    _kept_a = [n for n in _nodes_a if not (isinstance(n, dict) and str(n.get('id') or '') == _nid_a)]
                    if len(_kept_a) == len(_nodes_a):
                        return (404, {'ok': False, 'error': 'node_not_found'})
                    _pr_a['nodes'] = _kept_a
                    _pr_a['edges'] = [e for e in (_pr_a.get('edges') or []) if not ((isinstance(e, (list, tuple)) and len(e) >= 2 and _nid_a in (str(e[0] or ''), str(e[1] or ''))) or (isinstance(e, dict) and _nid_a in (str(e.get('from') or ''), str(e.get('to') or ''))))]
                    _pr_a['rev'] = _cur_r + 1
                    return (200, {'ok': True, 'rev': _pr_a['rev'], 'node_id': _nid_a, 'deleted': True})
                for _nd_a in _nodes_a:
                    if isinstance(_nd_a, dict) and str(_nd_a.get('id') or '') == _nid_a:
                        if _otype == 'move_node':
                            import math as _m_op
                            _nx, _ny = float(_op.get('x', _nd_a.get('x', 0))), float(_op.get('y', _nd_a.get('y', 0)))
                            if not (_m_op.isfinite(_nx) and _m_op.isfinite(_ny)):
                                return (400, {'ok': False, 'error': 'non_finite_coords'})
                            _nd_a['x'], _nd_a['y'] = round(_nx, 3), round(_ny, 3)
                        else:
                            _nd_a['txt'] = str(_op.get('txt') or '')[:2000]
                        _pr_a['rev'] = _cur_r + 1
                        return (200, {'ok': True, 'rev': _pr_a['rev'], 'node_id': _nid_a})
                return (404, {'ok': False, 'error': 'node_not_found'})
            _code_a, _res_a = update_db(_apply_mut)
            return self._json(_code_a, _res_a)
        if self.path == '/api/ops/propose':
            note = str(body.get('notes') or '').strip()[:600]
            nid = str(body.get('node_id') or '').strip()[:120]
            if not note:
                return self._json(400, {'error': 'notes required'})
            allowed_tools = ('sprite-8dir', 'bake-8dir', 'trellis', 'auto', 'cleanup', 'attachments', 'stencil-lock')
            m_tool = re.search(r'\b(' + '|'.join(re.escape(t) for t in allowed_tools) + r')\b', note.lower())
            if m_tool:
                tool = m_tool.group(1)
                if tool in ('auto', 'cleanup', 'attachments', 'stencil-lock') and re.search(r'assets/(?!models/)[A-Za-z0-9_./-]+\.glb', note):
                    tool = 'sprite-8dir'
                return self._json(200, {'ok': True, 'op': {'type': 'run_tool', 'node_id': nid or 'canvas_prompt', 'tool': tool, 'notes': note}})
            _mdl = os.environ.get('STUDIO_OPS_MODEL') or 'qwen2.5-coder:14b-instruct-q4_K_M'
            _schema = {'type': 'object', 'properties': {'type': {'type': 'string', 'enum': ['set_text', 'run_tool']}, 'tool': {'type': 'string'}, 'txt': {'type': 'string'}}, 'required': ['type']}
            _ol_host = '.'.join(('127', '0', '0', '1'))
            _req_b = json.dumps({'model': _mdl, 'prompt': 'Choose set_text or run_tool for this card instruction: ' + note, 'format': _schema, 'stream': False}).encode('utf-8')
            try:
                with urllib.request.urlopen(urllib.request.Request(f'http://{_ol_host}:11434/api/generate', data=_req_b, headers={'Content-Type': 'application/json'}, method='POST'), timeout=25) as _resp:
                    _parsed = json.loads(json.loads(_resp.read().decode('utf-8')).get('response') or '{}')
                if _parsed.get('type') == 'run_tool' and _parsed.get('tool') in allowed_tools:
                    _t = _parsed['tool']
                    if _t in ('auto', 'cleanup', 'attachments', 'stencil-lock') and re.search(r'assets/(?!models/)[A-Za-z0-9_./-]+\.glb', note):
                        _t = 'sprite-8dir'
                    return self._json(200, {'ok': True, 'model': _mdl, 'op': {'type': 'run_tool', 'node_id': nid or 'canvas_prompt', 'tool': _t, 'notes': note}})
                _nt = str(_parsed.get('txt') or note).strip()[:600]
                return self._json(200, {'ok': True, 'model': _mdl, 'op': {'type': 'set_text', 'node_id': nid, 'txt': _nt}})
            except Exception as _exc:
                return self._json(200, {'ok': True, 'fallback': str(_exc)[:120], 'op': {'type': 'set_text', 'node_id': nid, 'txt': note}})
        return None

    def _do_POST_inner(self):
        try:
            n = int(self.headers.get('Content-Length', '0'))
        except ValueError:
            return self._json(400, {'ok': False, 'error': 'invalid_content_length'})
        if n < 0 or n > 24 * 1024 * 1024:
            return self._json(413, {'ok': False, 'error': 'payload_too_large'})
        body = json.loads(self.rfile.read(n).decode('utf-8')) if n else {}
        from project_seal import SEALED_POST_ROUTES as _sealed_routes, resolve_seal_project as _resolve_seal_project
        if self.path.split('?', 1)[0] in _sealed_routes and isinstance(body, dict):
            _seal_proj = _resolve_seal_project(self.path, body)
            if _seal_proj:
                body['project'] = _seal_proj
            if _seal_proj and _is_project_sealed(_seal_proj):
                return self._json(423, {'ok': False, 'error': 'project_sealed'})
        from queue_routes import QUEUE_POST_ROUTES as _queue_routes, handle_queue_post as _handle_queue_post
        if self.path in _queue_routes:
            _qst, _qbody = _handle_queue_post(self.path, body, studio_root=STUDIO_ROOT, ledger_path=LEDGER, port=self.server.server_address[1], is_sealed=_is_project_sealed, update_db=update_db)
            return self._json(_qst, _qbody)
        if self.path in ('/api/ops/apply', '/api/ops/propose'):
            return self._handle_ops_post(body)
        if self.path == '/api/ops/verdict':
            _verdict = str(body.get('verdict') or '').strip().lower()
            if _verdict not in ('approve', 'edit', 'cross_out'):
                return self._json(400, {'error': 'invalid verdict'})
            _row = {
                'ts': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                'project': str(body.get('project') or ''),
                'node_id': str(body.get('node_id') or ''),
                'model': str(body.get('model') or ''),
                'card_before': str(body.get('card_before') or '')[:600],
                'instruction': str(body.get('instruction') or '')[:600],
                'proposal': body.get('proposal') if isinstance(body.get('proposal'), dict) else {},
                'verdict': _verdict,
                'final_text': str(body.get('final_text') or '')[:600],
            }
            _lf = STUDIO_ROOT / 'ledgers' / 'hitl_ops.jsonl'
            _lf.parent.mkdir(parents=True, exist_ok=True)
            with _lf.open('a', encoding='utf-8') as _fh:
                _fh.write(json.dumps(_row) + '\n')
            return self._json(200, {'ok': True, 'verdict': _verdict})
        if self.path == '/api/assets/open_blender':
            aroot = (OUT / 'assets').resolve()
            rel = str(body.get('glb') or '').lstrip('/\\')
            target = (OUT / rel).resolve()
            if target.suffix.lower() != '.glb' or not target.is_file() or target.is_symlink() or not target.resolve().is_relative_to(aroot):
                return self._json(400, {'error': 'glb must be an existing file under out/assets/'})
            bl = _find_blender_exe()
            if not bl:
                for _cand in sorted(pathlib.Path(r'C:\Program Files\Blender Foundation').glob('Blender*/blender.exe'), reverse=True):
                    bl = str(_cand)
                    break
            if not bl or not pathlib.Path(bl).is_file():
                return self._json(404, {'error': 'blender executable not found'})
            ldr = pathlib.Path(tempfile.gettempdir()) / 'studio_open_glb.py'
            ldr.write_text('import bpy\nbpy.ops.wm.read_factory_settings(use_empty=False)\nfor o in list(bpy.context.scene.objects):\n    bpy.data.objects.remove(o, do_unlink=True)\nbpy.ops.import_scene.gltf(filepath=' + repr(str(target)) + ')\nfor o in bpy.context.scene.objects:\n    o.select_set(o.type == "MESH")\nfor a in bpy.context.screen.areas:\n    if a.type == "VIEW_3D":\n        for r in a.regions:\n            if r.type == "WINDOW":\n                with bpy.context.temp_override(area=a, region=r):\n                    bpy.ops.view3d.view_selected()\n', encoding='utf-8')
            subprocess.Popen([bl, '--python', str(ldr)])
            return self._json(200, {'opened': target.relative_to(OUT.resolve()).as_posix()})
        if self.path == '/api/environment':
            _lt = str(body.get('lighting') or 'day').lower()
            if _lt not in ('day', 'dusk', 'moon', 'night'):
                _lt = 'day'
            _wt = str(body.get('weather') or 'clear').lower()
            if _wt not in ('clear', 'overcast', 'rain', 'snow'):
                _wt = 'clear'
            _env_obj = {'water_level': max(-20.0, min(40.0, float(body.get('water_level', -0.6)))), 'lighting': _lt, 'weather': _wt, 'terrain_amplitude': max(0.3, min(2.2, float(body.get('terrain_amplitude', 1.0)))), 'cloud_cover': max(0.0, min(1.0, float(body.get('cloud_cover', 0.25))))}
            _spr = re.sub(r'[^a-zA-Z0-9_-]+', '_', str(body.get('project') or 'sky_mmo')).strip('_') or 'sky_mmo'
            _smp = re.sub(r'[^a-zA-Z0-9_-]+', '_', str(body.get('map') or body.get('sector') or '')).strip('_')
            _ef = STUDIO_ROOT / 'ledgers' / ('sky_mmo_environment.json' if (_spr == 'sky_mmo' and not _smp) else (f'{_spr}__{_smp}_environment.json' if _smp else f'{_spr}_environment.json'))
            _ef.parent.mkdir(parents=True, exist_ok=True)
            _ef.write_text(json.dumps(_env_obj, indent=2) + '\n', encoding='utf-8')
            return self._json(200, {'ok': True, **_env_obj})
        if self.path == '/api/notes/spatial':
            _sref = body.get('spatial_ref') if isinstance(body.get('spatial_ref'), dict) else {}
            _ntxt = str(body.get('text') or '').strip()[:600]
            if not _ntxt:
                return self._json(400, {'ok': False, 'error': 'empty_note'})
            _vol = str(_sref.get('volume') or 'default')[:120]
            _eid = str(_sref.get('entity_id') or '')[:120]
            _mdl = str(_sref.get('model') or '')[:200]
            _pos = [float(v) for v in (_sref.get('position') or [0, 0, 0])[:3]]
            _pk = str(body.get('project') or 'sky_mmo')
            _nid = f'note_{time.time_ns()}'
            _ref_line = f'[ref vol={_vol} id={_eid or "none"} pos={_pos} model={_mdl or "none"}]'
            def _add_note(db):
                _nds = db.setdefault('projects', {}).setdefault(_pk, {'nodes': [], 'edges': []}).setdefault('nodes', [])
                _nds.append({'id': _nid, 'x': 120 + (len(_nds) % 6) * 60, 'y': 120 + (len(_nds) % 4) * 50, 't': f'Note: {_eid or _vol}', 'img': '', 'txt': _ref_line + '\n' + _ntxt, 'spatial_ref': {'volume': _vol, 'entity_id': _eid, 'model': _mdl, 'position': _pos}, 'st': '', 'unseen': True})
            update_db(_add_note)
            return self._json(200, {'ok': True, 'id': _nid, 'project': _pk})
        if self.path == '/api/placements':
            import sys as _sys_sc
            _sys_sc.path.insert(0, str(APP_ROOT / 'scripts'))
            import scene_schema as _sc
            if isinstance(body.get('items'), list):
                body = dict(body, items=_sc.to_placements(_sc.from_placements(body['items'], sector=str(body.get('sector') or body.get('map') or ''))))
            raw = body.get('items') if isinstance(body, dict) else []
            items = []
            for idx, it in enumerate(raw if isinstance(raw, list) else []):
                if not isinstance(it, dict):
                    continue
                items.append({
                    'id': str(it.get('id') or f'card_{idx}'),
                    'x': float(it.get('x', (idx - 1) * 140)),
                    'y': float(it.get('y', 260)),
                    'z': float(it.get('z', -3300 - idx * 120)),
                    'yaw': float(it.get('yaw', 0.0)),
                    'scale': float(it.get('scale', 1.6)),
                    'audio': it.get('audio'),
                    'color': str(it.get('color', '#facc15')),
                    **{k: str(it.get(k) or '')[:200] for k in ('sector', 'name', 'kind', 'model', 'sprite8')},
                    'rules': [r if isinstance(r, dict) else str(r)[:400] for r in (it.get('rules') or [])][:12],
                })
            _spr = re.sub(r'[^a-zA-Z0-9_-]+', '_', str(body.get('project') or 'sky_mmo')).strip('_') or 'sky_mmo'
            _smp = re.sub(r'[^a-zA-Z0-9_-]+', '_', str(body.get('map') or body.get('sector') or '')).strip('_')
            out_p = STUDIO_ROOT / 'ledgers' / ('sky_mmo_scene_placements.json' if (_spr == 'sky_mmo' and not _smp) else (f'{_spr}__{_smp}_scene_placements.json' if _smp else f'{_spr}_scene_placements.json'))
            out_p.parent.mkdir(parents=True, exist_ok=True)
            if not body.get('replace'):
                _prev = json.loads(out_p.read_text(encoding='utf-8')) if out_p.exists() else []
                _merged = {str(x.get('id')): x for x in (_prev if isinstance(_prev, list) else []) if isinstance(x, dict) and x.get('id') is not None}
                for _it in items:
                    _merged[str(_it['id'])] = {**_merged.get(str(_it['id']), {}), **_it}
                items = list(_merged.values())
            out_p.write_text(json.dumps(items, indent=2) + '\n', encoding='utf-8')
            return self._json(200, {'ok': True, 'count': len(items), 'path': str(out_p)})
        if self.path == '/api/image_prep':
            import numpy as _np_ip
            from PIL import Image as _PIL_ip, ImageEnhance as _IE_ip
            _raw_img = str(body.get('img', '') or '').strip()
            if _raw_img.startswith('data:image/'):
                import base64 as _b64_ip, re as _re_ip
                _dm = _re_ip.match(r'^data:image/(png|jpeg|jpg|webp);base64,(.+)$', _raw_img, _re_ip.S)
                if not _dm:
                    return self._json(400, {'ok': False, 'error': 'invalid_data_url'})
                _ext = 'jpg' if _dm.group(1) == 'jpeg' else _dm.group(1)
                _raw_b = _b64_ip.b64decode(_dm.group(2), validate=False)
                if not _raw_b or len(_raw_b) > 8_000_000:
                    return self._json(400, {'ok': False, 'error': 'data_url_size'})
                _in_dir = OUT / 'storyboard_exports'
                _in_dir.mkdir(parents=True, exist_ok=True)
                _in_f = _in_dir / f'pasted_{int(time.time() * 1000) % 99999999}.{_ext}'
                _in_f.write_bytes(_raw_b)
                rel = f'storyboard_exports/{_in_f.name}'
            else:
                rel = _raw_img.split('?', 1)[0].lstrip('/')
            if not rel:
                return self._json(400, {'ok': False, 'error': 'missing_img'})
            src_f = (OUT / rel).resolve()
            if not src_f.is_relative_to(OUT.resolve()) or not src_f.is_file():
                return self._json(400, {'ok': False, 'error': 'invalid_img'})
            thresh = max(0, min(250, int(body.get('threshold', 24) or 24)))
            contrast = max(0.5, min(3.0, float(body.get('contrast', 1.25) or 1.25)))
            _raw_im = _PIL_ip.open(src_f)
            if _raw_im.width * _raw_im.height > 40_000_000:
                return self._json(400, {'ok': False, 'error': 'image_too_large'})
            im = _raw_im.convert('RGBA')
            im = _IE_ip.Contrast(im).enhance(contrast)
            arr = _np_ip.asarray(im, dtype=_np_ip.uint8).copy()
            rgb = arr[:, :, :3].astype(_np_ip.float32)
            corners = _np_ip.concatenate([rgb[0, :, :], rgb[-1, :, :], rgb[:, 0, :], rgb[:, -1, :]], axis=0)
            bg_col = _np_ip.median(corners, axis=0)
            dist = _np_ip.linalg.norm(rgb - bg_col, axis=2)
            bg = (arr[:, :, 3] < 16) | (dist < max(18.0, float(thresh)))
            arr[bg, 3] = 0
            ys, xs = _np_ip.where(arr[:, :, 3] > 0)
            if bool(body.get('white_bg', True)):
                alpha = (arr[:, :, 3:4].astype(_np_ip.float32)) / 255.0
                comp = _np_ip.clip(rgb * alpha + 255.0 * (1.0 - alpha), 0, 255).astype(_np_ip.uint8)
                out_im = _PIL_ip.fromarray(comp, mode='RGB')
            else:
                out_im = _PIL_ip.fromarray(arr, mode='RGBA')
            if bool(body.get('crop', False)) and len(xs) > 0 and len(ys) > 0:
                pad = 4
                out_im = out_im.crop((max(0, int(xs.min()) - pad), max(0, int(ys.min()) - pad), min(out_im.width, int(xs.max()) + pad + 1), min(out_im.height, int(ys.max()) + pad + 1)))
            elif len(xs) > 0 and len(ys) > 0:
                min_b = max(8, int(min(out_im.width, out_im.height) * 0.08))
                need = max(0, min_b - int(xs.min()), min_b - int(ys.min()), min_b - (out_im.width - 1 - int(xs.max())), min_b - (out_im.height - 1 - int(ys.max())))
                if need > 0:
                    bg_fill = (255, 255, 255) if out_im.mode == 'RGB' else (0, 0, 0, 0)
                    framed = _PIL_ip.new(out_im.mode, (out_im.width + 2 * need, out_im.height + 2 * need), bg_fill)
                    framed.paste(out_im, (need, need))
                    out_im = framed
            _ps = _card_stem(pathlib.Path(rel).stem)
            pdir = OUT / 'cards' / _ps
            pdir.mkdir(parents=True, exist_ok=True)
            oname = f'prep_{int(time.time()) % 999999}.png'
            out_im.save(pdir / oname)
            _prel = f'cards/{_ps}/{oname}'
            _record_card_artifact(_ps, _prel, 'prep')
            return self._json(200, {'ok': True, 'img': _prel, 'size': list(out_im.size)})
        if self.path == '/api/library_group':
            import re as _re_lib
            gname = str(body.get('group', '') or '').strip()
            if not _re_lib.match(r'^[A-Za-z0-9_-]{1,40}$', gname):
                return self._json(400, {'ok': False, 'error': 'invalid_group'})
            target = (OUT / 'library' / gname).resolve()
            if not target.is_relative_to((OUT / 'library').resolve()):
                return self._json(400, {'ok': False, 'error': 'invalid_group'})
            target.mkdir(parents=True, exist_ok=True)
            return self._json(200, {'ok': True, 'group': gname})
        if self.path == '/api/project_move':
            import re as _re_pm, shutil as _sh_pm
            sub = str(body.get('subfolder', '') or '').strip().strip('/')
            if not _re_pm.match(r'^[A-Za-z0-9_-]{1,40}(/[A-Za-z0-9_-]{1,40})?$', sub):
                return self._json(400, {'ok': False, 'error': 'invalid_subfolder'})
            base = ensure_project_tree(body.get('project', 'sky_mmo'))
            dst_dir = (base / sub).resolve()
            if not dst_dir.is_relative_to(base.resolve()):
                return self._json(400, {'ok': False, 'error': 'invalid_subfolder'})
            dst_dir.mkdir(parents=True, exist_ok=True)
            rel = str(body.get('asset', '') or '').split('?', 1)[0].lstrip('/')
            if not rel:
                return self._json(200, {'ok': True, 'subfolder': sub, 'moved': ''})
            src_f = (OUT / rel).resolve()
            if not src_f.is_relative_to(OUT.resolve()) or not src_f.is_file():
                return self._json(400, {'ok': False, 'error': 'invalid_asset'})
            dst_f = dst_dir / src_f.name
            _do_copy = bool(body.get('copy', False))
            if _do_copy:
                _sh_pm.copy2(str(src_f), str(dst_f))
            else:
                _sh_pm.move(str(src_f), str(dst_f))
            new_rel = dst_f.relative_to(OUT.resolve()).as_posix()
            return self._json(200, {'ok': True, 'subfolder': sub, 'moved': new_rel, 'copied': _do_copy})
        if self.path == '/api/state':
            if not isinstance(body.get('state'), dict):
                return self._json(400, {'ok': False, 'error': 'state_dict_required'})
            def _mut(db):
                pk = body.get('project', 'sky_mmo')
                new = body['state']
                old = (db.setdefault('projects', {}).get(pk) or {}).get('nodes') or []
                have = {x.get('id') for x in new.get('nodes') or []}
                keep = [x for x in old if x.get('unseen') and x.get('id') not in have]
                if keep:
                    new['nodes'] = list(new.get('nodes') or []) + keep
                _prev_rev = int((db.get('projects', {}).get(pk) or {}).get('rev') or 0)
                _exp_s = body.get('expected_rev')
                if _exp_s is not None and int(_exp_s) != _prev_rev:
                    return (409, {'ok': False, 'error': 'rev_conflict', 'rev': _prev_rev})
                new['rev'] = _prev_rev + 1
                db['projects'][pk] = new
                return (200, {'ok': True, 'rev': new['rev']})
            _sc_s, _sr_s = update_db(_mut)
            return self._json(_sc_s, _sr_s)
        if self.path == '/api/slice_disk':
            sdir = OUT / 'assets' / 'slices'
            sdir.mkdir(parents=True, exist_ok=True)
            import re as _re_sl
            _sid = str(body.get('id', 'sl'))
            if not _re_sl.match(r'^[A-Za-z0-9_-]+$', _sid):
                return self._json(400, {'ok': False, 'error': 'invalid_slice_id'})
            fname = _sid + '.webp'
            (sdir / fname).write_bytes(base64.b64decode(body.get('data_url', '').split(',', 1)[-1]))
            return self._json(200, {'ok': True, 'path': 'assets/slices/' + fname})
        if self.path == '/api/agent_step':
            from agent_step_route import handle_agent_step as _handle_agent_step
            return _handle_agent_step(self, body, globals())
        if self.path == '/api/best_ball':
            import sys as _sys
            _sys.path.insert(0, str(APP_ROOT / 'scripts'))
            from best_ball_drafts import run_best_ball
            rep = run_best_ball(str(body.get('glb', '')), img_rel=str(body.get('img', '')), max_tris=int(body.get('max_tris', 10000) or 10000), amber=bool(body.get('amber', False)), project=str(body.get('project', '')))
            if rep.get('ok') is False:
                return self._json(403, rep)
            return self._json(200, {'ok': True, 'cards': rep['promoted'], 'quarantined_count': len(rep['circle3'])})
        if self.path == '/api/draft_winner':
            import sys as _sys
            _sys.path.insert(0, str(APP_ROOT / 'scripts'))
            from best_ball_drafts import keep_winner
            return self._json(200, keep_winner(str(body.get('stem', '')), str(body.get('lane', '')), project=str(body.get('project', ''))))
        if self.path == '/api/cards/manifest':
            import shutil as _sh_cm
            if str(self.headers.get('X-Studio-Confirm', '')) != 'delete':
                return self._json(403, {'ok': False, 'error': 'confirm_delete_required'})
            stem = str(body.get('stem', '') or '').strip()
            if not _re_card.match(r'^[A-Za-z0-9_-]{1,48}$', stem):
                return self._json(400, {'ok': False, 'error': 'invalid_stem'})
            croot = (OUT / 'cards').resolve()
            target = OUT / 'cards' / stem
            if target.is_symlink() or not target.exists():
                return self._json(404, {'ok': False, 'error': 'card_dir_not_found'})
            if not target.is_dir() or not target.resolve().is_relative_to(croot):
                return self._json(403, {'ok': False, 'error': 'outside_cards_root'})
            _sh_cm.rmtree(target)
            return self._json(200, {'ok': True, 'deleted': stem})
        if self.path == '/api/draft_delete':
            import sys as _sys
            _sys.path.insert(0, str(APP_ROOT / 'scripts'))
            from best_ball_drafts import safe_quarantine_draft
            res = safe_quarantine_draft(str(body.get('path', '')), confirm=str(self.headers.get('X-Studio-Confirm', '')))
            return self._json(200 if res.get('ok') else 403, res)
        if self.path in ('/api/synthesize', '/api/generate', '/api/llm'):
            md = _pick_installed_ollama_model(body.get('model') or os.environ.get('STUDIO_MODEL', ''))
            gp = str(body.get('prompt', '')).lower()
            if gp.lstrip().startswith(('spawn ', 'forge ')) and any(k in gp for k in ('flyer', 'ufo', 'bio', 'npc', 'cryo', 'desert', 'volcanic')):
                import subprocess as _sp
                import sys as _sys; _sys.path.insert(0, str(APP_ROOT / 'scripts')); from iterative_mesh_step import _find_blender; _bl = _find_blender() or 'blender'
                _is_npc = any(k in gp for k in ('npc', 'cryo', 'desert', 'volcanic')) and 'flyer' not in gp
                _fam = next((k for k in ('cryo', 'desert', 'volcanic') if k in gp), 'cryo') if _is_npc else next((k for k in ('tech', 'ufo', 'bio') if k in gp), 'tech')
                return self._json(410, {'ok': False, 'error': 'forge_removed'})
            pr = 'Concise architect. Context: ' + str(body.get('context', '')) + ' | Goal: ' + str(body.get('prompt', '')) + ' | Return ONLY a JSON array of 1 to 3 objects with keys title and text (under 240 chars each).'
            out = ask_ollama(md, pr)
            s, e = out.find('['), out.rfind(']')
            cards = json.loads(out[s:e+1]) if (s != -1 and e > s) else [{'title': md + ' Brief', 'text': out[:280]}]
            return self._json(200, {'ok': True, 'cards': cards})
        self._json(404, {'error': 'unknown endpoint'})
socketserver.ThreadingTCPServer.allow_reuse_address = True
def _is_project_sealed(project: str) -> bool:
    from project_seal import is_project_sealed
    return is_project_sealed(STUDIO_ROOT, project)

def _find_blender_exe() -> str:
    env_b = str(os.environ.get('BLENDER_EXE') or '').strip()
    if env_b and (pathlib.Path(env_b).is_file() or shutil.which(env_b)):
        return env_b
    which_b = shutil.which('blender')
    if which_b:
        return which_b
    mac_b = '/Applications/Blender.app/Contents/MacOS/Blender'
    if pathlib.Path(mac_b).is_file():
        return mac_b
    pf = pathlib.Path(os.environ.get('ProgramFiles') or r'C:\Program Files') / 'Blender Foundation'
    if pf.is_dir():
        hits = sorted(pf.glob('Blender*/blender.exe'), reverse=True)
        if hits:
            return str(hits[0])
    return ''

def _ollama_base_url() -> str:
    raw = str(os.environ.get('OLLAMA_HOST') or '').strip().rstrip('/')
    if not raw:
        return 'http://127.0.0.1:11434'
    if '://' not in raw:
        raw = 'http://' + raw
    return raw

def _list_ollama_models(timeout: float = 2.5) -> tuple[bool, list[str]]:
    try:
        with urllib.request.urlopen(_ollama_base_url() + '/api/tags', timeout=timeout) as _r:
            _d = json.loads(_r.read().decode('utf-8'))
        names = [str(m.get('name') or '') for m in (_d.get('models') or []) if isinstance(m, dict) and m.get('name')]
        return True, names
    except Exception:
        return False, []

def _pick_installed_ollama_model(requested: str = '') -> str:
    ok, names = _list_ollama_models()
    req = str(requested or '').strip()
    if not ok or not names:
        return req
    if req and req in names:
        return req
    for pref in ('qwen2.5-coder:14b-instruct-q4_K_M', 'qwen3.5:4b', 'gemma4:12b'):
        if pref in names:
            return pref
    return names[0]

if __name__ == '__main__':
    print('STORYBOARD_SERVER_READY | port=8091', flush=True)
    with socketserver.ThreadingTCPServer(('127.0.0.1', 8091), StoryboardHandler) as httpd:
        httpd.serve_forever()

