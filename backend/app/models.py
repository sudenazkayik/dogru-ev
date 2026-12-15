"""Veritabanı tabloları. ER diyagramını (Ek_Dokumanlar/ER_Diyagrami.png) izler.

ER'ye göre eklenenler:
- raporlar tablosu ("gerçeği yansıtmıyor" bildirimi, FR-11)
- olcumler: durum/kaynak/poligon (ölçüm kuyrukta beklerken satır zaten var olmalı)
- ilanlar: sahip_id, olculen_net_m2 anlık görüntüsü, rozet, bodrum_itiraz
- medya: etiket (oda tipi) ve yayinlanabilir (bulanıklaştırma bitti mi)
- kullanicilar: oneri_rizasi (davranış verisi için ayrı açık rıza, KVKK)
"""

from datetime import datetime
from decimal import Decimal

from geoalchemy2 import Geography
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def _now():
    return mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class Kullanici(Base):
    __tablename__ = "kullanicilar"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    ad_soyad: Mapped[str] = mapped_column(String(120))
    telefon: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    eposta: Mapped[str | None] = mapped_column(String(160))
    rol: Mapped[str] = mapped_column(String(20), server_default="kullanici")
    kvkk_riza_tarihi: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    oneri_rizasi: Mapped[bool] = mapped_column(Boolean, server_default="false")
    silindi: Mapped[bool] = mapped_column(Boolean, server_default="false")
    olusturma_tarihi: Mapped[datetime] = _now()

    __table_args__ = (CheckConstraint("rol IN ('kullanici','danisman','yonetici')", name="rol_gecerli"),)


class Mulk(Base):
    __tablename__ = "mulkler"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    sahip_id: Mapped[int] = mapped_column(ForeignKey("kullanicilar.id", ondelete="CASCADE"), index=True)
    adres: Mapped[str] = mapped_column(Text)
    konum = mapped_column(Geography(geometry_type="POINT", srid=4326, spatial_index=True), nullable=False)
    ada: Mapped[str | None] = mapped_column(String(20))
    parsel: Mapped[str | None] = mapped_column(String(20))
    kat_no: Mapped[int | None] = mapped_column(SmallInteger)
    bina_yasi: Mapped[int | None] = mapped_column(SmallInteger)
    oda_sayisi: Mapped[str | None] = mapped_column(String(10))  # "3+1" gibi
    olusturma_tarihi: Mapped[datetime] = _now()

    __table_args__ = (CheckConstraint("bina_yasi IS NULL OR bina_yasi >= 0", name="bina_yasi_pozitif"),)

    olcumler: Mapped[list["Olcum"]] = relationship(back_populates="mulk", cascade="all, delete-orphan")
    medya: Mapped[list["Medya"]] = relationship(back_populates="mulk", cascade="all, delete-orphan")


class Medya(Base):
    __tablename__ = "medya"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    mulk_id: Mapped[int] = mapped_column(ForeignKey("mulkler.id", ondelete="CASCADE"), index=True)
    tur: Mapped[str] = mapped_column(String(15))
    depolama_yolu: Mapped[str] = mapped_column(Text)
    etiket: Mapped[str | None] = mapped_column(String(30))
    kalite_skoru: Mapped[Decimal | None] = mapped_column(Numeric(4, 3))
    yayinlanabilir: Mapped[bool] = mapped_column(Boolean, server_default="false")
    yukleme_tarihi: Mapped[datetime] = _now()

    __table_args__ = (CheckConstraint("tur IN ('panorama','foto')", name="medya_tur_gecerli"),)

    mulk: Mapped[Mulk] = relationship(back_populates="medya")


class Olcum(Base):
    __tablename__ = "olcumler"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    mulk_id: Mapped[int] = mapped_column(ForeignKey("mulkler.id", ondelete="CASCADE"), index=True)
    medya_id: Mapped[int | None] = mapped_column(ForeignKey("medya.id", ondelete="SET NULL"))
    oda_tipi: Mapped[str | None] = mapped_column(String(30))
    kaynak: Mapped[str] = mapped_column(String(20))
    durum: Mapped[str] = mapped_column(String(15), server_default="beklemede")
    hata: Mapped[str | None] = mapped_column(Text)
    kamera_yuksekligi: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    poligon: Mapped[list | None] = mapped_column(JSONB)
    olculen_net_m2: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    guven_skoru: Mapped[Decimal | None] = mapped_column(Numeric(4, 3))
    bodrum_riski: Mapped[Decimal | None] = mapped_column(Numeric(4, 3))
    model_surumu: Mapped[str] = mapped_column(String(30))
    # Aynı AR oturumunda ölçülen odaların poligonları ortak koordinattadır; kroki bunları birlikte çizer.
    oturum: Mapped[str | None] = mapped_column(String(36))
    olusturma_tarihi: Mapped[datetime] = _now()

    __table_args__ = (
        CheckConstraint("kaynak IN ('ar_kose','panorama','elle')", name="olcum_kaynak_gecerli"),
        CheckConstraint("durum IN ('beklemede','tamam','hata')", name="olcum_durum_gecerli"),
        CheckConstraint("olculen_net_m2 IS NULL OR olculen_net_m2 > 0", name="olcum_m2_pozitif"),
        CheckConstraint("guven_skoru IS NULL OR guven_skoru BETWEEN 0 AND 1", name="olcum_guven_aralik"),
        CheckConstraint("durum <> 'tamam' OR olculen_net_m2 IS NOT NULL", name="olcum_tamamsa_m2_var"),
    )

    mulk: Mapped[Mulk] = relationship(back_populates="olcumler")


