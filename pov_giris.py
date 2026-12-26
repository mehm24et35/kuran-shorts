"""Hazır short'un başına kulaklık girişini ve POV yazısını koyar. Kaynak dosyalara dokunmaz, paylaşım yapmaz.
Kullanım: python pov_giris.py video.mp4 "POV: Zor bir gündü,|karşına bu ayet çıktı" cikti.mp4 [a|b] [kare]      (| = satır sonu)
a: göze dalan giriş, b: yalnız kararan giriş (varsayılan). kare: sure kısmı siyah zeminde kavisli köşeli kare,
üstteki sure/kâri başlığı ve alttaki filigran kadrajın dışında kalır."""
import re, subprocess, sys, tempfile
from pathlib import Path
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

GIRISLER = Path.home() / "Desktop/kuran-kissa-filmleri/giris/cikti"
# 24 fps kare sayıları. film: girişin bittiği kare; yazi_son: yazının gittiği kare (a: dalış başı, b: kararma); ust: yazının y'si
AYAR = {"a": dict(film=130, yazi_son=108, ust=1170), "b": dict(film=119, yazi_son=111, ust=262)}
PUNTO, SATIR = 62, 74
KARE_MERKEZ, KARE_BOY = (540, 956), (920, 868)   # ayet yazısının ortası; başlık 421'de biter, filigran 1472'de başlar
BOMBE, YUMUSAK = 7, 4   # kenar bombesi (büyüdükçe düzleşir) ve kenar yumuşaklığı (px): eski televizyon ekranı gibi
HEDEF_LUFS = -14.0
FF = imageio_ffmpeg.get_ffmpeg_exe()

video, yazi, cikti = sys.argv[1:4]
secim = sys.argv[4:]
mod = "a" if "a" in secim else "b"
KARE, SIYAH, UST = (AYAR[mod][k] for k in ("film", "yazi_son", "ust"))
GIRIS = GIRISLER / f"giris_riser_{mod}.mp4"
assert not Path(cikti).exists(), f"{cikti} zaten var, üzerine yazılmaz"

font = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", PUNTO)
golge, metin = (Image.new("RGBA", (1080, 1920)) for _ in range(2))
for i, s in enumerate(yazi.split("|")):
    assert font.getlength(s) <= 840, f"satır çok uzun: {s}"  # sağda 120 px arayüz payı, ortalı
    for katman, renk in ((golge, (0, 0, 0, 255)), (metin, (255, 255, 255, 255))):
        ImageDraw.Draw(katman).text((540, UST + i * SATIR), s, font=font, fill=renk, anchor="ma",
                                    stroke_width=4 if katman is golge else 0, stroke_fill=(0, 0, 0, 255))
golge = golge.filter(ImageFilter.GaussianBlur(7))
png = Path(tempfile.mkdtemp()) / "yazi.png"
Image.alpha_composite(golge, metin).save(png)

if "kare" in secim:  # süper elips: |x/a|^n + |y/b|^n <= 1
    y, x = np.mgrid[0:1920, 0:1080]
    ic = sum(np.abs((k - m) / (b / 2)) ** BOMBE for k, m, b in zip((x, y), KARE_MERKEZ, KARE_BOY)) <= 1
    maske = Image.fromarray(np.where(ic, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(YUMUSAK))
else:
    maske = Image.new("L", (1080, 1920), 0)
cerceve = Image.new("RGBA", (1080, 1920), (0, 0, 0, 255))
cerceve.putalpha(maske)
cerceve.save(png.with_name("cerceve.png"))

olcum = subprocess.run([FF, "-i", video, "-vn", "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
kazanc = min(0.0, HEDEF_LUFS - float(re.findall(r"I:\s+(-?[\d.]+) LUFS", olcum)[-1]))  # yalnız kısar, sıkıştırma yok
sn = KARE / 24
subprocess.run([FF, "-v", "error", "-i", str(GIRIS), "-i", video, "-i", str(png), "-i", str(png.with_name("cerceve.png")), "-filter_complex",
    f"[0:v]trim=end_frame={KARE},setpts=PTS-STARTPTS[g];[g][2:v]overlay=enable='lt(n,{SIYAH})',fps=30,format=yuv420p,setsar=1[v0];"
    f"[1:v][3:v]overlay,fps=30,format=yuv420p,setsar=1[v1];"
    f"[0:a]atrim=0:{sn},afade=t=out:st={sn - .05}:d=0.05,aresample=48000,aformat=channel_layouts=stereo[a0];"
    f"[1:a]volume={kazanc}dB,aresample=48000,aformat=channel_layouts=stereo[a1];"
    "[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]",
    "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "17", "-preset", "veryfast", "-colorspace", "bt709",
    "-color_primaries", "bt709", "-color_trc", "bt709", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", cikti], check=True)
print(cikti, f"kıraat kazancı {kazanc:.1f} dB")
