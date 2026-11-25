"""Uç noktaların paylaştığı yardımcılar."""

from decimal import Decimal

from fastapi import HTTPException, UploadFile, status
from geoalchemy2.shape import to_shape
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Belge, Ilan, Kullanici, Medya, Mulk, Olcum
from app.storage import get_depo

MAX_FOTO = 15 * 1024 * 1024
MAX_PANORAMA = 40 * 1024 * 1024
MAX_BELGE = 10 * 1024 * 1024
RESIM_TURLERI = {"image/jpeg", "image/png", "image/webp", "image/heic"}


def nokta(enlem: float, boylam: float):
    # PostGIS sırası (boylam, enlem)'dir — Teknik doküman 6.6'daki uyarı.
    return func.ST_SetSRID(func.ST_MakePoint(boylam, enlem), 4326)


def koordinat(mulk: Mulk) -> tuple[float, float]:
    p = to_shape(mulk.konum)
    return p.y, p.x


def benim_mulkum(db: Session, mulk_id: int, kullanici: Kullanici) -> Mulk:
    mulk = db.get(Mulk, mulk_id)
    if mulk is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Mülk bulunamadı.")
    if mulk.sahip_id != kullanici.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu mülk size ait değil.")
    return mulk


def aktif_ilan(db: Session, ilan_id: int) -> Ilan:
    ilan = db.get(Ilan, ilan_id)
    if ilan is None or ilan.durum != "aktif":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "İlan bulunamadı.")
    return ilan


# Planlı Alanlar İmar Yönetmeliği md. 4/1-ğ-3: balkon ve teraslar net alana girmez.
NET_DISI = ("balkon", "teras")


def toplam_olculen(db: Session, mulk_id: int) -> Decimal | None:
    return db.scalar(
        select(func.sum(Olcum.olculen_net_m2)).where(
            Olcum.mulk_id == mulk_id, Olcum.durum == "tamam", Olcum.kaynak != "elle",
            or_(Olcum.oda_tipi.is_(None), Olcum.oda_tipi.not_in(NET_DISI)),
        )
    )


def brut_alan(db: Session, ilan: Ilan) -> tuple[Decimal | None, bool]:
    """Doğrulanmış belgedeki brüt alan, yoksa ilan sahibinin beyanı; ikinci değer belge doğrulandı mı."""
    belge = db.scalar(select(Belge).where(Belge.mulk_id == ilan.mulk_id, Belge.dogrulandi_mi.is_(True)).limit(1))
    if belge is not None and belge.belge_brut_m2:
        return belge.belge_brut_m2, True
    return ilan.beyan_brut_m2, belge is not None


def bodrum_riski(db: Session, mulk_id: int) -> float | None:
    deger = db.scalar(select(func.max(Olcum.bodrum_riski)).where(Olcum.mulk_id == mulk_id, Olcum.durum == "tamam"))
    return float(deger) if deger is not None else None


def bodrum_uyarisi(db: Session, mulk_id: int) -> bool:
    risk = bodrum_riski(db, mulk_id)
    return risk is not None and risk >= get_settings().bodrum_esik


def kapak_url(db: Session, mulk_id: int) -> str | None:
    medya = db.scalar(
        select(Medya)
        .where(Medya.mulk_id == mulk_id, Medya.tur == "foto", Medya.yayinlanabilir.is_(True))
        .order_by(Medya.kalite_skoru.desc().nullslast(), Medya.id)
        .limit(1)
    )
    return get_depo().url(medya.depolama_yolu) if medya else None


async def dosya_oku(dosya: UploadFile, max_boyut: int, turler: set[str]) -> bytes:
    if dosya.content_type not in turler:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Bu dosya türü desteklenmiyor.")
    veri = await dosya.read(max_boyut + 1)
    if len(veri) > max_boyut:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Dosya çok büyük.")
    if not veri:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Dosya boş.")
    return veri
