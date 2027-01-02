import ast, re

def normalize_blender4_script(src: str) -> str:
    for old, new in (
        ("inputs['Transmission']", "inputs['Transmission Weight']"),
        ('inputs["Transmission"]', 'inputs["Transmission Weight"]'),
        ("inputs['Emission']", "inputs['Emission Color']"),
        ('inputs["Emission"]', 'inputs["Emission Color"]'),
        ("export_format='GLTF_EMBEDDED'", "export_format='GLB'"),
        ('export_format="GLTF_EMBEDDED"', 'export_format="GLB"'),
    ):
        src = src.replace(old, new)
    return src

def _validate_freeform_ast(code: str) -> str:
    import ast as _ast
    try:
        tree = _ast.parse(code)
    except SyntaxError as exc:
        return f'syntax_error:{exc.msg}'
    if tree.body and isinstance(tree.body[0], _ast.Expr) and isinstance(tree.body[0].value, _ast.Dict):
        return 'ollama_error_payload'
    allowed_mods = {'bpy', 'bmesh', 'math', 'mathutils', 'llm_vocab'}
    banned_calls = {'open', 'eval', 'exec', 'compile', '__import__', 'input', 'getattr', 'setattr', 'delattr', 'globals', 'locals', 'vars', 'breakpoint'}
    for node in _ast.walk(tree):
        if isinstance(node, _ast.Import):
            for alias in node.names:
                if alias.name.split('.')[0] not in allowed_mods or alias.name.startswith('bpy.ops'):
                    return 'disallowed_bpy_operator' if alias.name.startswith('bpy.ops') else f'disallowed_import:{alias.name}'
        elif isinstance(node, _ast.ImportFrom):
            mod = (node.module or '').split('.')[0]
            if node.level or mod not in allowed_mods:
                return f'disallowed_import:{node.module}'
            if mod == 'bpy' and any(a.name.split('.')[0] in {'ops', 'app', 'utils'} for a in node.names):
                return 'disallowed_bpy_operator'
            if (node.module or '').startswith('bpy.ops'):
                return 'disallowed_bpy_operator'
        elif isinstance(node, _ast.Name):
            if node.id in banned_calls or node.id.startswith('__'):
                return f'disallowed_call:{node.id}'
        elif isinstance(node, _ast.Attribute):
            if node.attr.startswith('_') or node.attr in {'modules', 'as_module', 'system', 'popen', 'Popen', 'run', 'unlink', 'rmdir', 'rmtree', 'remove'}:
                return f'disallowed_attr:{node.attr}'
            if node.attr in {'wm', 'script', 'preferences'} and isinstance(node.value, _ast.Attribute) and node.value.attr == 'ops':
                return 'disallowed_bpy_operator'
    if any(tok in code for tok in ('bpy.ops.wm.', 'bpy.ops.script.', 'bpy.ops.preferences.')):
        return 'disallowed_bpy_operator'
    return ''
