#!/usr/bin/env python3
"""Perkirakan waktu tiap kata dari naskah + file suara (tanpa jaringan, tanpa model).

Cara kerja: ffmpeg silencedetect mencari jeda nyata di suara. Waktu bicara
(bukan jeda) dibagi ke tiap kata sebanding dengan jumlah suku katanya, lalu
dipetakan kembali ke garis waktu asli sehingga kata jatuh di sekitar jeda yang
terdeteksi. Hasilnya PERKIRAAN, bukan forced alignment. Waktu sudah digeser
+1 detik (suara mulai di detik ke-1 video).

Pakai:  python3 kata_ke_waktu.py naskah.txt suara.mp3 [--noise -35] [--jeda 0.25]
                                 [--geser 1.0] [--out kata.json]
"""
import argparse
import json
import re
import subprocess
import sys

VOKAL = re.compile(r"[aiueoAIUEO]+")


def suku(kata):
    return max(1, len(VOKAL.findall(kata)))


def durasi(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", path], capture_output=True, text=True)
    if r.returncode or not r.stdout.strip():
        sys.exit(f"Tidak bisa membaca durasi {path}: {r.stderr.strip()}")
    return float(r.stdout)


def hening(path, noise, jeda):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-af",
                        f"silencedetect=noise={noise}dB:d={jeda}", "-f", "null", "-"],
                       capture_output=True, text=True)
    mulai, hasil = None, []
    for ln in r.stderr.splitlines():
        m = re.search(r"silence_start: (-?[0-9.]+)", ln)
        if m:
            mulai = max(0.0, float(m.group(1)))
        m = re.search(r"silence_end: ([0-9.]+)", ln)
        if m and mulai is not None:
            hasil.append((mulai, float(m.group(1))))
            mulai = None
    return hasil, mulai


def bicara(total, sil, sil_terbuka):
    """Kebalikan dari jeda: daftar (mulai, selesai) saat ada suara."""
    if sil_terbuka is not None:
        sil = sil + [(sil_terbuka, total)]
    out, kursor = [], 0.0
    for a, b in sorted(sil):
        if a - kursor > 0.02:
            out.append((kursor, a))
        kursor = max(kursor, b)
    if total - kursor > 0.02:
        out.append((kursor, total))
    return out or [(0.0, total)]


def peta(u, seg):
    """Waktu-suara-bersih u (detik) -> waktu asli."""
    for a, b in seg:
        if u <= b - a + 1e-9:
            return a + u
        u -= b - a
    return seg[-1][1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("naskah"); ap.add_argument("suara")
    ap.add_argument("--noise", type=float, default=-35)
    ap.add_argument("--jeda", type=float, default=0.25)
    ap.add_argument("--geser", type=float, default=1.0)
    ap.add_argument("--out", default="kata.json")
    a = ap.parse_args()
    kata = re.sub(r"\[[^\]]*\]", " ", open(a.naskah, encoding="utf-8").read()).split()
    if not kata:
        sys.exit("Naskah kosong.")
    total = durasi(a.suara)
    sil, terbuka = hening(a.suara, a.noise, a.jeda)
    seg = bicara(total, sil, terbuka)
    efektif = sum(b - x for x, b in seg)
    bobot = [suku(k) for k in kata]
    skala = efektif / sum(bobot)
    hasil, u = [], 0.0
    for k, w in zip(kata, bobot):
        s, e = u, u + w * skala
        hasil.append({"kata": k, "mulai": round(peta(s, seg) + a.geser, 3),
                      "selesai": round(peta(e - 1e-6, seg) + a.geser, 3)})
        u = e
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump({"perkiraan": True, "durasi_suara": round(total, 3), "jeda_terdeteksi": len(sil),
                   "kata": hasil}, f, ensure_ascii=False, indent=1)
    print(f"{len(kata)} kata, {len(sil)} jeda terdeteksi, suara {total:.2f} dtk -> {a.out} (PERKIRAAN)")


if __name__ == "__main__":
    main()
