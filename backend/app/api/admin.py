"""Yönetici işlemleri: bildirim inceleme, belge onayı, bodrum itirazı."""

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select, update

from app.deps import DB, Yonetici
from app.models import Belge, Ilan, Olcum, Rapor
from app.schemas import BelgeCikti, BelgeKarar, Model
from app.storage import get_depo

router = APIRouter(prefix="/admin", tags=["Yönetici"])


class RaporCikti(Model):
    id: int
    ilan_id: int
    neden: str
    aciklama: str | None
    durum: str


class IlanKarar(Model):
    durum: str  # aktif | pasif


class ItirazKarar(Model):
    kabul: bool


@router.get("/reports", response_model=list[RaporCikti])
def acik_bildirimler(db: DB, _: Yonetici) -> list[Rapor]:
    return list(db.scalars(select(Rapor).where(Rapor.durum == "acik").order_by(Rapor.ilan_id, Rapor.id)))


@router.post("/listings/{ilan_id}/decision")
def ilan_karari(ilan_id: int, girdi: IlanKarar, db: DB, _: Yonetici) -> dict:
    if girdi.durum not in ("aktif", "pasif"):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "durum: aktif veya pasif")
    ilan = db.get(Ilan, ilan_id)
    if ilan is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "İlan bulunamadı.")
    ilan.durum = girdi.durum
    db.execute(update(Rapor).where(Rapor.ilan_id == ilan_id, Rapor.durum == "acik").values(durum="kapandi"))
    db.commit()
    return {"durum": ilan.durum}


@router.post("/listings/{ilan_id}/basement-objection")
def bodrum_itiraz_karari(ilan_id: int, girdi: ItirazKarar, db: DB, _: Yonetici) -> dict:
    ilan = db.get(Ilan, ilan_id)
    if ilan is None or not ilan.bodrum_itiraz:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Bekleyen itiraz yok.")
    if girdi.kabul:
        db.execute(update(Olcum).where(Olcum.mulk_id == ilan.mulk_id).values(bodrum_riski=None))
    ilan.bodrum_itiraz = False
    db.commit()
    return {"kabul": girdi.kabul}


@router.get("/documents", response_model=list[dict])
def bekleyen_belgeler(db: DB, _: Yonetici) -> list[dict]:
    depo = get_depo()
    return [
        {**BelgeCikti.model_validate(b).model_dump(mode="json"), "url": depo.url(b.depolama_yolu)}
        for b in db.scalars(select(Belge).where(Belge.durum == "inceleme").order_by(Belge.id))
    ]


@router.post("/documents/{belge_id}", response_model=BelgeCikti)
def belge_karari(belge_id: int, girdi: BelgeKarar, db: DB, _: Yonetici) -> Belge:
    belge = db.get(Belge, belge_id)
    if belge is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Belge bulunamadı.")
    belge.durum = girdi.durum
    belge.dogrulandi_mi = girdi.durum == "onaylandi"
    if girdi.belge_brut_m2 is not None:
        belge.belge_brut_m2 = girdi.belge_brut_m2
    db.commit()
    return belge
