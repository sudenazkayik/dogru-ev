"""Kişisel notlar (FR-10), "gerçeği yansıtmıyor" bildirimi (FR-11), etkileşim olayları ve öneriler (FR-12)."""

from collections import defaultdict

from fastapi import APIRouter, HTTPException, Query, status
from geoalchemy2 import Geography
from sqlalchemy import cast, delete, func, select
from sqlalchemy.exc import IntegrityError

from app.api.common import aktif_ilan, koordinat, nokta
from app.api.listings import ozet
from app.config import get_settings
from app.deps import DB, Ben
from app.models import Etkilesim, Ilan, Medya, Mulk, Not, Rapor
from app.schemas import IlanOzet, NotCikti, NotGirdi, NotGuncelle, OlayToplu, RaporGirdi

router = APIRouter(tags=["Not, bildirim ve öneri"])


# --- Notlar: yalnızca sahibi görür ---
@router.post("/notes", response_model=NotCikti, status_code=status.HTTP_201_CREATED)
def not_ekle(girdi: NotGirdi, db: DB, ben: Ben) -> Not:
    aktif_ilan(db, girdi.ilan_id)
    not_ = Not(kullanici_id=ben.id, ilan_id=girdi.ilan_id, metin=girdi.metin)
    db.add(not_)
    if ben.oneri_rizasi:
        db.add(Etkilesim(kullanici_id=ben.id, ilan_id=girdi.ilan_id, olay_turu="not"))
    db.commit()
    db.refresh(not_)
    return not_


@router.get("/notes", response_model=list[NotCikti])
def notlarim(db: DB, ben: Ben, ilan_id: int | None = None) -> list[Not]:
    sorgu = select(Not).where(Not.kullanici_id == ben.id)
    if ilan_id is not None:
        sorgu = sorgu.where(Not.ilan_id == ilan_id)
    return list(db.scalars(sorgu.order_by(Not.id.desc())))


def _benim_notum(db, not_id: int, ben) -> Not:
    not_ = db.get(Not, not_id)
    if not_ is None or not_.kullanici_id != ben.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not bulunamadı.")
    return not_


@router.patch("/notes/{not_id}", response_model=NotCikti)
def not_guncelle(not_id: int, girdi: NotGuncelle, db: DB, ben: Ben) -> Not:
    not_ = _benim_notum(db, not_id, ben)
    not_.metin = girdi.metin
    db.commit()
    return not_


@router.delete("/notes/{not_id}", status_code=status.HTTP_204_NO_CONTENT)
def not_sil(not_id: int, db: DB, ben: Ben) -> None:
    db.delete(_benim_notum(db, not_id, ben))
    db.commit()


# --- Bildirim ---
@router.post("/reports", status_code=status.HTTP_201_CREATED)
def bildir(girdi: RaporGirdi, db: DB, ben: Ben) -> dict:
    ilan = aktif_ilan(db, girdi.ilan_id)
    if ilan.sahip_id == ben.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Kendi ilanınızı bildiremezsiniz.")
    db.add(Rapor(ilan_id=ilan.id, kullanici_id=ben.id, neden=girdi.neden, aciklama=girdi.aciklama))
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Bu ilanı zaten bildirdiniz.")
    acik = db.scalar(select(func.count()).where(Rapor.ilan_id == ilan.id, Rapor.durum == "acik"))
    # Farklı kişilerden yeterli bildirim gelirse ilan yönetici incelemesine alınır.
    if acik >= get_settings().rapor_inceleme_esigi:
        ilan.durum = "incelemede"
    db.commit()
    return {"mesaj": "Bildiriminiz alındı. Teşekkürler."}


# --- Etkileşim olayları (açık rıza gerekir) ---
@router.post("/events", status_code=status.HTTP_202_ACCEPTED)
def olaylar(girdi: OlayToplu, db: DB, ben: Ben) -> dict:
    if not ben.oneri_rizasi:
        # Rıza yoksa veri sessizce atılır; uygulama da göndermemelidir.
        return {"kaydedilen": 0}
    gecerli = set(db.scalars(select(Ilan.id).where(Ilan.id.in_({o.ilan_id for o in girdi.olaylar}))))
    kayitlar = [
        Etkilesim(kullanici_id=ben.id, ilan_id=o.ilan_id, olay_turu=o.olay_turu, etiket=o.etiket, sure_sn=o.sure_sn)
        for o in girdi.olaylar
        if o.ilan_id in gecerli
    ]
    db.add_all(kayitlar)
    db.commit()
    return {"kaydedilen": len(kayitlar)}


