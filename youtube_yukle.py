"""cikti/ altındaki paylaşılmamış videoları ayet sırasıyla YouTube Shorts'a yükler.

Kullanım:
  python youtube_yukle.py --giris         # sadece Google girişi (ilk seferde, tarayıcı açılır)
  python youtube_yukle.py --adet 3        # 3 video yükle (günlük kota ~6 video)
  python youtube_yukle.py --adet 1 --kuru # yüklemeden ne yükleneceğini göster
Paylaşılanlar paylasilan.csv'ye yazılır, bir daha yüklenmez.
"""
import argparse, csv, datetime, itertools, os, re
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

KOK = Path(__file__).parent
CIKTI, KAYIT, PAYLASILAN, POV = KOK / "cikti", KOK / "kayit.csv", KOK / "paylasilan.csv", KOK / "pov.csv"
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
YT_NEREDEN = "📖 Kıraatin tamamı kanalımızda."
IG_NEREDEN = "📖 Kıraatin tamamı biyografimizdeki linkte."
ACIKLAMA = """{sure} Suresi {ayetler}. Ayet | {okuyan}

{nereden}

#kuran #kuranıkerim #tilavet #{etiket} #shorts"""


def giris():
    token = KOK / "token.json"
    cred = Credentials.from_authorized_user_file(token, SCOPES) if token.exists() else None
    if not cred or not cred.valid:
        if cred and cred.expired and cred.refresh_token:
            cred.refresh(Request())
        else:
            cred = InstalledAppFlow.from_client_secrets_file(KOK / "client_secret.json", SCOPES).run_local_server(port=0)
        token.write_text(cred.to_json())
    return build("youtube", "v3", credentials=cred)


SURE_SIRASI = ["Bakara", "Al-iImran", "Nisa", "Maide"]  # mushaf sırası; listede olmayanlar sona, alfabetik (yeni sure gelince ekle)


SURE_ADI = {"Al-iImran": "Âl-i İmrân", "Maide": "Mâide"}  # başlık ve açıklamada görünen ad


def sira(ad):  # "Nisa_103-105" -> (1, "Nisa", 103)
    sure, ayet = ad.split("_", 1)
    s = SURE_SIRASI.index(sure) if sure in SURE_SIRASI else len(SURE_SIRASI)
    return s, sure, int(re.match(r"\d+", ayet).group())


def okuyanlar():
    if not KAYIT.exists():
        return {}
    with KAYIT.open(encoding="utf-8") as f:
        return {r["dosya"]: r["okuyan"] for r in csv.DictReader(f)}


def povlar():  # {"Bakara_255_pov": "POV cümlesi"}; dosyadaki sıra paylaşım sırasıdır
    with POV.open(encoding="utf-8") as f:
        return {r["dosya"]: r["cumle"] for r in csv.DictReader(f)}


def metin(ad, nereden):  # videonun (başlık, açıklama) çifti
    cumle = povlar().get(ad)
    asil = ad.removesuffix("_pov")
    sure, ayetler = asil.split("_", 1)
    okuyan = okuyanlar().get(asil, "Muhammad Al-Luhaidan")
    ack = ACIKLAMA.format(sure=SURE_ADI.get(sure, sure), ayetler=ayetler, okuyan=okuyan, etiket=sure.lower().replace("-", "") + "suresi", nereden=nereden)
    if cumle:
        return f"{cumle} | {SURE_ADI.get(sure, sure)} {ayetler} #shorts", f"POV: {cumle}\n\n{ack}"
    return f"{sure} Suresi {ayetler}. Ayet | {okuyan} #shorts"[:100], ack


def paylasilanlar():
    if not PAYLASILAN.exists():
        return set()
    with PAYLASILAN.open(encoding="utf-8") as f:
        return {r["dosya"] for r in csv.DictReader(f)}


POV_ACIK = False  # kullanıcı 30 Ara 2026'da POV'luların paylaşımını durdurdu; True olunca kaldığı yerden sürer


