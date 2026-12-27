import importlib.util, json, pathlib, sys, time

def _load_trellis_mod(script_path=r'C:\tools\trellis_to_glb.py'):
    spec = importlib.util.spec_from_file_location('trellis_to_glb_mod', script_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def run_batch(jobs, script_path=r'C:\tools\trellis_to_glb.py'):
    mod = _load_trellis_mod(script_path)
    results = []
    for job in jobs:
        t0 = time.perf_counter()
        out_p = mod.image_to_glb(
            job['img'],
            job['out_glb'],
            int(job.get('seed', 1)),
            int(job.get('max_tris', 12000)),
            float(job.get('yaw_deg', 0.0)),
        )
        results.append({'out_glb': str(out_p), 'elapsed_s': round(time.perf_counter() - t0, 2)})
    return results

def serve_stdin(idle_timeout_s=300.0, script_path=r'C:\tools\trellis_to_glb.py'):
    mod = _load_trellis_mod(script_path)
    deadline = time.monotonic() + float(idle_timeout_s)
    for line in sys.stdin:
        if time.monotonic() > deadline:
            break
        raw = line.strip()
        if not raw:
            continue
        if raw == 'QUIT':
            break
        job = json.loads(raw)
        t0 = time.perf_counter()
        out_p = mod.image_to_glb(
            job['img'],
            job['out_glb'],
            int(job.get('seed', 1)),
            int(job.get('max_tris', 12000)),
            float(job.get('yaw_deg', 0.0)),
        )
        deadline = time.monotonic() + float(idle_timeout_s)
        print(json.dumps({'ok': True, 'out_glb': str(out_p), 'elapsed_s': round(time.perf_counter() - t0, 2)}), flush=True)

if __name__ == '__main__':
    if len(sys.argv) >= 2 and sys.argv[1] == '--serve':
        serve_stdin(float(sys.argv[2]) if len(sys.argv) > 2 else 300.0)
    elif len(sys.argv) >= 2:
        manifest = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding='utf-8-sig'))
        print(json.dumps(run_batch(manifest), indent=2))
