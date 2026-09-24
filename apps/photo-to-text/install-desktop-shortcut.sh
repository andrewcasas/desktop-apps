#!/usr/bin/env bash
# Put a clickable "Photo to Text" shortcut (with icon) on your desktop.
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DESKTOP_DIR="$(xdg-user-dir DESKTOP 2>/dev/null || echo "${HOME}/Desktop")"
LAUNCHER="${DESKTOP_DIR}/photo-to-text.desktop"

mkdir -p "${DESKTOP_DIR}"

cat > "${LAUNCHER}" <<EOF
[Desktop Entry]
Type=Application
Name=Photo to Text
Comment=Extract text from images with OCR
Exec=/usr/bin/python3 "${APP_DIR}/photo_to_text.py"
Icon=${APP_DIR}/icon.png
Terminal=false
Categories=Graphics;Utility;
StartupNotify=true
StartupWMClass=PhotoToText
EOF

chmod +x "${LAUNCHER}"
gio set "${LAUNCHER}" metadata::trusted true 2>/dev/null || true

echo "✓ Created: ${LAUNCHER}"
echo "If the icon looks like a generic file, right-click it and choose 'Allow Launching' (one time only)."
