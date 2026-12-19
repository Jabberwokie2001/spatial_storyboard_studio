import os as _os, pathlib as _pl
STUDIO_ROOT = _pl.Path(_os.environ.get('STUDIO_ROOT', str(_pl.Path(__file__).resolve().parent.parent)))
import argparse, datetime, json, pathlib, re

PROJECTS = pathlib.Path(str(STUDIO_ROOT / 'out', 'projects'))
NAME_RE = re.compile(r"^[A-Za-z0-9_-]+$")

def manage_project(name: str, action: str, milestone: str = '') -> dict:
    if not NAME_RE.match(name):
        raise ValueError(f"invalid project name: {name}")
    raw_p = PROJECTS / name
    if raw_p.is_symlink():
        raise ValueError('symlinked project directory rejected')
    pdir = raw_p.resolve()
    if pdir.parent != PROJECTS.resolve():
        raise ValueError("project path escaped out/projects")
    for sub in ("models", "exports", "circle3_scratch"):
        (pdir / sub).mkdir(parents=True, exist_ok=True)
    lock_p = pdir / "project_lock.json"
    cur = json.loads(lock_p.read_text('utf-8-sig')) if lock_p.is_file() else {}
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    if action == "init":
        if cur.get("readonly") is True:
            raise RuntimeError("project is already sealed readonly")
        data = {
            "project": name,
            "readonly": False,
            "milestone": milestone or cur.get("milestone", "draft"),
            "updated_ts": now,
        }
    elif action == "seal":
        data = {
            "project": name,
            "readonly": True,
            "milestone": milestone or cur.get("milestone", "sealed"),
            "sealed_ts": now,
            "updated_ts": now,
        }
    else:
        data = cur or {'project': name, 'readonly': False}
    if action in ("init", "seal"):
        lock_p.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print("PROJECT_LOCK:", json.dumps(data))
    return data

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=("init", "seal", "status"))
    ap.add_argument("name")
    ap.add_argument("--milestone", default="")
    args = ap.parse_args()
    manage_project(args.name, args.action, milestone=args.milestone)
