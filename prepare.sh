#!/usr/bin/env bash
set -euo pipefail
umask 077
key=$(realpath "${1:?Pass the absolute path to nyretro.key}")
cd "$(dirname "$0")"
[ -s "$key" ]
mkdir -p runtime
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cat assets/part-* > "$tmp/archive.gpg"
(cd "$tmp"; echo 'cad7ff8e305460e3e0931c3b57c50a1773c0fae7bf38b81bf98808ba79043f42  archive.gpg' | sha256sum -c -)
gpg --batch --pinentry-mode loopback --passphrase-file "$key" --output "$tmp/data.tar" --decrypt "$tmp/archive.gpg"
tar -xf "$tmp/data.tar" -C runtime
cp server.py screen.html phone.html requirements.txt runtime/
python3 - <<'PY'
from pathlib import Path
import json
d=json.loads(Path('runtime/deck.json').read_text())
assert len(d['names'])==26 and len(d['slides'])==43
assert len(list(Path('runtime/media').glob('*')))==35
print('OK: 43 scenes, 26 participants, 35 assets')
PY
