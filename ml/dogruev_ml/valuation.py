"""Değerleme modeli: LightGBM + SHAP katkıları (Teknik doküman 9).

LightGBM'in `pred_contrib=True` çıktısı TreeSHAP değerleridir; ayrı `shap` paketi gerekmez.
Her satırın son sütunu taban değeri (bölge ortalaması), diğerleri özellik katkılarıdır.
Hedef log(fiyat/m²) olarak eğitilir; böylece katkılar yüzde etkisine dönüştürülebilir.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

OZELLIKLER = [
    "net_m2",
    "oda_sayisi",
    "kat_no",
    "bina_yasi",
    "enlem",
    "boylam",
    "kiralik",
    "bodrum_riski",
    "ic_durum",
]

OZELLIK_ADLARI = {
    "net_m2": "Net alan",
    "oda_sayisi": "Oda sayısı",
    "kat_no": "Kat",
    "bina_yasi": "Bina yaşı",
    "enlem": "Konum",
    "boylam": "Konum",
    "kiralik": "İlan türü",
    "bodrum_riski": "Bodrum riski",
    "ic_durum": "İç durum",
}


def oda_sayisi_coz(metin: str | None) -> float:
    """'3+1' → 4, '2+0' → 2, 'stüdyo' → 1."""
    if not metin:
        return math.nan
    try:
        return float(sum(float(p) for p in metin.replace(",", ".").split("+")))
    except ValueError:
        return 1.0 if "st" in metin.lower() else math.nan


def vektor(ozellik: dict) -> np.ndarray:
    return np.array([[float(ozellik.get(k)) if ozellik.get(k) is not None else math.nan for k in OZELLIKLER]])


@dataclass
class Tahmin:
    m2_fiyat: float
    alt: float
    ust: float
    taban: float
    katkilar: dict[str, float]  # TL cinsinden, toplam fiyata katkı


def egit(X: np.ndarray, y_fiyat: np.ndarray, net_m2: np.ndarray, kayit_yolu: str) -> dict:
    """Eğitir, ev bazında ayrılmış test kümesinde MAPE döndürür (H4 hedefi: ≤ %15)."""
    import lightgbm as lgb

    hedef = np.log(y_fiyat / net_m2)
    rng = np.random.default_rng(42)
    idx = rng.permutation(len(X))
    n_test = max(1, int(0.15 * len(X)))
    test, egitim = idx[:n_test], idx[n_test:]
    model = lgb.LGBMRegressor(
        n_estimators=600, learning_rate=0.03, num_leaves=31, min_child_samples=10, subsample=0.8,
        subsample_freq=1, colsample_bytree=0.8, verbose=-1,
    )
    model.fit(X[egitim], hedef[egitim])
    tahmin = np.exp(model.predict(X[test])) * net_m2[test]
    mape = float(np.mean(np.abs(tahmin - y_fiyat[test]) / y_fiyat[test]))
    model.booster_.save_model(kayit_yolu)
    return {"mape": mape, "egitim": len(egitim), "test": len(test)}


class DegerlemeModeli:
    def __init__(self, yol: str, aralik: float = 0.12) -> None:
        import lightgbm as lgb

        self.booster = lgb.Booster(model_file=yol)
        self.aralik = aralik  # test MAPE'sine göre ayarlanmalı

    def tahmin(self, ozellik: dict) -> Tahmin:
        x = vektor(ozellik)
        katki = self.booster.predict(x, pred_contrib=True)[0]
        log_m2 = float(katki.sum())
        m2_fiyat = math.exp(log_m2)
        taban_m2 = math.exp(float(katki[-1]))
        net = float(ozellik["net_m2"])
        # log uzayındaki katkıları TL'ye orantılı dağıt.
        toplam_fark = (m2_fiyat - taban_m2) * net
        log_fark = log_m2 - float(katki[-1])
        katkilar: dict[str, float] = {}
        for ad, deger in zip(OZELLIKLER, katki[:-1]):
            tl = toplam_fark * (float(deger) / log_fark) if abs(log_fark) > 1e-9 else 0.0
            etiket = OZELLIK_ADLARI[ad]
            katkilar[etiket] = katkilar.get(etiket, 0.0) + tl
        fiyat = m2_fiyat * net
        return Tahmin(
            m2_fiyat=m2_fiyat,
            alt=fiyat * (1 - self.aralik),
            ust=fiyat * (1 + self.aralik),
            taban=taban_m2 * net,
            katkilar=katkilar,
        )
