#!/usr/bin/env python3
"""Package the pinned official Windows Colibri archive for the Web bridge."""
import hashlib
from pathlib import Path, PurePosixPath
import shutil
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE_SHA256 = 'e0591f374bbfd95c181cf0212d494edd09660455d0677288232853f00ba063e1'

def patch_usage(server):
    server = Path(server)
    text = server.read_text(encoding='utf-8')
    old = '"total_tokens": prompt + completion}'
    new = '"total_tokens": prompt + completion,\n                "tokens_per_second": stats.get("tokens_per_second")}'
    if text.count(old) != 1:
        raise ValueError('Unexpected Colibri gateway usage format')
    server.write_text(text.replace(old, new, 1), encoding='utf-8')

def build(source, output):
    source, output = Path(source), Path(output)
    with source.open('rb') as f:
        h = hashlib.sha256()
        for data in iter(lambda: f.read(1024 * 1024), b''):
            h.update(data)
    if h.hexdigest() != ARCHIVE_SHA256:
        raise ValueError('Colibri archive SHA-256 mismatch')
    with tempfile.TemporaryDirectory(prefix='llamanest-windows-bridge-') as temp:
        stage = Path(temp) / 'LlamaNest-Web-Colibri-Bridge-Windows'
        engine = stage / 'colibri'
        engine.mkdir(parents=True)
        with zipfile.ZipFile(source) as archive:
            for item in archive.infolist():
                name = PurePosixPath(item.filename.replace('\\', '/'))
                if name.is_absolute() or '..' in name.parts or ':' in item.filename or (item.external_attr >> 16) & 0o170000 == 0o120000:
                    raise ValueError('Unsafe archive path')
            archive.extractall(engine)
        if any(not (engine / name).is_file() for name in ('coli', 'qwen36.exe', 'inkling.exe', 'deepseek_v4.exe')):
            raise ValueError('Official archive lacks an engine or the launcher')
        patch_usage(engine / 'openai_server.py')
        for name in ('colibri-web-windows.py', 'colibri-download-model.py', 'colibri-qwen-model.json'):
            shutil.copy2(ROOT / 'scripts' / name, stage / name)
        shutil.copy2(ROOT / 'scripts/colibri-web-windows.cmd', stage / 'Avvia Colibri Web.cmd')
        shutil.copy2(ROOT / 'scripts/colibri-download-windows.cmd', stage / 'Scarica modello Qwen.cmd')
        shutil.copy2(ROOT / 'LICENSE', stage / 'LICENSE-LlamaNest.txt')
        upstream = ROOT / 'colibri-upstream-source'
        for name in ('LICENSE', 'NOTICE', 'THIRD_PARTY_NOTICES.md'):
            if not (upstream / name).is_file():
                raise ValueError(f'Missing pinned Colibri attribution: {name}')
            shutil.copy2(upstream / name, stage / ('COLIBRI-' + name))
        (stage / 'LEGGIMI.txt').write_text('LlamaNest Web Colibri per Windows x64 (sperimentale)\n\nRichiede Python 3 con tkinter. Apri Scarica modello Qwen.cmd per scaricare Qwen, oppure riusa una cartella Colibri Qwen, Inkling-2 Mini o DeepSeek V4 Flash compatibile. Apri Avvia Colibri Web.cmd, scegli la cartella del modello e incolla la chiave nel sito. Tieni aperta la finestra. Il modello non e incluso. La velocita e compatibilita dipendono dal PC; il funzionamento con un modello reale su Windows deve essere verificato.\n', encoding='utf-8')
        output.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as out:
            for path in sorted(stage.rglob('*')):
                if path.is_file(): out.write(path, path.relative_to(stage.parent))

if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('Usage: package-colibri-web-windows.py OFFICIAL_ZIP OUTPUT_ZIP')
    build(sys.argv[1], sys.argv[2])
