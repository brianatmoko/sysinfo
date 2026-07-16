#!/usr/bin/env bash
set -euo pipefail

BIN_DIR="$HOME/.local/bin"
LIB_DIR="$HOME/.local/lib/sysinfo"

mkdir -p "$BIN_DIR" "$LIB_DIR"

cp -r sysinfo "$LIB_DIR/"

cat > "$BIN_DIR/sysinfo" << 'SCRIPT'
#!/usr/bin/env bash
exec python3 -m sysinfo "$@"
SCRIPT

chmod +x "$BIN_DIR/sysinfo"

echo "sysinfo v2 terinstal!"
echo "  Jalankan: sysinfo"
echo "  Pastikan $BIN_DIR ada di PATH"
