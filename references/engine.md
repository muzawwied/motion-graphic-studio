# Mesin Render (`scripts/mg_engine.py`)

Menggambar tiap frame dari waktu saja (`t = frame / 30`), jadi hasilnya deterministik dan bisa dilanjutkan.

```bash
scripts/init_proyek.sh proyek 40                    # kerangka + timeline contoh, dur 40 detik
python3 proyek/mg/mg_engine.py proyek/timeline.json proyek/frames --pekerja $(nproc)
python3 proyek/mg/mg_engine.py proyek/timeline.json proyek/frames --mulai 0 --akhir 300   # per potongan
python3 proyek/mg/mg_engine.py proyek/timeline.json /tmp/pv --skala 0.5 --akhir 90         # pratinjau cepat
python3 proyek/mg/mg_engine.py proyek/timeline.json proyek/frames --blur 3                 # motion blur 3 sub-frame
```

## Struktur `timeline.json`

```json
{ "meta":  { "dur": 40, "fps": 30, "lebar": 1080, "tinggi": 1920,
             "font_tebal": null, "font_biasa": null,
             "area_aman": {"atas": 120, "bawah": 300, "sisi": 60} },
  "tema":  "editorial-kuning",          // nama dari assets/tema.json, atau objek warna sendiri
  "scenes": [ { "mulai": 0, "selesai": 3, "latar": "latar",
                "transisi": {"tipe": "geser", "dur": 0.4},   // masuk ke adegan ini
                "elemen": [ ... ] } ] }
```

`meta.dur` harus sama dengan `DUR` dari `durasi.sh`. Waktu adegan dalam detik video. `mulai` elemen relatif terhadap awal adegannya. Warna: nama tema (`latar`, `teks`, `aksen`, `aksen2`, `redup`) atau hex. Adegan pertama harus mulai di 0 dan adegan terakhir menutup sampai `dur`.

## Elemen (`tipe`)

| tipe | properti utama |
|---|---|
| `teks` | `isi`, `ukuran`, `gaya` (tebal/biasa), `warna`, `rata`, `lebar` (batas bungkus), `kapital`, `spasi`, `jeda_unit` |
| `angka` | `dari`, `ke`, `desimal`, `prefiks`, `sufiks`, `dur_hitung`, plus properti teks. Format Indonesia (1.800,5) |
| `bentuk` | `bentuk` (persegi, lingkaran, cincin, garis), `w`, `h`, `radius`, `tebal`, `warna` |
| `ikon` | `ikon` (bintang, centang, panah, petir, silang), `ukuran`, `warna` |
| `bar` | `w`, `h`, `nilai` (0–1), `dur_isi`, `warna`, `warna_latar` |
| `gambar` | `file` (relatif ke timeline.json), `w`, `h`, `fit` (contain/cover), `zoom` (Ken Burns), `radius` |

Umum untuk semua: `posisi: [x, y]` (titik tengah), `mulai`, `dur_masuk`, `keluar` (detik relatif adegan), `dur_keluar`, `melayang` (amplitudo px), `denyut`, `rotasi`.

## Animasi masuk (`anim`)

`fade`, `naik`, `turun`, `kiri`, `kanan`, `skala`/`pop` (overshoot), `putar`, `mask` (reveal kiri ke kanan). Khusus teks: `kata` dan `huruf` (muncul bergantian, atur `jeda_unit`).

## Transisi

`fade`, `geser`, `naik`, `wipe`, `skala`. Dihitung di dalam durasi adegan baru, jadi tidak memperpanjang video.

## Batas yang perlu diketahui

Bukan editor video penuh: tidak ada background removal, video sebagai layer, atau font selain yang terpasang. Hal itu harus dikatakan ke user, bukan dijanjikan. Teks dibungkus dengan pengukuran font nyata, tapi tetap lihat frame hasilnya untuk memastikan tidak keluar area aman.
