# 🎬 Motion Graphic Studio

Skill untuk Claude yang mengubah **satu topik jadi video motion graphic 9:16** (1080×1920, 30 fps, maksimal 60 detik, MP4 H.264 + AAC), siap untuk Reels, TikTok, dan Shorts. Bukan storyboard: hasilnya file MP4, lengkap dengan bukti durasi dari file itu sendiri.

![contoh frame](docs/contoh-kontak.png)
*Frame dari video contoh yang dirender oleh `selftest.sh` (timeline di `assets/contoh/`).*

## Kenapa skill ini

- **Berfungsi, dan bisa dibuktikan.** `scripts/selftest.sh` menjalankan alur penuh (suara uji → render 210 frame → ekspor → cek spesifikasi) dan CI menjalankannya di setiap push.
- **Transparan.** Semua lokal: ffmpeg + Python (Pillow, numpy) + bash. Tanpa jaringan, telemetri, atau watermark. Batasan ditulis jujur (tidak ada TTS, timing kata hanya perkiraan, musik bawaan sintetis).
- **Tahan limit.** Render bertahap dan bisa dilanjutkan: frame disimpan atomik, `lanjut.sh` memulihkan sisa yang rusak.
- **Mesin render siap pakai.** `timeline.json` → frame: teks kata/huruf bergantian, angka berhitung, bar, ikon, gambar sendiri (Ken Burns), 5 transisi, motion blur, render paralel, 6 tema warna.
- **Durasi pasti.** `suara + 1 dtk + 1,5 dtk`, dibulatkan ke atas; lebih dari 60 detik ditolak, bukan dipotong.

## Pasang

**Claude.ai / Claude Desktop:** Settings → Capabilities → Skills → unggah zip repo ini (atau folder berisi `SKILL.md`).
**Claude Code:** salin folder ke `~/.claude/skills/motion-graphic-studio/`.

Butuh di mesin render: `ffmpeg`, `python3`, `pip install pillow numpy`.

## Pakai

Katakan ke Claude: *"buatin video motion graphic tentang kenapa kopi bikin melek"*. Alurnya: naskah → tanya aset sekali → rencana adegan (kamu setujui) → render → cek → serah terima. Unggah suara voiceover untuk timing paling akurat.

Tanpa Claude, mesinnya bisa dipakai langsung:

```bash
scripts/init_proyek.sh proyek 7
python3 proyek/mg/mg_engine.py proyek/timeline.json proyek/frames --pekerja $(nproc)
proyek/mg/ekspor.sh proyek/frames suara.wav - video.mp4 7
proyek/mg/cek.sh video.mp4 7
```

## Isi

| Path | Fungsi |
|---|---|
| `SKILL.md` | Instruksi alur 8 langkah untuk Claude |
| `scripts/mg_engine.py` | Mesin render timeline → frame |
| `scripts/durasi.sh` `ekspor.sh` `cek.sh` | Hitung durasi, mixing + ekspor, verifikasi dari metadata |
| `scripts/kata_ke_waktu.py` | Perkiraan timing kata dari naskah + suara |
| `scripts/lanjut.sh` `init_proyek.sh` `musik_latar.py` | Pulihkan render, kerangka proyek, musik sintetis |
| `scripts/selftest.sh` | Uji menyeluruh |
| `references/` | Gaya visual, render, format engine, tema, rumus naskah |
| `assets/` | Tema warna dan contoh timeline |

## Atur pemilik dan handle

```bash
scripts/atur-brand.sh "Nama Pemilik" "@handle" 2026
```

Mengisi `LICENSE` dan `brand.json`. Handle kosong = ajakan tag/follow di chat dimatikan. Video tidak pernah diberi watermark.

## Batasan jujur

Bukan editor video penuh: tidak ada background removal, video sebagai layer, atau TTS. Visual dibuat dari kode (bentuk, tipografi, ikon, gambar user), bukan foto fotorealistik.

## Lisensi

MIT, lihat `LICENSE` dan `NOTICE.md` (termasuk catatan asal-usul alur dasar). Kontribusi: `CONTRIBUTING.md`.

---

## English (short)

A Claude skill that turns a topic into a ready-to-upload **9:16 motion-graphic MP4** (1080×1920, 30 fps, ≤60 s). Includes a pure-Python render engine (JSON timeline → frames), resumable rendering, ffmpeg export, metadata-based verification, and a self-test that proves it all works offline. Needs `ffmpeg`, Python 3, Pillow, numpy. MIT licensed. The workflow language is Indonesian; PRs for other languages welcome.
