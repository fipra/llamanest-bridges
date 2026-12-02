#!/usr/bin/env python3
"""Launch the LlamaNest Colibri bridge on Windows; all inference stays local."""
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
ENGINE_DIR = ROOT / 'colibri'
ORIGIN = 'https://llamanest.vercel.app'
SUPPORTED_ENGINES = {'qwen36', 'inkling', 'deepseek_v4'}


def choose_model():
    import tkinter as tk
    from tkinter import filedialog
    root = tk.Tk()
    root.withdraw()
    try:
        return filedialog.askdirectory(title='Scegli la cartella del modello Colibri', mustexist=True)
    finally:
        root.destroy()


def validate_model(path):
    path = Path(path).resolve(strict=True)
    if not path.is_dir() or not (path / 'config.json').is_file() or not (path / 'tokenizer.json').is_file():
        raise ValueError('The folder must contain config.json and tokenizer.json / La cartella deve contenere config.json e tokenizer.json')
    sys.path.insert(0, str(ENGINE_DIR))
    from family_registry import resolve_model
    family = resolve_model(str(path)).descriptor.id
    if family not in SUPPORTED_ENGINES:
        raise ValueError(f'Unsupported Colibri model / Modello Colibri non supportato: {family}')
    return path, family


def main():
    selected = choose_model()
    if not selected:
        return 0
    model, family = validate_model(selected)
    launcher = ENGINE_DIR / 'coli'
    binary = ENGINE_DIR / f'{family}.exe'
    if not launcher.is_file() or not binary.is_file():
        raise ValueError(f'Colibri engine missing / Motore Colibri mancante: {family}')
    with socket.socket() as probe:
        try:
            probe.bind(('127.0.0.1', 48180))
        except OSError as exc:
            raise ValueError('Port 48180 is occupied: close the previous Colibri bridge / Porta 48180 occupata: chiudi il ponte precedente') from exc
    token = secrets.token_hex(32)
    env = os.environ.copy()
    env['COLI_API_KEY'] = token
    env['COLI_ENGINE'] = str(binary)
    env.setdefault('Q36_MAXT', '32000')
    print('\nLlamaNest Web Colibri — local key / chiave locale:\n' + token, flush=True)
    print('\nOpen / Apri: ' + ORIGIN + '/colibri-web/', flush=True)
    print('Paste the key in Models. Keep this window open. / Incolla la chiave in Modelli. Lascia aperta questa finestra.', flush=True)
    return subprocess.call([sys.executable, str(launcher), 'serve', '--model', str(model), '--host', '127.0.0.1', '--port', '48180', '--model-id', model.name, '--cors-origin', ORIGIN], env=env)


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, ImportError) as error:
        print('Error / Errore:', error, file=sys.stderr)
        raise SystemExit(1)
