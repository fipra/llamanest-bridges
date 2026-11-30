"""Serve the bundled UI on the existing loopback API listener, without a proxy."""
import mimetypes
from pathlib import Path
import shutil
from urllib.parse import unquote, urlsplit

PREFIX = '/colibri-web/'


def asset_path(root, url):
    path = unquote(urlsplit(url).path)
    if not path.startswith(PREFIX) or '\\' in path or '\x00' in path:
        return None
    relative = path[len(PREFIX):] or 'index.html'
    if any(part in ('.', '..') for part in relative.split('/')):
        return None
    root = Path(root).resolve()
    candidate = root / relative
    # Resolve before opening; never follow a symlink outside the shipped UI.
    try:
        resolved = candidate.resolve()
        resolved.relative_to(root)
        if resolved.is_file():
            return resolved
    except (OSError, ValueError):
        pass
    return None


def handler_for(base, root):
    class LocalHandler(base):
        def local_origin(self):
            return 'http://127.0.0.1:' + str(self.server.server_address[1])

        def end_headers(self):
            self.send_header('Cross-Origin-Opener-Policy', 'same-origin')
            self.send_header('Cross-Origin-Embedder-Policy', 'require-corp')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Referrer-Policy', 'no-referrer')
            super().end_headers()

        def do_HEAD(self):
            if not self.serve_ui(head=True):
                self.send_error(404)

        def do_GET(self):
            if not self.serve_ui():
                super().do_GET()

        def serve_ui(self, head=False):
            path = urlsplit(self.path).path
            if path not in ('/', '/colibri-web') and not path.startswith(PREFIX):
                return False
            if self.headers.get('Host') != self.local_origin().removeprefix('http://'):
                self.send_error(403)
                return True
            if path in ('/', '/colibri-web'):
                self.send_response(302)
                self.send_header('Location', PREFIX)
                self.send_header('Content-Length', '0')
                self.end_headers()
                return True
            asset = asset_path(root, self.path)
            if asset is None:
                self.send_error(404)
                return True
            mime = {'.js':'text/javascript', '.mjs':'text/javascript', '.wasm':'application/wasm',
                    '.css':'text/css', '.json':'application/json', '.webmanifest':'application/manifest+json'}.get(asset.suffix)
            mime = mime or mimetypes.guess_type(str(asset))[0] or 'application/octet-stream'
            try:
                with asset.open('rb') as stream:
                    self.send_response(200)
                    self.send_header('Content-Type', mime)
                    self.send_header('Content-Length', str(asset.stat().st_size))
                    self.send_header('Cache-Control', 'no-cache')
                    self.end_headers()
                    if not head:
                        shutil.copyfileobj(stream, self.wfile)
            except (BrokenPipeError, ConnectionResetError):
                pass
            return True
    return LocalHandler


def copy_ui(source, destination):
    source = Path(source)
    if not (source / 'index.html').is_file() or not (source / 'assets').is_dir():
        raise ValueError('A built local UI is required; provide --ui PATH')
    for file in source.rglob('*'):
        if file.is_symlink():
            raise ValueError('UI symlinks are not allowed')
    shutil.copytree(source, destination, dirs_exist_ok=True)
