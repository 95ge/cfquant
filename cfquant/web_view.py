"""Optional display adapter. No QMT, task engine or runtime lifecycle imports."""
import mimetypes
import json
import re
from urllib.parse import quote


def stamp_release_version(relative, raw, version):
    """Stamp the served assets, so source and wheel installs share one version."""
    if relative not in {'app.js', 'index.html'}:
        return raw
    source = raw.decode('utf-8')
    if relative == 'app.js':
        source = re.sub(r'''^const FRONTEND_VERSION\s*=\s*['"][^'"]+['"];''',
                        lambda _: 'const FRONTEND_VERSION = %s;' % json.dumps(version), source, count=1)
    else:
        source = re.sub(r'''((?:src|href)=["']/[^"']*[?&]v=)[^"'&]+''',
                        lambda match: match.group(1) + quote(version, safe=''), source)
    return source.encode('utf-8')


def serve_static(handler, path, read_asset, markdown_paths=(), enabled=True):
    if not enabled:
        handler._write_json({'ok': False, 'error': 'Web display is disabled; core services remain available'}, 404)
        return
    try:
        relative, raw = read_asset(path)
    except PermissionError:
        handler._write_json({'ok': False, 'error': 'forbidden'}, 403)
        return
    if raw is None:
        handler._write_json({'ok': False, 'error': 'not found'}, 404)
        return
    content_type = mimetypes.guess_type(relative)[0] or 'application/octet-stream'
    if relative in markdown_paths:
        content_type = 'text/markdown; charset=utf-8'
    try:
        handler.send_response(200)
        handler.send_header('Content-Type', content_type)
        handler.send_header('Content-Length', str(len(raw)))
        handler.send_header('Cache-Control', 'no-store')
        handler.end_headers()
        handler.wfile.write(raw)
    except OSError:
        pass
