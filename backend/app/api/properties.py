"""Mülk (fiziksel ev) ve fotoğrafları."""

import uuid
from decimal import Decimal

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status
from sqlalchemy import select

from app.api.common import MAX_FOTO, RESIM_TURLERI, benim_mulkum, dosya_oku, koordinat, nokta, toplam_olculen
from app.deps import DB, Ben
from app.models import Medya, Mulk
from app.schemas import MedyaCikti, MulkCikti, MulkGirdi
from app.storage import get_depo
from app.worker import medya_isle

router = APIRouter(prefix="/properties", tags=["Mülk"])

ODA_ETIKETLERI = {"salon", "yatak_odasi", "mutfak", "banyo", "balkon", "koridor", "cephe", "manzara", "diger"}


def mulk_cikti(db, mulk: Mulk) -> MulkCikti:
    enlem, boylam = koordinat(mulk)
    toplam = toplam_olculen(db, mulk.id)
    return MulkCikti(
        id=mulk.id, adres=mulk.adres, enlem=enlem, boylam=boylam, ada=mulk.ada, parsel=mulk.parsel,
        kat_no=mulk.kat_no, bina_yasi=mulk.bina_yasi, oda_sayisi=mulk.oda_sayisi,
        toplam_olculen_m2=float(toplam) if toplam is not None else None,
    )


@router.post("", response_model=MulkCikti, status_code=status.HTTP_201_CREATED)
def mulk_olustur(girdi: MulkGirdi, db: DB, ben: Ben) -> MulkCikti:
    veri = girdi.model_dump(exclude={"enlem", "boylam"})
    mulk = Mulk(sahip_id=ben.id, konum=nokta(girdi.enlem, girdi.boylam), **veri)
    db.add(mulk)
    db.commit()
    db.refresh(mulk)
    return mulk_cikti(db, mulk)


@router.get("", response_model=list[MulkCikti])
def mulklerim(db: DB, ben: Ben) -> list[MulkCikti]:
    mulkler = db.scalars(select(Mulk).where(Mulk.sahip_id == ben.id).order_by(Mulk.id.desc())).all()
    return [mulk_cikti(db, m) for m in mulkler]


@router.get("/{mulk_id}", response_model=MulkCikti)
def mulk_getir(mulk_id: int, db: DB, ben: Ben) -> MulkCikti:
    return mulk_cikti(db, benim_mulkum(db, mulk_id, ben))


@router.post("/{mulk_id}/media", response_model=MedyaCikti, status_code=status.HTTP_201_CREATED)
async def foto_yukle(
    mulk_id: int, db: DB, ben: Ben, dosya: UploadFile = File(...), etiket: str = Form("diger")
) -> MedyaCikti:
    from dogruev_ml.image import coz, jpeg, kalite_skoru

    benim_mulkum(db, mulk_id, ben)
    if etiket not in ODA_ETIKETLERI:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Geçersiz fotoğraf etiketi.")
    veri = await dosya_oku(dosya, MAX_FOTO, RESIM_TURLERI)
    try:
        img = coz(veri)
    except ValueError:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Görüntü okunamadı.")
    skor, uyarilar = kalite_skoru(img)
    # Her fotoğraf JPEG'e çevrilir; bu, EXIF içindeki GPS gibi meta verileri de temizler.
    yol = f"mulk/{mulk_id}/foto/{uuid.uuid4().hex}.jpg"
    get_depo().koy(yol, jpeg(img), "image/jpeg")
    medya = Medya(mulk_id=mulk_id, tur="foto", depolama_yolu=yol, etiket=etiket, kalite_skoru=Decimal(str(skor)))
    db.add(medya)
    db.commit()
    medya_isle.delay(medya.id)
    db.refresh(medya)
    return MedyaCikti(id=medya.id, tur="foto", etiket=etiket, kalite_skoru=skor, url=None, uyarilar=uyarilar)


@router.delete("/{mulk_id}/media/{medya_id}", status_code=status.HTTP_204_NO_CONTENT)
def foto_sil(mulk_id: int, medya_id: int, db: DB, ben: Ben) -> None:
    benim_mulkum(db, mulk_id, ben)
    medya = db.get(Medya, medya_id)
    if medya is None or medya.mulk_id != mulk_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Fotoğraf bulunamadı.")
    get_depo().sil(medya.depolama_yolu)
    db.delete(medya)
    db.commit()
