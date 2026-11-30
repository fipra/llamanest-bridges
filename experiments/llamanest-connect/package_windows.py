"""Package only Qwen and the pinned embedded CPython runtime for Windows x64."""
import argparse
import hashlib
from pathlib import Path, PurePosixPath
import shutil
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent.parent
PYTHON_SHA = 'd012f3aa29cf07436dae8aea1fec0fd195c2612a0b059b1f915ae0afb9ad1f62'
COLIBRI_SHA = 'e0591f374bbfd95c181cf0212d494edd09660455d0677288232853f00ba063e1'

def extract(source, dest, expected):
    if hashlib.sha256(source.read_bytes()).hexdigest() != expected:
        raise ValueError('SHA-256 mismatch: ' + str(source))
    with zipfile.ZipFile(source) as archive:
        for item in archive.infolist():
            name = PurePosixPath(item.filename.replace('\\', '/'))
            if name.is_absolute() or '..' in name.parts or ':' in item.filename or (item.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError('Unsafe archive member')
        archive.extractall(dest)

def patch_usage(server):
    """Forward the engine's measured decode rate, as the Mac bridge does."""
    text = server.read_text(encoding='utf-8')
    old = '"total_tokens": prompt + completion}'
    new = '"total_tokens": prompt + completion,\n                "tokens_per_second": stats.get("tokens_per_second")}'
    if text.count(old) != 1:
        raise ValueError('Unexpected upstream usage payload; refusing to publish without speed metrics')
    server.write_text(text.replace(old, new, 1), encoding='utf-8')

def build(engine_zip, python_zip, output, notices):
    with tempfile.TemporaryDirectory(prefix='llamanest-connect-') as temp:
        temp = Path(temp)
        upstream = temp / 'upstream'
        extract(engine_zip, upstream, COLIBRI_SHA)
        stage = temp / 'LlamaNest-Connect-Windows-Beta'
        engine = stage / 'colibri'
        engine.mkdir(parents=True)
        for pattern in ['*.py', '*.dll']:
            for source in upstream.glob(pattern):
                shutil.copy2(source, engine / source.name)
        for name in ['coli', 'qwen36.exe']:
            shutil.copy2(upstream / name, engine / name)
        for name in ['data', 'profiles']:
            if (upstream / name).is_dir():
                shutil.copytree(upstream / name, engine / name)
        patch_usage(engine / 'openai_server.py')
        extract(python_zip, stage / 'python', PYTHON_SHA)
        # Explicit imports only; embedded Python ignores ambient PYTHONPATH/site-packages.
        (stage / 'python/python315._pth').write_text('python315.zip\n.\n..\n../colibri\n', encoding='utf-8')
        for name in ['Connect.ps1', 'Start LlamaNest Connect.cmd', 'strings.json', 'worker.py', 'engine_control.py', 'bridge_bootstrap.py', 'context_control.py', 'README.md']:
            shutil.copy2(ROOT / name, stage / name)
        # Windows PowerShell 5.1 needs a BOM for UTF-8 non-ASCII script strings.
        ps = stage / 'Connect.ps1'
        ps.write_text(ps.read_text(encoding='utf-8'), encoding='utf-8-sig')
        shutil.copy2(REPO / 'scripts/colibri-qwen-model.json', stage / 'colibri-qwen-model.json')
        shutil.copy2(REPO / 'scripts/colibri-coder-model.json', stage / 'colibri-coder-model.json')
        shutil.copy2(REPO / 'LICENSE', stage / 'LICENSE-LlamaNest.txt')
        for name in ['LICENSE', 'NOTICE', 'THIRD_PARTY_NOTICES.md']:
            shutil.copy2(notices / name, stage / ('COLIBRI-' + name))
        (stage / 'LEGGIMI.txt').write_text('LlamaNest Connect — Windows x64 BETA\n\nEstrai TUTTO lo ZIP, poi apri Start LlamaNest Connect.cmd. Python è incluso. Scegli una cartella Qwen esistente oppure scarica Qwen3.6 generale (circa 23 GB) oppure Qwen3-Coder programmazione (circa 19 GB), anche su SSD esterno. Premi Avvia: la chat si apre sul sito LlamaNest; il modello resta sul computer, senza copiare chiavi. Lascia Connect aperto.\n\nExtract the ENTIRE ZIP, then open Start LlamaNest Connect.cmd. Python is included. Choose an existing Qwen folder or download Qwen3.6 General (about 23 GB) or Qwen3-Coder Programming (about 19 GB), external SSD supported. Start opens the LlamaNest website. The model runs locally. An already loaded chat can continue through an Internet interruption. Keep Connect open.\n\nWindows 10/11 x64. Experimental: real-model inference still needs validation on Windows. Unsigned beta; managed work PCs may block scripts. No admin rights are requested and no system execution policy is changed.\n',encoding='utf-8')
        output.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(stage.rglob('*')):
                if path.is_file():
                    archive.write(path, path.relative_to(temp))
    print(output)

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('engine_zip', type=Path)
    parser.add_argument('python_zip', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--notices', type=Path, default=REPO / 'colibri-upstream-source')
    args = parser.parse_args()
    build(args.engine_zip, args.python_zip, args.output, args.notices)
