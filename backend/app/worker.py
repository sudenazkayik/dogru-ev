"""Arka plan işçisi (Celery). Uzun süren işler: panorama ölçümü, fotoğraf işleme, süresi dolan teklifler."""

import logging
from decimal import Decimal

from celery import Celery

from app.config import get_settings
from app.db import SessionLocal
from app.models import Medya, Olcum

log = logging.getLogger("dogruev.worker")
s = get_settings()

celery = Celery("dogruev", broker=s.redis_url, backend=s.redis_url)
celery.conf.update(
    task_always_eager=s.celery_eager,
    task_eager_propagates=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    timezone="Europe/Istanbul",
    beat_schedule={"suresi-dolan-teklifler": {"task": "app.worker.suresi_dolan_teklifler", "schedule": 3600.0}},
)

_layout_model = None


def _layout():
    global _layout_model
    if _layout_model is None and s.layout_model_yolu:
        from dogruev_ml.layout import LayoutModel

        _layout_model = LayoutModel(s.layout_model_yolu)
    return _layout_model


@celery.task(name="app.worker.panorama_olc")
def panorama_olc(olcum_id: int) -> None:
    from dogruev_ml.image import coz
    from dogruev_ml.layout import OlcumHatasi, panorama_olcumu

    from app.storage import get_depo

    with SessionLocal() as db:
        olcum = db.get(Olcum, olcum_id)
        if olcum is None or olcum.durum != "beklemede":
            return
        try:
            model = _layout()
            if model is None:
                raise OlcumHatasi("Panorama ölçüm modeli henüz devrede değil. Lütfen AR köşe modunu kullanın.")
            medya = db.get(Medya, olcum.medya_id)
            rgb = coz(get_depo().al(medya.depolama_yolu))[:, :, ::-1]
            sinir = model.zemin_siniri(rgb)
            alan, guven, poligon = panorama_olcumu(sinir, float(olcum.kamera_yuksekligi))
            olcum.olculen_net_m2 = Decimal(str(alan))
            olcum.guven_skoru = Decimal(str(guven))
            olcum.poligon = poligon
            olcum.model_surumu = model.surum
            olcum.durum = "tamam"
            db.flush()
            from app.api.listings import mulk_ilanlarini_guncelle

            mulk_ilanlarini_guncelle(db, olcum.mulk_id)
        except OlcumHatasi as e:
            olcum.durum, olcum.hata = "hata", str(e)
        except Exception:
            log.exception("Panorama ölçümü başarısız: %s", olcum_id)
            olcum.durum, olcum.hata = "hata", "Ölçüm sırasında beklenmeyen bir hata oluştu."
        db.commit()


@celery.task(name="app.worker.medya_isle")
def medya_isle(medya_id: int) -> None:
    """Yüzleri bulanıklaştırır ve yayınlanabilir işaretler (NFR-03). Orijinal saklanmaz."""
    from dogruev_ml.image import coz, jpeg, yuzleri_bulaniklastir

    from app.storage import get_depo

    with SessionLocal() as db:
        medya = db.get(Medya, medya_id)
        if medya is None or medya.yayinlanabilir:
            return
        depo = get_depo()
        img = coz(depo.al(medya.depolama_yolu))
        temiz, sayi = yuzleri_bulaniklastir(img)
        if sayi:
            depo.koy(medya.depolama_yolu, jpeg(temiz), "image/jpeg")
        medya.yayinlanabilir = True
        db.commit()


@celery.task(name="app.worker.suresi_dolan_teklifler")
def suresi_dolan_teklifler() -> int:
    from app.api.offers import suresi_dolanlari_kapat

    with SessionLocal() as db:
        sayi = suresi_dolanlari_kapat(db)
        db.commit()
        return sayi

