from typing import Annotated

import jwt
import redis
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.models import Kullanici
from app.security import jeton_coz

_bearer = HTTPBearer(auto_error=False)
_redis: redis.Redis | None = None


def get_redis() -> redis.Redis:
    global _redis
    if _redis is None:
        _redis = redis.Redis.from_url(get_settings().redis_url, decode_responses=True)
    return _redis


DB = Annotated[Session, Depends(get_db)]
Redis = Annotated[redis.Redis, Depends(get_redis)]


def _kullanici_bul(db: Session, kimlik: HTTPAuthorizationCredentials | None) -> Kullanici | None:
    if kimlik is None:
        return None
    try:
        kullanici_id = jeton_coz(kimlik.credentials, "access")
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Oturum süresi doldu, tekrar giriş yapın.")
    kullanici = db.get(Kullanici, kullanici_id)
    if kullanici is None or kullanici.silindi:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Kullanıcı bulunamadı.")
    return kullanici


def aktif_kullanici(db: DB, kimlik: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> Kullanici:
    kullanici = _kullanici_bul(db, kimlik)
    if kullanici is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Giriş yapmanız gerekiyor.")
    return kullanici


def opsiyonel_kullanici(db: DB, kimlik: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> Kullanici | None:
    return _kullanici_bul(db, kimlik)


def yonetici(kullanici: Kullanici = Depends(aktif_kullanici)) -> Kullanici:
    if kullanici.rol != "yonetici":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu işlem için yetkiniz yok.")
    return kullanici


Ben = Annotated[Kullanici, Depends(aktif_kullanici)]
BenOps = Annotated[Kullanici | None, Depends(opsiyonel_kullanici)]
Yonetici = Annotated[Kullanici, Depends(yonetici)]
