import json, os, sys, urllib.parse, urllib.request
BASE = os.environ.get('STUDIO_URL', 'http://127.0.0.1:8091').rstrip('/')
TOOLS = [
    {'name': 'studio_capabilities', 'description': 'Read /api/capabilities backend status', 'inputSchema': {'type': 'object', 'properties': {}}},
    {'name': 'studio_bot_tail', 'description': 'Read /api/bot_tail queue counts and log tail', 'inputSchema': {'type': 'object', 'properties': {}}},
    {'name': 'studio_card_manifest', 'description': 'Read /api/cards/manifest for a card stem', 'inputSchema': {'type': 'object', 'properties': {'stem': {'type': 'string'}}}},
]
def _get(path):
    with urllib.request.urlopen(BASE + path, timeout=5) as r:
        return r.read().decode('utf-8', 'replace')
def handle(msg):
    mid, m = msg.get('id'), msg.get('method')
    if m == 'initialize':
        return {'jsonrpc': '2.0', 'id': mid, 'result': {'protocolVersion': '2024-11-05', 'capabilities': {'tools': {}}, 'serverInfo': {'name': 'studio-mcp-ro', 'version': '0.1.0'}}}
    if m == 'tools/list':
        return {'jsonrpc': '2.0', 'id': mid, 'result': {'tools': TOOLS}}
    if m == 'tools/call':
        pr = msg.get('params') or {}
        nm, ar = pr.get('name'), pr.get('arguments') or {}
        routes = {'studio_capabilities': '/api/capabilities', 'studio_bot_tail': '/api/bot_tail', 'studio_card_manifest': '/api/cards/manifest?' + urllib.parse.urlencode({'stem': str(ar.get('stem') or '')})}
        if nm not in routes:
            return {'jsonrpc': '2.0', 'id': mid, 'error': {'code': -32602, 'message': 'unknown tool'}}
        return {'jsonrpc': '2.0', 'id': mid, 'result': {'content': [{'type': 'text', 'text': _get(routes[nm])}]}}
    return None if mid is None else {'jsonrpc': '2.0', 'id': mid, 'error': {'code': -32601, 'message': 'method not found'}}
if __name__ == '__main__':
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        out = handle(json.loads(line))
        if out is not None:
            sys.stdout.write(json.dumps(out) + '\n')
            sys.stdout.flush()
