"""Bağlayıcı olmayan açık teklif sistemi (FR-09, Teknik doküman 11)."""

import hashlib
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.api.common import aktif_ilan
from app.config import get_settings
from app.deps import DB, Ben
from app.models import Etkilesim, Ilan, Kullanici, Teklif
from app.rules import teklif_gecisi_gecerli
from app.schemas import TeklifCikti, TeklifDurumGirdi, TeklifGirdi

router = APIRouter(tags=["Teklif"])

ACIK_DURUMLAR = ("beklemede", "goruldu")


def suresi_dolanlari_kapat(db: Session, ilan_id: int | None = None) -> int:
    sinir = datetime.now(UTC) - timedelta(days=get_settings().teklif_omru_gun)
    sorgu = update(Teklif).where(Teklif.durum.in_(ACIK_DURUMLAR), Teklif.olusturma_tarihi < sinir)
    if ilan_id is not None:
        sorgu = sorgu.where(Teklif.ilan_id == ilan_id)
    return db.execute(sorgu.values(durum="suresi_doldu")).rowcount


def takma_ad(teklif: Teklif) -> str:
    # Kimlik gizli; aynı alıcı aynı ilanda hep aynı takma adı alır.
    ozet = hashlib.sha256(f"{teklif.ilan_id}:{teklif.alici_id}:{get_settings().jwt_secret}".encode()).hexdigest()
    return f"Alıcı #{int(ozet[:6], 16) % 10000:04d}"


def cikti(db: Session, teklif: Teklif, ilan: Ilan, ben: Kullanici) -> TeklifCikti:
    iletisim = None
    if teklif.durum == "kabul":
        if ben.id == ilan.sahip_id:
            iletisim = db.get(Kullanici, teklif.alici_id).telefon
        elif ben.id == teklif.alici_id:
            iletisim = db.get(Kullanici, ilan.sahip_id).telefon
    return TeklifCikti(
        id=teklif.id, ilan_id=teklif.ilan_id, tutar=float(teklif.tutar), durum=teklif.durum,
        olusturma_tarihi=teklif.olusturma_tarihi, alici_takma_ad=takma_ad(teklif),
        benim=teklif.alici_id == ben.id, iletisim=iletisim,
    )


@router.post("/offers", response_model=TeklifCikti, status_code=status.HTTP_201_CREATED)
def teklif_ver(girdi: TeklifGirdi, db: DB, ben: Ben) -> TeklifCikti:
    ilan = aktif_ilan(db, girdi.ilan_id)
    if ilan.sahip_id == ben.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Kendi ilanınıza teklif veremezsiniz.")
    gun_basi = datetime.now(UTC) - timedelta(days=1)
    bugun = db.scalar(select(func.count()).where(Teklif.alici_id == ben.id, Teklif.olusturma_tarihi >= gun_basi))
    if bugun >= get_settings().gunluk_teklif_limiti:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Günlük teklif sınırına ulaştınız.")
    suresi_dolanlari_kapat(db, ilan.id)
    # Aynı ilana tek açık teklif: yeni teklif eskisini geri çeker.
    db.execute(
        update(Teklif)
        .where(Teklif.ilan_id == ilan.id, Teklif.alici_id == ben.id, Teklif.durum.in_(ACIK_DURUMLAR))
        .values(durum="geri_cekildi")
    )
    teklif = Teklif(ilan_id=ilan.id, alici_id=ben.id, tutar=girdi.tutar)
    db.add(teklif)
    if ben.oneri_rizasi:
        db.add(Etkilesim(kullanici_id=ben.id, ilan_id=ilan.id, olay_turu="teklif"))
    db.commit()
    db.refresh(teklif)
    return cikti(db, teklif, ilan, ben)


@router.get("/listings/{ilan_id}/offers", response_model=list[TeklifCikti])
def ilan_teklifleri(ilan_id: int, db: DB, ben: Ben) -> list[TeklifCikti]:
    """Teklifler ilan sayfasında kimlik gizlenerek herkese açık listelenir."""
    ilan = db.get(Ilan, ilan_id)
    if ilan is None or (ilan.durum != "aktif" and ilan.sahip_id != ben.id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "İlan bulunamadı.")
    suresi_dolanlari_kapat(db, ilan_id)
    db.commit()
    teklifler = db.scalars(
        select(Teklif).where(Teklif.ilan_id == ilan_id).order_by(Teklif.tutar.desc(), Teklif.id)
    ).all()
    if ilan.sahip_id != ben.id:
        # Herkese açık listede yalnızca açık ve kabul edilen teklifler görünür.
        teklifler = [t for t in teklifler if t.durum in (*ACIK_DURUMLAR, "kabul") or t.alici_id == ben.id]
    return [cikti(db, t, ilan, ben) for t in teklifler]


@router.get("/offers/mine", response_model=list[TeklifCikti])
def tekliflerim(db: DB, ben: Ben) -> list[TeklifCikti]:
    suresi_dolanlari_kapat(db)
    db.commit()
    teklifler = db.scalars(select(Teklif).where(Teklif.alici_id == ben.id).order_by(Teklif.id.desc())).all()
    return [cikti(db, t, db.get(Ilan, t.ilan_id), ben) for t in teklifler]


@router.patch("/offers/{teklif_id}", response_model=TeklifCikti)
def teklif_durumu(teklif_id: int, girdi: TeklifDurumGirdi, db: DB, ben: Ben) -> TeklifCikti:
    teklif = db.get(Teklif, teklif_id, with_for_update=True)
    if teklif is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Teklif bulunamadı.")
    ilan = db.get(Ilan, teklif.ilan_id)
    if ben.id == ilan.sahip_id:
        rol = "satici"
    elif ben.id == teklif.alici_id:
        rol = "alici"
    else:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu teklif üzerinde yetkiniz yok.")
    suresi_dolanlari_kapat(db, ilan.id)
    db.refresh(teklif)
    if not teklif_gecisi_gecerli(rol, teklif.durum, girdi.durum):
        raise HTTPException(status.HTTP_409_CONFLICT, f"Teklif '{teklif.durum}' durumundan '{girdi.durum}' yapılamaz.")
    teklif.durum = girdi.durum
    db.commit()
    db.refresh(teklif)
    return cikti(db, teklif, ilan, ben)
