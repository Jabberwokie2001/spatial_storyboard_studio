import pathlib

def resolve_out_file(out_root: pathlib.Path, rel_path: str):
    base = out_root.resolve()
    clean = str(rel_path or '').lstrip('/').split('?', 1)[0]
    if not clean:
        return None
    cur = base
    for part in pathlib.PurePosixPath(clean.replace('\\', '/')).parts:
        if part in ('', '.'):
            continue
        if part == '..':
            return None
        cur = cur / part
        if cur.is_symlink():
            return None
    res = cur.resolve()
    return res if res.is_relative_to(base) and res.is_file() else None
