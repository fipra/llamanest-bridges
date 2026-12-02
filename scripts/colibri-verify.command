# Sourced only by the Colibri launchers, after DIR has been set.
# These hashes pin the exact local binaries chosen for this release.
verify_binary() {
    file="$1"
    expected="$2"
    if [ ! -f "$file" ]; then
        echo "File necessario mancante: $file" >&2
        exit 1
    fi
    actual=$(/usr/bin/shasum -a 256 "$file" | /usr/bin/awk '{print $1}')
    if [ "$actual" != "$expected" ]; then
        echo "Controllo di integrita fallito: $file" >&2
        echo "Scarica nuovamente il pacchetto ufficiale." >&2
        exit 1
    fi
    if ! /usr/bin/codesign --verify --strict "$file"; then
        echo "Firma del file non valida: $file" >&2
        exit 1
    fi
}
release_binary() {
    file="$1"
    if /usr/bin/xattr -p com.apple.quarantine "$file" >/dev/null 2>&1; then
        echo "File verificato; rimozione quarantena del pacchetto: $(basename "$file")"
        if ! /usr/bin/xattr -d com.apple.quarantine "$file"; then
            echo "Impossibile rimuovere la quarantena: $file" >&2
            exit 1
        fi
    fi
}
verify_binary "$DIR/bin/usb-ai-rust" df2c2ad751a221fe7e4d1af6ec4be50ef962a206b555e986897f1e35e4f32b42
verify_binary "$DIR/colibri/qwen36" 63d2927a643d5a3e3aa61f4f131def449a3346fc4be532d123f0456b4b4a8d9a
verify_binary "$DIR/colibri/inkling" 8cafeedb5a86a7e423ceb27a51645c8729b0b2ef0b05601c65f55b8c7de1d502
verify_binary "$DIR/lib/libomp.dylib" 408d3fafcc2e1ca422f09b0d20421d95d85a97bedcf6a2e7eebb57bb8f5f216a
manifest="$DIR/bin/colibri-prism-hashes.txt"
if [ -f "$manifest" ]; then
    manifest_hash=$(/usr/bin/shasum -a 256 "$manifest" | /usr/bin/awk '{print $1}')
    if [ "$manifest_hash" != c5762d5c8680f664469b827dd3bbd954e891e03fa170ba30d0d4c128b08da786 ]; then
        echo "Controllo del manifest PrismML fallito." >&2
        exit 1
    fi
    while IFS=' ' read -r expected relative; do
        case "$relative" in
            bin/prism/*|lib/*.dylib|bin/llama-server|bin/llama-cli|bin/llama-quantize|bin/pdftotext) ;;
            *) echo "Percorso PrismML non valido." >&2; exit 1 ;;
        esac
        verify_binary "$DIR/$relative" "$expected"
    done < "$manifest"
elif [ -e "$DIR/bin/prism/llama-server" ]; then
    echo "Manifest PrismML mancante." >&2
    exit 1
fi
release_binary "$DIR/bin/usb-ai-rust"
release_binary "$DIR/colibri/qwen36"
release_binary "$DIR/colibri/inkling"
release_binary "$DIR/lib/libomp.dylib"
if [ -f "$manifest" ]; then
    while IFS=' ' read -r expected relative; do
        release_binary "$DIR/$relative"
    done < "$manifest"
fi
