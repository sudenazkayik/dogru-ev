"""Testler gerçek PostgreSQL+PostGIS ve Redis'e karşı çalışır (docker compose).

    docker compose run --rm api pytest -q
"""

import os

os.environ.setdefault("ORTAM", "test")
os.environ["CELERY_EAGER"] = "true"
# Testler gerçek dil modeline gitmez; LLM yolu test_ajan.py'de sahte _sohbet ile denenir.
os.environ["LLM_SAGLAYICI"] = "kural"
_ana_url = os.environ.get("DATABASE_URL", "postgresql+psycopg://dogruev:dogruev@db:5432/dogruev")
os.environ["DATABASE_URL"] = _ana_url.rsplit("/", 1)[0] + "/dogruev_test"
os.environ["REDIS_URL"] = os.environ.get("REDIS_URL", "redis://redis:6379/0").rsplit("/", 1)[0] + "/15"

import pytest  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402


def _test_veritabani_hazirla() -> None:
    motor = create_engine(_ana_url, isolation_level="AUTOCOMMIT")
    with motor.connect() as c:
        if not c.scalar(text("SELECT 1 FROM pg_database WHERE datname = 'dogruev_test'")):
            c.execute(text("CREATE DATABASE dogruev_test"))
    motor.dispose()
    test_motor = create_engine(os.environ["DATABASE_URL"], isolation_level="AUTOCOMMIT")
    with test_motor.connect() as c:
        c.execute(text("CREATE EXTENSION IF NOT EXISTS postgis"))
    test_motor.dispose()

    from alembic import command
    from alembic.config import Config

    cfg = Config(os.path.join(os.path.dirname(__file__), "..", "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(os.path.dirname(__file__), "..", "alembic"))
    command.upgrade(cfg, "head")


_test_veritabani_hazirla()

from fastapi.testclient import TestClient  # noqa: E402

from app import storage  # noqa: E402
from app.db import engine  # noqa: E402
from app.deps import get_redis  # noqa: E402
from app.main import app  # noqa: E402

TABLOLAR = "etkilesimler, notlar, raporlar, teklifler, belgeler, olcumler, ilanlar, medya, mulkler, kullanicilar"


class SahteDepo:
    def __init__(self) -> None:
        self.dosyalar: dict[str, bytes] = {}

    def koy(self, yol, veri, icerik_turu):
        self.dosyalar[yol] = veri

    def al(self, yol):
        return self.dosyalar[yol]

    def sil(self, yol):
        self.dosyalar.pop(yol, None)

    def url(self, yol):
        return f"http://depo.test/{yol}"


@pytest.fixture(autouse=True)
def temiz(monkeypatch):
    with engine.begin() as c:
        c.execute(text(f"TRUNCATE {TABLOLAR} RESTART IDENTITY CASCADE"))
    get_redis().flushdb()
    depo = SahteDepo()
    monkeypatch.setattr(storage, "_depo", depo)
    yield depo


@pytest.fixture
def smsler(monkeypatch):
    gelen: dict[str, str] = {}

    def yakala(telefon, metin):
        gelen[telefon] = metin.split(": ")[1][:6]

    monkeypatch.setattr("app.api.auth.sms_gonder", yakala)
    return gelen


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def giris(client, smsler):
    """Kullanıcı oluşturup Authorization başlığı döndürür."""

    def _giris(telefon: str = "5321112233", ad: str = "Test Kullanıcı", rol: str | None = None) -> dict:
        client.post("/auth/otp", json={"telefon": telefon}).raise_for_status()
        tel = "+90" + telefon
        get_redis().delete(f"otp:bekle:{tel}")
        yanit = client.post(
            "/auth/verify", json={"telefon": telefon, "kod": smsler[tel], "ad_soyad": ad, "kvkk_onay": True}
        )
        yanit.raise_for_status()
        if rol:
            with engine.begin() as c:
                c.execute(text("UPDATE kullanicilar SET rol = :r WHERE telefon = :t"), {"r": rol, "t": tel})
        return {"Authorization": f"Bearer {yanit.json()['access_token']}"}

    return _giris


@pytest.fixture
def mulk(client, giris):
    """Giriş yapmış bir satıcı ve mülkü: (başlık, mülk_id)."""

    def _mulk(basliklar=None, enlem=41.18, boylam=28.74, bina_yasi=10, oda="3+1"):
        basliklar = basliklar or giris()
        yanit = client.post(
            "/properties",
            headers=basliklar,
            json={"adres": "Arnavutköy, İstanbul", "enlem": enlem, "boylam": boylam, "bina_yasi": bina_yasi,
                  "kat_no": 2, "oda_sayisi": oda},
        )
        yanit.raise_for_status()
        return basliklar, yanit.json()["id"]

    return _mulk


def kose_olc(client, basliklar, mulk_id, en=10.0, boy=9.0, oda="salon"):
    yanit = client.post(
        "/measurements/corners",
        headers=basliklar,
        json={"mulk_id": mulk_id, "oda_tipi": oda, "koseler": [[0, 0], [en, 0], [en, boy], [0, boy]]},
    )
    yanit.raise_for_status()
    return yanit.json()


def ilan_ac(client, basliklar, mulk_id, beyan=90, fiyat=3_000_000, tip="satilik"):
    return client.post(
        "/listings",
        headers=basliklar,
        json={"mulk_id": mulk_id, "tip": tip, "baslik": "Güneş alan 3+1 daire", "fiyat": fiyat,
              "beyan_net_m2": beyan},
    )
