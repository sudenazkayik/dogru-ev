"""İlanlar (FR-04, FR-06, FR-13)."""

from decimal import Decimal

from fastapi import APIRouter, HTTPException, Query, status
from geoalchemy2 import Geography
from sqlalchemy import Select, cast, func, select
from sqlalchemy.orm import Session

from app.ajan import ilan_kontrol
from app.api.common import (
    aktif_ilan,
    benim_mulkum,
    bodrum_uyarisi,
    brut_alan,
    kapak_url,
    koordinat,
    nokta,
    toplam_olculen,
)
from app.deps import DB, Ben, BenOps
from app.models import Ilan, Medya, Mulk, Olcum, Teklif
from app.rules import brut_net_tutarli, m2_kontrol, m2_ust_sinir
from app.schemas import (
    IlanDetay,
    IlanGirdi,
    IlanGuncelle,
    IlanKontrolCikti,
    IlanOzet,
    MedyaCikti,
    OlcumCikti,
    Sayfa,
)
from app.storage import get_depo

router = APIRouter(prefix="/listings", tags=["İlan"])


def rozet_hesapla(db: Session, ilan: Ilan) -> None:
    olculen = toplam_olculen(db, ilan.mulk_id)
    ilan.olculen_net_m2 = olculen
    ilan.m2_onayli = olculen is not None and float(ilan.beyan_net_m2) <= m2_ust_sinir(float(olculen)) + 1e-9


def mulk_ilanlarini_guncelle(db: Session, mulk_id: int) -> None:
    """Ölçüm eklenince/silinince rozetler yeniden hesaplanır; silinen ölçümle rozet kalamaz."""
    for ilan in db.scalars(select(Ilan).where(Ilan.mulk_id == mulk_id)):
        rozet_hesapla(db, ilan)


def ozet(db: Session, ilan: Ilan) -> IlanOzet:
    enlem, boylam = koordinat(ilan.mulk)
    return IlanOzet(
        id=ilan.id, mulk_id=ilan.mulk_id, tip=ilan.tip, baslik=ilan.baslik, fiyat=float(ilan.fiyat),
        beyan_net_m2=float(ilan.beyan_net_m2),
        olculen_net_m2=float(ilan.olculen_net_m2) if ilan.olculen_net_m2 is not None else None,
        m2_onayli=ilan.m2_onayli, bodrum_uyarisi=bodrum_uyarisi(db, ilan.mulk_id),
        durum=ilan.durum, adres=ilan.mulk.adres, enlem=enlem, boylam=boylam, oda_sayisi=ilan.mulk.oda_sayisi,
        kapak_url=kapak_url(db, ilan.mulk_id), olusturma_tarihi=ilan.olusturma_tarihi,
    )


def detay(db: Session, ilan: Ilan, ben) -> IlanDetay:
    mulk = ilan.mulk
    depo = get_depo()
    medya = db.scalars(
        select(Medya).where(Medya.mulk_id == mulk.id, Medya.yayinlanabilir.is_(True)).order_by(Medya.id)
    ).all()
    olcumler = db.scalars(
        select(Olcum).where(Olcum.mulk_id == mulk.id, Olcum.durum == "tamam").order_by(Olcum.id)
    ).all()
    teklif = db.execute(
        select(func.count(), func.max(Teklif.tutar)).where(
            Teklif.ilan_id == ilan.id, Teklif.durum.in_(("beklemede", "goruldu", "kabul"))
        )
    ).one()
    brut, belge_dogrulandi = brut_alan(db, ilan)
    tutarli = brut_net_tutarli(brut, ilan.olculen_net_m2)
    return IlanDetay(
        **ozet(db, ilan).model_dump(),
        aciklama=ilan.aciklama,
        beyan_brut_m2=float(ilan.beyan_brut_m2) if ilan.beyan_brut_m2 else None,
        kat_no=mulk.kat_no, bina_yasi=mulk.bina_yasi, ada=mulk.ada, parsel=mulk.parsel,
        bodrum_itiraz=ilan.bodrum_itiraz,
        brut_dogrulanmadi=tutarli is False,
        belge_dogrulandi=belge_dogrulandi,
        medya=[
            MedyaCikti(id=m.id, tur=m.tur, etiket=m.etiket,
                       kalite_skoru=float(m.kalite_skoru) if m.kalite_skoru is not None else None,
                       url=depo.url(m.depolama_yolu))
            for m in medya
        ],
        olcumler=[OlcumCikti.model_validate(o) for o in olcumler],
        teklif_sayisi=teklif[0],
        en_yuksek_teklif=float(teklif[1]) if teklif[1] is not None else None,
        benim_ilanim=ben is not None and ben.id == ilan.sahip_id,
    )


