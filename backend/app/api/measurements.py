"""Oda ölçümleri (FR-02, FR-03). İki yol: AR köşe modu (anında) ve panorama (kuyrukta, model gerekli)."""

import uuid
from decimal import Decimal

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status
from sqlalchemy import select

from app.api.common import MAX_PANORAMA, RESIM_TURLERI, benim_mulkum, dosya_oku
from app.api.listings import mulk_ilanlarini_guncelle
from app.deps import DB, Ben
from app.models import Medya, Olcum
from app.schemas import KoseOlcumGirdi, KoseOnizlemeCikti, KoseOnizlemeGirdi, OlcumCikti
from app.storage import get_depo
from app.worker import panorama_olc

router = APIRouter(prefix="/measurements", tags=["Ölçüm"])

AR_SURUM = "ar-kose-1"


def _benim_olcumum(db, olcum_id: int, ben) -> Olcum:
    olcum = db.get(Olcum, olcum_id)
    if olcum is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ölçüm bulunamadı.")
    benim_mulkum(db, olcum.mulk_id, ben)
    return olcum


@router.post("/corners", response_model=OlcumCikti, status_code=status.HTTP_201_CREATED)
def kose_olcumu_kaydet(girdi: KoseOlcumGirdi, db: DB, ben: Ben) -> Olcum:
    from dogruev_ml.layout import OlcumHatasi, kose_olcumu

    benim_mulkum(db, girdi.mulk_id, ben)
    try:
        alan, guven = kose_olcumu(girdi.koseler)
    except OlcumHatasi as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(e))
    olcum = Olcum(
        mulk_id=girdi.mulk_id, oda_tipi=girdi.oda_tipi, kaynak=girdi.kaynak, durum="tamam",
        kamera_yuksekligi=Decimal(str(round(girdi.kamera_yuksekligi, 2))) if girdi.kamera_yuksekligi else None,
        poligon=[list(k) for k in girdi.koseler], olculen_net_m2=Decimal(str(alan)),
        guven_skoru=Decimal(str(guven)), model_surumu=AR_SURUM if girdi.kaynak == "ar_kose" else "elle",
        oturum=girdi.oturum,
    )
    db.add(olcum)
    db.flush()
    mulk_ilanlarini_guncelle(db, girdi.mulk_id)
    db.commit()
    db.refresh(olcum)
    return olcum


@router.post("/corners/preview", response_model=KoseOnizlemeCikti)
def kose_olcumu_onizle(girdi: KoseOnizlemeGirdi, ben: Ben) -> KoseOnizlemeCikti:
    """Hızlı ölç / saha testi: aynı hesap ve doğrulama, mülke kaydetmeden."""
    from dogruev_ml.layout import OlcumHatasi, kose_olcumu

    try:
        alan, guven = kose_olcumu(girdi.koseler)
    except OlcumHatasi as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(e))
    return KoseOnizlemeCikti(olculen_net_m2=alan, guven_skoru=guven)


@router.post("", response_model=OlcumCikti, status_code=status.HTTP_202_ACCEPTED)
async def panorama_yukle(
    db: DB,
    ben: Ben,
    mulk_id: int = Form(...),
    oda_tipi: str = Form(..., max_length=30),
    kamera_yuksekligi: float = Form(..., gt=0.3, lt=2.5),
    panorama: UploadFile = File(...),
) -> Olcum:
    benim_mulkum(db, mulk_id, ben)
    veri = await dosya_oku(panorama, MAX_PANORAMA, RESIM_TURLERI)
    yol = f"mulk/{mulk_id}/panorama/{uuid.uuid4().hex}.jpg"
    get_depo().koy(yol, veri, panorama.content_type or "image/jpeg")
    medya = Medya(mulk_id=mulk_id, tur="panorama", depolama_yolu=yol, etiket=oda_tipi)
    db.add(medya)
    db.flush()
    olcum = Olcum(
        mulk_id=mulk_id, medya_id=medya.id, oda_tipi=oda_tipi, kaynak="panorama", durum="beklemede",
        kamera_yuksekligi=Decimal(str(round(kamera_yuksekligi, 2))), model_surumu="kuyrukta",
    )
    db.add(olcum)
    db.commit()
    panorama_olc.delay(olcum.id)
    db.refresh(olcum)
    return olcum


@router.get("/{olcum_id}", response_model=OlcumCikti)
def olcum_getir(olcum_id: int, db: DB, ben: Ben) -> Olcum:
    return _benim_olcumum(db, olcum_id, ben)


@router.get("", response_model=list[OlcumCikti])
def mulk_olcumleri(mulk_id: int, db: DB, ben: Ben) -> list[Olcum]:
    benim_mulkum(db, mulk_id, ben)
    return list(db.scalars(select(Olcum).where(Olcum.mulk_id == mulk_id).order_by(Olcum.id)))


@router.delete("/{olcum_id}", status_code=status.HTTP_204_NO_CONTENT)
def olcum_sil(olcum_id: int, db: DB, ben: Ben) -> None:
    """Bir oda yeniden ölçülecekse eskisi silinir; toplam alan yalnızca kalan ölçümlerden hesaplanır."""
    olcum = _benim_olcumum(db, olcum_id, ben)
    db.delete(olcum)
    db.flush()
    mulk_ilanlarini_guncelle(db, olcum.mulk_id)
    db.commit()
