"""Dosya deposu (MinIO / S3). Veritabanına yalnızca dosyanın yolu yazılır."""

import io
from datetime import timedelta
from typing import Protocol

from minio import Minio

from app.config import get_settings


class Depo(Protocol):
    def koy(self, yol: str, veri: bytes, icerik_turu: str) -> None: ...
    def al(self, yol: str) -> bytes: ...
    def sil(self, yol: str) -> None: ...
    def url(self, yol: str) -> str: ...


class MinioDepo:
    def __init__(self) -> None:
        s = get_settings()
        self.bucket = s.s3_bucket
        self.ic = Minio(s.s3_endpoint, s.s3_access_key, s.s3_secret_key, secure=s.s3_secure, region=s.s3_region)
        # İmzalı URL'ler telefonun erişebileceği adresle üretilmeli; imzalama ağ bağlantısı gerektirmez.
        self.dis = Minio(
            s.s3_public_endpoint, s.s3_access_key, s.s3_secret_key, secure=s.s3_public_secure, region=s.s3_region
        )
        self._hazir = False

    def _bucket_hazirla(self) -> None:
        if not self._hazir:
            if not self.ic.bucket_exists(self.bucket):
                self.ic.make_bucket(self.bucket)
            self._hazir = True

    def koy(self, yol: str, veri: bytes, icerik_turu: str) -> None:
        self._bucket_hazirla()
        self.ic.put_object(self.bucket, yol, io.BytesIO(veri), len(veri), content_type=icerik_turu)

    def al(self, yol: str) -> bytes:
        yanit = self.ic.get_object(self.bucket, yol)
        try:
            return yanit.read()
        finally:
            yanit.close()
            yanit.release_conn()

    def sil(self, yol: str) -> None:
        self.ic.remove_object(self.bucket, yol)

    def url(self, yol: str) -> str:
        return self.dis.presigned_get_object(self.bucket, yol, expires=timedelta(hours=1))


_depo: Depo | None = None


def get_depo() -> Depo:
    global _depo
    if _depo is None:
        _depo = MinioDepo()
    return _depo
