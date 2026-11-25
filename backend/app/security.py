import hashlib
import hmac
import re
import secrets
from datetime import UTC, datetime, timedelta

import jwt

from app.config import get_settings

_TR_CEP = re.compile(r"^5\d{9}$")


def telefon_normalize(ham: str) -> str:
    """Türk cep numarasını +905XXXXXXXXX biçimine çevirir; geçersizse ValueError."""
    rakam = re.sub(r"\D", "", ham)
    if rakam.startswith("90"):
        rakam = rakam[2:]
    rakam = rakam.lstrip("0")
    if not _TR_CEP.match(rakam):
        raise ValueError("Geçerli bir cep telefonu numarası girin (5XX XXX XX XX).")
    return "+90" + rakam


def otp_uret() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def otp_ozet(telefon: str, kod: str) -> str:
    # Redis'te kodun kendisi değil, gizli anahtarla imzalanmış özeti tutulur.
    anahtar = get_settings().jwt_secret.encode()
    return hmac.new(anahtar, f"{telefon}:{kod}".encode(), hashlib.sha256).hexdigest()


def jeton_uret(kullanici_id: int, tur: str) -> str:
    s = get_settings()
    simdi = datetime.now(UTC)
    omur = timedelta(minutes=s.jwt_access_dakika) if tur == "access" else timedelta(days=s.jwt_refresh_gun)
    yuk = {"sub": str(kullanici_id), "tur": tur, "iat": simdi, "exp": simdi + omur, "jti": secrets.token_hex(8)}
    return jwt.encode(yuk, s.jwt_secret, algorithm="HS256")


def jeton_coz(jeton: str, beklenen_tur: str) -> int:
    yuk = jwt.decode(jeton, get_settings().jwt_secret, algorithms=["HS256"])
    if yuk.get("tur") != beklenen_tur:
        raise jwt.InvalidTokenError("yanlış jeton türü")
    return int(yuk["sub"])
