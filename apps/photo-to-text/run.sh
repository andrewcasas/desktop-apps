#!/usr/bin/env bash
# Launch Photo to Text from its own directory (so ocr_core.py is importable).
cd "$(dirname "$0")" || exit 1
exec python3 photo_to_text.py