@router.post("", response_model=IlanDetay, status_code=status.HTTP_201_CREATED)
def ilan_olustur(girdi: IlanGirdi, db: DB, ben: Ben) -> IlanDetay:
    benim_mulkum(db, girdi.mulk_id, ben)
    if db.scalar(select(Ilan.id).where(Ilan.mulk_id == girdi.mulk_id, Ilan.durum.in_(("aktif", "incelemede")))):
        raise HTTPException(status.HTTP_409_CONFLICT, "Bu mülk için zaten aktif bir ilan var.")
    olculen = toplam_olculen(db, girdi.mulk_id)
    m2_kontrol(float(girdi.beyan_net_m2), float(olculen) if olculen is not None else None)
    if girdi.beyan_brut_m2 is not None and girdi.beyan_brut_m2 < girdi.beyan_net_m2:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Brüt alan net alandan küçük olamaz.")
    ilan = Ilan(sahip_id=ben.id, **girdi.model_dump())
    rozet_hesapla(db, ilan)
    db.add(ilan)
    db.commit()
    db.refresh(ilan)
    return detay(db, ilan, ben)


def _filtrele(
    sorgu: Select, tip, min_fiyat, max_fiyat, min_m2, max_m2, sadece_onayli, bbox, enlem, boylam, yaricap_m
) -> Select:
    sorgu = sorgu.where(Ilan.durum == "aktif")
    if tip:
        sorgu = sorgu.where(Ilan.tip == tip)
    if min_fiyat is not None:
        sorgu = sorgu.where(Ilan.fiyat >= min_fiyat)
    if max_fiyat is not None:
        sorgu = sorgu.where(Ilan.fiyat <= max_fiyat)
    if min_m2 is not None:
        sorgu = sorgu.where(Ilan.beyan_net_m2 >= min_m2)
    if max_m2 is not None:
        sorgu = sorgu.where(Ilan.beyan_net_m2 <= max_m2)
    if sadece_onayli:
        sorgu = sorgu.where(Ilan.m2_onayli.is_(True))
    if bbox:
        try:
            min_lon, min_lat, max_lon, max_lat = (float(x) for x in bbox.split(","))
        except ValueError:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "bbox biçimi: minBoylam,minEnlem,maxBoylam,maxEnlem")
        kutu = func.ST_MakeEnvelope(min_lon, min_lat, max_lon, max_lat, 4326)
        sorgu = sorgu.where(func.ST_Intersects(Mulk.konum, cast(kutu, Geography)))
    if enlem is not None and boylam is not None:
        sorgu = sorgu.where(func.ST_DWithin(Mulk.konum, cast(nokta(enlem, boylam), Geography), yaricap_m))
    return sorgu


@router.get("", response_model=Sayfa)
def ilan_listesi(
    db: DB,
    tip: str | None = Query(None, pattern="^(satilik|kiralik)$"),
    min_fiyat: Decimal | None = Query(None, ge=0),
    max_fiyat: Decimal | None = Query(None, ge=0),
    min_m2: Decimal | None = Query(None, ge=0),
    max_m2: Decimal | None = Query(None, ge=0),
    sadece_onayli: bool = False,
    bbox: str | None = None,
    enlem: float | None = Query(None, ge=-90, le=90),
    boylam: float | None = Query(None, ge=-180, le=180),
    yaricap_m: int = Query(2000, ge=100, le=50000),
    siralama: str = Query("yeni", pattern="^(yeni|fiyat_artan|fiyat_azalan|yakin)$"),
    sayfa: int = Query(1, ge=1),
    boyut: int = Query(20, ge=1, le=100),
) -> Sayfa:
    filtre = (tip, min_fiyat, max_fiyat, min_m2, max_m2, sadece_onayli, bbox, enlem, boylam, yaricap_m)
    temel = _filtrele(select(Ilan).join(Mulk, Mulk.id == Ilan.mulk_id), *filtre)
    toplam = db.scalar(select(func.count()).select_from(temel.subquery()))
    if siralama == "fiyat_artan":
        temel = temel.order_by(Ilan.fiyat.asc(), Ilan.id)
    elif siralama == "fiyat_azalan":
        temel = temel.order_by(Ilan.fiyat.desc(), Ilan.id)
    elif siralama == "yakin" and enlem is not None and boylam is not None:
        temel = temel.order_by(func.ST_Distance(Mulk.konum, cast(nokta(enlem, boylam), Geography)))
    else:
        temel = temel.order_by(Ilan.olusturma_tarihi.desc(), Ilan.id.desc())
    ilanlar = db.scalars(temel.offset((sayfa - 1) * boyut).limit(boyut)).all()
    return Sayfa(toplam=toplam, sayfa=sayfa, boyut=boyut, kayitlar=[ozet(db, i) for i in ilanlar])


