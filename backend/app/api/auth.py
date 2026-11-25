"""Telefon + SMS kodu ile parolasız giriş (FR-01, NFR-02)."""

from datetime import UTC, datetime

import jwt
from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.config import get_settings
from app.deps import DB, Redis
from app.models import Kullanici
from app.schemas import DogrulaIstek, Jetonlar, OtpIstek, YenileIstek
from app.security import jeton_coz, jeton_uret, otp_ozet, otp_uret
from app.sms import sms_gonder

router = APIRouter(prefix="/auth", tags=["Kimlik"])


@router.post("/otp", status_code=status.HTTP_202_ACCEPTED)
def otp_gonder(girdi: OtpIstek, r: Redis) -> dict:
    s = get_settings()
    # Aynı numaraya art arda SMS atılmasını engelle (SMS maliyeti ve kötüye kullanım).
    if not r.set(f"otp:bekle:{girdi.telefon}", "1", nx=True, ex=s.otp_tekrar_bekleme_sn):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Yeni kod istemeden önce biraz bekleyin.")
    kod = otp_uret()
    r.set(f"otp:kod:{girdi.telefon}", otp_ozet(girdi.telefon, kod), ex=s.otp_gecerlilik_sn)
    r.delete(f"otp:deneme:{girdi.telefon}")
    sms_gonder(girdi.telefon, f"DoğruEv giriş kodunuz: {kod}. Kodu kimseyle paylaşmayın.")
    return {"gecerlilik_sn": s.otp_gecerlilik_sn}


@router.post("/verify", response_model=Jetonlar)
def otp_dogrula(girdi: DogrulaIstek, db: DB, r: Redis) -> Jetonlar:
    s = get_settings()
    anahtar = f"otp:kod:{girdi.telefon}"
    deneme = r.incr(f"otp:deneme:{girdi.telefon}")
    r.expire(f"otp:deneme:{girdi.telefon}", s.otp_gecerlilik_sn)
    if deneme > s.otp_max_deneme:
        r.delete(anahtar)
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Çok fazla hatalı deneme. Yeni kod isteyin.")
    beklenen = r.get(anahtar)
    if beklenen is None or beklenen != otp_ozet(girdi.telefon, girdi.kod):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Kod hatalı ya da süresi dolmuş.")

    kullanici = db.scalar(select(Kullanici).where(Kullanici.telefon == girdi.telefon))
    yeni = kullanici is None
    if yeni:
        if not girdi.ad_soyad or not girdi.kvkk_onay:
            # Kodu silmiyoruz; uygulama ad ve KVKK onayını alıp aynı kodla tekrar çağırır.
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                {"kod": "kayit_bilgisi_gerekli", "mesaj": "Kayıt için ad soyad ve KVKK onayı gerekli."},
            )
        kullanici = Kullanici(ad_soyad=girdi.ad_soyad, telefon=girdi.telefon, kvkk_riza_tarihi=datetime.now(UTC))
        db.add(kullanici)
        db.commit()
    elif kullanici.silindi:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu hesap silinmiş.")

    r.delete(anahtar, f"otp:deneme:{girdi.telefon}")
    return Jetonlar(
        access_token=jeton_uret(kullanici.id, "access"),
        refresh_token=jeton_uret(kullanici.id, "refresh"),
        yeni_kullanici=yeni,
    )


@router.post("/refresh", response_model=Jetonlar)
def yenile(girdi: YenileIstek, db: DB, r: Redis) -> Jetonlar:
    try:
        kullanici_id = jeton_coz(girdi.refresh_token, "refresh")
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Oturum süresi doldu, tekrar giriş yapın.")
    # Her refresh jetonu bir kez kullanılabilir (çalınan jetonun tekrar kullanımını sınırlar).
    if not r.set(f"refresh:kullanildi:{girdi.refresh_token[-32:]}", "1", nx=True,
                 ex=get_settings().jwt_refresh_gun * 86400):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Oturum geçersiz, tekrar giriş yapın.")
    kullanici = db.get(Kullanici, kullanici_id)
    if kullanici is None or kullanici.silindi:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Kullanıcı bulunamadı.")
    return Jetonlar(access_token=jeton_uret(kullanici.id, "access"), refresh_token=jeton_uret(kullanici.id, "refresh"))
