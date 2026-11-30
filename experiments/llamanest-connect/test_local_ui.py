import contextlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
import os
from pathlib import Path
import socket
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

ROOT = Path(__file__).parent
spec = importlib.util.spec_from_file_location('local_ui', ROOT / 'local_ui.py')
ui = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ui)


class LocalUI(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)/'ui'
        (self.root/'assets').mkdir(parents=True)
        ((self.root/'index.html').resolve()).write_text('<script type="module" src="/colibri-web/assets/app.js"></script>')
        (self.root/'assets/app.js').write_text('console.log("local")')

    def test_only_packaged_files_are_resolved(self):
        self.assertEqual(ui.asset_path(self.root,'/colibri-web/'),(self.root/'index.html').resolve())
        for url in ('/colibri-web/../secret','/colibri-web/%2e%2e/secret','/colibri-web/%5csecret','/etc/passwd','/colibri-web//etc/passwd','/colibri-web/missing'):
            self.assertIsNone(ui.asset_path(self.root,url),url)

    def test_symlinks_cannot_escape_and_packaging_rejects_them(self):
        secret=Path(self.temp.name)/'secret';secret.write_text('private')
        try:(self.root/'secret').symlink_to(secret)
        except (OSError,NotImplementedError):self.skipTest('Symlink privilege unavailable')
        self.assertIsNone(ui.asset_path(self.root,'/colibri-web/secret'))
        with self.assertRaises(ValueError):ui.copy_ui(self.root,Path(self.temp.name)/'copy')

    def test_package_requires_complete_ui(self):
        with self.assertRaises(ValueError):ui.copy_ui(Path(self.temp.name)/'missing',Path(self.temp.name)/'copy')
        ui.copy_ui(self.root,Path(self.temp.name)/'copy')
        self.assertTrue((Path(self.temp.name)/'copy/index.html').is_file())

    def test_download_integrity_and_archive_traversal(self):
        import hashlib
        import zipfile
        spec=importlib.util.spec_from_file_location('unpack_ui', ROOT / 'unpack_ui.py')
        unpack=importlib.util.module_from_spec(spec);spec.loader.exec_module(unpack)
        archive=Path(self.temp.name)/'ui.zip'
        for extra in ('../escape','C:/escape','/escape'):
            with zipfile.ZipFile(archive,'w') as z:
                z.writestr('index.html','local');z.writestr('assets/app.js','local');z.writestr(extra,'bad')
            digest=hashlib.sha256(archive.read_bytes()).hexdigest()
            with self.assertRaises(ValueError):unpack.unpack(archive,Path(self.temp.name)/'output',digest)
        with zipfile.ZipFile(archive,'w') as z:
            z.writestr('index.html','local');z.writestr('assets/app.js','local')
        with self.assertRaises(ValueError):unpack.unpack(archive,Path(self.temp.name)/'output','0'*64)
        digest=hashlib.sha256(archive.read_bytes()).hexdigest()
        unpack.unpack(archive,Path(self.temp.name)/'output',digest)
        self.assertEqual((Path(self.temp.name)/'output/index.html').read_text(),'local')

    def test_real_reload_static_headers_and_api_auth(self):
        class API(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200 if self.headers.get('Authorization')=='Bearer fixture' else 401)
                self.end_headers();self.wfile.write(b'API')
            def log_message(self,*_):pass
        try:server=ThreadingHTTPServer(('127.0.0.1',0),ui.handler_for(API,self.root))
        except PermissionError:self.skipTest('Runner denies local listeners')
        self.addCleanup(server.server_close)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        self.addCleanup(server.shutdown)
        origin='http://127.0.0.1:'+str(server.server_port)
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        # Both requests are served locally; neither path opens an Internet socket.
        for _ in range(2):
            with opener.open(origin+'/colibri-web/') as page:
                self.assertIn(b'app.js',page.read())
                self.assertEqual(page.headers['Cross-Origin-Embedder-Policy'],'require-corp')
        with opener.open(origin+'/colibri-web/assets/app.js') as script:
            self.assertEqual(script.headers['Content-Type'],'text/javascript')
        for url,headers,status in [('/colibri-web/',{'Host':'evil.example'},403),('/v1/models',{},401),('/colibri-web/%2e%2e/secret',{},404)]:
            with self.assertRaises(urllib.error.HTTPError) as error:
                opener.open(urllib.request.Request(origin+url,headers=headers))
            self.assertEqual(error.exception.code,status)
        with opener.open(urllib.request.Request(origin+'/v1/models',headers={'Authorization':'Bearer fixture'})) as response:
            self.assertEqual(response.status,200)


if __name__=='__main__':unittest.main()
