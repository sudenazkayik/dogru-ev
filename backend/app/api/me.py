"""Hesabım ve KVKK hakları (NFR-04): bilgilerimi gör, dışa aktar, sil."""

import logging

from fastapi import APIRouter, status
from sqlalchemy import delete, select, update

from app.deps import DB, Ben
from app.models import Belge, Etkilesim, Ilan, Kullanici, Medya, Mulk, Not, Olcum, Rapor, Teklif
from app.schemas import KullaniciCikti, KullaniciGuncelle
from app.storage import get_depo

router = APIRouter(prefix="/me", tags=["Hesabım"])
log = logging.getLogger("dogruev.kvkk")


@router.get("", response_model=KullaniciCikti)
def ben_kimim(ben: Ben) -> Kullanici:
    return ben


@router.patch("", response_model=KullaniciCikti)
def guncelle(girdi: KullaniciGuncelle, db: DB, ben: Ben) -> Kullanici:
    degisiklik = girdi.model_dump(exclude_unset=True)
    for alan, deger in degisiklik.items():
        setattr(ben, alan, deger)
    if degisiklik.get("oneri_rizasi") is False:
        # Rıza geri çekilince toplanmış davranış verisi de silinir.
        db.execute(delete(Etkilesim).where(Etkilesim.kullanici_id == ben.id))
    db.commit()
    return ben


def _satirlar(db, model, kosul) -> list[dict]:
    return [
        {k: (str(v) if v is not None and not isinstance(v, (int, float, bool, str, list, dict)) else v)
         for k, v in vars(r).items() if not k.startswith("_") and k != "konum"}
        for r in db.scalars(select(model).where(kosul))
    ]


@router.get("/export")
def disa_aktar(db: DB, ben: Ben) -> dict:
    """KVKK md. 11: kişinin kendisi hakkında işlenen verileri öğrenme hakkı."""
    mulk_idler = list(db.scalars(select(Mulk.id).where(Mulk.sahip_id == ben.id)))
    return {
        "kullanici": KullaniciCikti.model_validate(ben).model_dump(mode="json"),
        "mulkler": _satirlar(db, Mulk, Mulk.sahip_id == ben.id),
        "olcumler": _satirlar(db, Olcum, Olcum.mulk_id.in_(mulk_idler)),
        "ilanlar": _satirlar(db, Ilan, Ilan.sahip_id == ben.id),
        "teklifler": _satirlar(db, Teklif, Teklif.alici_id == ben.id),
        "notlar": _satirlar(db, Not, Not.kullanici_id == ben.id),
        "bildirimler": _satirlar(db, Rapor, Rapor.kullanici_id == ben.id),
        "etkilesimler": _satirlar(db, Etkilesim, Etkilesim.kullanici_id == ben.id),
    }


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def hesabi_sil(db: DB, ben: Ben) -> None:
    """Hesap silme: kişisel veriler ve dosyalar silinir; kullanıcı satırı anonimleştirilir."""
    mulk_idler = list(db.scalars(select(Mulk.id).where(Mulk.sahip_id == ben.id)))
    yollar = list(db.scalars(select(Medya.depolama_yolu).where(Medya.mulk_id.in_(mulk_idler))))
    yollar += list(db.scalars(select(Belge.depolama_yolu).where(Belge.mulk_id.in_(mulk_idler))))

    db.execute(delete(Etkilesim).where(Etkilesim.kullanici_id == ben.id))
    db.execute(delete(Not).where(Not.kullanici_id == ben.id))
    db.execute(delete(Rapor).where(Rapor.kullanici_id == ben.id))
    db.execute(
        update(Teklif)
        .where(Teklif.alici_id == ben.id, Teklif.durum.in_(("beklemede", "goruldu")))
        .values(durum="geri_cekildi")
    )
    db.execute(delete(Mulk).where(Mulk.sahip_id == ben.id))  # ilan, ölçüm, medya, belge zincirleme silinir
    ben.ad_soyad = "Silinmiş kullanıcı"
    ben.telefon = f"silindi-{ben.id}"
    ben.eposta = None
    ben.oneri_rizasi = False
    ben.silindi = True
    db.commit()

    depo = get_depo()
    for yol in yollar:
        try:
            depo.sil(yol)
        except Exception:
            log.exception("Dosya silinemedi: %s", yol)
