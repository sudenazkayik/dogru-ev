"""Saha testi analizi: lazermetre (referans) ile DoğruEv ölçümünün uyumu.

Girdi CSV (bkz. saha_sablonu.csv): konut_id, oda_id, olcen, yontem, lazer_m2, olculen_m2
    yontem: ar_kose | panorama | elle

    python eval/olcum_analizi.py saha.csv

Çıktı: oda düzeyinde MAE ve MAPE, konut düzeyinde toplam alan hatası, Bland-Altman uyum sınırları
(yan = ortalama fark, sınırlar = yan ± 1,96·SS) ve bu sınırlara göre önerilen M2_TOLERANS.
"""

import csv
import sys
from collections import defaultdict

import numpy as np


def bland_altman(referans: np.ndarray, olculen: np.ndarray) -> dict:
    """Göreli fark (%) üzerinden; alan büyüdükçe mutlak hata da büyüdüğü için yüzde kullanılır."""
    fark = (olculen - referans) / referans * 100
    yan, ss = float(fark.mean()), float(fark.std(ddof=1))
    return {"yan": yan, "alt": yan - 1.96 * ss, "ust": yan + 1.96 * ss, "fark": fark,
            "ortalama": (olculen + referans) / 2}


def ozet(satirlar: list[dict]) -> dict:
    ref = np.array([float(s["lazer_m2"]) for s in satirlar])
    olc = np.array([float(s["olculen_m2"]) for s in satirlar])
    konut = defaultdict(lambda: [0.0, 0.0])
    for s in satirlar:
        konut[s["konut_id"]][0] += float(s["lazer_m2"])
        konut[s["konut_id"]][1] += float(s["olculen_m2"])
    k_ref, k_olc = np.array(list(konut.values())).T
    ba = bland_altman(ref, olc)
    ba_konut = bland_altman(k_ref, k_olc)
    return {
        "oda_sayisi": len(ref),
        "konut_sayisi": len(konut),
        "oda_mae_m2": float(np.abs(olc - ref).mean()),
        "oda_mape": float((np.abs(olc - ref) / ref).mean() * 100),
        "konut_mape": float((np.abs(k_olc - k_ref) / k_ref).mean() * 100),
        "ba": ba,
        "ba_konut": ba_konut,
        # Kural konutun toplam net alanına uygulanır; dürüst ilan sahibi, ölçüm gerçeğin altında kaldığında
        # reddedilmesin diye tolerans konut düzeyindeki alt uyum sınırının mutlak değeridir.
        "onerilen_tolerans": max(0.0, -ba_konut["alt"]) / 100,
    }


def oku(yol: str) -> list[dict]:
    with open(yol, encoding="utf-8") as f:
        return [s for s in csv.DictReader(f) if s["yontem"] != "elle"]


if __name__ == "__main__":
    o = ozet(oku(sys.argv[1]))
    print(f"{o['konut_sayisi']} konut, {o['oda_sayisi']} oda")
    print(f"Oda MAE {o['oda_mae_m2']:.2f} m², oda MAPE %{o['oda_mape']:.2f}, konut MAPE %{o['konut_mape']:.2f}")
    for ad, ba in [("oda", o["ba"]), ("konut", o["ba_konut"])]:
        print(f"Bland-Altman ({ad}) yan %{ba['yan']:.2f}, uyum sınırları %{ba['alt']:.2f} .. %{ba['ust']:.2f}")
    print(f"Önerilen M2_TOLERANS={o['onerilen_tolerans']:.3f}")
