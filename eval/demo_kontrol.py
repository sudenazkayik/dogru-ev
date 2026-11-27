"""Uçtan uca demo: OTP giriş, mülk (kat -1), 6 oda AR ölçümü, 70 m² beyanın reddi, 67 m² ilan, ilan kontrolü.

Geliştirme ortamında, çalışan API'ye karşı (SMS kodu API logundan okunur). dogruev/ içinden:
    python3 eval/demo_kontrol.py > ../Gorseller/ornek_dogrulama_raporu.json
"""

import json
import re
import subprocess
import time
import urllib.error
import urllib.request

API = "http://localhost:8080"
ODALAR = [("salon", 6, 5), ("yatak", 4, 3.5), ("yatak", 3.5, 3), ("mutfak", 3, 3), ("banyo", 2, 2), ("balkon", 3, 1.5)]


def istek(yol: str, veri: dict | None = None, jeton: str | None = None, yontem: str | None = None):
    r = urllib.request.Request(API + yol, data=json.dumps(veri).encode() if veri is not None else None,
                               method=yontem or ("POST" if veri is not None else "GET"))
    r.add_header("Content-Type", "application/json")
    if jeton:
        r.add_header("Authorization", f"Bearer {jeton}")
    with urllib.request.urlopen(r) as y:
        govde = y.read()
        return json.loads(govde) if govde else None


def giris(tel: str) -> str:
    istek("/auth/otp", {"telefon": tel})
    time.sleep(1)
    log = subprocess.run(["docker", "compose", "logs", "--since", "2m", "api"], capture_output=True, text=True).stdout
    kod = re.findall(r"\+90" + tel + r": .*?(\d{6})", log)[-1]
    return istek("/auth/verify", {"telefon": tel, "kod": kod, "ad_soyad": "Demo Satıcı", "kvkk_onay": True})["access_token"]


def main() -> None:
    j = giris(f"532{int(time.time()) % 10_000_000:07d}")  # her çalıştırmada yeni test numarası
    m = istek("/properties", {"adres": "Keşan, Edirne", "enlem": 40.856, "boylam": 26.633, "bina_yasi": 8,
                              "kat_no": -1, "oda_sayisi": "3+1"}, j)["id"]
    for oda, en, boy in ODALAR:
        istek("/measurements/corners",
              {"mulk_id": m, "oda_tipi": oda, "koseler": [[0, 0], [en, 0], [en, boy], [0, boy]]}, j)
    ilan_g = {"mulk_id": m, "tip": "satilik", "baslik": "Ters dubleks 4+1 geniş daire", "fiyat": 3500000,
              "beyan_net_m2": 70}
    red = None
    try:
        istek("/listings", ilan_g, j)
    except urllib.error.HTTPError as e:
        red = {"durum": e.code, "yanit": json.loads(e.read())}
    ilan_g["beyan_net_m2"] = 67
    ilan = istek("/listings", ilan_g, j)
    istek(f"/listings/{ilan['id']}", {"aciklama": "Net 110 m², brüt 125 m² ferah 4+1 ters dubleks. Balkon dahil."},
          j, "PATCH")
    rapor = istek(f"/listings/{ilan['id']}/check", {}, j)
    ozet = {k: ilan.get(k) for k in ("id", "beyan_net_m2", "olculen_net_m2", "m2_onayli")}
    print(json.dumps({"beyan_70_m2_reddi": red, "ilan": ozet, "kontrol": rapor}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