# --- Öneriler ---
OLAY_AGIRLIGI = {"ilan_acma": 1.0, "galeri_durma": 0.0, "oda_gezme": 0.0, "not": 3.0, "teklif": 5.0, "favori": 4.0}


def _ilgi_profili(db, kullanici_id: int):
    """Etiket ilgisi (ör. mutfak fotoğraflarında uzun kalma) ve ilgilenilen ilanların ağırlıklı merkezi."""
    olaylar = db.execute(
        select(Etkilesim.ilan_id, Etkilesim.olay_turu, Etkilesim.etiket, Etkilesim.sure_sn)
        .where(Etkilesim.kullanici_id == kullanici_id)
        .order_by(Etkilesim.id.desc())
        .limit(2000)
    ).all()
    etiket = defaultdict(float)
    ilan_agirlik = defaultdict(float)
    for ilan_id, tur, et, sure in olaylar:
        sure = float(sure or 0)
        if et and tur in ("galeri_durma", "oda_gezme"):
            etiket[et] += min(sure, 60)
        ilan_agirlik[ilan_id] += OLAY_AGIRLIGI.get(tur, 0) + min(sure, 120) / 30
    toplam = sum(etiket.values()) or 1
    return {k: v / toplam for k, v in etiket.items()}, ilan_agirlik


@router.get("/recommendations", response_model=list[IlanOzet])
def oneriler(db: DB, ben: Ben, limit: int = Query(20, ge=1, le=50)) -> list[IlanOzet]:
    etiket_ilgisi, ilan_agirlik = _ilgi_profili(db, ben.id) if ben.oneri_rizasi else ({}, {})
    temel = select(Ilan).join(Mulk, Mulk.id == Ilan.mulk_id).where(Ilan.durum == "aktif", Ilan.sahip_id != ben.id)

    if not ilan_agirlik:
        # Soğuk başlangıç: onaylı m² rozetli ve yeni ilanlar öne.
        ilanlar = db.scalars(temel.order_by(Ilan.m2_onayli.desc(), Ilan.olusturma_tarihi.desc()).limit(limit)).all()
        return [ozet(db, i) for i in ilanlar]

    gorulen = db.scalars(select(Ilan).where(Ilan.id.in_(ilan_agirlik))).all()
    toplam_w = sum(ilan_agirlik.values())
    merkez = [0.0, 0.0]
    m2_fiyat = 0.0
    tip_oy = defaultdict(float)
    for i in gorulen:
        w = ilan_agirlik[i.id] / toplam_w
        enlem, boylam = koordinat(i.mulk)
        merkez[0] += w * enlem
        merkez[1] += w * boylam
        m2_fiyat += w * float(i.fiyat) / float(i.beyan_net_m2)
        tip_oy[i.tip] += w
    tercih_tip = max(tip_oy, key=tip_oy.get)

    adaylar = db.execute(
        temel.add_columns(func.ST_Distance(Mulk.konum, cast(nokta(*merkez), Geography)).label("uzaklik"))
        .where(Ilan.tip == tercih_tip, Ilan.id.not_in(ilan_agirlik))
        .order_by("uzaklik")
        .limit(300)
    ).all()
    etiket_sayilari = defaultdict(lambda: defaultdict(int))
    if adaylar and etiket_ilgisi:
        for mulk_id, et, sayi in db.execute(
            select(Medya.mulk_id, Medya.etiket, func.count())
            .where(Medya.mulk_id.in_({a[0].mulk_id for a in adaylar}), Medya.yayinlanabilir.is_(True))
            .group_by(Medya.mulk_id, Medya.etiket)
        ):
            etiket_sayilari[mulk_id][et] = sayi

    def skor(ilan: Ilan, uzaklik: float) -> float:
        yakinlik = 1 / (1 + uzaklik / 3000)
        fiyat_benzerligi = 1 / (1 + abs(float(ilan.fiyat) / float(ilan.beyan_net_m2) - m2_fiyat) / max(m2_fiyat, 1))
        ilgi = sum(etiket_ilgisi.get(et, 0) * min(n, 5) / 5 for et, n in etiket_sayilari[ilan.mulk_id].items())
        return 0.4 * yakinlik + 0.3 * fiyat_benzerligi + 0.2 * ilgi + 0.1 * ilan.m2_onayli

    sirali = sorted(adaylar, key=lambda a: -skor(a[0], a[1]))[:limit]
    return [ozet(db, a[0]) for a in sirali]


@router.delete("/events", status_code=status.HTTP_204_NO_CONTENT)
def olaylarimi_sil(db: DB, ben: Ben) -> None:
    db.execute(delete(Etkilesim).where(Etkilesim.kullanici_id == ben.id))
    db.commit()
