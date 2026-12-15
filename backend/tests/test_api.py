"""Entegrasyon testleri: Teknik doküman 1. bölümdeki Ahmet Bey / Elif Hanım hikâyesi uçtan uca."""

import io

import numpy as np
from sqlalchemy import text

from app.db import engine
from tests.conftest import ilan_ac, kose_olc


def _jpeg(renk=128) -> bytes:
    import cv2

    rng = np.random.default_rng(0)
    img = np.clip(rng.normal(renk, 60, (240, 320, 3)), 0, 255).astype(np.uint8)
    return cv2.imencode(".jpg", img)[1].tobytes()


# --- Kimlik ---
def test_kayit_ad_ve_kvkk_ister(client, smsler):
    client.post("/auth/otp", json={"telefon": "0532 111 22 33"}).raise_for_status()
    kod = smsler["+905321112233"]
    y = client.post("/auth/verify", json={"telefon": "5321112233", "kod": kod})
    assert y.status_code == 409
    y = client.post("/auth/verify", json={"telefon": "5321112233", "kod": kod, "ad_soyad": "Ahmet", "kvkk_onay": True})
    assert y.status_code == 200 and y.json()["yeni_kullanici"]


def test_otp_hatali_kod_ve_deneme_siniri(client, smsler):
    client.post("/auth/otp", json={"telefon": "5321112233"})
    for _ in range(5):
        assert client.post("/auth/verify", json={"telefon": "5321112233", "kod": "000000"}).status_code == 400
    assert client.post("/auth/verify", json={"telefon": "5321112233", "kod": smsler["+905321112233"]}).status_code == 429


def test_otp_tekrar_bekleme(client, smsler):
    assert client.post("/auth/otp", json={"telefon": "5321112233"}).status_code == 202
    assert client.post("/auth/otp", json={"telefon": "5321112233"}).status_code == 429


def test_refresh_tek_kullanimlik(client, smsler):
    client.post("/auth/otp", json={"telefon": "5321112233"})
    j = client.post("/auth/verify", json={"telefon": "5321112233", "kod": smsler["+905321112233"],
                                          "ad_soyad": "A B", "kvkk_onay": True}).json()
    assert client.post("/auth/refresh", json={"refresh_token": j["refresh_token"]}).status_code == 200
    assert client.post("/auth/refresh", json={"refresh_token": j["refresh_token"]}).status_code == 401


def test_giris_gerekli(client):
    assert client.post("/properties", json={}).status_code == 401


# --- m² kuralı ve rozet ---
def test_ahmet_bey_m2_kurali(client, mulk):
    ahmet, mulk_id = mulk()
    kose_olc(client, ahmet, mulk_id, 10, 6)  # salon 60
    olcum = kose_olc(client, ahmet, mulk_id, 4, 8, "yatak_odasi")  # 32 → toplam 92
    assert olcum["olculen_net_m2"] == 32
    assert client.get(f"/properties/{mulk_id}", headers=ahmet).json()["toplam_olculen_m2"] == 92

    y = ilan_ac(client, ahmet, mulk_id, beyan=120)
    assert y.status_code == 422 and "En fazla 94.8" in y.json()["detail"]

    y = ilan_ac(client, ahmet, mulk_id, beyan=92)
    assert y.status_code == 201
    ilan = y.json()
    assert ilan["m2_onayli"] and ilan["olculen_net_m2"] == 92

    # Ölçüm silinirse rozet kalkar; PATCH ile beyan yükseltilemez.
    client.delete(f"/measurements/{olcum['id']}", headers=ahmet).raise_for_status()
    assert client.get(f"/listings/{ilan['id']}").json()["m2_onayli"] is False
    assert client.patch(f"/listings/{ilan['id']}", headers=ahmet, json={"beyan_net_m2": 92}).status_code == 422


def test_elle_olcum_rozet_vermez(client, mulk):
    ahmet, mulk_id = mulk()
    client.post("/measurements/corners", headers=ahmet, json={
        "mulk_id": mulk_id, "oda_tipi": "salon", "kaynak": "elle", "koseler": [[0, 0], [9, 0], [9, 10], [0, 10]]
    }).raise_for_status()
    ilan = ilan_ac(client, ahmet, mulk_id, beyan=90).json()
    assert ilan["m2_onayli"] is False and ilan["olculen_net_m2"] is None


