#!/usr/bin/env python3
"""mg_engine: mesin render motion graphic 2D (Pillow + numpy), tanpa jaringan.

Setiap frame digambar murni dari waktu: t = nomor_frame / fps. Karena itu
render bisa dilanjutkan dari frame mana pun dan hasilnya selalu sama.

Pakai sebagai CLI:
    python3 mg_engine.py timeline.json frames [--mulai 0] [--akhir N]
                         [--blur 1] [--pekerja 1] [--skala 1.0]
Pakai sebagai library:
    from mg_engine import Proyek
    p = Proyek.dari_file("timeline.json"); img = p.render(1.25)

Format timeline.json dijelaskan di references/engine.md.
"""
import argparse
import json
import math
import os
import sys
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FPS = 30

# ----------------------------------------------------------------- easing
def klem(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def ease_out(p):
    return 1 - (1 - p) ** 3


def ease_in(p):
    return p ** 3


def ease_in_out(p):
    return 4 * p ** 3 if p < 0.5 else 1 - (-2 * p + 2) ** 3 / 2


def overshoot(p, s=1.70158):
    p = p - 1
    return p * p * ((s + 1) * p + s) + 1


def pegas(p):
    """Pantulan lembut mendekati 1 (elastis ringan)."""
    if p <= 0:
        return 0.0
    if p >= 1:
        return 1.0
    return 1 - math.exp(-6 * p) * math.cos(10 * p)


EASING = {"linier": lambda p: p, "keluar": ease_out, "masuk": ease_in,
          "masuk-keluar": ease_in_out, "overshoot": overshoot, "pegas": pegas}


def hex_rgb(h, alpha=255):
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), alpha)


# ------------------------------------------------------------------- font
KANDIDAT_FONT = {
    "tebal": [
        "/usr/share/fonts/opentype/inter/Inter-Black.otf",
        "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
        "/Library/Fonts/Arial Bold.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
    ],
    "biasa": [
        "/usr/share/fonts/opentype/inter/Inter-Medium.otf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
        "/Library/Fonts/Arial.ttf", "/System/Library/Fonts/Supplemental/Arial.ttf",
        "C:/Windows/Fonts/arial.ttf",
    ],
}


def cari_font(gaya="tebal", file=None):
    """Kembalikan path font. Berhenti dengan pesan jelas kalau tak ada satu pun."""
    daftar = ([file] if file else []) + KANDIDAT_FONT.get(gaya, KANDIDAT_FONT["tebal"])
    for f in daftar:
        if f and os.path.exists(f):
            return f
    raise SystemExit("Tidak ada font yang ditemukan. Beri path lewat meta.font_tebal / "
                     "meta.font_biasa di timeline.json, atau pasang font (fc-list untuk cek).")


@lru_cache(maxsize=256)
def muat_font(path, ukuran):
    return ImageFont.truetype(path, int(ukuran))


# --------------------------------------------------------------- utilitas
def tempel(dasar, layer, cx, cy):
    """Tempel layer RGBA dengan titik tengah (cx, cy), aman di luar tepi."""
    x, y = int(round(cx - layer.width / 2)), int(round(cy - layer.height / 2))
    sx, sy = max(0, -x), max(0, -y)
    ex, ey = min(layer.width, dasar.width - x), min(layer.height, dasar.height - y)
    if ex <= sx or ey <= sy:
        return
    dasar.alpha_composite(layer.crop((sx, sy, ex, ey)), (x + sx, y + sy))


def ubah(layer, skala=1.0, rot=0.0, alpha=1.0):
    if alpha < 1:
        a = layer.getchannel("A").point(lambda v: int(v * klem(alpha)))
        layer = layer.copy()
        layer.putalpha(a)
    if abs(skala - 1) > 1e-3 and skala > 0.01:
        layer = layer.resize((max(1, int(layer.width * skala)), max(1, int(layer.height * skala))),
                             Image.LANCZOS)
    if abs(rot) > 1e-2:
        layer = layer.rotate(-rot, expand=True, resample=Image.BICUBIC)
    return layer


