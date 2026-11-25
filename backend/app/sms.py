"""SMS gönderimi. Geliştirmede kod konsola yazılır; üretimde bir SMS sağlayıcısına HTTP ile gönderilir.

Türkiye'de OTP SMS'i için ticari sözleşme ve İYS/BTK uyumlu başlık gerekir. Sağlayıcı seçilince
`sms_http_url` ve `sms_http_token` doldurulur; sağlayıcının beklediği gövde farklıysa yalnızca
`_http_gonder` uyarlanır.
"""

import logging

import httpx

from app.config import get_settings

log = logging.getLogger("dogruev.sms")


def _http_gonder(telefon: str, metin: str) -> None:
    s = get_settings()
    yanit = httpx.post(
        s.sms_http_url,
        headers={"Authorization": f"Bearer {s.sms_http_token}"},
        json={"to": telefon, "message": metin, "sender": s.sms_baslik},
        timeout=10,
    )
    yanit.raise_for_status()


def sms_gonder(telefon: str, metin: str) -> None:
    s = get_settings()
    if s.sms_saglayici == "konsol":
        if s.ortam == "uretim":
            raise RuntimeError("Üretimde SMS_SAGLAYICI=konsol kullanılamaz.")
        log.warning("SMS (konsol) %s: %s", telefon, metin)
        return
    if s.sms_saglayici == "http":
        _http_gonder(telefon, metin)
        return
    raise RuntimeError(f"Bilinmeyen SMS sağlayıcısı: {s.sms_saglayici}")
