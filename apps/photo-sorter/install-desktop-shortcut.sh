#!/usr/bin/env bash
# Put a clickable "Photo Sorter" shortcut (with icon) on your desktop.
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DESKTOP_DIR="$(xdg-user-dir DESKTOP 2>/dev/null || echo "${HOME}/Desktop")"
LAUNCHER="${DESKTOP_DIR}/photo-sorter.desktop"

mkdir -p "${DESKTOP_DIR}"

cat > "${LAUNCHER}" <<EOF
[Desktop Entry]
Type=Application
Name=Photo Sorter
Comment=Sort photos into folders with one keypress
Exec=/usr/bin/python3 "${APP_DIR}/photo_sorter.py"
Icon=${APP_DIR}/icon.png
Terminal=false
Categories=Graphics;Utility;
StartupNotify=true
StartupWMClass=PhotoSorter
EOF

chmod +x "${LAUNCHER}"
gio set "${LAUNCHER}" metadata::trusted true 2>/dev/null || true

echo "✓ Created: ${LAUNCHER}"
echo "If the icon looks like a generic file, right-click it and choose 'Allow Launching' (one time only)."
