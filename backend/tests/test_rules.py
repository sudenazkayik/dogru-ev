"""Saf fonksiyonların birim testleri (Teknik doküman 14: birim testi)."""

import math

import numpy as np
import pytest
from dogruev_ml.layout import OlcumHatasi, kose_olcumu, panorama_olcumu, poligon_alani
from fastapi import HTTPException

from app.rules import brut_net_tutarli, m2_kontrol, teklif_gecisi_gecerli
from app.security import telefon_normalize


def test_m2_kontrol_dokumandaki_ornek():
    # Teknik doküman: m2_kontrol(55, 50) hata vermeli, m2_kontrol(50, 50) vermemeli
    with pytest.raises(HTTPException) as e:
        m2_kontrol(55, 50)
    assert e.value.status_code == 422
    m2_kontrol(50, 50)


def test_m2_kontrol_tolerans_siniri():
    m2_kontrol(51.5, 50)  # %3 içinde
    with pytest.raises(HTTPException):
        m2_kontrol(51.6, 50)


def test_m2_kontrol_olcum_yoksa_serbest():
    m2_kontrol(120, None)


def test_brut_net():
    assert brut_net_tutarli(110, 92) is True
    assert brut_net_tutarli(180, 92) is False
    assert brut_net_tutarli(None, 92) is None


def test_teklif_gecisleri():
    assert teklif_gecisi_gecerli("satici", "beklemede", "kabul")
    assert not teklif_gecisi_gecerli("satici", "ret", "kabul")
    assert not teklif_gecisi_gecerli("alici", "beklemede", "kabul")
    assert teklif_gecisi_gecerli("alici", "goruldu", "geri_cekildi")


@pytest.mark.parametrize("ham", ["05321112233", "+90 532 111 22 33", "5321112233", "90-532-111-2233"])
def test_telefon_normalize(ham):
    assert telefon_normalize(ham) == "+905321112233"


@pytest.mark.parametrize("ham", ["123", "02121112233", "53211122334"])
def test_telefon_gecersiz(ham):
    with pytest.raises(ValueError):
        telefon_normalize(ham)


def test_poligon_alani_l_sekli():
    l_sekli = [[0, 0], [6, 0], [6, 3], [3, 3], [3, 5], [0, 5]]
    assert poligon_alani(l_sekli) == pytest.approx(6 * 3 + 3 * 2)


def test_kose_olcumu_kesisen_kenarlar():
    with pytest.raises(OlcumHatasi):
        kose_olcumu([[0, 0], [4, 4], [4, 0], [0, 4]])  # köşeler çapraz sırayla


def test_panorama_dikdortgen_oda():
    """Kamera 4x5 m odanın ortasında 1,5 m yükseklikte; zemin sınırı analitik hesaplanır."""
    w, h = 1024, 1.5
    boylam = (np.arange(w) + 0.5) / w * 2 * math.pi - math.pi
    yari_x, yari_y = 2.0, 2.5
    uzaklik = np.minimum(yari_x / np.maximum(np.abs(np.sin(boylam)), 1e-9),
                         yari_y / np.maximum(np.abs(np.cos(boylam)), 1e-9))
    enlem = np.arctan(h / uzaklik)
    alan, guven, poligon = panorama_olcumu(enlem, h)
    assert alan == pytest.approx(20.0, rel=0.01)
    assert 0 < guven <= 1
    assert len(poligon) >= 16


def test_panorama_kamera_yuksekligi_olcegi():
    """Aynı panorama, kamera yüksekliği iki katına çıkınca alan dört katına çıkar (ölçek = h)."""
    enlem = np.full(512, 0.6)
    a1, _, _ = panorama_olcumu(enlem, 0.8)
    a2, _, _ = panorama_olcumu(enlem, 1.6)
    assert a2 == pytest.approx(4 * a1, rel=2e-3)  # alanlar 2 basamağa yuvarlanır
