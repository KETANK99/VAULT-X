#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
python3 -m pip install -r requirements.txt
arch=$(python3 -c 'import platform; print(platform.machine())')
case "$arch" in arm64) label=Apple-Silicon;; x86_64) label=Intel;; *) exit 1;; esac
python3 -m PyInstaller --clean --noconfirm --windowed --onedir --name 'VAULT X' --target-arch "$arch" --osx-bundle-identifier com.vaultx.desktop --icon app_icon.icns --add-data 'app_icon.ico:.' vault_x.py
mkdir -p release
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
 ditto 'dist/VAULT X.app' "$stage/VAULT X.app"
ln -s /Applications "$stage/Applications"
hdiutil create -ov -volname 'VAULT X' -srcfolder "$stage" -format UDZO "release/VAULT-X-$label.dmg"