def test_olcumsuz_ilan_rozetsiz(client, mulk):
    ahmet, mulk_id = mulk()
    y = ilan_ac(client, ahmet, mulk_id, beyan=120)
    assert y.status_code == 201 and y.json()["m2_onayli"] is False


def test_baskasinin_mulku(client, mulk, giris):
    _, mulk_id = mulk()
    elif_ = giris("5339998877")
    assert ilan_ac(client, elif_, mulk_id).status_code == 403
    assert client.post("/measurements/corners", headers=elif_,
                       json={"mulk_id": mulk_id, "oda_tipi": "salon", "koseler": [[0, 0], [3, 0], [3, 3]]}
                       ).status_code == 403


def test_tek_aktif_ilan(client, mulk):
    ahmet, mulk_id = mulk()
    assert ilan_ac(client, ahmet, mulk_id).status_code == 201
    assert ilan_ac(client, ahmet, mulk_id).status_code == 409


def test_ilan_kaldir_yeniden_yayinla_sil(client, mulk, giris):
    ahmet, mulk_id = mulk()
    ilk = ilan_ac(client, ahmet, mulk_id).json()["id"]
    assert client.patch(f"/listings/{ilk}", headers=ahmet, json={"durum": "pasif"}).status_code == 200
    ikinci = ilan_ac(client, ahmet, mulk_id).json()["id"]
    assert client.patch(f"/listings/{ilk}", headers=ahmet, json={"durum": "aktif"}).status_code == 409
    assert client.delete(f"/listings/{ikinci}", headers=giris("5329998877")).status_code == 404
    assert client.delete(f"/listings/{ikinci}", headers=ahmet).status_code == 204
    assert client.get(f"/listings/{ikinci}", headers=ahmet).status_code == 404
    assert client.patch(f"/listings/{ilk}", headers=ahmet, json={"durum": "aktif"}).status_code == 200


def test_kose_onizleme_kaydetmez(client, mulk):
    ahmet, mulk_id = mulk()
    y = client.post("/measurements/corners/preview", headers=ahmet, json={"koseler": [[0, 0], [4, 0], [4, 3], [0, 3]]})
    assert y.status_code == 200 and y.json()["olculen_net_m2"] == 12
    assert client.post("/measurements/corners/preview", headers=ahmet,
                       json={"koseler": [[0, 0], [4, 4], [4, 0], [0, 4]]}).status_code == 422
    assert client.get(f"/properties/{mulk_id}", headers=ahmet).json()["toplam_olculen_m2"] is None


def test_gecersiz_kose(client, mulk):
    ahmet, mulk_id = mulk()
    y = client.post("/measurements/corners", headers=ahmet,
                    json={"mulk_id": mulk_id, "oda_tipi": "salon", "koseler": [[0, 0], [4, 4], [4, 0], [0, 4]]})
    assert y.status_code == 422


def test_panorama_model_yoksa_hata_durumu(client, mulk):
    ahmet, mulk_id = mulk()
    y = client.post("/measurements", headers=ahmet,
                    data={"mulk_id": mulk_id, "oda_tipi": "salon", "kamera_yuksekligi": 1.4},
                    files={"panorama": ("p.jpg", io.BytesIO(_jpeg()), "image/jpeg")})
    assert y.status_code == 202
    sonuc = client.get(f"/measurements/{y.json()['id']}", headers=ahmet).json()
    assert sonuc["durum"] == "hata" and "AR köşe" in sonuc["hata"]


# --- Arama ve harita ---
def test_ilan_arama_konum_ve_filtre(client, mulk, giris):
    ahmet = giris()
    _, yakin = mulk(ahmet, enlem=41.18, boylam=28.74)
    _, uzak = mulk(ahmet, enlem=39.92, boylam=32.85)  # Ankara
    kose_olc(client, ahmet, yakin)
    ilan_ac(client, ahmet, yakin, beyan=90).raise_for_status()
    ilan_ac(client, ahmet, uzak, beyan=90, tip="kiralik", fiyat=20000).raise_for_status()

    y = client.get("/listings", params={"enlem": 41.181, "boylam": 28.741, "yaricap_m": 2000}).json()
    assert y["toplam"] == 1 and y["kayitlar"][0]["mulk_id"] == yakin
    y = client.get("/listings", params={"bbox": "32.0,39.0,33.0,40.5"}).json()
    assert [k["mulk_id"] for k in y["kayitlar"]] == [uzak]
    assert client.get("/listings", params={"sadece_onayli": True}).json()["toplam"] == 1
    assert client.get("/listings", params={"tip": "kiralik"}).json()["toplam"] == 1
    assert client.get("/listings", params={"bbox": "bozuk"}).status_code == 422


