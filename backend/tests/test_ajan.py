"""İlan kontrol ajanı, mevzuat RAG'ı ve balkonun net alan dışında tutulması."""

import json

from app import ajan
from app.ajan import metin_iddialari
from app.rag import ara
from tests.conftest import ilan_ac, kose_olc


def test_rag_balkon_maddesini_bulur():
    sonuc = ara("balkon net alana dahil mi")
    net = [p for p in sonuc if p.baslik.startswith("Bağımsız bölüm net alanı")]
    assert net and "balkonlar" in net[0].metin
    assert ara("bodrum kat nedir")[0].baslik.startswith("Bodrum kat")


def test_metin_iddialari():
    i = metin_iddialari("Net 90 m², brüt 110 m2 ferah 3+1 daire, ters dubleks. 120 metrekare bahçe")
    assert i["m2"] == [(90.0, "net"), (110.0, "brut"), (120.0, None)]
    assert i["oda"] == ["3+1"]
    assert "ters dubleks" in i["kat"]


def test_balkon_net_alana_katilmaz(client, mulk):
    ahmet, mulk_id = mulk()
    kose_olc(client, ahmet, mulk_id, 10, 9)  # salon 90
    kose_olc(client, ahmet, mulk_id, 2, 5, "balkon")  # 10 m², net alana girmez
    assert ilan_ac(client, ahmet, mulk_id, beyan=100).status_code == 422
    ilan = ilan_ac(client, ahmet, mulk_id, beyan=92).json()
    assert ilan["olculen_net_m2"] == 90 and ilan["m2_onayli"]


def test_kontrol_metin_ile_olcum_celiskisi(client, mulk, giris):
    ahmet, mulk_id = mulk(oda="3+1")
    kose_olc(client, ahmet, mulk_id, 10, 9)  # 90
    kose_olc(client, ahmet, mulk_id, 2, 5, "balkon")
    ilan_id = ilan_ac(client, ahmet, mulk_id, beyan=90).json()["id"]
    client.patch(f"/listings/{ilan_id}", headers=ahmet,
                 json={"aciklama": "Net 130 m² geniş 4+1 daire, brüt 115 m²."}).raise_for_status()

    y = client.post(f"/listings/{ilan_id}/check", headers=ahmet)
    assert y.status_code == 200
    sonuc = y.json()
    kodlar = {b["kod"]: b for b in sonuc["bulgular"]}
    assert sonuc["yontem"] == "kural"
    assert kodlar["metin_m2_asiyor"]["ciddiyet"] == "yuksek"
    assert "Bağımsız bölüm net alanı" in kodlar["metin_m2_asiyor"]["kaynaklar"][0]["baslik"]
    assert "oda_sayisi_celiski" in kodlar and "net_disi_alan" in kodlar
    assert "metin_brut_tutarsiz" not in kodlar  # 115/90 = 1.28, aralıkta

    assert client.post(f"/listings/{ilan_id}/check", headers=giris("5320000009")).status_code == 404


def _llm_ile(monkeypatch, sohbet):
    monkeypatch.setenv("LLM_SAGLAYICI", "openai_uyumlu")
    ajan.get_settings.cache_clear()
    monkeypatch.setattr(ajan, "_sohbet", sohbet)


def test_kontrol_llm_dongusu(client, mulk, monkeypatch):
    """Model önce mevzuat_ara aracını çağırır, sonra JSON yanıt verir; bulgular koddan gelir."""
    ahmet, mulk_id = mulk()
    kose_olc(client, ahmet, mulk_id, 10, 9)
    ilan_id = ilan_ac(client, ahmet, mulk_id, beyan=90).json()["id"]
    client.patch(f"/listings/{ilan_id}", headers=ahmet, json={"aciklama": "Net 150 m² daire"}).raise_for_status()

    gelen: list[list[dict]] = []
    yanitlar = [
        {"role": "assistant", "content": None, "tool_calls": [
            {"id": "c1", "type": "function", "function": {"name": "mevzuat_ara", "arguments": '{"sorgu": "net alan"}'}}]},
        {"role": "assistant", "content": json.dumps(
            {"aciklama": "Metindeki 150 m² ölçümü aşıyor (İmar Yön. md. 4).", "ek_bulgular": ["Başlık abartılı."]})},
    ]

    def sahte_sohbet(mesajlar, _araclar):
        gelen.append(list(mesajlar))
        return yanitlar[len(gelen) - 1]

    _llm_ile(monkeypatch, sahte_sohbet)
    try:
        sonuc = client.post(f"/listings/{ilan_id}/check", headers=ahmet).json()
    finally:
        monkeypatch.delenv("LLM_SAGLAYICI")
        ajan.get_settings.cache_clear()

    assert sonuc["yontem"] == "llm"
    assert sonuc["aciklama"].startswith("Metindeki 150")
    assert [b["kod"] for b in sonuc["bulgular"]] == ["metin_m2_asiyor", "llm_gozlem"]
    arac_yaniti = gelen[1][-1]
    assert arac_yaniti["role"] == "tool" and "net alan" in arac_yaniti["content"].lower()