def bungkus(teks, font, lebar_maks):
    """Pecah teks jadi baris sesuai lebar nyata font (bukan tebakan)."""
    baris, cur = [], ""
    for kata in teks.split():
        coba = (cur + " " + kata).strip()
        if cur and font.getlength(coba) > lebar_maks:
            baris.append(cur)
            cur = kata
        else:
            cur = coba
    if cur:
        baris.append(cur)
    return baris or [""]


# ----------------------------------------------------------------- animasi
def kemajuan(t, mulai, dur, easing="keluar"):
    p = klem((t - mulai) / dur) if dur > 0 else (1.0 if t >= mulai else 0.0)
    return EASING.get(easing, ease_out)(p) if easing != "overshoot" else overshoot(p)


def efek_masuk(anim, p, ukuran):
    """Kembalikan (dx, dy, skala, alpha, rot, potong_x) untuk animasi masuk."""
    dx = dy = rot = 0.0
    s, a, pot = 1.0, 1.0, 1.0
    if anim in ("fade",):
        a = p
    elif anim == "naik":
        dy, a = (1 - p) * 90, klem(p * 1.6)
    elif anim == "turun":
        dy, a = -(1 - p) * 90, klem(p * 1.6)
    elif anim == "kiri":
        dx, a = -(1 - p) * 420, klem(p * 1.6)
    elif anim == "kanan":
        dx, a = (1 - p) * 420, klem(p * 1.6)
    elif anim in ("skala", "pop"):
        s, a = max(0.01, p), klem(p * 2)
    elif anim == "putar":
        s, a, rot = 0.6 + 0.4 * p, klem(p * 1.8), (1 - p) * -12
    elif anim == "mask":
        pot, a = klem(p), 1.0
    return dx, dy, s, a, rot, pot


