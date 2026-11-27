#!/usr/bin/env python3
"""Download the pinned Colibri Qwen model into this bridge's models folder."""
import hashlib
import json
import os
from pathlib import Path
import sys
import subprocess
import urllib.request

root = Path(__file__).resolve().parent
manifest = json.loads((root / 'colibri-qwen-model.json').read_text())
dest = root / 'models' / 'qwen36-35b'
dest.mkdir(parents=True, exist_ok=True)
print('Qwen3.6-35B-A3B Colibri: circa 23 GB, licenza Apache 2.0. / About 23 GB, Apache 2.0.')
print('Destinazione / Destination:', dest)
if '--automatic' not in sys.argv and input('Avviare il download? / Start download? [y/N] ').strip().lower() not in ('y', 'yes', 's', 'si', 'sì'):
    sys.exit(0)
total = sum(entry['size'] for entry in manifest['files'])
completed = 0
for entry in manifest['files']:
    name, size, expected = entry['name'], entry['size'], entry['sha256']
    target = dest / name
    def valid(path):
        if not path.is_file() or path.stat().st_size != size: return False
        digest = hashlib.sha256()
        with path.open('rb') as data:
            for chunk in iter(lambda: data.read(1024 * 1024), b''): digest.update(chunk)
        return digest.hexdigest() == expected
    if valid(target):
        completed += size
        print(f'Verificato / Verified: {name} · {completed * 100 // total}%', flush=True); continue
    part = dest / (name + '.partial')
    url = f"https://huggingface.co/{manifest['repository']}/resolve/{manifest['revision']}/{name}"
    print('Download:', name, flush=True)
    digest = hashlib.sha256(); count = 0
    try:
        if sys.platform == 'darwin':
            # Apple curl uses the macOS trust store, including on Python.org installs
            # whose separate certificate bundle has not yet been configured.
            subprocess.run(['/usr/bin/curl', '--fail', '--location', '--retry', '3',
                            '--connect-timeout', '60', '--output', str(part), url], check=True)
            with part.open('rb') as data:
                while chunk := data.read(1024 * 1024):
                    digest.update(chunk); count += len(chunk)
        else:
            with urllib.request.urlopen(url, timeout=60) as response, part.open('wb') as output:
                while chunk := response.read(1024 * 1024):
                    output.write(chunk); digest.update(chunk); count += len(chunk)
                    print(f'\rDownload: {(completed + count) * 100 // total}% ', end='', flush=True)
        if count != size or digest.hexdigest() != expected:
            raise ValueError(f'Verifica fallita / Verification failed: {name}')
        os.replace(part, target)
        completed += size
        print(f'\nVerificato / Verified: {name}', flush=True)
    except BaseException:
        part.unlink(missing_ok=True)
        raise
print('\nDownload completato. Apri Avvia Colibri Web.command e scegli questa cartella:')
print(dest)
