import json
import urllib.request
import studio_job_queue as _jq

QUEUE_POST_ROUTES = ('/api/queue', '/api/queue/remove', '/api/queue/run')

def handle_queue_post(route, body, *, studio_root, ledger_path, port, is_sealed, update_db):
    qp = studio_root / 'ledgers' / 'studio_job_queue.json'
    if route == '/api/queue':
        proj = str(body.get('project') or '').strip()
        if not proj:
            proj = str((json.loads(ledger_path.read_text(encoding='utf-8')) if ledger_path.exists() else {}).get('active') or 'default')
        jb = _jq.enqueue_job(body.get('node_id', ''), tool=body.get('tool', 'auto'), notes=body.get('notes', ''), path=qp, project=proj, node=body.get('node'), linked=body.get('linked', ''))
        return 200, {'ok': True, 'job': jb}
    if route == '/api/queue/remove':
        rem = _jq.remove_job(str(body.get('id') or ''), path=qp)
        return 200, {'ok': True, 'remaining': rem}
    lim = max(1, min(16, int(body.get('max_jobs', 16))))
    def _exec_job(jb):
        sf = studio_root / 'ledgers' / 'storyboard_state.json'
        db = json.loads(sf.read_text(encoding='utf-8')) if sf.exists() else {'active': 'default', 'projects': {'default': {'nodes': [], 'edges': []}}}
        pk = str(jb.get('project') or db.get('active') or 'default')
        nid = str(jb.get('node_id') or '')
        if is_sealed(pk):
            return {'dispatched': False, 'ok': False, 'error': 'project_sealed', 'project': pk, 'node_id': nid}
        nds = db.setdefault('projects', {}).setdefault(pk, {'nodes': [], 'edges': []}).setdefault('nodes', [])
        nd = next((x for x in nds if str(x.get('id')) == nid), jb.get('node') if isinstance(jb.get('node'), dict) else {'id': nid, 't': str(jb.get('notes') or nid)})
        note = str(jb.get('notes') or '').strip()
        if note and isinstance(nd, dict):
            nd = dict(nd, txt=note)
        pl = json.dumps({'project': pk, 'node': nd, 'tool': str(jb.get('tool') or 'auto'), 'linked': str(jb.get('linked') or '')}).encode('utf-8')
        rq = urllib.request.Request(f'http://127.0.0.1:{port}/api/agent_step', data=pl, headers={'Content-Type': 'application/json', 'Host': f'127.0.0.1:{port}'})
        with urllib.request.urlopen(rq, timeout=180) as resp:
            res = json.loads(resp.read().decode('utf-8'))
        if isinstance(res.get('next_node'), dict):
            nn = dict(res['next_node'], unseen=True)
            update_db(lambda cur: cur.setdefault('projects', {}).setdefault(str(jb.get('project') or cur.get('active') or pk), {'nodes': [], 'edges': []}).setdefault('nodes', []).append(nn))
        return {'dispatched': True, 'ok': bool(res.get('ok')), 'tool': str(jb.get('tool') or 'auto'), 'node_id': nid}
    done = _jq.drain_queue(_exec_job, path=qp, max_jobs=lim, project=body.get('project'))
    return 200, {'ok': True, 'ran': len(done), 'items': done}
