#!/usr/bin/env bash
# Atur nama pemilik hak cipta dan handle sosial media di seluruh skill dengan satu perintah.
# Pakai:  atur-brand.sh "Nama Pemilik" ["@handle"] [tahun]
# Tanpa handle, ajakan tag/follow di pesan serah terima dimatikan.
set -euo pipefail
[ $# -ge 1 ] || { echo 'Pakai: atur-brand.sh "Nama Pemilik" ["@handle"] [tahun]' >&2; exit 1; }
AKAR="$(cd "$(dirname "$0")/.." && pwd)"
python3 - "$AKAR" "$1" "${2:-}" "${3:-$(date +%Y)}" <<'PY'
import json, os, sys
akar, nama, handle, tahun = sys.argv[1:5]
if handle and not handle.startswith("@"): handle = "@" + handle
cfg = {"pemilik": nama, "handle": handle, "tahun": tahun}
json.dump(cfg, open(os.path.join(akar, "brand.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
lic = os.path.join(akar, "LICENSE")
isi = open(lic, encoding="utf-8").read().splitlines()
isi = [f"Copyright (c) {tahun} {nama}" if l.startswith("Copyright (c)") else l for l in isi]
open(lic, "w", encoding="utf-8").write("\n".join(isi) + "\n")
print(f"brand.json dan LICENSE diperbarui: {nama} {handle or '(tanpa handle)'} {tahun}")
PY
