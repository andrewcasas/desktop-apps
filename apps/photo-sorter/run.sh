#!/usr/bin/env bash
# Launch Photo Sorter from its own directory (so sorter_core.py is importable).
cd "$(dirname "$0")" || exit 1
exec python3 photo_sorter.py
