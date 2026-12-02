#!/bin/sh
set -eu
DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
cd "$DIR"
python3 "$DIR/colibri-download-model.py"
printf '\nPremi Invio per chiudere / Press Enter to close. '
read -r reply