class Ilan(Base):
    __tablename__ = "ilanlar"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    mulk_id: Mapped[int] = mapped_column(ForeignKey("mulkler.id", ondelete="CASCADE"), index=True)
    sahip_id: Mapped[int] = mapped_column(ForeignKey("kullanicilar.id", ondelete="CASCADE"), index=True)
    tip: Mapped[str] = mapped_column(String(10))
    baslik: Mapped[str] = mapped_column(String(140))
    aciklama: Mapped[str | None] = mapped_column(Text)
    fiyat: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    beyan_net_m2: Mapped[Decimal] = mapped_column(Numeric(6, 2))
    beyan_brut_m2: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    olculen_net_m2: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    m2_onayli: Mapped[bool] = mapped_column(Boolean, server_default="false")
    bodrum_itiraz: Mapped[bool] = mapped_column(Boolean, server_default="false")
    durum: Mapped[str] = mapped_column(String(15), server_default="aktif", index=True)
    olusturma_tarihi: Mapped[datetime] = _now()
    guncelleme_tarihi: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        CheckConstraint("tip IN ('satilik','kiralik')", name="ilan_tip_gecerli"),
        CheckConstraint("fiyat > 0", name="ilan_fiyat_pozitif"),
        CheckConstraint("beyan_net_m2 > 0", name="ilan_beyan_pozitif"),
        CheckConstraint("durum IN ('aktif','pasif','satildi','incelemede')", name="ilan_durum_gecerli"),
    )

    mulk: Mapped[Mulk] = relationship()


class Belge(Base):
    __tablename__ = "belgeler"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    mulk_id: Mapped[int] = mapped_column(ForeignKey("mulkler.id", ondelete="CASCADE"), index=True)
    tur: Mapped[str] = mapped_column(String(10))
    barkod: Mapped[str | None] = mapped_column(String(64))
    depolama_yolu: Mapped[str] = mapped_column(Text)
    belge_brut_m2: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    dogrulandi_mi: Mapped[bool] = mapped_column(Boolean, server_default="false")
    durum: Mapped[str] = mapped_column(String(15), server_default="inceleme")
    yukleme_tarihi: Mapped[datetime] = _now()

    __table_args__ = (
        CheckConstraint("tur IN ('tapu','iskan')", name="belge_tur_gecerli"),
        CheckConstraint("durum IN ('inceleme','onaylandi','reddedildi')", name="belge_durum_gecerli"),
    )


class Teklif(Base):
    __tablename__ = "teklifler"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    ilan_id: Mapped[int] = mapped_column(ForeignKey("ilanlar.id", ondelete="CASCADE"), index=True)
    alici_id: Mapped[int] = mapped_column(ForeignKey("kullanicilar.id", ondelete="CASCADE"), index=True)
    tutar: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    durum: Mapped[str] = mapped_column(String(15), server_default="beklemede")
    olusturma_tarihi: Mapped[datetime] = _now()
    guncelleme_tarihi: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        CheckConstraint("tutar > 0", name="teklif_tutar_pozitif"),
        CheckConstraint(
            "durum IN ('beklemede','goruldu','kabul','ret','suresi_doldu','geri_cekildi')",
            name="teklif_durum_gecerli",
        ),
    )


class Not(Base):
    __tablename__ = "notlar"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanicilar.id", ondelete="CASCADE"), index=True)
    ilan_id: Mapped[int] = mapped_column(ForeignKey("ilanlar.id", ondelete="CASCADE"), index=True)
    metin: Mapped[str] = mapped_column(Text)
    gizli_mi: Mapped[bool] = mapped_column(Boolean, server_default="true")
    olusturma_tarihi: Mapped[datetime] = _now()


class Etkilesim(Base):
    __tablename__ = "etkilesimler"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanicilar.id", ondelete="CASCADE"), index=True)
    ilan_id: Mapped[int] = mapped_column(ForeignKey("ilanlar.id", ondelete="CASCADE"), index=True)
    olay_turu: Mapped[str] = mapped_column(String(20))
    etiket: Mapped[str | None] = mapped_column(String(30))
    sure_sn: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    zaman: Mapped[datetime] = _now()

    __table_args__ = (
        CheckConstraint(
            "olay_turu IN ('ilan_acma','galeri_durma','oda_gezme','not','teklif','favori')",
            name="etkilesim_tur_gecerli",
        ),
    )


class Rapor(Base):
    __tablename__ = "raporlar"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    ilan_id: Mapped[int] = mapped_column(ForeignKey("ilanlar.id", ondelete="CASCADE"), index=True)
    kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanicilar.id", ondelete="CASCADE"))
    neden: Mapped[str] = mapped_column(String(30))
    aciklama: Mapped[str | None] = mapped_column(Text)
    durum: Mapped[str] = mapped_column(String(15), server_default="acik")
    olusturma_tarihi: Mapped[datetime] = _now()

    __table_args__ = (
        UniqueConstraint("ilan_id", "kullanici_id", name="rapor_tekil"),
        CheckConstraint(
            "neden IN ('m2_yanlis','bodrum','fotograf','fiyat','satilmis','diger')", name="rapor_neden_gecerli"
        ),
        CheckConstraint("durum IN ('acik','kapandi')", name="rapor_durum_gecerli"),
    )
