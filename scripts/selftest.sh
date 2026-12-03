#!/usr/bin/env bash
# Uji menyeluruh tanpa jaringan: suara uji -> durasi -> render -> ekspor -> cek.
# Membuktikan semua skrip benar-benar berfungsi di mesin ini.
# Pakai:  scripts/selftest.sh [folder-kerja]     (bawaan: folder sementara)
set -euo pipefail
AKAR="$(cd "$(dirname "$0")/.." && pwd)"
W="${1:-$(mktemp -d)}"; mkdir -p "$W"; cd "$W"
ok() { echo "  ok   $1"; }
echo "== Alat =="
for b in ffmpeg ffprobe python3; do command -v $b >/dev/null || { echo "BEDA $b tidak ada"; exit 1; }; ok "$b"; done
python3 -c "import PIL, numpy" || { echo "BEDA butuh: pip install pillow numpy"; exit 1; }; ok "pillow + numpy"

echo "== Suara uji (4,5 dtk dengan jeda 0,5 dtk) =="
ffmpeg -hide_banner -loglevel error -y -f lavfi -i "sine=f=220:d=4.5:sample_rate=48000" \
  -af "volume=enable='between(t,2,2.5)':volume=0" -ac 2 vo.wav
eval "$("$AKAR/scripts/durasi.sh" vo.wav)"
[ "$DUR" = "7" ] && [ "$FRAMES" = "210" ] || { echo "BEDA durasi.sh: DUR=$DUR FRAMES=$FRAMES"; exit 1; }
ok "durasi.sh: DUR=$DUR FRAMES=$FRAMES"
"$AKAR/scripts/durasi.sh" vo.wav 3 >/dev/null 2>&1 && { echo "BEDA target terlalu pendek harus ditolak"; exit 1; } || ok "target terlalu pendek ditolak"
ffmpeg -hide_banner -loglevel error -y -f lavfi -i "sine=f=220:d=58:sample_rate=48000" long.wav
"$AKAR/scripts/durasi.sh" long.wav >/dev/null 2>&1 && { echo "BEDA >60 dtk harus ditolak"; exit 1; } || ok ">60 detik ditolak"

echo "== Timing kata =="
echo "Video enam puluh detik. Dibuat dari satu topik saja." > naskah.txt
python3 "$AKAR/scripts/kata_ke_waktu.py" naskah.txt vo.wav --out kata.json
python3 - <<'PY'
import json
k = json.load(open("kata.json"))["kata"]
t = [x["mulai"] for x in k]
assert t == sorted(t) and all(x["selesai"] >= x["mulai"] for x in k), "waktu kata tidak monoton"
assert k[0]["mulai"] >= 1.0 and k[-1]["selesai"] <= 5.6, "di luar jendela suara"
print("  ok   kata_ke_waktu: monoton dan di dalam jendela suara")
PY

echo "== Musik latar =="
python3 "$AKAR/scripts/musik_latar.py" musik.wav "$DUR" --suasana tenang >/dev/null; ok "musik_latar.py"

echo "== Proyek + render (${FRAMES} frame 1080x1920) =="
"$AKAR/scripts/init_proyek.sh" proyek "$DUR" >/dev/null; ok "init_proyek.sh"
N="$(python3 -c 'import os;print(os.cpu_count() or 1)')"
python3 proyek/mg/mg_engine.py proyek/timeline.json proyek/frames --pekerja "$N" --akhir 100
python3 proyek/mg/mg_engine.py proyek/timeline.json proyek/frames --mulai 100
rm proyek/frames/00150.png
echo "x" > proyek/frames/00151.png.tmp
proyek/mg/lanjut.sh proyek/frames "$DUR" | tee lanjut.log
grep -q "RENTANG=150-151,209-210" lanjut.log || { echo "BEDA lanjut.sh tidak melaporkan frame yang hilang"; exit 1; }
ok "lanjut.sh melaporkan frame hilang"
python3 proyek/mg/mg_engine.py proyek/timeline.json proyek/frames --mulai 150 --akhir 151 >/dev/null
python3 proyek/mg/mg_engine.py proyek/timeline.json proyek/frames --mulai 209 >/dev/null
JML=$(find proyek/frames -name '[0-9][0-9][0-9][0-9][0-9].png' | wc -l | tr -d ' ')
[ "$JML" = "$FRAMES" ] || { echo "BEDA jumlah frame $JML, seharusnya $FRAMES"; exit 1; }
ok "render bisa dilanjutkan"

echo "== Ekspor + cek =="
"$AKAR/scripts/ekspor.sh" proyek/frames vo.wav musik.wav video.mp4 "$DUR"
"$AKAR/scripts/cek.sh" video.mp4 "$DUR" | tee cek.log
grep -q "SPESIFIKASI COCOK" cek.log || { echo "BEDA cek.sh"; exit 1; }
echo
echo "SELFTEST LULUS. Hasil di: $W/video.mp4"
