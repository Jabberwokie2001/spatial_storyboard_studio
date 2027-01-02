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
        _sealed_routes = ('/api/state', '/api/ops/apply', '/api/ops/propose', '/api/queue', '/api/queue/run', '/api/queue/remove', '/api/environment', '/api/notes/spatial', '/api/placements', '/api/project_move', '/api/slice_disk', '/api/agent_step', '/api/best_ball', '/api/draft_winner', '/api/draft_delete')
        if self.path.split('?', 1)[0] in _sealed_routes and isinstance(body, dict):
            _seal_proj = (body.get('project') or body.get('target_project') or ('sky_mmo' if self.path.split('?', 1)[0] != '/api/queue/run' else '')).strip()
            if _seal_proj:
                body['project'] = _seal_proj
            if _seal_proj and _is_project_sealed(_seal_proj):
                return self._json(423, {'ok': False, 'error': 'project_sealed'})
        if self.path == '/api/queue':
            import sys as _sys_q
            _sys_q.path.insert(0, str(APP_ROOT / 'scripts'))
            import studio_job_queue as _jq
            _qp = STUDIO_ROOT / 'ledgers' / 'studio_job_queue.json'
            _proj_q = str(body.get('project') or '').strip()
            if not _proj_q:
                _proj_q = str((json.loads(LEDGER.read_text(encoding='utf-8')) if LEDGER.exists() else {}).get('active') or 'default')
            _jb = _jq.enqueue_job(body.get('node_id', ''), tool=body.get('tool', 'auto'), notes=body.get('notes', ''), path=_qp, project=_proj_q, node=body.get('node'), linked=body.get('linked', ''))
            return self._json(200, {'ok': True, 'job': _jb})
        if self.path == '/api/queue/remove':
            import sys as _sys_qr
            _sys_qr.path.insert(0, str(APP_ROOT / 'scripts'))
            import studio_job_queue as _jqr
            _qp = STUDIO_ROOT / 'ledgers' / 'studio_job_queue.json'
            _jid = str(body.get('id') or '')
            _rem = _jqr.remove_job(_jid, path=_qp)
            return self._json(200, {'ok': True, 'remaining': _rem})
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
        if self.path == '/api/queue/run':
            import sys as _sys_q
            _sys_q.path.insert(0, str(APP_ROOT / 'scripts'))
            import studio_job_queue as _jq
            _qp = STUDIO_ROOT / 'ledgers' / 'studio_job_queue.json'
            _lim = max(1, min(16, int(body.get('max_jobs', 16))))
            def _exec_job(jb):
                import urllib.request as _urq
                _sf_q = STUDIO_ROOT / 'ledgers' / 'storyboard_state.json'
                _db_q = json.loads(_sf_q.read_text(encoding='utf-8')) if _sf_q.exists() else {'active': 'default', 'projects': {'default': {'nodes': [], 'edges': []}}}
                _pk_q = str(jb.get('project') or _db_q.get('active') or 'default')
                if _is_project_sealed(_pk_q):
                    return {'dispatched': False, 'ok': False, 'error': 'project_sealed', 'project': _pk_q, 'node_id': str(jb.get('node_id') or '')}
                _nds_q = _db_q.setdefault('projects', {}).setdefault(_pk_q, {'nodes': [], 'edges': []}).setdefault('nodes', [])
                _nid_q = str(jb.get('node_id') or '')
                _nd_q = next((x for x in _nds_q if str(x.get('id')) == _nid_q), jb.get('node') if isinstance(jb.get('node'), dict) else {'id': _nid_q, 't': str(jb.get('title') or _nid_q), 'txt': str(jb.get('txt') or ''), 'img': str(jb.get('img') or '')})
                _n_note = str(jb.get('notes') or '').strip()
                if _n_note and isinstance(_nd_q, dict):
                    _nd_q = dict(_nd_q, txt=_n_note)
                _pl_q = json.dumps({'project': _pk_q, 'node': _nd_q, 'tool': str(jb.get('tool') or 'auto'), 'linked': str(jb.get('linked') or '')}).encode('utf-8')
                _port_q = self.server.server_address[1]
                _rq_q = _urq.Request(f'http://127.0.0.1:{_port_q}/api/agent_step', data=_pl_q, headers={'Content-Type': 'application/json', 'Host': f'127.0.0.1:{_port_q}', 'X-Studio-Token': self.headers.get('X-Studio-Token', '')}, method='POST')
                with _urq.urlopen(_rq_q, timeout=180) as _resp_q:
                    _res_q = json.loads(_resp_q.read().decode('utf-8'))
                if isinstance(_res_q.get('next_node'), dict):
                    _nn_q = dict(_res_q['next_node'], unseen=True)
                    def _append_q(_db_cur):
                        _p_cur = str(jb.get('project') or _db_cur.get('active') or _pk_q)
                        _db_cur.setdefault('projects', {}).setdefault(_p_cur, {'nodes': [], 'edges': []}).setdefault('nodes', []).append(_nn_q)
                    update_db(_append_q)
                return {'dispatched': True, 'ok': bool(_res_q.get('ok')), 'tool': str(jb.get('tool') or 'auto'), 'node_id': _nid_q}
            _done = _jq.drain_queue(_exec_job, path=_qp, max_jobs=_lim, project=body.get('project'))
            return self._json(200, {'ok': True, 'ran': len(_done), 'items': _done})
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
            nd = body.get('node', {})
            md = _pick_installed_ollama_model(body.get('model') or os.environ.get('STUDIO_MODEL', ''))
            linked = str(body.get('linked', ''))[:1200]
            world = f' | Linked rules/story to respect: {linked}' if linked else ''
            title_s = str(nd.get('t', '')).strip()
            notes_s = str(nd.get('txt', '')).strip()
            blob = (title_s + ' ' + notes_s).lower()
            sid = 'step_' + __import__('uuid').uuid4().hex[:12]
            img_rel, extra = '', ''
            _explicit_tool = str(body.get('tool', '') or '').strip().lower() not in ('', 'auto')
            if _explicit_tool or any(k in blob for k in ('3d', 'mesh', 'triangle', 'fidelity', 'glb', 'model', 'hull')):
                import sys as _sys
                _sdir = str(APP_ROOT / 'scripts')
                if _sdir not in _sys.path:
                    _sys.path.insert(0, _sdir)
                import re as _re
                from iterative_mesh_step import build_iterative_step
                _pm = _re.search(r'(assets/models/[A-Za-z0-9_.-]+\.glb)', notes_s)
                _nmt = _re.search(r'\b(?:max_tris|tris)\s*=\s*(\d+)', notes_s, _re.I)
                _mt = max(1500, min(40000, int(body.get('max_tris') or (_nmt.group(1) if _nmt else 12000))))
                _req_tool = str(body.get('tool', '') or '').strip().lower()
                _stg = _req_tool if _req_tool in ('cleanup', 'attachments', 'zones', 'auto') else (('cleanup' if any(w in blob for w in ('clean', 'island', 'float', 'weld', 'bridge', 'lint', 'solid')) else ('zones' if any(w in blob for w in ('crevice', 'paint', 'zone', 'color', 'contrast', 'ao', 'shade')) else ('attachments' if any(w in blob for w in ('top', 'detail', 'fin', 'attach', 'socket', 'greeble', 'marker')) else 'auto'))))
                _raw_img = str(nd.get('img', '') or '')
                _img_arg = '' if _raw_img.startswith('data:') else _raw_img
                if _req_tool == 'best-ball':
                    from best_ball_drafts import run_best_ball as _rbb
                    _bb_glb = str(body.get('glb') or (_pm.group(1) if _pm else ''))
                    _bb_img = str(body.get('img') or _img_arg or '')
                    _bb_rep = _rbb(_bb_glb, img_rel=_bb_img, max_tris=int(body.get('max_tris', 10000) or 10000), amber=('amber' in blob), project=str(body.get('project', '')))
                    return self._json(200, {'ok': True, 'tool': 'best-ball', 'best_ball': _bb_rep})
                _adv = ''
                if _req_tool == 'trellis' and '[prep]' not in blob and 'prep_' not in str(_img_arg):
                    _adv = ' [advisory: run Prep first for an 8% white border]'
                if _req_tool == 'trellis':
                    import subprocess as _sp_tr
                    from iterative_mesh_step import _render_iso_preview as _rip_tr
                    from seed_brief import load_colored as _lc_tr
                    _src_img = resolve_out_file(OUT, _img_arg) if _img_arg else None
                    if not _src_img:
                        return self._json(422, {'ok': False, 'error': 'trellis_requires_image'})
                    import numpy as _np_tr
                    from PIL import Image as _PIL_tr
                    _im_tr = _PIL_tr.open(_src_img).convert('RGBA')
                    _arr_tr = _np_tr.asarray(_im_tr, dtype=_np_tr.float32)
                    _c_tr = _np_tr.concatenate([_arr_tr[0, :, :3], _arr_tr[-1, :, :3], _arr_tr[:, 0, :3], _arr_tr[:, -1, :3]], axis=0)
                    _bg_tr = _np_tr.median(_c_tr, axis=0)
                    from scipy import ndimage as _nd_tr
                    _d_tr = _np_tr.linalg.norm(_arr_tr[:, :, :3] - _bg_tr, axis=2)
                    _fg_tr = (_arr_tr[:, :, 3] >= 16) & (_d_tr >= 26.0)
                    _lbl_tr, _n_tr = _nd_tr.label(_fg_tr)
                    if _n_tr > 1:
                        _sz_tr = _nd_tr.sum(_fg_tr, _lbl_tr, range(1, _n_tr + 1))
                        _keep_tr = _np_tr.isin(_lbl_tr, [i + 1 for i, s in enumerate(_sz_tr) if s >= max(_sz_tr) * 0.015])
                        _fg_tr = _fg_tr & _keep_tr
                    _a_tr = _np_tr.where(_fg_tr, _arr_tr[:, :, 3], 0.0) / 255.0
                    _comp_tr = _np_tr.clip(_arr_tr[:, :, :3] * _a_tr[:, :, None] + 255.0 * (1.0 - _a_tr[:, :, None]), 0, 255).astype(_np_tr.uint8)
                    _prep_tr = OUT / 'circle3_scratch' / f'{sid}_trellis_in.png'
                    _prep_tr.parent.mkdir(parents=True, exist_ok=True)
                    _PIL_tr.fromarray(_comp_tr, mode='RGB').save(_prep_tr)
                    _src_img = _prep_tr
                    _glb_rel = f'assets/models/{sid}_trellis.glb'
                    _glb_abs = OUT / _glb_rel
                    _glb_abs.parent.mkdir(parents=True, exist_ok=True)
                    _tseed = int(body.get('seed', 1) or 1)
                    _tr_env = dict(os.environ, HF_HUB_OFFLINE='1')
                    _tr_res = _run_trellis_warm(os.environ.get('TRELLIS_PYTHON', r'C:\tools\trellis_venv\Scripts\python.exe'), _src_img, _glb_abs, _tseed, _mt, _tr_env)
                    if _tr_res.returncode != 0 or not _glb_abs.is_file() or _glb_abs.stat().st_size == 0:
                        return self._json(500, {'ok': False, 'error': 'trellis_failed', 'detail': (_tr_res.stderr or _tr_res.stdout)[-240:]})
                    import iterative_mesh_step as _ims_tr, trimesh as _tm_tr
                    _np_tr = _ims_tr._parse_note_palette(notes_s)
                    if _np_tr is not None and 'zones' in blob:
                        _m_tr = _tm_tr.load(_glb_abs, force='mesh')
                        _ims_tr._apply_surface_zones(_m_tr, amber=('amber' in blob), seed_palette=_np_tr).export(_glb_abs)
                    _tmesh = _lc_tr(_glb_abs)
                    _write_glb_sidecar(_glb_abs, {'tool': 'trellis', 'seed': _tseed, 'source_img': _img_arg, 'max_tris': _mt, 'triangles': int(len(_tmesh.faces))})
                    _iso_rel = f'storyboard_exports/{sid}_trellis_iso.png'
                    _rip_tr(_tmesh, OUT / _iso_rel, amber=('amber' in blob))
                    _nxt = {'id': sid, 'x': int(nd.get('x', 100)) + 310, 'y': int(nd.get('y', 100)), 't': (title_s or 'Trellis') + ' [trellis]', 'img': _iso_rel, 'txt': f'[GLB {len(_tmesh.faces)} tris trellis=True -> {_glb_rel}]', 'st': ''}
                    return self._json(200, {'ok': True, 'next_node': _nxt})
                if _req_tool in ('', 'auto', 'cleanup', 'attachments', 'stencil-lock') and re.search(r'assets/(?!models/)[A-Za-z0-9_./-]+\.glb', str(body.get('notes') or '')):
                    return self._json(400, {'error': 'Scenery GLB outside assets/models/ refuses vehicle-shaped Agent Step; use sprite-8dir.'})
                if _req_tool in ('blender-freeform', 'stencil-lock'):
                    import re as _re_ff, subprocess as _sp, tempfile as _tf
                    from iterative_mesh_step import _find_blender, _render_iso_preview
                    _bl = _find_blender() or 'blender'
                    _glb_rel = f'assets/models/{sid}.glb'
                    _glb_abs = OUT / _glb_rel
                    _glb_abs.parent.mkdir(parents=True, exist_ok=True)
                    from llm_vocab import resolve_theme as _rt_vocab
                    _ov = body.get('overrides') if isinstance(body.get('overrides'), dict) else None
                    _tv = _rt_vocab(title_s + ' ' + notes_s, overrides=_ov)
                    _seed_glb_abs = None
                    if _req_tool == 'stencil-lock' and _pm:
                        _cand = (OUT / _pm.group(1)).resolve()
                        if _cand.is_relative_to(OUT.resolve()) and _cand.is_file():
                            _seed_glb_abs = _cand
                    elif _req_tool == 'blender-freeform' and _img_arg:
                        try:
                            from iterative_mesh_step import build_iterative_step as _bis_seed
                            _sr = _bis_seed(f'{sid}_seed', img_rel=_img_arg, stage='auto')
                            if _sr.get('glb') and (OUT / _sr['glb']).is_file():
                                _seed_glb_abs = (OUT / _sr['glb']).resolve()
                        except Exception as _se:
                            _seed_glb_abs = None
                            _seed_err = f'seed_mesh_err: {type(_se).__name__}: {str(_se)[:60]}'
                    _brief, _brief_note = '', locals().get('_seed_err', 'seed: none (text only)')
                    _seed_img = (OUT / _img_arg.split('?', 1)[0]).resolve() if _img_arg else None
                    if _req_tool == 'blender-freeform' and _seed_img and _seed_img.is_relative_to(OUT.resolve()) and _seed_img.is_file():
                        import seed_brief as _sb
                        _brief = f'Match these image colors (RGB 0..1): {_sb.palette(_seed_img)}. '
                        if _seed_glb_abs:
                            _brief += f'Seed bounds xyz: {[round(float(v), 2) for v in _sb.load_colored(_seed_glb_abs).extents]}. '
                        _vm = str(body.get('vision_model') or os.environ.get('STUDIO_VISION_MODEL', 'qwen3.5:4b'))
                        try:
                            _seen = json.loads(ask_ollama(_vm, _sb.vision_prompt(title_s, notes_s), images=[_sb.png_b64(_seed_img)]))
                            _brief += 'Build every part in this reading of the image, including hidden sides: ' + json.dumps(_seen)[:2400] + ' '
                            _brief_note = f"seen by {_vm}: {_seen.get('object', '?')} / {', '.join(str(x.get('name', '?')) for x in _seen.get('parts', []))}"
                        except Exception as _ve:
                            _brief_note = f'vision failed ({_vm}): {str(_ve)[:80]}; colors + bounds only'
                    _theme = f"Archetype={_tv['archetype']} {_tv['spec']} Theme={_tv['color_theme']} {_tv['palette']} Shape={_tv['shape_theme']} {_tv['shape']}. "
                    if _brief and not _ov:
                        _theme = ''
                    _base_pr = (
                        'Write ONLY Python for headless Blender 4.x (bpy, bmesh, math). '
                        'Clear the scene and design an original, multi-part 3D model with cohesive RGB Principled BSDF materials (hull, dark trim, glass, emissive glow â€” use numeric (r,g,b) tuples 0..1, never color name strings). '
                        'Build connected parts using primitive add ops or bmesh, bevel key edges, join mesh objects, and export GLB to OUT_GLB (predefined string path). '
                        'Subject: '
                        + (f'SEED BASE: import base GLB {str(_seed_glb_abs)} via bpy.ops.import_scene.gltf(filepath=...), keep its outer silhouette bounds, and refine parts + materials. ' if _seed_glb_abs else '')
                        + _brief + _theme
                        + title_s + ' | ' + notes_s + world
                        + f'. Target 400..{_mt} triangles.'
                    )
                    _code, _last_err, _ok = '', '', False
                    for _try in range(2):
                        _ask = _base_pr if _try == 0 else (_base_pr + ' Previous script failed with stderr: ' + _last_err[-320:] + '. Fix it and output ONLY Python code.')
                        _raw = ask_ollama(md, _ask)
                        _m = _re_ff.search(r'```(?:python|py)?\s*(.*?)```', _raw, _re_ff.S | _re_ff.I)
                        _code = (_m.group(1) if _m else _raw).strip()
                        _code = normalize_blender4_script(_code)
                        _ast_err = _validate_freeform_ast(_code)
                        if _ast_err:
                            _last_err = f'sandbox_rejected:{_ast_err}'
                            continue
                        with _tf.TemporaryDirectory() as _td:
                            _sp_py = pathlib.Path(_td) / f'{sid}.py'
                            _sp_py.write_text('OUT_GLB = ' + repr(str(_glb_abs)) + '\n' + _code, encoding='utf-8')
                            _pr = _sp.run([_bl, '--background', '--factory-startup', '--python', str(_sp_py), '--', str(_glb_abs)], capture_output=True, text=True, timeout=90, cwd=_td)
                        if _pr.returncode == 0 and _glb_abs.is_file() and _glb_abs.stat().st_size > 0:
                            import trimesh as _tm_chk
                            _ld_chk = _tm_chk.load(_glb_abs, force='mesh')
                            _m_chk = _ld_chk if isinstance(_ld_chk, _tm_chk.Trimesh) else _tm_chk.util.concatenate(_ld_chk.dump())
                            _parts = len(_m_chk.split(only_watertight=False))
                            _ext = _m_chk.extents
                            import numpy as _np_chk
                            _nrm_ok = bool(_np_chk.all(_np_chk.isfinite(_m_chk.face_normals)))
                            _deg_n = int(_np_chk.sum(_np_chk.asarray(_m_chk.area_faces, dtype=_np_chk.float64) <= 1e-12))
                            _dup_n = int(len(_m_chk.faces) - len(_np_chk.unique(_np_chk.sort(_np_chk.asarray(_m_chk.faces), axis=1), axis=0)))
                            if len(_m_chk.faces) > 0 and _nrm_ok and _deg_n <= max(4, int(len(_m_chk.faces) * 0.02)) and float(_ext.min()) > 1e-4:
                                _write_glb_sidecar(_glb_abs, {'tool': _req_tool, 'model': md, 'overrides': _ov, 'triangles': int(len(_m_chk.faces)), 'parts': int(_parts)})
                                _ok = True
                                break
                            _last_err = f'weak_structure:tris={len(_m_chk.faces)},parts={_parts},span_ratio={float(_ext[0])/max(float(_ext[2]),1e-4):.2f} (need >=400 tris, >=4 distinct parts, wingspan >= 1.4x height)'
                        else:
                            _last_err = (_pr.stderr or _pr.stdout or f'rc={_pr.returncode}')[-500:]
                    if not _ok:
                        _ib = OUT / 'inbox' / 'failed'
                        _ib.mkdir(parents=True, exist_ok=True)
                        _pkt = {'sid': sid, 'project': str(body.get('project', '')), 'tool': _req_tool, 'title': title_s, 'notes': notes_s, 'max_tris': _mt, 'error': _last_err, 'script': _code}
                        (_ib / f'{sid}.json').write_text(json.dumps(_pkt, indent=2) + '\n', encoding='utf-8')
                        return self._json(422, {'ok': False, 'error': 'freeform_failed_logged_to_inbox', 'inbox': f'inbox/failed/{sid}.json', 'detail': _last_err[-180:]})
                    import trimesh as _tm
                    from seed_brief import load_colored as _lc
                    _mesh = _lc(_glb_abs)
                    _img_rel = f'storyboard_exports/{sid}_iso.png'
                    _render_iso_preview(_mesh, OUT / _img_rel, amber=('amber' in blob))
                    _nxt = {'id': sid, 'x': int(nd.get('x', 100)) + 310, 'y': int(nd.get('y', 100)), 't': (title_s or 'Freeform') + ' [freeform]', 'img': _img_rel, 'txt': f'[GLB {len(_mesh.faces)} tris blender=True -> {_glb_rel}]\n{_brief_note}', 'st': ''}
                    return self._json(200, {'ok': True, 'next_node': _nxt})
                if _req_tool == 'zones':
                    _gm_z = _re_card.search(r'([A-Za-z0-9_./-]+\.glb)', notes_s + ' ' + str(body.get('linked', '')))
                    _g_z = resolve_out_file(OUT, _pm.group(1) if _pm else (_gm_z.group(1) if _gm_z else ''))
                    if _g_z:
                        import numpy as _npz, trimesh as _tmz
                        _pal = {'purple': (148, 72, 224), 'violet': (138, 82, 232), 'yellow': (236, 206, 56), 'gold': (218, 174, 54), 'amber': (217, 138, 43), 'green': (58, 186, 108), 'teal': (46, 138, 142), 'blue': (64, 132, 224), 'cyan': (56, 189, 248), 'red': (214, 68, 68), 'orange': (228, 122, 46), 'slate': (62, 74, 88), 'grey': (112, 124, 138), 'gray': (112, 124, 138), 'black': (28, 34, 42)}
                        _picked = [_pal[w] for w in _re_card.findall(r'[a-z]+', blob) if w in _pal]
                        _uniq = list(dict.fromkeys(_picked)) or ([(64, 132, 224), (217, 138, 43), (46, 138, 142)])
                        _mz = _tmz.load(str(_g_z), force='mesh')
                        _vz = _npz.asarray(_mz.vertices, dtype=_npz.float64)
                        _lo, _hi = _vz.min(axis=0), _vz.max(axis=0)
                        _spn = _npz.maximum(1e-6, _hi - _lo)
                        _wing = _npz.abs((_vz[:, 0] - (_lo[0] + _hi[0]) * 0.5) / (_spn[0] * 0.5))
                        _nose = (_vz[:, 2] - _lo[2]) / _spn[2]
                        _cols = _npz.tile(_npz.array(_uniq[0], dtype=_npz.uint8), (len(_vz), 1))
                        if len(_uniq) > 1:
                            _cols[_wing > 0.48] = _npz.array(_uniq[1], dtype=_npz.uint8)
                        if len(_uniq) > 2:
                            _cols[_nose > 0.66] = _npz.array(_uniq[2], dtype=_npz.uint8)
                        _mz.visual.vertex_colors = _npz.column_stack([_cols, _npz.full((len(_vz), 1), 255, dtype=_npz.uint8)])
                        _cs_z = _card_stem(title_s or _g_z.stem)
                        _out_z = f'cards/{_cs_z}/{sid}_zones.glb'
                        (OUT / _out_z).parent.mkdir(parents=True, exist_ok=True)
                        _mz.export(str(OUT / _out_z))
                        _record_card_artifact(_cs_z, _out_z, _req_tool)
                        _nxt = {'id': sid, 'x': int(nd.get('x', 100)) + 310, 'y': int(nd.get('y', 100)), 't': (title_s or 'Asset') + f' [{_req_tool}]', 'img': _img_arg, 'txt': f'Zone colors ({len(_uniq)}) preserving mesh -> {_out_z}', 'st': ''}
                        return self._json(200, {'ok': True, 'next_node': _nxt})
                if _req_tool == 'bake-8dir':
                    from bake_8dir_to_glb import bake_8views_to_glb as _bk8
                    _gm_b = _re_card.search(r'([A-Za-z0-9_./-]+\.glb)', notes_s + ' ' + str(body.get('linked', '')))
                    _g_b = resolve_out_file(OUT, _pm.group(1) if _pm else (_gm_b.group(1) if _gm_b else ''))
                    _i_b = resolve_out_file(OUT, _img_arg) if _img_arg else None
                    if not _g_b or not _i_b:
                        return self._json(422, {'ok': False, 'error': 'bake_8dir_requires_glb_and_view'})
                    _v_base = _re_card.sub(r'_v[0-7]\.png$', '', _i_b.name)
                    _v_list = [_i_b.parent / f'{_v_base}_v{k}.png' for k in range(8)]
                    if not all(vp.is_file() for vp in _v_list):
                        from PIL import Image as _ImB8
                        _st_im = _ImB8.open(_i_b).convert('RGBA')
                        if _st_im.width >= _st_im.height * 6:
                            _fw = _st_im.width // 8
                            _td = OUT / 'circle3_scratch' / f'bake8_src_{sid}'
                            _td.mkdir(parents=True, exist_ok=True)
                            _v_list = []
                            for k in range(8):
                                _vp = _td / f'v{k}.png'
                                _st_im.crop((k * _fw, 0, (k + 1) * _fw, _st_im.height)).save(_vp)
                                _v_list.append(_vp)
                        else:
                            _edirs = sorted((OUT / 'circle3_scratch').glob('eevee8_*'), key=lambda d: d.stat().st_mtime, reverse=True)
                            _v_list = sorted(_edirs[0].glob('*_v[0-7].png'))[:8] if _edirs else []
                    if len(_v_list) != 8 or not all(vp.is_file() for vp in _v_list):
                        return self._json(422, {'ok': False, 'error': 'bake_8dir_requires_8_views'})
                    _cs_b = _card_stem(title_s or _g_b.stem)
                    _out_b = f'cards/{_cs_b}/{sid}_baked8.glb'
                    _bk8(_g_b, _v_list, OUT / _out_b)
                    _record_card_artifact(_cs_b, _out_b, 'bake-8dir')
                    _nxt = {'id': sid, 'x': int(nd.get('x', 100)) + 310, 'y': int(nd.get('y', 100)), 't': (title_s or 'Asset') + ' [baked8]', 'img': _img_arg, 'txt': f'Baked 8-view -> {_out_b}', 'st': ''}
                    return self._json(200, {'ok': True, 'next_node': _nxt})
                if _req_tool == 'sprite-8dir':
                    from iterative_mesh_step import bake_8dir_strip as _b8, build_iterative_step as _bis8
                    _gm8 = _re_card.search(r'([A-Za-z0-9_./-]+\.glb)', notes_s + ' ' + str(body.get('linked', '')))
                    _grel = _pm.group(1) if _pm else (_gm8.group(1) if _gm8 else '')
                    if not _grel and _img_arg:
                        _grel = str(_bis8(f'{sid}_src', img_rel=_img_arg, stage='auto').get('glb', ''))
                    if not _grel:
                        return self._json(422, {'ok': False, 'error': 'missing_glb_or_img'})
                    _strip_rel = ''
                    _g8_abs = resolve_out_file(OUT, _grel)
                    if _g8_abs:
                        try:
                            import subprocess as _sp8
                            from PIL import Image as _ImS8
                            from iterative_mesh_step import _find_blender as _fb8
                            _bl8 = _fb8()
                            _tmp8 = OUT / 'circle3_scratch' / f'eevee8_{sid}'
                            if _bl8:
                                _sp8.run([_bl8, '--background', '--python', str(APP_ROOT / 'scripts' / 'blender_8dir_render.py'), '--', str(_g8_abs), str(_tmp8), sid], check=True, capture_output=True, timeout=120)
                                _frames = [_ImS8.open(_tmp8 / f'{sid}_v{k}.png').convert('RGBA') for k in range(8)]
                                _st = _ImS8.new('RGBA', (320 * 8, 320))
                                for k, _fr in enumerate(_frames):
                                    _st.paste(_fr, (k * 320, 0))
                                _strip_rel = f'storyboard_exports/turntable8_{sid}.png'
                                (OUT / _strip_rel).parent.mkdir(parents=True, exist_ok=True)
                                _st.save(OUT / _strip_rel)
                        except (OSError, ValueError, _sp8.SubprocessError):
                            _strip_rel = ''
                    if not _strip_rel:
                        _strip_rel = _b8(_grel, out_name=f'turntable8_{sid}.png', amber=('amber' in blob))
                    _ascii = ''
                    try:
                        from PIL import Image as _ImA
                        _im_a = _ImA.open(OUT / _strip_rel).convert('L').resize((32, 8))
                        _ramp = ' .:-=+*#%@'
                        _px = list(_im_a.get_flattened_data())
                        _ascii = '\n'.join(''.join(_ramp[min(9, v * 10 // 256)] for v in _px[r*32:(r+1)*32]) for r in range(8))
                    except (OSError, ValueError):
                        _ascii = '(ascii preview unavailable)'
                    _nxt = {'id': sid, 'x': int(nd.get('x', 100)) + 310, 'y': int(nd.get('y', 100)), 't': (title_s or 'Asset') + ' [8dir+ascii]', 'img': _strip_rel, 'txt': f'8-dir strip -> {_strip_rel} (from {_grel})\n{_ascii}', 'st': ''}
                    _views = []
                    try:
                        from PIL import Image as _ImV
                        _st_im = _ImV.open(OUT / _strip_rel)
                        _sw, _sh = _st_im.size
                        _fw = max(1, _sw // 8)
                        _bx, _by = int(nd.get('x', 100)) + 310, int(nd.get('y', 100))
                        _cs8 = _card_stem(title_s or pathlib.Path(_grel).stem)
                        (OUT / 'cards' / _cs8).mkdir(parents=True, exist_ok=True)
                        for _vi in range(8):
                            _vrel = f'cards/{_cs8}/card_{sid}_v{_vi}.png'
                            _st_im.crop((_vi * _fw, 0, _sw if _vi == 7 else (_vi + 1) * _fw, _sh)).save(OUT / _vrel)
                            _record_card_artifact(_cs8, _vrel, 'sprite-8dir')
                            _views.append({'id': f'{sid}_v{_vi}', 'x': _bx + (_vi % 4) * 290, 'y': _by + (_vi // 4) * 360, 't': f'{title_s or "Asset"} [{_vi * 45}deg]', 'img': _vrel, 'txt': f'8dir view {_vi * 45}deg -> {_grel}', 'st': ''})
                    except (OSError, ValueError):
                        _views = []
                    return self._json(200, {'ok': True, 'next_node': _views[0] if _views else _nxt, 'next_nodes': _views or [_nxt]})
                if _req_tool in ('forge-flyer', 'forge-npc'):
                    import subprocess as _sp
                    from iterative_mesh_step import _find_blender
                    _bl = _find_blender() or 'blender'
                    _is_npc = _req_tool == 'forge-npc'
                    _fam = next((k for k in ('cryo', 'desert', 'volcanic') if k in blob), 'cryo') if _is_npc else next((k for k in ('tech', 'ufo', 'bio') if k in blob), 'tech')
                    return self._json(410, {'ok': False, 'error': 'forge_removed'})
                _prev_arg = _pm.group(1) if _pm else ''
                if _req_tool == 'crop-right' and _img_arg:
                    _src_f = (OUT / _img_arg.split('?', 1)[0]).resolve()
                    if _src_f.is_relative_to(OUT.resolve()) and _src_f.is_file():
                        from PIL import Image as _PILIm
                        _im = _PILIm.open(_src_f).convert('RGBA')
                        _cw, _ch = _im.size
                        _cdir = OUT / 'circle3_scratch'
                        _cdir.mkdir(parents=True, exist_ok=True)
                        _cname = f'{sid}_crop.png'
                        import numpy as _np_cr
                        _arr = _np_cr.asarray(_im, dtype=_np_cr.float32)
                        _corners = _np_cr.concatenate([_arr[:8, :8, :3].reshape(-1, 3), _arr[:8, -8:, :3].reshape(-1, 3), _arr[-8:, :8, :3].reshape(-1, 3), _arr[-8:, -8:, :3].reshape(-1, 3)], axis=0)
                        _bg = _np_cr.median(_corners, axis=0)
                        _fg = (_arr[:, :, 3] > 24) & (_np_cr.linalg.norm(_arr[:, :, :3] - _bg, axis=2) > 22.0)
                        _cols = _np_cr.where(_fg.sum(axis=0) >= max(3, int(_ch * 0.015)))[0]
                        _spans = []
                        for _x in _cols:
                            if not _spans or int(_x) - _spans[-1][1] > max(6, int(_cw * 0.01)):
                                _spans.append([int(_x), int(_x)])
                            else:
                                _spans[-1][1] = int(_x)
                        _spans = [s for s in _spans if (s[1] - s[0]) >= max(16, int(_cw * 0.03))]
                        if _spans:
                            _x0, _x1 = max(0, _spans[-1][0] - 6), min(_cw, _spans[-1][1] + 7)
                            _ys = _np_cr.where(_fg[:, _x0:_x1].any(axis=1))[0]
                            _y0 = max(0, int(_ys.min()) - 6) if len(_ys) else 0
                            _y1 = min(_ch, int(_ys.max()) + 7) if len(_ys) else _ch
                            _im.crop((_x0, _y0, _x1, _y1)).save(_cdir / _cname)
                        else:
                            _im.crop((int(_cw * 0.78), 0, _cw, _ch)).save(_cdir / _cname)
                        _img_arg = f'circle3_scratch/{_cname}'
                _use_amber = 'amber' in blob
                try:
                    res = build_iterative_step(sid, notes=notes_s, img_rel=_img_arg, prev_glb_rel=_prev_arg, amber=_use_amber, max_tris=_mt, stage=_stg, allow_primitive=not (_img_arg or _prev_arg))
                    img_rel = res['img']
                    extra = f" [GLB {res['triangles']} tris blender={res['blender']} -> {res['glb']}]"
                except ValueError as _ve:
                    return self._json(400, {'ok': False, 'error': str(_ve)})
            pr = 'Propose ONE concrete NEXT engineering step (do NOT repeat input text). Card: ' + title_s + ' | Notes: ' + notes_s + world + ' | Return ONLY JSON {"title":"...","text":"..."} (under 200 chars).'
            out = ask_ollama(md, pr)
            s, e = out.find('{'), out.rfind('}')
            parsed = json.loads(out[s:e+1]) if (s != -1 and e > s) else {'title': md + ' Build Step', 'text': out[:200]}
            nt = str(parsed.get('title', 'Build Step')).strip()
            nx = str(parsed.get('text', '')).strip()
            if not nx or nx.lower() == notes_s.lower():
                nx = 'No model reply received; inspect card notes or run sprite-8dir explicitly.'
            nxt = {'id': sid, 'x': int(nd.get('x', 100)) + 310, 'y': int(nd.get('y', 100)), 't': nt, 'img': img_rel, 'txt': (nx + extra)[:260], 'st': ''}
            return self._json(200, {'ok': True, 'next_node': nxt})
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
    pk = str(project or '').strip()
    if not pk:
        return False
    for cand in (STUDIO_ROOT / 'projects' / pk / 'project_lock.json', STUDIO_ROOT / 'out' / 'projects' / pk / 'project_lock.json'):
        if cand.is_file():
            try:
                d = json.loads(cand.read_text(encoding='utf-8-sig'))
                if d.get('sealed') is True or str(d.get('mode') or '').lower() == 'readonly' or d.get('sealed_ts'):
                    return True
            except Exception:
                return True
    return False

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

