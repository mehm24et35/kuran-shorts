"""Instagram anahtarını (60 gün ömürlü) GitHub'daki IG_TOKEN'a yazar ve süresi dolmadan yeniler. Anahtarı ekrana basmaz.
python ig_anahtar.py --yeni   : panodaki yeni anahtarı alır (Meta'da "Generate token" > kopyala, sonra bunu çalıştır)
python ig_anahtar.py          : kayıtlı anahtarı 60 gün uzatır (Windows Görev Zamanlayıcı haftada bir çalıştırır)"""
import datetime, subprocess, sys
from pathlib import Path
import requests

KOK = Path(__file__).parent
DOSYA = KOK / "instagram.token"  # .gitignore'da
HESAP = "miskatulfurkan"
API = "https://graph.instagram.com"


def iste(yol, **p):
    r = requests.get(f"{API}/{yol}", params=p, timeout=60)
    if not r.ok:  # istek adresinde anahtar var, o yüzden yalnız yanıt yazılır
        raise SystemExit(f"Instagram {r.status_code}: {r.text[:300]}")
    return r.json()


if "--yeni" in sys.argv:
    tok = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-Clipboard"], capture_output=True, text=True).stdout.strip()
    if not tok.startswith("IG") or len(tok) < 80 or any(c.isspace() for c in tok):
        raise SystemExit("Panoda Instagram anahtarı yok. Meta sayfasında anahtarı kopyalayıp tekrar çalıştır.")
else:
    tok = DOSYA.read_text().strip()

ad = iste("v21.0/me", fields="username", access_token=tok)["username"]
if ad != HESAP:
    raise SystemExit(f"Bu anahtar {ad} hesabının. {HESAP} satırındaki anahtar lazım, hiçbir şey değiştirilmedi.")
if "--yeni" not in sys.argv:  # Meta 24 saatten genç anahtarı yenilemez; yeni anahtar zaten 60 günlük
    y = iste("refresh_access_token", grant_type="ig_refresh_token", access_token=tok)
    tok = y["access_token"]
    print("yeni bitiş:", datetime.date.today() + datetime.timedelta(seconds=y["expires_in"]))
DOSYA.write_text(tok)
subprocess.run(["gh", "secret", "set", "IG_TOKEN"], input=tok, text=True, check=True, cwd=KOK)
print(f"Tamam: {ad} anahtarı GitHub'a yazıldı.")
