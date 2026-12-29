#!/usr/bin/env bash
set -euo pipefail

# Mirrors Blender-exported GLBs and screen PNGs into godot/assets/
# so the Godot project works cleanly on Linux, macOS, and Windows exports.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

mkdir -p "${SCRIPT_DIR}/assets/models" "${SCRIPT_DIR}/assets/screens"

if [ -d "${ROOT_DIR}/assets/models" ]; then
  find "${ROOT_DIR}/assets/models" -maxdepth 1 -name '*.glb' -exec cp -u {} "${SCRIPT_DIR}/assets/models/" \;
  echo "Synced models:"
  ls -lh "${SCRIPT_DIR}/assets/models/"
fi

if [ -d "${ROOT_DIR}/assets/screens" ]; then
  find "${ROOT_DIR}/assets/screens" -maxdepth 1 -name '*.png' -exec cp -u {} "${SCRIPT_DIR}/assets/screens/" \;
  echo "Synced screens:"
  ls -lh "${SCRIPT_DIR}/assets/screens/"
fi
