#!/usr/bin/env bash
# Periksa dan bereskan folder frame sebelum melanjutkan render yang terputus.
# Pakai:  lanjut.sh <folder-frames> <DUR>
# Yang dilakukan: hapus sisa .tmp, hapus frame terakhir (bisa rusak), cek PNG yang
# tidak terbaca, lalu cetak rentang frame yang masih kurang.
set -euo pipefail
[ $# -eq 2 ] || { echo "Pakai: lanjut.sh <folder-frames> <DUR>" >&2; exit 1; }
FR="$1"; FRAMES=$(( $2 * 30 ))
[ -d "$FR" ] || { echo "Folder $FR belum ada. Render dari frame 0." ; echo "RENTANG=0-$FRAMES"; exit 0; }
find "$FR" -name '*.tmp' -delete
LAST=$(find "$FR" -maxdepth 1 -name '[0-9][0-9][0-9][0-9][0-9].png' | sort | tail -1)
[ -n "$LAST" ] && { rm -f "$LAST"; echo "Frame terakhir dihapus (mungkin rusak): $(basename "$LAST")"; }
python3 - "$FR" "$FRAMES" <<'PY'
import os, sys
from PIL import Image
fr, n = sys.argv[1], int(sys.argv[2])
ada, rusak = set(), []
for f in os.listdir(fr):
    if f.endswith(".png") and f[:5].isdigit():
        try:
            with Image.open(os.path.join(fr, f)) as im: im.verify()
            ada.add(int(f[:5]))
        except Exception:
            rusak.append(f); os.remove(os.path.join(fr, f))
if rusak: print("PNG rusak dihapus:", ", ".join(sorted(rusak)))
kurang = [i for i in range(n) if i not in ada]
if not kurang:
    print(f"LENGKAP: {n}/{n} frame. Lanjut ekspor."); sys.exit(0)
rentang, a = [], kurang[0]
for x, y in zip(kurang, kurang[1:] + [None]):
    if y != x + 1:
        rentang.append(f"{a}-{x + 1}"); a = y
print(f"ADA {len(ada)}/{n}. Kurang {len(kurang)} frame.")
print("RENTANG=" + ",".join(rentang), "(format mulai-akhir, akhir tidak ikut; pakai --mulai/--akhir)")
PY