@router.get("/mine", response_model=list[IlanOzet])
def ilanlarim(db: DB, ben: Ben) -> list[IlanOzet]:
    ilanlar = db.scalars(select(Ilan).where(Ilan.sahip_id == ben.id).order_by(Ilan.id.desc())).all()
    return [ozet(db, i) for i in ilanlar]


@router.get("/{ilan_id}", response_model=IlanDetay)
def ilan_detay(ilan_id: int, db: DB, ben: BenOps) -> IlanDetay:
    ilan = db.get(Ilan, ilan_id)
    if ilan is None or (ilan.durum != "aktif" and (ben is None or ben.id != ilan.sahip_id)):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "İlan bulunamadı.")
    return detay(db, ilan, ben)


@router.patch("/{ilan_id}", response_model=IlanDetay)
def ilan_guncelle(ilan_id: int, girdi: IlanGuncelle, db: DB, ben: Ben) -> IlanDetay:
    ilan = db.get(Ilan, ilan_id)
    if ilan is None or ilan.sahip_id != ben.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "İlan bulunamadı.")
    degisiklik = girdi.model_dump(exclude_unset=True)
    if ilan.durum == "incelemede" and "durum" in degisiklik and degisiklik["durum"] == "aktif":
        raise HTTPException(status.HTTP_409_CONFLICT, "İlan incelemede; yönetici onayı bekleniyor.")
    if degisiklik.get("durum") == "aktif" and ilan.durum != "aktif" and db.scalar(
        select(Ilan.id).where(Ilan.mulk_id == ilan.mulk_id, Ilan.id != ilan.id, Ilan.durum.in_(("aktif", "incelemede")))
    ):
        raise HTTPException(status.HTTP_409_CONFLICT, "Bu mülk için zaten aktif bir ilan var.")
    for alan, deger in degisiklik.items():
        setattr(ilan, alan, deger)
    olculen = toplam_olculen(db, ilan.mulk_id)
    m2_kontrol(float(ilan.beyan_net_m2), float(olculen) if olculen is not None else None)
    if ilan.beyan_brut_m2 is not None and ilan.beyan_brut_m2 < ilan.beyan_net_m2:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Brüt alan net alandan küçük olamaz.")
    rozet_hesapla(db, ilan)
    db.commit()
    db.refresh(ilan)
    return detay(db, ilan, ben)


@router.delete("/{ilan_id}", status_code=status.HTTP_204_NO_CONTENT)
def ilan_sil(ilan_id: int, db: DB, ben: Ben) -> None:
    """İlanı ve ona bağlı teklif, favori ve notları siler (FK ON DELETE CASCADE). Geri alınamaz;
    geçici olarak kaldırmak için PATCH durum=pasif. İncelemedeki ilan, şikâyet kaydı kaybolmasın diye silinemez."""
    ilan = db.get(Ilan, ilan_id)
    if ilan is None or ilan.sahip_id != ben.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "İlan bulunamadı.")
    if ilan.durum == "incelemede":
        raise HTTPException(status.HTTP_409_CONFLICT, "İlan incelemede; yönetici kararından sonra silebilirsiniz.")
    db.delete(ilan)
    db.commit()


@router.post("/{ilan_id}/check", response_model=IlanKontrolCikti)
def ilan_kontrol_et(ilan_id: int, db: DB, ben: Ben) -> IlanKontrolCikti:
    """İlan kontrol ajanı (app/ajan.py): ilan metnini ölçümle, belgelerle ve mevzuatla karşılaştırır.
    Dil modeli çağrısı ücretli olabileceğinden yalnızca ilan sahibi ve yönetici çalıştırır."""
    ilan = db.get(Ilan, ilan_id)
    if ilan is None or (ilan.sahip_id != ben.id and ben.rol != "yonetici"):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "İlan bulunamadı.")
    return IlanKontrolCikti(**ilan_kontrol(db, ilan))


@router.post("/{ilan_id}/basement-objection", response_model=IlanDetay)
def bodrum_itiraz(ilan_id: int, db: DB, ben: Ben) -> IlanDetay:
    """FR-06: ilan sahibi bodrum uyarısına itiraz eder. Uyarı "sahibi itiraz etti" notuyla görünmeye devam eder;
    yönetici belgeye bakıp karar verir (POST /admin/listings/{id}/basement-objection)."""
    ilan = aktif_ilan(db, ilan_id)
    if ilan.sahip_id != ben.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Yalnızca ilan sahibi itiraz edebilir.")
    if not bodrum_uyarisi(db, ilan.mulk_id):
        raise HTTPException(status.HTTP_409_CONFLICT, "Bu ilanda bodrum uyarısı yok.")
    ilan.bodrum_itiraz = True
    db.commit()
    return detay(db, ilan, ben)
