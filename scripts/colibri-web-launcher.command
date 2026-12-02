#!/bin/sh
set -eu
DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
. "$DIR/bin/colibri-verify.command"
if [ -n "${LLAMANEST_COLIBRI_MODEL:-}" ]; then
    MODEL="$LLAMANEST_COLIBRI_MODEL"
else
    MODEL="$(/usr/bin/osascript -e 'POSIX path of (choose folder with prompt "Scegli la cartella del modello Colibri / Choose a Colibri model folder")')" || exit 0
fi
[ -n "$MODEL" ] || exit 0
ENGINE_NAME="$(python3 - "$DIR/colibri" "$MODEL" <<'PY'
import sys
sys.path.insert(0, sys.argv[1])
from family_registry import resolve_model
try:
    family = resolve_model(sys.argv[2]).descriptor.id
except Exception as error:
    raise SystemExit(f'Cartella Colibri non valida / Invalid Colibri folder: {error}')
if family not in ('qwen36', 'inkling', 'deepseek_v4'):
    raise SystemExit('Modello non compatibile: questa versione include i motori Colibri Qwen, Inkling-2 e DeepSeek V4 Flash. / This launcher supports Qwen, Inkling-2 and DeepSeek V4 Flash.')
print(family)
PY
)"
if [ ! -x "$DIR/colibri/$ENGINE_NAME" ]; then
    echo "Motore mancante / Engine missing: $ENGINE_NAME" >&2
    exit 1
fi
python3 - <<'PYPORT'
import socket
with socket.socket() as listener:
    try:
        listener.bind(('127.0.0.1', 48180))
    except OSError:
        raise SystemExit('La porta 48180 è occupata: chiudi la precedente finestra Colibri Web e riprova. / Port 48180 is in use: close the previous Colibri Web window and retry.')
PYPORT
TOKEN="$(/usr/bin/openssl rand -hex 32)"
export COLI_API_KEY="$TOKEN"
export COLI_ENGINE="$DIR/colibri/$ENGINE_NAME"
export COLI_METAL=1
printf '\nLlamaNest Web Colibri — chiave locale:\n%s\n\nApri https://llamanest.vercel.app/colibri-web/ e incolla la chiave.\nLascia aperta questa finestra; premi Ctrl-C per terminare.\n\n' "$TOKEN"
exec "$DIR/colibri/coli" serve --model "$MODEL" --host 127.0.0.1 --port 48180 --model-id "$(basename "$MODEL")" --cors-origin https://llamanest.vercel.app
