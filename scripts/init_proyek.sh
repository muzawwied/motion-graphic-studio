#!/usr/bin/env bash
# Buat kerangka proyek: timeline.json contoh, folder aset/frames, salinan skrip.
# Pakai:  init_proyek.sh <nama-folder> [DUR]
set -euo pipefail
[ $# -ge 1 ] || { echo "Pakai: init_proyek.sh <nama-folder> [DUR]" >&2; exit 1; }
P="$1"; DUR="${2:-}"
AKAR="$(cd "$(dirname "$0")/.." && pwd)"
[ -e "$P/timeline.json" ] && { echo "$P/timeline.json sudah ada, tidak ditimpa." >&2; exit 2; }
mkdir -p "$P/aset" "$P/frames"
cp -r "$AKAR/scripts" "$P/mg" && chmod +x "$P"/mg/*.sh
cp "$AKAR/assets/contoh/timeline-contoh.json" "$P/timeline.json"
cp "$AKAR/assets/contoh/aset/gambar1.png" "$P/aset/gambar1.png"
[ -n "$DUR" ] && python3 - "$P/timeline.json" "$DUR" <<'PY'
import json, sys
p, d = sys.argv[1], float(sys.argv[2])
j = json.load(open(p, encoding="utf-8")); j["meta"]["dur"] = d
json.dump(j, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
PY
echo "Proyek siap di $P. Edit timeline.json, lalu:"
echo "  python3 $P/mg/mg_engine.py $P/timeline.json $P/frames --pekerja \$(nproc)"
