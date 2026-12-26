"""Instagram anahtarını (60 gün ömürlü) GitHub'daki IG_TOKEN'a yazar ve süresi dolmadan yeniler. Anahtarı ekrana basmaz.
python ig_anahtar.py --yeni   : sıfırdan yeni anahtar alır; ekrandaki iki şeyi kopyalaman yeter, panodan kendisi okur
                                (Meta'nın "Generate token" penceresi beyaz kaldığı için o pencereyi atlar)
python ig_anahtar.py          : kayıtlı anahtarı 60 gün uzatır (Windows Görev Zamanlayıcı haftada bir çalıştırır)"""
import datetime, re, subprocess, sys, time, urllib.parse
from pathlib import Path
import requests

KOK = Path(__file__).parent
DOSYA = KOK / "instagram.token"  # .gitignore'da
HESAP = "miskatulfurkan"
CHROME = "C:/Program Files/Google/Chrome/Application/chrome.exe"  # Instagram girişi Chrome'da; varsayılan tarayıcı Opera
API = "https://graph.instagram.com"
UYGULAMA = "1825479035252059"  # Meta > Kuran Shorts Paylasim > Instagram app ID
DONUS = "https://mehm24et35.github.io/kuran-shorts/tiktok_donus.html"  # gelen kodu ekrana yazan sayfa
IZIN = "instagram_business_basic,instagram_business_content_publish,instagram_business_manage_insights"


def iste(yol, **p):
    r = requests.get(f"{API}/{yol}", params=p, timeout=60)
    if not r.ok:  # istek adresinde anahtar var, o yüzden yalnız yanıt yazılır
        raise SystemExit(f"Instagram {r.status_code}: {r.text[:300]}")
    return r.json()


def panodan(kalip, ne):
    print(f"Bekliyorum: {ne} kopyala...", flush=True)
    for _ in range(600):  # 10 dakika
        m = re.fullmatch(kalip, subprocess.run(["powershell", "-NoProfile", "-Command", "Get-Clipboard"],
                                               capture_output=True, text=True, errors="replace").stdout.strip())
        if m:
            print("  alındı.", flush=True)
            return m[0]
        time.sleep(1)
    raise SystemExit("10 dakikada kopyalanmadı, hiçbir şey değişmedi. Tekrar çalıştırabilirsin.")


if "--yeni" in sys.argv:
    sir = panodan(r"[0-9a-f]{32}", "Meta sayfasında 'Instagram app secret' yanındaki Show'a basıp çıkan değeri")
    subprocess.Popen([CHROME, "https://www.instagram.com/oauth/authorize?" + urllib.parse.urlencode(
        {"client_id": UYGULAMA, "redirect_uri": DONUS, "response_type": "code", "scope": IZIN})])
    kod = panodan(r"(?!IG)[\w-]{60,}", "açılan sayfada Allow de, sonra ekranda çıkan kodu")
    r = requests.post("https://api.instagram.com/oauth/access_token", timeout=60, data={
        "client_id": UYGULAMA, "client_secret": sir, "grant_type": "authorization_code", "redirect_uri": DONUS, "code": kod})
    if not r.ok:
        raise SystemExit(f"Instagram {r.status_code}: {r.text[:300]}")
    tok = iste("access_token", grant_type="ig_exchange_token", client_secret=sir, access_token=r.json()["access_token"])["access_token"]
    subprocess.run(["powershell", "-NoProfile", "-Command", "Set-Clipboard -Value ' '"])  # sır panoda kalmasın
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
