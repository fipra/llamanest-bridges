"""Build the local Apple Silicon prototype from an explicitly supplied bridge."""
import argparse
import hashlib
import plistlib
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument('bridge', type=Path)
args = parser.parse_args()
bridge = args.bridge
repo = ROOT.parent.parent
app = repo / 'release/LlamaNest Connect Beta.app'
resources = app / 'Contents/Resources'
macos = app / 'Contents/MacOS'
for relative, digest in {
    'colibri/qwen36': '63d2927a643d5a3e3aa61f4f131def449a3346fc4be532d123f0456b4b4a8d9a',
    'lib/libomp.dylib': '408d3fafcc2e1ca422f09b0d20421d95d85a97bedcf6a2e7eebb57bb8f5f216a',
}.items():
    path = bridge / relative
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise SystemExit('Unexpected runtime binary: ' + str(path))
    subprocess.run(['/usr/bin/codesign', '--verify', '--strict', str(path)], check=True)
resources.mkdir(parents=True, exist_ok=True)
macos.mkdir(parents=True, exist_ok=True)
(resources / 'colibri').mkdir(exist_ok=True)
# Clean older generated staging folders so the restored package is connector-only.
shutil.rmtree(resources / 'ui', ignore_errors=True)
(resources / 'local_ui.py').unlink(missing_ok=True)
# Include upstream Python dependencies and only the Qwen native engine.
for source in (bridge / 'colibri').glob('*.py'):
    shutil.copy2(source, resources / 'colibri' / source.name)
for name in ['coli', 'qwen36']:
    shutil.copy2(bridge / 'colibri' / name, resources / 'colibri' / name)
for name in ['data', 'profiles']:
    if (bridge / 'colibri' / name).is_dir():
        shutil.copytree(bridge / 'colibri' / name, resources / 'colibri' / name, dirs_exist_ok=True)
shutil.copytree(bridge / 'lib', resources / 'lib', dirs_exist_ok=True)
for source in bridge.iterdir():
    if source.is_file() and ('LICENSE' in source.name or 'NOTICE' in source.name):
        shutil.copy2(source, resources / source.name)
shutil.copy2(ROOT / 'worker.py', resources / 'worker.py')
shutil.copy2(ROOT / 'engine_control.py', resources / 'engine_control.py')
shutil.copy2(ROOT / 'bridge_bootstrap.py', resources / 'bridge_bootstrap.py')
shutil.copy2(ROOT / 'context_control.py', resources / 'context_control.py')
shutil.copy2(repo / 'scripts/colibri-qwen-model.json', resources / 'colibri-qwen-model.json')
shutil.copy2(repo / 'scripts/colibri-coder-model.json', resources / 'colibri-coder-model.json')
shutil.copy2(ROOT / 'README.md', resources / 'README.md')
with (app / 'Contents/Info.plist').open('wb') as stream:
    plistlib.dump(dict(CFBundleName='LlamaNest Connect Beta', CFBundleDisplayName='LlamaNest Connect Beta',
                      CFBundleExecutable='LlamaNest Connect', CFBundleIdentifier='app.llamanest.connect.beta',
                      CFBundleVersion='10', CFBundleShortVersionString='0.4.0', CFBundlePackageType='APPL',
                      NSHighResolutionCapable=True, LSMinimumSystemVersion='13.0'), stream)
subprocess.run(['xcrun', 'swiftc', '-target', 'arm64-apple-macosx13.0', '-module-cache-path', '/private/tmp/llamanest-swift-cache',
                '-parse-as-library', '-framework', 'SwiftUI', '-framework', 'AppKit', str(ROOT / 'Connect.swift'), str(ROOT / 'LocalSession.swift'),
                '-o', str(macos / 'LlamaNest Connect')], check=True)
# Ad-hoc signing is only for this local prototype; it is not notarization.
subprocess.run(['/usr/bin/codesign', '--force', '--sign', '-', str(app)], check=True)
print(app)