# -------------------------------------------------------- penggambar elemen
class Proyek:
    def __init__(self, data, dasar_dir="."):
        self.d = data
        m = data.get("meta", {})
        self.fps = int(m.get("fps", FPS))
        self.W = int(m.get("lebar", 1080))
        self.H = int(m.get("tinggi", 1920))
        self.dur = float(m["dur"])
        self.dir = dasar_dir
        self.tema = {"latar": "#f4f1ea", "teks": "#0d0d0d", "aksen": "#ffd400",
                     "aksen2": "#ff4d2e", "redup": "#6b6b6b"}
        tm = data.get("tema", {})
        if isinstance(tm, str):                     # nama tema dari assets/tema.json
            f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "tema.json")
            if not os.path.exists(f):
                f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tema.json")
            daftar = json.load(open(f, encoding="utf-8"))
            if tm not in daftar:
                raise SystemExit(f"Tema '{tm}' tidak ada. Pilihan: {', '.join(daftar)}")
            tm = daftar[tm]
        self.tema.update(tm)
        self.f_tebal = cari_font("tebal", m.get("font_tebal"))
        self.f_biasa = cari_font("biasa", m.get("font_biasa"))
        self.scenes = data["scenes"]
        self.aman = m.get("area_aman", {"atas": 120, "bawah": 300, "sisi": 60})
        self._gambar = {}

    @classmethod
    def dari_file(cls, path):
        with open(path, encoding="utf-8") as f:
            return cls(json.load(f), os.path.dirname(os.path.abspath(path)))

    @property
    def total_frame(self):
        return int(round(self.dur * self.fps))

    def warna(self, v, default="teks"):
        v = v or default
        return hex_rgb(self.tema.get(v, v))

    # --- elemen
    def _font(self, el):
        path = self.f_tebal if el.get("gaya", "tebal") == "tebal" else self.f_biasa
        return muat_font(path, el.get("ukuran", 96))

    def _teks(self, el, t):
        font = self._font(el)
        maks = el.get("lebar", self.W - 2 * self.aman["sisi"] - 40)
        baris = bungkus(el["isi"], font, maks)
        if el.get("kapital"):
            baris = [b.upper() for b in baris]
        asc, desc = font.getmetrics()
        tinggi_baris = int((asc + desc) * el.get("spasi", 1.05))
        lebar = int(max(font.getlength(b) for b in baris)) + 8
        tinggi = tinggi_baris * len(baris) + 8
        warna = self.warna(el.get("warna"))
        rata = el.get("rata", "tengah")
        mode = el.get("anim", "naik")
        mulai = el.get("mulai", 0.0)
        dur = el.get("dur_masuk", 0.5)
        unit_mode = mode in ("kata", "huruf")
        layer = Image.new("RGBA", (lebar, tinggi), (0, 0, 0, 0))
        dr = ImageDraw.Draw(layer)
        n_unit = 0
        for b in baris:
            n_unit += len(b.split()) if mode == "kata" else len(b.replace(" ", ""))
        idx = 0
        stagger = el.get("jeda_unit", 0.06)
        for i, b in enumerate(baris):
            y0 = 4 + i * tinggi_baris
            lb = font.getlength(b)
            x0 = {"tengah": (lebar - lb) / 2, "kiri": 4, "kanan": lebar - lb - 4}[rata]
            if not unit_mode:
                dr.text((x0, y0), b, font=font, fill=warna)
                continue
            if mode == "kata":
                x = x0
                for kata in b.split(" "):
                    p = kemajuan(t, mulai + idx * stagger, dur, "keluar")
                    self._unit(layer, kata, font, warna, x, y0, p)
                    x += font.getlength(kata + " ")
                    idx += 1
            else:
                for j, ch in enumerate(b):
                    x = x0 + font.getlength(b[:j])
                    if ch != " ":
                        p = kemajuan(t, mulai + idx * stagger * 0.5, dur, "keluar")
                        self._unit(layer, ch, font, warna, x, y0, p)
                        idx += 1
        return layer

    @staticmethod
    def _unit(layer, s, font, warna, x, y, p):
        if p <= 0:
            return
        tmp = Image.new("RGBA", layer.size, (0, 0, 0, 0))
        ImageDraw.Draw(tmp).text((x, y + (1 - p) * 60), s, font=font,
                                 fill=warna[:3] + (int(255 * klem(p * 1.5)),))
        layer.alpha_composite(tmp)

    def _bentuk(self, el, t):
        w, h = int(el.get("w", 200)), int(el.get("h", 200))
        ss = 2  # supersample supaya tepi halus
        layer = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
        dr = ImageDraw.Draw(layer)
        warna = self.warna(el.get("warna"), "aksen")
        b = el.get("bentuk", "persegi")
        r = int(el.get("radius", 0)) * ss
        if b == "lingkaran":
            dr.ellipse((0, 0, w * ss - 1, h * ss - 1), fill=warna)
        elif b == "cincin":
            tb = int(el.get("tebal", 14)) * ss
            dr.ellipse((0, 0, w * ss - 1, h * ss - 1), outline=warna, width=tb)
        elif b == "garis":
            dr.rectangle((0, 0, w * ss, h * ss), fill=warna)
        else:
            dr.rounded_rectangle((0, 0, w * ss - 1, h * ss - 1), radius=r, fill=warna)
        return layer.resize((w, h), Image.LANCZOS)

    def _ikon(self, el, t):
        u = int(el.get("ukuran", 200))
        ss = 3
        S = u * ss
        layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        dr = ImageDraw.Draw(layer)
        warna = self.warna(el.get("warna"), "aksen")
        n = el.get("ikon", "bintang")
        if n == "bintang":
            pts = []
            for i in range(10):
                ang = -math.pi / 2 + i * math.pi / 5
                rad = S * (0.48 if i % 2 == 0 else 0.20)
                pts.append((S / 2 + rad * math.cos(ang), S / 2 + rad * math.sin(ang)))
            dr.polygon(pts, fill=warna)
        elif n == "centang":
            dr.line([(S * .18, S * .55), (S * .42, S * .78), (S * .84, S * .24)],
                    fill=warna, width=int(S * .13), joint="curve")
        elif n == "panah":
            dr.line([(S * .1, S * .5), (S * .82, S * .5)], fill=warna, width=int(S * .12))
            dr.polygon([(S * .64, S * .22), (S * .94, S * .5), (S * .64, S * .78)], fill=warna)
        elif n == "petir":
            dr.polygon([(S * .58, S * .04), (S * .22, S * .56), (S * .46, S * .56),
                        (S * .38, S * .96), (S * .80, S * .40), (S * .54, S * .40)], fill=warna)
        elif n == "silang":
            dr.line([(S * .2, S * .2), (S * .8, S * .8)], fill=warna, width=int(S * .13))
            dr.line([(S * .8, S * .2), (S * .2, S * .8)], fill=warna, width=int(S * .13))
        return layer.resize((u, u), Image.LANCZOS)

    def _angka(self, el, t):
        mulai, dur = el.get("mulai", 0.0), el.get("dur_hitung", 1.2)
        p = ease_out(klem((t - mulai) / dur))
        v = el.get("dari", 0) + (el["ke"] - el.get("dari", 0)) * p
        desimal = int(el.get("desimal", 0))
        s = f"{v:,.{desimal}f}".replace(",", "X").replace(".", ",").replace("X", ".")
        e = dict(el)
        e["isi"] = f"{el.get('prefiks', '')}{s}{el.get('sufiks', '')}"
        e["anim"] = "fade"
        return self._teks(e, t)

    def _bar(self, el, t):
        w, h = int(el.get("w", 700)), int(el.get("h", 36))
        p = ease_out(klem((t - el.get("mulai", 0)) / el.get("dur_isi", 1.0)))
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        dr = ImageDraw.Draw(layer)
        dr.rounded_rectangle((0, 0, w - 1, h - 1), radius=h // 2, fill=self.warna(el.get("warna_latar"), "redup")[:3] + (70,))
        isi = int(w * klem(el.get("nilai", 1.0)) * p)
        if isi > h // 2:
            dr.rounded_rectangle((0, 0, isi - 1, h - 1), radius=h // 2, fill=self.warna(el.get("warna"), "aksen"))
        return layer

    def _gambar_el(self, el, t, sc_t, sc_dur):
        path = el["file"] if os.path.isabs(el["file"]) else os.path.join(self.dir, el["file"])
        if path not in self._gambar:
            if not os.path.exists(path):
                raise SystemExit(f"Gambar tidak ditemukan: {path}")
            self._gambar[path] = Image.open(path).convert("RGBA")
        im = self._gambar[path]
        w, h = int(el.get("w", 800)), int(el.get("h", 800))
        mode = el.get("fit", "contain")
        k = (max if mode == "cover" else min)(w / im.width, h / im.height)
        # zoom pelan selama adegan (Ken Burns); detail penting tidak dipotong karena fit-nya terukur
        k *= 1 + el.get("zoom", 0.0) * klem(sc_t / max(sc_dur, 1e-6))
        g = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ox, oy = (w - g.width) // 2, (h - g.height) // 2     # negatif kalau gambar lebih besar: dipotong simetris
        layer.alpha_composite(g, (max(0, ox), max(0, oy)), (max(0, -ox), max(0, -oy)))
        if el.get("radius"):
            m = Image.new("L", (w * 2, h * 2), 0)
            ImageDraw.Draw(m).rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), radius=int(el["radius"]) * 2, fill=255)
            m = m.resize((w, h), Image.LANCZOS)
            a = np.minimum(np.array(layer.getchannel("A")), np.array(m))
            layer.putalpha(Image.fromarray(a))
        return layer

    # --- satu adegan
    def gambar_scene(self, sc, t):
        W, H = self.W, self.H
        kanvas = Image.new("RGBA", (W, H), self.warna(sc.get("latar"), "latar"))
        s_mulai, s_akhir = sc["mulai"], sc["selesai"]
        sc_t, sc_dur = t - s_mulai, s_akhir - s_mulai
        for el in sc.get("elemen", []):
            e_mulai = s_mulai + el.get("mulai", 0.0)
            if t < e_mulai - 1e-9:
                continue
            ke = dict(el)
            ke["mulai"] = e_mulai
            tipe = el["tipe"]
            if tipe == "teks":
                layer = self._teks(ke, t)
            elif tipe == "bentuk":
                layer = self._bentuk(ke, t)
            elif tipe == "ikon":
                layer = self._ikon(ke, t)
            elif tipe == "angka":
                layer = self._angka(ke, t)
            elif tipe == "bar":
                layer = self._bar(ke, t)
            elif tipe == "gambar":
                layer = self._gambar_el(ke, t, sc_t, sc_dur)
            else:
                raise SystemExit(f"Tipe elemen tidak dikenal: {tipe}")
            x, y = el.get("posisi", [W / 2, H / 2])
            anim = el.get("anim", "naik" if tipe in ("teks", "angka") else "skala")
            p = kemajuan(t, e_mulai, el.get("dur_masuk", 0.5),
                         "overshoot" if anim in ("pop", "skala") else el.get("easing", "keluar"))
            if tipe == "teks" and anim in ("kata", "huruf"):
                dx = dy = rot = 0.0; s = 1.0; a = 1.0; pot = 1.0
            else:
                dx, dy, s, a, rot, pot = efek_masuk(anim, p, layer.size)
            # animasi keluar
            e_keluar = el.get("keluar")
            if e_keluar is not None:
                pk = kemajuan(t, s_mulai + e_keluar, el.get("dur_keluar", 0.35), "masuk")
                a *= 1 - pk
                dy -= pk * 40
            if el.get("melayang"):
                dy += math.sin((t - e_mulai) * 2.2) * el["melayang"]
            if el.get("denyut"):
                s *= 1 + el["denyut"] * math.sin((t - e_mulai) * 5)
            if pot < 1:                              # reveal kiri-ke-kanan, posisi tetap
                arr = np.array(layer)
                arr[:, int(layer.width * pot):, 3] = 0
                layer = Image.fromarray(arr)
            layer = ubah(layer, s, rot + el.get("rotasi", 0), a)
            tempel(kanvas, layer, x + dx, y + dy)
        return kanvas

    # --- transisi antaradegan
    def _transisi(self, a, b, jenis, p):
        W, H = self.W, self.H
        p = ease_in_out(klem(p))
        if jenis == "fade":
            return Image.blend(a, b, p)
        out = a.copy()
        if jenis == "geser":                         # b mendorong a ke kiri
            out = Image.new("RGBA", (W, H))
            out.paste(a, (int(-W * p), 0))
            out.paste(b, (int(W - W * p), 0))
        elif jenis == "naik":                        # b naik dari bawah
            out.paste(b, (0, int(H * (1 - p))))
        elif jenis == "wipe":                        # tirai diagonal-lembut dari kiri
            m = Image.new("L", (W, H), 0)
            ImageDraw.Draw(m).polygon([(0, 0), (int((W + 300) * p), 0), (int((W + 300) * p - 300), H), (0, H)], fill=255)
            out.paste(b, (0, 0), m)
        elif jenis == "skala":                       # b membesar dari titik tengah
            s = 0.4 + 0.6 * p
            bb = b.resize((int(W * s), int(H * s)), Image.LANCZOS)
            m = Image.new("L", bb.size, int(255 * klem(p * 1.5)))
            out.paste(bb, ((W - bb.width) // 2, (H - bb.height) // 2), m)
        else:
            raise SystemExit(f"Transisi tidak dikenal: {jenis}")
        return out

    def render(self, t):
        """Gambar satu frame penuh pada waktu t (detik). Mengembalikan Image RGB."""
        t = klem(t, 0.0, self.dur - 1e-6)
        scs = self.scenes
        idx = 0
        for i, sc in enumerate(scs):
            if sc["mulai"] <= t:
                idx = i
        sc = scs[idx]
        frame = self.gambar_scene(sc, t)
        # transisi masuk ke adegan ini, memakai bagian akhir adegan sebelumnya
        tr = sc.get("transisi")
        if idx > 0 and tr:
            d = tr.get("dur", 0.4)
            if t - sc["mulai"] < d:
                prev = self.gambar_scene(scs[idx - 1], t)
                frame = self._transisi(prev, frame, tr.get("tipe", "fade"), (t - sc["mulai"]) / d)
        return frame.convert("RGB")

    def render_blur(self, t, n=1):
        if n <= 1:
            return self.render(t)
        sub = [np.asarray(self.render(t - (k / n) * (0.5 / self.fps)), dtype=np.float32) for k in range(n)]
        return Image.fromarray(np.mean(sub, axis=0).astype(np.uint8))


# ------------------------------------------------------------- render batch
def simpan_atomik(img, path):
    tmp = path + ".tmp"
    img.save(tmp, format="PNG", compress_level=1)
    os.replace(tmp, path)          # frame tidak pernah setengah tertulis


_P = None


def _init(path, blur, skala):
    global _P
    _P = (Proyek.dari_file(path), blur, skala)


def _kerja(args):
    i, out = args
    p, blur, skala = _P
    path = os.path.join(out, f"{i:05d}.png")
    if os.path.exists(path):
        return i, False
    img = p.render_blur(i / p.fps, blur)
    if skala != 1.0:
        img = img.resize((int(img.width * skala), int(img.height * skala)), Image.LANCZOS)
    simpan_atomik(img, path)
    return i, True


def main():
    ap = argparse.ArgumentParser(description="Render frame PNG dari timeline.json (bisa dilanjutkan).")
    ap.add_argument("timeline")
    ap.add_argument("frames")
    ap.add_argument("--mulai", type=int, default=0)
    ap.add_argument("--akhir", type=int, default=None, help="frame akhir, tidak ikut")
    ap.add_argument("--blur", type=int, default=1, help="jumlah sub-frame motion blur (1 = mati)")
    ap.add_argument("--pekerja", type=int, default=1)
    ap.add_argument("--skala", type=float, default=1.0, help="hanya untuk pratinjau cepat, mis. 0.5")
    a = ap.parse_args()
    p = Proyek.dari_file(a.timeline)
    akhir = p.total_frame if a.akhir is None else min(a.akhir, p.total_frame)
    os.makedirs(a.frames, exist_ok=True)
    for f in os.listdir(a.frames):                 # sisa tulis yang terputus
        if f.endswith(".tmp"):
            os.remove(os.path.join(a.frames, f))
    tugas = [(i, a.frames) for i in range(a.mulai, akhir)]
    baru = 0
    if a.pekerja > 1:
        import multiprocessing as mp
        with mp.Pool(a.pekerja, initializer=_init, initargs=(a.timeline, a.blur, a.skala)) as pool:
            for _, dibuat in pool.imap_unordered(_kerja, tugas, chunksize=4):
                baru += dibuat
    else:
        _init(a.timeline, a.blur, a.skala)
        for tg in tugas:
            baru += _kerja(tg)[1]
    print(f"Selesai frame {a.mulai}-{akhir - 1}: {baru} baru, {len(tugas) - baru} sudah ada. "
          f"Total di folder: {len([f for f in os.listdir(a.frames) if f.endswith('.png')])}/{p.total_frame}")


if __name__ == "__main__":
    sys.exit(main())