def bekleyenler():  # POV'lular ile normaller dönüşümlü: günde iki paylaşımın biri POV olur
    yapilan = paylasilanlar()
    dosyalar = [f for f in CIKTI.rglob("*.mp4") if not f.name.endswith(".yarim.mp4") and f.stem not in yapilan
                and (POV_ACIK or not f.stem.endswith("_pov"))]
    pov = [f for ad in povlar() for f in dosyalar if f.stem == ad]
    normal = sorted((f for f in dosyalar if f not in pov), key=lambda f: sira(f.stem))
    son = PAYLASILAN.read_text(encoding="utf-8").strip().rsplit("\n", 1)[-1] if PAYLASILAN.exists() else ""
    ilk, ikinci = (normal, pov) if "_pov," in son else (pov, normal)
    return [f for cift in itertools.zip_longest(ilk, ikinci) for f in cift if f]


def yukle(yt, f, gizlilik):
    baslik, ack = metin(f.stem, YT_NEREDEN)
    govde = {
        "snippet": {
            "title": baslik,
            "description": ack,
            "categoryId": "22",
        },
        "status": {"privacyStatus": gizlilik, "selfDeclaredMadeForKids": False},
    }
    istek = yt.videos().insert(part="snippet,status", body=govde, media_body=MediaFileUpload(str(f), resumable=True))
    yanit = None
    while yanit is None:
        _, yanit = istek.next_chunk()
    return yanit["id"]


if __name__ == "__main__":
    assert sira("Nisa_103-105") == (2, "Nisa", 103) and sira("Bakara_102") == (0, "Bakara", 102)
    assert sorted(["Maide_1", "Al-iImran_1", "Nisa_9", "Bakara_9"], key=sira) == ["Bakara_9", "Al-iImran_1", "Nisa_9", "Maide_1"]
    assert all(len(metin(ad, "")[0]) <= 100 for ad in povlar()) and metin("Bakara_255", "")[0].startswith("Bakara Suresi 255. Ayet")
    a = argparse.ArgumentParser()
    a.add_argument("--giris", action="store_true")
    a.add_argument("--adet", type=int, default=1)
    a.add_argument("--kuru", action="store_true")
    a.add_argument("--gizlilik", default="public", choices=["public", "unlisted", "private"])
    arg = a.parse_args()

    if arg.giris:
        giris()
        print("Giriş tamam, token.json kaydedildi.")
        raise SystemExit
    secilen = bekleyenler()[:arg.adet]
    if not secilen:
        raise SystemExit("Paylaşılacak video kalmadı.")
    yt = None if arg.kuru else giris()
    hatali = []
    for f in secilen:
        if arg.kuru:
            print("yüklenecek:", f.name, "|", metin(f.stem, IG_NEREDEN)[0])
            continue
        vid = yukle(yt, f, arg.gizlilik)
        yeni = not PAYLASILAN.exists()
        with PAYLASILAN.open("a", newline="", encoding="utf-8") as g:
            w = csv.writer(g)
            if yeni:
                w.writerow(["tarih", "dosya", "youtube_id"])
            w.writerow([datetime.date.today(), f.stem, vid])
        print("yüklendi:", f.name, "https://youtube.com/shorts/" + vid)
        _, ack = metin(f.stem, IG_NEREDEN)
        kapak = {"kapak": 3800} if f.stem in povlar() else {}  # POV'da kapak: yüz kameraya bakıyor, yazı ekranda
        if os.environ.get("IG_TOKEN"):  # Instagram da ayarlıysa aynı videoyu Reels olarak paylaş
            from instagram_yukle import reels
            try:
                print("instagram:", reels(os.environ["VIDEO_URL_TABANI"] + f.relative_to(KOK).as_posix(), ack, **kapak))
            except Exception as e:  # YouTube'a gitti ve kaydedildi; Instagram hatası tekrar yüklemeye yol açmasın
                print("INSTAGRAM HATASI:", e)
                hatali.append("Instagram")
        if os.environ.get("TIKTOK_REFRESH_TOKEN"):  # TikTok da ayarlıysa aynı videoyu paylaş
            from tiktok_yukle import video
            try:
                print("tiktok:", video(f, ack))
            except Exception as e:  # aynı gerekçe: hata YouTube kaydını bozmasın
                print("TIKTOK HATASI:", e)
                hatali.append("TikTok")
        f.unlink()  # paylaşıldı, saklamaya gerek yok
    if hatali:  # iş kırmızı bitsin ki GitHub haber versin; kayıt adımı always() olduğu için yine çalışır
        raise SystemExit("Paylaşılamayan yer: " + ", ".join(hatali))
