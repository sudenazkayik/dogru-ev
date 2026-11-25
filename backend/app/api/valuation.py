"""Açıklanabilir değerleme (FR-08, Teknik doküman 9).

Eğitilmiş LightGBM modeli varsa (DEGERLEME_MODEL_YOLU) model + SHAP katkıları kullanılır.
Yoksa platformdaki yakın emsal ilanların m² fiyatından açıklamalı bir tahmin üretilir.
Böylece ilk günden çalışan bir değerleme sunulur; yeterli veri birikince model devreye alınır.
"""

import statistics

from fastapi import APIRouter, HTTPException, status
from geoalchemy2 import Geography
from sqlalchemy import cast, func, select

from app.api.common import aktif_ilan, bodrum_riski, koordinat
from app.config import get_settings
from app.deps import DB
from app.models import Ilan, Mulk
from app.schemas import DegerlemeCikti, Katki

router = APIRouter(prefix="/valuation", tags=["Değerleme"])

YAS_ETKISI_YILLIK = 0.006  # yıl başına m² fiyatına etkisi; model eğitilince gereksizleşir
YAS_ETKISI_MAX = 0.20
BODRUM_ETKISI = 0.15
MIN_EMSAL = 3

_model = None


def _degerleme_modeli():
    global _model
    yol = get_settings().degerleme_model_yolu
    if _model is None and yol:
        from dogruev_ml.valuation import DegerlemeModeli

        _model = DegerlemeModeli(yol)
    return _model


def _net(ilan: Ilan) -> float:
    return float(ilan.olculen_net_m2 if ilan.m2_onayli and ilan.olculen_net_m2 else ilan.beyan_net_m2)


def _emsaller(db, ilan: Ilan) -> list[Ilan]:
    for yaricap in (2000, 5000, 15000):
        emsal = db.scalars(
            select(Ilan)
            .join(Mulk, Mulk.id == Ilan.mulk_id)
            .where(
                Ilan.id != ilan.id,
                Ilan.tip == ilan.tip,
                Ilan.durum.in_(("aktif", "satildi")),
                func.ST_DWithin(Mulk.konum, cast(ilan.mulk.konum, Geography), yaricap),
            )
            .limit(200)
        ).all()
        if len(emsal) >= MIN_EMSAL:
            return list(emsal)
    return []


def _emsal_degerleme(db, ilan: Ilan) -> DegerlemeCikti:
    emsal = _emsaller(db, ilan)
    if not emsal:
        raise HTTPException(status.HTTP_409_CONFLICT, "Bu bölgede tahmin için yeterli emsal ilan yok.")
    m2_fiyatlar = [float(e.fiyat) / _net(e) for e in emsal]
    medyan_m2 = statistics.median(m2_fiyatlar)
    ort_net = statistics.mean(_net(e) for e in emsal)
    yaslar = [e.mulk.bina_yasi for e in emsal if e.mulk.bina_yasi is not None]

    net = _net(ilan)
    taban = medyan_m2 * ort_net
    katkilar = [Katki(ozellik="Net alan", tl=medyan_m2 * (net - ort_net))]
    m2_carpan = 1.0
    if ilan.mulk.bina_yasi is not None and yaslar:
        fark = ilan.mulk.bina_yasi - statistics.mean(yaslar)
        etki = max(-YAS_ETKISI_MAX, min(YAS_ETKISI_MAX, -fark * YAS_ETKISI_YILLIK))
        katkilar.append(Katki(ozellik="Bina yaşı", tl=medyan_m2 * net * etki))
        m2_carpan += etki
    risk = bodrum_riski(db, ilan.mulk_id)
    if risk is not None and risk >= get_settings().bodrum_esik:
        katkilar.append(Katki(ozellik="Bodrum riski", tl=-medyan_m2 * net * BODRUM_ETKISI))
        m2_carpan -= BODRUM_ETKISI
    tahmin = medyan_m2 * net * m2_carpan

    if len(m2_fiyatlar) >= 4:
        q = statistics.quantiles(m2_fiyatlar, n=4)
        yayilim = (q[2] - q[0]) / 2 / medyan_m2
    else:
        yayilim = 0.15
    yayilim = min(max(yayilim, 0.08), 0.30)
    return DegerlemeCikti(
        ilan_id=ilan.id, alt=tahmin * (1 - yayilim), tahmin=tahmin, ust=tahmin * (1 + yayilim), taban=taban,
        yontem="emsal", emsal_sayisi=len(emsal), katkilar=katkilar,
    )


def _model_degerleme(model, db, ilan: Ilan) -> DegerlemeCikti:
    from dogruev_ml.valuation import oda_sayisi_coz

    enlem, boylam = koordinat(ilan.mulk)
    risk = bodrum_riski(db, ilan.mulk_id)
    t = model.tahmin({
        "net_m2": _net(ilan), "oda_sayisi": oda_sayisi_coz(ilan.mulk.oda_sayisi), "kat_no": ilan.mulk.kat_no,
        "bina_yasi": ilan.mulk.bina_yasi, "enlem": enlem, "boylam": boylam,
        "kiralik": 1.0 if ilan.tip == "kiralik" else 0.0, "bodrum_riski": risk, "ic_durum": None,
    })
    tahmin = t.m2_fiyat * _net(ilan)
    katkilar = sorted((Katki(ozellik=k, tl=v) for k, v in t.katkilar.items()), key=lambda k: -abs(k.tl))
    return DegerlemeCikti(
        ilan_id=ilan.id, alt=t.alt, tahmin=tahmin, ust=t.ust, taban=t.taban, yontem="model", katkilar=katkilar
    )


@router.get("/{ilan_id}", response_model=DegerlemeCikti)
def degerleme(ilan_id: int, db: DB) -> DegerlemeCikti:
    ilan = aktif_ilan(db, ilan_id)
    model = _degerleme_modeli()
    return _model_degerleme(model, db, ilan) if model else _emsal_degerleme(db, ilan)
