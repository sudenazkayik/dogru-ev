"""Oda düzeni → net m².

İki ölçüm yolu vardır:

1. AR köşe modu: Telefon ARCore/ARKit ile zemini algılar, kullanıcı oda köşelerine dokunur.
   Köşeler zaten metre cinsindendir; alan doğrudan poligon alanıdır. Model gerektirmez.

2. Panorama modu (Teknik doküman 8.3): LGT-Net / HorizonNet panoramadaki her sütun için zemin-duvar
   sınırının enlemini tahmin eder. Kamera yüksekliği h biliniyorsa o yöndeki duvar uzaklığı
   d = h / tan(enlem) olur. Tüm yönler birleşince metre cinsinden oda poligonu çıkar.
   Bu dosyadaki geometri modelden bağımsızdır; model ağırlıkları `LayoutModel` ile yüklenir.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

MIN_ODA_M2 = 1.0
MAX_ODA_M2 = 400.0


class OlcumHatasi(ValueError):
    pass


def poligon_alani(noktalar: Sequence[Sequence[float]]) -> float:
    """Shoelace formülü; noktalar [[x, y], ...] metre cinsinden. Yön fark etmez."""
    p = np.asarray(noktalar, dtype=float)
    if p.ndim != 2 or p.shape[1] != 2 or len(p) < 3:
        raise OlcumHatasi("Poligon için en az 3 köşe gerekir.")
    x, y = p[:, 0], p[:, 1]
    return float(abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))) / 2)


def _kesisir(a, b, c, d) -> bool:
    def yon(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    d1, d2, d3, d4 = yon(c, d, a), yon(c, d, b), yon(a, b, c), yon(a, b, d)
    return (d1 * d2 < 0) and (d3 * d4 < 0)


def basit_poligon_mu(noktalar: Sequence[Sequence[float]]) -> bool:
    """Kenarlar birbirini kesiyor mu? (Kullanıcı köşelere yanlış sırayla dokunduysa kesişir.)"""
    n = len(noktalar)
    kenarlar = [(noktalar[i], noktalar[(i + 1) % n]) for i in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            if abs(i - j) in (1, n - 1):
                continue
            if _kesisir(*kenarlar[i], *kenarlar[j]):
                return False
    return True


def kose_olcumu(koseler: Sequence[Sequence[float]]) -> tuple[float, float]:
    """AR köşe modu. Döndürür: (net_m2, guven_skoru)."""
    if len(koseler) < 3:
        raise OlcumHatasi("En az 3 köşe işaretleyin.")
    if len(koseler) > 32:
        raise OlcumHatasi("En fazla 32 köşe işaretlenebilir.")
    if not basit_poligon_mu(koseler):
        raise OlcumHatasi("Köşeler sırayla işaretlenmemiş; kenarlar kesişiyor. Odanın çevresinde sırayla dokunun.")
    alan = poligon_alani(koseler)
    if not MIN_ODA_M2 <= alan <= MAX_ODA_M2:
        raise OlcumHatasi(f"Ölçülen alan ({alan:.1f} m²) gerçekçi değil. Ölçümü tekrarlayın.")
    # AR'nin kendi hatası tipik olarak birkaç cm'dir; çok küçük odalarda bağıl hata büyür.
    guven = 0.95 if alan >= 4 else 0.85
    return round(alan, 2), guven


def sinirdan_poligon(zemin_enlem: np.ndarray, kamera_yuksekligi: float) -> np.ndarray:
    """Eşdikdörtgen (equirectangular) panoramada her sütun için zemin sınırı enleminden poligon.

    zemin_enlem: (W,) radyan; ufkun altı pozitif (HorizonNet `y_bon[1]` gösterimi).
    Döndürür: (W, 2) metre cinsinden [x, y] noktaları; kamera orijinde.
    """
    if kamera_yuksekligi <= 0.3 or kamera_yuksekligi > 2.5:
        raise OlcumHatasi("Kamera yüksekliği 0,3–2,5 m aralığında olmalı.")
    enlem = np.asarray(zemin_enlem, dtype=float)
    w = enlem.shape[0]
    # Ufka çok yakın sınır sonsuz uzaklık demektir; 0,02 rad ≈ 1,1° altını geçersiz say.
    gecerli = enlem > 0.02
    if gecerli.mean() < 0.9:
        raise OlcumHatasi("Zemin-duvar sınırı panoramanın büyük kısmında görünmüyor.")
    enlem = np.where(gecerli, enlem, np.nan)
    enlem = _nan_doldur(enlem)
    boylam = (np.arange(w) + 0.5) / w * 2 * math.pi - math.pi
    uzaklik = kamera_yuksekligi / np.tan(enlem)
    return np.stack([uzaklik * np.sin(boylam), uzaklik * np.cos(boylam)], axis=1)


def _nan_doldur(dizi: np.ndarray) -> np.ndarray:
    idx = np.arange(len(dizi))
    iyi = ~np.isnan(dizi)
    return np.interp(idx, idx[iyi], dizi[iyi], period=len(dizi))


def panorama_olcumu(zemin_enlem: np.ndarray, kamera_yuksekligi: float) -> tuple[float, float, list[list[float]]]:
    """Döndürür: (net_m2, guven_skoru, sadeleştirilmiş poligon)."""
    poligon = sinirdan_poligon(zemin_enlem, kamera_yuksekligi)
    alan = poligon_alani(poligon)
    if not MIN_ODA_M2 <= alan <= MAX_ODA_M2:
        raise OlcumHatasi(f"Ölçülen alan ({alan:.1f} m²) gerçekçi değil. Çekimi tekrarlayın.")
    # Güven: sınırın ne kadar pürüzsüz olduğu. Eşya yüzünden zıplayan sınır güveni düşürür.
    farklar = np.abs(np.diff(np.asarray(zemin_enlem, dtype=float)))
    puruz = float(np.percentile(farklar, 95))
    guven = float(np.clip(1.0 - puruz * 10, 0.3, 0.97))
    sade = poligon[:: max(1, len(poligon) // 64)]
    return round(alan, 2), round(guven, 3), np.round(sade, 3).tolist()


@dataclass
class LayoutModel:
    """ONNX'e aktarılmış LGT-Net / HorizonNet modeli.

    Girdi: (1, 3, 512, 1024) float32, 0-1 aralığında RGB panorama.
    Çıktı: `y_bon` (1, 2, 1024) radyan — [tavan sınırı, zemin sınırı].
    Eğitimden sonra `ml/export_onnx.py` ile üretilir (model ağırlıkları repoda tutulmaz).
    """

    yol: str
    surum: str = "horizonnet-onnx"

    def __post_init__(self) -> None:
        import onnxruntime as ort  # yalnızca model varsa gerekir

        self._oturum = ort.InferenceSession(self.yol, providers=["CPUExecutionProvider"])
        self._girdi = self._oturum.get_inputs()[0].name

    def zemin_siniri(self, rgb: np.ndarray) -> np.ndarray:
        import cv2

        img = cv2.resize(rgb, (1024, 512), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
        x = np.transpose(img, (2, 0, 1))[None]
        y_bon = self._oturum.run(None, {self._girdi: x})[0]
        return np.asarray(y_bon[0, 1], dtype=float)