# --- Fotoğraf ---
def test_foto_yukleme_kalite_ve_yayin(client, mulk, temiz):
    ahmet, mulk_id = mulk()
    y = client.post(f"/properties/{mulk_id}/media", headers=ahmet, data={"etiket": "mutfak"},
                    files={"dosya": ("m.jpg", io.BytesIO(_jpeg(20)), "image/jpeg")})
    assert y.status_code == 201
    assert any("karanlık" in u for u in y.json()["uyarilar"])
    ilan = ilan_ac(client, ahmet, mulk_id).json()
    # İşçi (eager) bulanıklaştırmayı bitirdi; fotoğraf yayında.
    assert len(ilan["medya"]) == 1 and ilan["kapak_url"].startswith("http://depo.test/")
    assert client.post(f"/properties/{mulk_id}/media", headers=ahmet,
                       files={"dosya": ("x.txt", io.BytesIO(b"abc"), "text/plain")}).status_code == 415


# --- Teklif ---
def test_elif_hanim_teklif_akisi(client, mulk, giris):
    ahmet, mulk_id = mulk()
    ilan_id = ilan_ac(client, ahmet, mulk_id).json()["id"]
    elif_ = giris("5339998877", "Elif")

    assert client.post("/offers", headers=ahmet, json={"ilan_id": ilan_id, "tutar": 1}).status_code == 403
    t = client.post("/offers", headers=elif_, json={"ilan_id": ilan_id, "tutar": 2_800_000})
    assert t.status_code == 201
    teklif = t.json()
    assert teklif["alici_takma_ad"].startswith("Alıcı #") and teklif["iletisim"] is None

    # Herkes görür, kimlik görmez.
    liste = client.get(f"/listings/{ilan_id}/offers", headers=giris("5300000001")).json()
    assert len(liste) == 1 and "telefon" not in str(liste)

    # Alıcı kabul edemez; satıcı kabul edince iki taraf iletişim bilgisini görür.
    assert client.patch(f"/offers/{teklif['id']}", headers=elif_, json={"durum": "kabul"}).status_code == 409
    kabul = client.patch(f"/offers/{teklif['id']}", headers=ahmet, json={"durum": "kabul"}).json()
    assert kabul["iletisim"] == "+905339998877"
    assert client.get("/offers/mine", headers=elif_).json()[0]["iletisim"] == "+905321112233"
    assert client.patch(f"/offers/{teklif['id']}", headers=ahmet, json={"durum": "ret"}).status_code == 409


def test_yeni_teklif_eskisini_geri_ceker(client, mulk, giris):
    ahmet, mulk_id = mulk()
    ilan_id = ilan_ac(client, ahmet, mulk_id).json()["id"]
    elif_ = giris("5339998877")
    client.post("/offers", headers=elif_, json={"ilan_id": ilan_id, "tutar": 2_500_000})
    client.post("/offers", headers=elif_, json={"ilan_id": ilan_id, "tutar": 2_700_000})
    durumlar = sorted(t["durum"] for t in client.get(f"/listings/{ilan_id}/offers", headers=ahmet).json())
    assert durumlar == ["beklemede", "geri_cekildi"]


def test_teklif_suresi_dolar(client, mulk, giris):
    ahmet, mulk_id = mulk()
    ilan_id = ilan_ac(client, ahmet, mulk_id).json()["id"]
    elif_ = giris("5339998877")
    tid = client.post("/offers", headers=elif_, json={"ilan_id": ilan_id, "tutar": 2_500_000}).json()["id"]
    with engine.begin() as c:
        c.execute(text("UPDATE teklifler SET olusturma_tarihi = now() - interval '8 days'"))
    assert client.get("/offers/mine", headers=elif_).json()[0]["durum"] == "suresi_doldu"
    assert client.patch(f"/offers/{tid}", headers=ahmet, json={"durum": "kabul"}).status_code == 409


def test_gunluk_teklif_limiti(client, mulk, giris, monkeypatch):
    monkeypatch.setattr("app.api.offers.get_settings", lambda: type("S", (), {
        "gunluk_teklif_limiti": 2, "teklif_omru_gun": 7, "jwt_secret": "x"})())
    ahmet, mulk_id = mulk()
    ilan_id = ilan_ac(client, ahmet, mulk_id).json()["id"]
    elif_ = giris("5339998877")
    for _ in range(2):
        assert client.post("/offers", headers=elif_, json={"ilan_id": ilan_id, "tutar": 1000}).status_code == 201
    assert client.post("/offers", headers=elif_, json={"ilan_id": ilan_id, "tutar": 1000}).status_code == 429


