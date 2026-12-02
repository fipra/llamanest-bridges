#!/usr/bin/env python3
"""Create the standalone Apple Silicon bridge from a verified Colibri package."""
from pathlib import Path
import shutil
import hashlib
import subprocess
import sys
import tarfile
import tempfile
import zipfile

root = Path(__file__).resolve().parents[1]
source = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else root / 'release/LlamaNest-Colibri-Mac-arm64'
out = root / 'release/LlamaNest-Web-Colibri-Bridge-Mac-arm64.zip'
upstream = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else None
upstream_sha256 = '6fce6e344131e527f904d012e2701044345e615be5a2ca3611f6b2f905d864d9'
if upstream is None or not upstream.is_file() or hashlib.sha256(upstream.read_bytes()).hexdigest() != upstream_sha256:
    raise SystemExit('Provide the verified Colibri v2.2.0 macOS arm64 archive as the second argument.')
if not (source / 'colibri/coli').is_file():
    raise SystemExit('Provide an assembled LlamaNest Colibri Mac package as the first argument.')
with tempfile.TemporaryDirectory(prefix='llamanest-bridge-') as tmp:
    stage = Path(tmp) / 'LlamaNest-Web-Colibri-Bridge'
    (stage / 'bin').mkdir(parents=True)
    (stage / 'lib').mkdir()
    shutil.copytree(source / 'colibri', stage / 'colibri', ignore=shutil.ignore_patterns('__pycache__', '*.o', '*.d', '.git'))
    extra_pins = {}
    with tarfile.open(upstream, 'r:gz') as archive:
        for name in ('inkling', 'deepseek_v4'):
            matches = [member for member in archive.getmembers()
                       if member.isfile() and Path(member.name).name == name]
            if len(matches) != 1:
                raise SystemExit(f'Pinned Colibri archive lacks an unambiguous engine: {name}')
            binary = stage / 'colibri' / name
            with archive.extractfile(matches[0]) as src, binary.open('wb') as dst:
                shutil.copyfileobj(src, dst)
            binary.chmod(0o755)
            if sys.platform != 'darwin':
                raise SystemExit('Build this bridge on macOS to verify and relocate its native engines.')
            dependencies = subprocess.check_output(['/usr/bin/otool', '-L', binary], text=True)
            for line in dependencies.splitlines()[1:]:
                dependency = line.strip().split(' (', 1)[0]
                relocated = '@loader_path/../lib/libomp.dylib'
                if dependency.endswith('/libomp.dylib') and dependency != relocated:
                    subprocess.run(['/usr/bin/install_name_tool', '-change', dependency, relocated, binary], check=True)
                    subprocess.run(['/usr/bin/codesign', '--force', '--sign', '-', binary], check=True)
            extra_pins[name] = hashlib.sha256(binary.read_bytes()).hexdigest()
    shutil.copy2(source / 'lib/libomp.dylib', stage / 'lib/libomp.dylib')
    for name in ('colibri-download-model.py', 'colibri-qwen-model.json'):
        shutil.copy2(root / 'scripts' / name, stage / name)
    shutil.copy2(root / 'scripts/colibri-download-model.command', stage / 'Scarica modello Qwen.command')
    for name in ('LICENSE', 'COLIBRI-LICENSE.txt', 'COLIBRI-NOTICE.txt', 'COLIBRI-THIRD-PARTY-NOTICES.md'):
        shutil.copy2(source / name, stage / name)
    launcher = (root / 'scripts/colibri-web-launcher.command').read_text()
    launcher = launcher.replace('if [ -n "${LLAMANEST_COLIBRI_MODEL:-}" ]; then', '''if [ -z "${LLAMANEST_COLIBRI_MODEL:-}" ]; then
    CHOICE="$(/usr/bin/osascript -e 'button returned of (display dialog "Usa una cartella Colibri esistente o scarica Qwen. / Use an existing Colibri model folder or download Qwen." buttons {"Annulla / Cancel", "Scegli modello / Choose model", "Scarica / Download"} default button 2 cancel button 1)')" || exit 0
    case "$CHOICE" in
      "Scegli modello / Choose model")
        LLAMANEST_COLIBRI_MODEL="$(/usr/bin/osascript -e 'POSIX path of (choose folder with prompt "Scegli la cartella del modello Colibri / Choose your Colibri model folder")')" || exit 0
        export LLAMANEST_COLIBRI_MODEL ;;
      "Scarica / Download")
        echo "Preparazione di Qwen Colibri: download fino a 23 GB. / Preparing Qwen Colibri: download up to 23 GB."
        python3 "$DIR/colibri-download-model.py" --automatic
        export LLAMANEST_COLIBRI_MODEL="$DIR/models/qwen36-35b" ;;
      *) exit 0 ;;
    esac
fi
if [ -n "${LLAMANEST_COLIBRI_MODEL:-}" ]; then''')
    launcher = launcher.replace('export COLI_API_KEY="$TOKEN"', 'printf %s "$TOKEN" | /usr/bin/pbcopy\nexport Q36_MAXT="${Q36_MAXT:-32000}"\nexport COLI_API_KEY="$TOKEN"')
    launcher = launcher.replace('exec "$DIR/colibri/coli" serve', '/usr/bin/open "https://llamanest.vercel.app/colibri-web/#colibri-key=$TOKEN"\nexec "$DIR/colibri/coli" serve')
    launcher = launcher.replace('incolla la chiave.', 'incolla la chiave già copiata negli appunti (⌘V).')
    (stage / 'Avvia Colibri Web.command').write_text(launcher)
    (stage / 'Avvia Colibri Web.command').chmod(0o755)
    verify = (root / 'scripts/colibri-verify.command').read_text()
    verify = verify[:verify.index('verify_binary "$DIR/bin/usb-ai-rust"')] + f'''verify_binary "$DIR/colibri/qwen36" 63d2927a643d5a3e3aa61f4f131def449a3346fc4be532d123f0456b4b4a8d9a
verify_binary "$DIR/colibri/inkling" {extra_pins['inkling']}
verify_binary "$DIR/colibri/deepseek_v4" {extra_pins['deepseek_v4']}
verify_binary "$DIR/lib/libomp.dylib" 408d3fafcc2e1ca422f09b0d20421d95d85a97bedcf6a2e7eebb57bb8f5f216a
release_binary "$DIR/colibri/qwen36"
release_binary "$DIR/colibri/inkling"
release_binary "$DIR/colibri/deepseek_v4"
release_binary "$DIR/lib/libomp.dylib"
'''
    (stage / 'bin/colibri-verify.command').write_text(verify)
    (stage / 'LEGGIMI.txt').write_text('LlamaNest Web — Ponte Colibri per Mac Apple Silicon\n\nRichiede Python 3. Apri Avvia Colibri Web.command e scegli una cartella Colibri Qwen, Inkling-2 Mini o DeepSeek V4 Flash già preparata, oppure scarica e verifica Qwen (circa 23 GB). Il motore DeepSeek V4 su Mac usa la CPU. Lascia aperta la finestra del terminale. Il servizio ascolta solo su questo Mac.\n')
    # Pin the Mac binaries before publication; macOS also checks their signatures.
    pins = {'colibri/qwen36': '63d2927a643d5a3e3aa61f4f131def449a3346fc4be532d123f0456b4b4a8d9a',
            **{f'colibri/{name}': digest for name, digest in extra_pins.items()},
            'lib/libomp.dylib': '408d3fafcc2e1ca422f09b0d20421d95d85a97bedcf6a2e7eebb57bb8f5f216a'}
    for name, expected in pins.items():
        binary = stage / name
        if hashlib.sha256(binary.read_bytes()).hexdigest() != expected:
            raise SystemExit(f'Binary integrity check failed: {name}')
        if sys.platform == 'darwin':
            subprocess.run(['/usr/bin/codesign', '--verify', '--strict', str(binary)], check=True)
    out.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(stage.rglob('*')):
            if path.is_file(): archive.write(path, path.relative_to(stage.parent))
print(out)
