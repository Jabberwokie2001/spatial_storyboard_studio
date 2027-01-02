import json, pathlib, threading, time

DEFAULT_QUEUE = pathlib.Path(__file__).resolve().parent.parent / 'ledgers' / 'studio_job_queue.json'
_LOCK = threading.Lock()

def load_queue(path=DEFAULT_QUEUE):
    p = pathlib.Path(path)
    if not p.is_file():
        return list()
    data = json.loads(p.read_text(encoding='utf-8-sig'))
    return data if isinstance(data, list) else list()

def save_queue(items, path=DEFAULT_QUEUE):
    p = pathlib.Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    import os as _os_jq, tempfile as _tf_jq
    _fd, _tp = _tf_jq.mkstemp(dir=str(p.parent), prefix=p.name + '.', suffix='.tmp')
    try:
        with _os_jq.fdopen(_fd, 'w', encoding='utf-8') as _fh:
            _fh.write(json.dumps(list(items), indent=2) + '\n')
            _fh.flush()
            _os_jq.fsync(_fh.fileno())
        _os_jq.replace(_tp, p)
    except Exception:
        pathlib.Path(_tp).unlink(missing_ok=True)
        raise
    return items

def enqueue_job(node_id, tool='auto', notes='', path=DEFAULT_QUEUE, project='', node=None, linked=''):
    with _LOCK:
        items = load_queue(path)
        next_ord = max((int(it.get('order', 0)) for it in items), default=0) + 1
        job = {
            'id': f'job_{next_ord}_{int(time.time() * 1000) % 100000}',
            'order': next_ord,
            'node_id': str(node_id),
            'tool': str(tool or 'auto'),
            'notes': str(notes or ''),
            'project': str(project or ''),
            'linked': str(linked or ''),
            **({'node': node} if isinstance(node, dict) else {}),
            'status': 'pending',
            'result': None,
            'error': '',
        }
        items.append(job)
        save_queue(items, path)
        return job

def recover_stale_running(lease_s: float = 300.0, path=DEFAULT_QUEUE, now: float | None = None) -> int:
    ts = float(time.time() if now is None else now)
    recovered = 0
    with _LOCK:
        items = load_queue(path)
        for it in items:
            if it.get('status') != 'running':
                continue
            hb = float(it.get('heartbeat_at') or it.get('started_at') or 0.0)
            if ts - hb >= float(lease_s):
                it['status'] = 'pending'
                it['error'] = 'lease_expired_recovered'
                recovered += 1
        if recovered:
            save_queue(items, path)
    return recovered

def remove_job(job_id, path=DEFAULT_QUEUE) -> int:
    jid = str(job_id or '')
    with _LOCK:
        kept = [x for x in load_queue(path) if (str(x.get('id')) != jid or x.get('status') == 'running')]
        save_queue(kept, path)
        return len(kept)

def touch_heartbeat(job_id, path=DEFAULT_QUEUE, now: float | None = None) -> None:
    jid = str(job_id or '')
    ts = float(time.time() if now is None else now)
    with _LOCK:
        items = load_queue(path)
        for it in items:
            if str(it.get('id')) == jid and it.get('status') == 'running':
                it['heartbeat_at'] = ts
                save_queue(items, path)
                break

def drain_queue(runner, path=DEFAULT_QUEUE, max_jobs: int = 16, lease_s: float = 300.0, project=None):
    recover_stale_running(lease_s=lease_s, path=path)
    done = list()
    while len(done) < max(1, int(max_jobs)):
        with _LOCK:
            items = load_queue(path)
            _pf = str(project or '').strip(); pending = sorted((it for it in items if it.get('status') == 'pending' and (not _pf or str(it.get('project') or '') == _pf)), key=lambda x: int(x.get('order', 0)))
            if not pending:
                break
            target_id = pending.__getitem__(0).get('id')
            job = next(it for it in items if it.get('id') == target_id)
            _now = time.time(); _tok = __import__('uuid').uuid4().hex; _att = int(job.get('attempt') or 0) + 1; job.update({'status': 'running', 'started_at': _now, 'heartbeat_at': _now, 'attempt': _att, 'lease_token': _tok})
            save_queue(items, path)
        _stop_hb = threading.Event()
        _hb_iv = max(0.05, min(30.0, float(lease_s) / 3.0))
        def _hb_loop():
            while not _stop_hb.wait(_hb_iv):
                touch_heartbeat(target_id, path=path)
        _hb_th = threading.Thread(target=_hb_loop, daemon=True)
        _hb_th.start()
        try:
            res = runner(dict(job))
            if isinstance(res, dict) and res.get('ok') is False:
                status, err = 'failed', str(res.get('error') or 'runner_returned_false')
            else:
                status, err = 'done', ''
        except Exception as exc:
            res, status, err = None, 'failed', str(exc)
        finally:
            _stop_hb.set()
            _hb_th.join(timeout=1.0)
        with _LOCK:
            items = load_queue(path)
            for it in items:
                if it.get('id') == target_id:
                    if it.get('lease_token') == _tok:
                        it.update({'status': status, 'result': res, 'error': err})
                    done.append(dict(it))
                    break
            save_queue(items, path)
    return done