def test_kontrol_llm_hatasinda_kurala_doner(client, mulk, monkeypatch):
    ahmet, mulk_id = mulk()
    ilan_id = ilan_ac(client, ahmet, mulk_id, beyan=90).json()["id"]

    def bozuk(*_):
        raise ValueError("bozuk yanıt")

    _llm_ile(monkeypatch, bozuk)
    try:
        sonuc = client.post(f"/listings/{ilan_id}/check", headers=ahmet).json()
    finally:
        monkeypatch.delenv("LLM_SAGLAYICI")
        ajan.get_settings.cache_clear()
    assert sonuc["yontem"] == "kural"
    assert [b["kod"] for b in sonuc["bulgular"]] == ["olcum_yok"]


def _llm_kontrol(client, ahmet, ilan_id, monkeypatch, yanit: dict) -> dict:
    _llm_ile(monkeypatch, lambda *_: {"role": "assistant", "content": json.dumps(yanit, ensure_ascii=False)})
    try:
        return client.post(f"/listings/{ilan_id}/check", headers=ahmet).json()
    finally:
        monkeypatch.delenv("LLM_SAGLAYICI")
        ajan.get_settings.cache_clear()


def test_kontrol_llm_dayanaksiz_sayi_kurala_duser(client, mulk, monkeypatch):
    """Model girdide olmayan bir sayı (uydurma oran) yazarsa yanıtı atılır."""
    ahmet, mulk_id = mulk()
    kose_olc(client, ahmet, mulk_id, 10, 9)
    ilan_id = ilan_ac(client, ahmet, mulk_id, beyan=90).json()["id"]
    client.patch(f"/listings/{ilan_id}", headers=ahmet, json={"aciklama": "Net 150 m² daire"}).raise_for_status()

    sonuc = _llm_kontrol(client, ahmet, ilan_id, monkeypatch,
                         {"aciklama": "Metindeki alan ölçümün %45 fazlası.", "ek_bulgular": []})
    assert sonuc["yontem"] == "kural"
    assert sonuc["aciklama"].startswith("Metinde net 150 m²")


def test_kontrol_llm_bulgu_yoksa_aciklamayi_kod_yazar(client, mulk, monkeypatch):
    """Dürüst ilanda modelin uydurduğu 'ihlal' açıklamaya girmez; ek bulgu yalnızca bilgi düzeyindedir."""
    ahmet, mulk_id = mulk()
    kose_olc(client, ahmet, mulk_id, 10, 9)
    ilan_id = ilan_ac(client, ahmet, mulk_id, beyan=90).json()["id"]
    client.patch(f"/listings/{ilan_id}", headers=ahmet, json={"aciklama": "Net 90 m² daire"}).raise_for_status()

    sonuc = _llm_kontrol(client, ahmet, ilan_id, monkeypatch,
                         {"aciklama": "Brüt alan yazılmamış, bu mevzuata aykırıdır.", "ek_bulgular": ["Başlık kısa."]})
    assert sonuc["yontem"] == "llm"
    assert sonuc["aciklama"] == "İlan metni ile ölçüm ve kayıtlar arasında çelişki bulunmadı."
    assert [(b["kod"], b["ciddiyet"]) for b in sonuc["bulgular"]] == [("llm_gozlem", "bilgi")]