# --- Not, bildirim ---
def test_notlar_gizli(client, mulk, giris):
    ahmet, mulk_id = mulk()
    ilan_id = ilan_ac(client, ahmet, mulk_id).json()["id"]
    elif_ = giris("5339998877")
    n = client.post("/notes", headers=elif_, json={"ilan_id": ilan_id, "metin": "balkon küçük, kombi yeni"}).json()
    assert client.get("/notes", headers=ahmet).json() == []
    assert client.patch(f"/notes/{n['id']}", headers=ahmet, json={"metin": "x"}).status_code == 404
    assert client.get("/notes", headers=elif_, params={"ilan_id": ilan_id}).json()[0]["metin"].startswith("balkon")
    assert client.delete(f"/notes/{n['id']}", headers=elif_).status_code == 204


def test_bildirim_esigi_incelemeye_alir(client, mulk, giris):
    ahmet, mulk_id = mulk()
    ilan_id = ilan_ac(client, ahmet, mulk_id).json()["id"]
    for i in range(3):
        b = giris(f"530000000{i}")
        assert client.post("/reports", headers=b, json={"ilan_id": ilan_id, "neden": "m2_yanlis"}).status_code == 201
    assert client.post("/reports", headers=b, json={"ilan_id": ilan_id, "neden": "diger"}).status_code == 404
    assert client.get(f"/listings/{ilan_id}").status_code == 404  # incelemede, herkese kapalı
    assert client.get(f"/listings/{ilan_id}", headers=ahmet).json()["durum"] == "incelemede"

    yonetici = giris("5309999999", rol="yonetici")
    assert len(client.get("/admin/reports", headers=yonetici).json()) == 3
    assert client.get("/admin/reports", headers=ahmet).status_code == 403
    client.post(f"/admin/listings/{ilan_id}/decision", headers=yonetici, json={"durum": "aktif"}).raise_for_status()
    assert client.get(f"/listings/{ilan_id}").status_code == 200


# --- Değerleme ---
def test_degerleme_emsal(client, mulk, giris):
    ahmet = giris()
    hedef = None
    for i, (m2, fiyat) in enumerate([(90, 2_700_000), (100, 3_000_000), (80, 2_400_000), (110, 3_300_000)]):
        _, mid = mulk(ahmet, enlem=41.18 + i * 0.001, boylam=28.74)
        ilan = ilan_ac(client, ahmet, mid, beyan=m2, fiyat=fiyat).json()
        hedef = hedef or ilan["id"]
    d = client.get(f"/valuation/{hedef}").json()
    assert d["yontem"] == "emsal" and d["emsal_sayisi"] == 3
    assert d["alt"] < d["tahmin"] < d["ust"]
    assert abs(d["tahmin"] - 90 * 30_000) < 1  # emsallerin hepsi 30.000 TL/m²
    assert "resmi değerleme değildir" in d["uyari"]


def test_degerleme_emsal_yok(client, mulk):
    ahmet, mulk_id = mulk()
    ilan_id = ilan_ac(client, ahmet, mulk_id).json()["id"]
    assert client.get(f"/valuation/{ilan_id}").status_code == 409


# --- Öneri ve KVKK ---
def test_olaylar_riza_olmadan_kaydedilmez(client, mulk, giris):
    ahmet, mulk_id = mulk()
    ilan_id = ilan_ac(client, ahmet, mulk_id).json()["id"]
    elif_ = giris("5339998877")
    olay = {"olaylar": [{"ilan_id": ilan_id, "olay_turu": "galeri_durma", "etiket": "mutfak", "sure_sn": 12}]}
    assert client.post("/events", headers=elif_, json=olay).json()["kaydedilen"] == 0
    client.patch("/me", headers=elif_, json={"oneri_rizasi": True}).raise_for_status()
    assert client.post("/events", headers=elif_, json=olay).json()["kaydedilen"] == 1
    client.patch("/me", headers=elif_, json={"oneri_rizasi": False})
    assert client.get("/me/export", headers=elif_).json()["etkilesimler"] == []


