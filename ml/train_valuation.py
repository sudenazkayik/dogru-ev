"""Değerleme modelini eğitir (Teknik doküman 9, hedef H4: MAPE ≤ %15).

Girdi CSV sütunları: fiyat, net_m2, oda_sayisi (ör. "3+1"), kat_no, bina_yasi, enlem, boylam,
tip (satilik/kiralik), bodrum_riski (boş olabilir), ic_durum (boş olabilir).

    python ml/train_valuation.py veri/ilanlar.csv ml/models/degerleme.txt
    # sonra API ortamında: DEGERLEME_MODEL_YOLU=/srv/ml/models/degerleme.txt

Not: Satılık ve kiralık ilanlar farklı ölçekte olduğundan en iyisi ayrı ayrı eğitmektir.
"""

import csv
import math
import sys

import numpy as np

from dogruev_ml.valuation import OZELLIKLER, egit, oda_sayisi_coz


def _sayi(v: str) -> float:
    return float(v) if v not in ("", None) else math.nan


def oku(yol: str):
    X, y, net = [], [], []
    with open(yol, newline="", encoding="utf-8") as f:
        for satir in csv.DictReader(f):
            ozellik = {
                "net_m2": _sayi(satir["net_m2"]),
                "oda_sayisi": oda_sayisi_coz(satir.get("oda_sayisi")),
                "kat_no": _sayi(satir.get("kat_no", "")),
                "bina_yasi": _sayi(satir.get("bina_yasi", "")),
                "enlem": _sayi(satir["enlem"]),
                "boylam": _sayi(satir["boylam"]),
                "kiralik": 1.0 if satir.get("tip") == "kiralik" else 0.0,
                "bodrum_riski": _sayi(satir.get("bodrum_riski", "")),
                "ic_durum": _sayi(satir.get("ic_durum", "")),
            }
            fiyat = _sayi(satir["fiyat"])
            if not (fiyat > 0 and ozellik["net_m2"] > 0):
                continue
            X.append([ozellik[k] for k in OZELLIKLER])
            y.append(fiyat)
            net.append(ozellik["net_m2"])
    return np.array(X), np.array(y), np.array(net)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    X, y, net = oku(sys.argv[1])
    if len(X) < 200:
        sys.exit(f"Yalnızca {len(X)} geçerli satır var; güvenilir bir model için en az birkaç yüz ilan gerekir.")
    sonuc = egit(X, y, net, sys.argv[2])
    print(f"Eğitim: {sonuc['egitim']}  Test: {sonuc['test']}  Test MAPE: %{sonuc['mape'] * 100:.1f}")
    if sonuc["mape"] > 0.15:
        print("UYARI: H4 hedefi (MAPE ≤ %15) karşılanmadı; modeli devreye almayın.")
