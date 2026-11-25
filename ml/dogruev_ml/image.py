"""Görüntü kalitesi (FR-02) ve gizlilik için yüz bulanıklaştırma (NFR-03)."""

from __future__ import annotations

import cv2
import numpy as np


def coz(veri: bytes) -> np.ndarray:
    dizi = np.frombuffer(veri, dtype=np.uint8)
    img = cv2.imdecode(dizi, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Görüntü okunamadı.")
    return img


def jpeg(img: np.ndarray, kalite: int = 88) -> bytes:
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, kalite])
    if not ok:
        raise ValueError("Görüntü kodlanamadı.")
    return buf.tobytes()


def kalite_skoru(img: np.ndarray) -> tuple[float, list[str]]:
    """0-1 arası kalite skoru ve kullanıcıya gösterilecek uyarılar.

    Parlaklık, kontrast ve netlik (Laplace varyansı) birleştirilir. Model gerektirmez; CURL ile
    iyileştirme (Küp vd., 2025) eğitildiğinde bu skor iyileştirme kararında da kullanılır.
    """
    gri = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    olcek = 720 / max(gri.shape)
    if olcek < 1:
        gri = cv2.resize(gri, None, fx=olcek, fy=olcek, interpolation=cv2.INTER_AREA)
    parlaklik = float(gri.mean()) / 255
    kontrast = float(gri.std()) / 128
    netlik = float(cv2.Laplacian(gri, cv2.CV_64F).var())

    uyarilar = []
    if parlaklik < 0.25:
        uyarilar.append("Fotoğraf çok karanlık; ışıkları açıp tekrar çekin.")
    elif parlaklik > 0.85:
        uyarilar.append("Fotoğraf çok parlak; pencereye doğrudan çekmeyin.")
    if netlik < 60:
        uyarilar.append("Fotoğraf bulanık; telefonu sabit tutun.")
    if kontrast < 0.15:
        uyarilar.append("Fotoğraf soluk görünüyor.")

    p = 1 - min(1.0, abs(parlaklik - 0.5) / 0.4)
    k = min(1.0, kontrast / 0.4)
    n = min(1.0, netlik / 300)
    return round(0.3 * p + 0.2 * k + 0.5 * n, 3), uyarilar


_yuz = None


def yuzleri_bulaniklastir(img: np.ndarray) -> tuple[np.ndarray, int]:
    """Yüzleri (aile fotoğrafları dahil) bulanıklaştırır. Döndürür: (görüntü, bulunan yüz sayısı)."""
    global _yuz
    if _yuz is None:
        _yuz = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    gri = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    kutular = _yuz.detectMultiScale(gri, scaleFactor=1.1, minNeighbors=5, minSize=(24, 24))
    cikti = img.copy()
    for x, y, w, h in kutular:
        pay = int(0.2 * max(w, h))
        x0, y0 = max(0, x - pay), max(0, y - pay)
        x1, y1 = min(img.shape[1], x + w + pay), min(img.shape[0], y + h + pay)
        bolge = cikti[y0:y1, x0:x1]
        k = max(15, (max(w, h) // 2) | 1)
        cikti[y0:y1, x0:x1] = cv2.GaussianBlur(bolge, (k, k), 0)
    return cikti, len(kutular)