def test_oneriler_ilgiye_gore(client, mulk, giris):
    ahmet = giris()
    ilanlar = []
    for i, enlem in enumerate([41.18, 41.181, 41.182, 39.9]):
        _, mid = mulk(ahmet, enlem=enlem, boylam=28.74 if enlem > 40 else 32.85)
        ilanlar.append(ilan_ac(client, ahmet, mid, fiyat=3_000_000 + i).json()["id"])
    elif_ = giris("5339998877")
    assert len(client.get("/recommendations", headers=elif_).json()) == 4  # soğuk başlangıç
    client.patch("/me", headers=elif_, json={"oneri_rizasi": True})
    client.post("/events", headers=elif_, json={"olaylar": [
        {"ilan_id": ilanlar[0], "olay_turu": "ilan_acma", "sure_sn": 90}]})
    oneri = [o["id"] for o in client.get("/recommendations", headers=elif_).json()]
    assert ilanlar[0] not in oneri and oneri[-1] == ilanlar[3]  # uzak ilan en sonda


def test_hesap_silme(client, mulk, giris, temiz):
    ahmet, mulk_id = mulk()
    client.post(f"/properties/{mulk_id}/media", headers=ahmet,
                files={"dosya": ("m.jpg", io.BytesIO(_jpeg()), "image/jpeg")}).raise_for_status()
    ilan_id = ilan_ac(client, ahmet, mulk_id).json()["id"]
    assert temiz.dosyalar
    assert client.delete("/me", headers=ahmet).status_code == 204
    assert not temiz.dosyalar
    assert client.get(f"/listings/{ilan_id}").status_code == 404
    assert client.get("/me", headers=ahmet).status_code == 401


# --- Belge ---
def test_belge_yukleme_ve_onay(client, mulk, giris):
    ahmet, mulk_id = mulk()
    kose_olc(client, ahmet, mulk_id)  # 90 m²
    ilan_id = ilan_ac(client, ahmet, mulk_id).json()["id"]
    pdf = io.BytesIO(b"%PDF-1.4 test")
    b = client.post("/documents", headers=ahmet, data={"mulk_id": mulk_id, "tur": "tapu", "barkod": "ABC123"},
                    files={"dosya": ("t.pdf", pdf, "application/pdf")})
    assert b.status_code == 201 and b.json()["dogrulandi_mi"] is False
    sahte = client.post("/documents", headers=ahmet, data={"mulk_id": mulk_id, "tur": "tapu"},
                        files={"dosya": ("t.pdf", io.BytesIO(b"degil"), "application/pdf")})
    assert sahte.status_code == 415

    yonetici = giris("5309999999", rol="yonetici")
    client.post(f"/admin/documents/{b.json()['id']}", headers=yonetici,
                json={"durum": "onaylandi", "belge_brut_m2": 180}).raise_for_status()
    detay = client.get(f"/listings/{ilan_id}").json()
    assert detay["belge_dogrulandi"] and detay["brut_dogrulanmadi"]  # 180/90 = 2.0 aralık dışı


def test_saglik(client):
    assert client.get("/health").json() == {"durum": "ok"}


def test_ayni_oturumdaki_odalar_kroki_icin_birlikte_doner(client, mulk):
    """Tek AR oturumunda ölçülen odalar ortak koordinatta ve aynı oturum kimliğiyle saklanır."""
    ahmet, mulk_id = mulk()
    oturum = "3f2b8c1e-0d4a-4b7e-9c11-2a6f5e8d9b00"
    for oda, koseler in [("salon", [[0, 0], [5, 0], [5, 4], [0, 4]]), ("mutfak", [[5, 0], [8, 0], [8, 3], [5, 3]])]:
        client.post("/measurements/corners", headers=ahmet,
                    json={"mulk_id": mulk_id, "oda_tipi": oda, "koseler": koseler, "oturum": oturum}).raise_for_status()
    olcumler = client.get("/measurements", headers=ahmet, params={"mulk_id": mulk_id}).json()
    assert [(o["oda_tipi"], o["oturum"]) for o in olcumler] == [("salon", oturum), ("mutfak", oturum)]
    assert olcumler[1]["poligon"][0] == [5, 0]  # koordinatlar olduğu gibi saklanır (kroki hizası)
    kotu = client.post("/measurements/corners", headers=ahmet, json={
        "mulk_id": mulk_id, "oda_tipi": "banyo", "koseler": [[0, 0], [2, 0], [2, 2]], "oturum": "x'; drop"})
    assert kotu.status_code == 422
