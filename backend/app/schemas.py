from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.security import telefon_normalize


class Model(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Kimlik ---
class OtpIstek(Model):
    telefon: str

    @field_validator("telefon")
    @classmethod
    def _tel(cls, v: str) -> str:
        return telefon_normalize(v)


class DogrulaIstek(OtpIstek):
    kod: str = Field(pattern=r"^\d{6}$")
    ad_soyad: str | None = Field(default=None, min_length=2, max_length=120)
    kvkk_onay: bool = False


class YenileIstek(Model):
    refresh_token: str


class Jetonlar(Model):
    access_token: str
    refresh_token: str
    yeni_kullanici: bool = False


class KullaniciCikti(Model):
    id: int
    ad_soyad: str
    telefon: str
    eposta: str | None
    rol: str
    oneri_rizasi: bool
    kvkk_riza_tarihi: datetime


class KullaniciGuncelle(Model):
    ad_soyad: str | None = Field(default=None, min_length=2, max_length=120)
    eposta: str | None = Field(default=None, max_length=160, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    oneri_rizasi: bool | None = None


# --- Mülk ---
class MulkGirdi(Model):
    adres: str = Field(min_length=5)
    enlem: float = Field(ge=35.5, le=42.5)  # Türkiye sınırları
    boylam: float = Field(ge=25.5, le=45.0)
    ada: str | None = Field(default=None, max_length=20)
    parsel: str | None = Field(default=None, max_length=20)
    kat_no: int | None = Field(default=None, ge=-5, le=80)
    bina_yasi: int | None = Field(default=None, ge=0, le=200)
    oda_sayisi: str | None = Field(default=None, pattern=r"^(\d{1,2}\+\d|stüdyo)$")


class MulkCikti(Model):
    id: int
    adres: str
    enlem: float
    boylam: float
    ada: str | None
    parsel: str | None
    kat_no: int | None
    bina_yasi: int | None
    oda_sayisi: str | None
    toplam_olculen_m2: float | None = None


class MedyaCikti(Model):
    id: int
    tur: str
    etiket: str | None
    kalite_skoru: float | None
    url: str | None
    uyarilar: list[str] = []


# --- Ölçüm ---
class OlcumCikti(Model):
    id: int
    mulk_id: int
    oda_tipi: str | None
    kaynak: str
    durum: str
    hata: str | None
    olculen_net_m2: float | None
    guven_skoru: float | None
    bodrum_riski: float | None
    poligon: list | None
    model_surumu: str
    oturum: str | None = None
    olusturma_tarihi: datetime


class KoseOlcumGirdi(Model):
    mulk_id: int
    oda_tipi: str = Field(max_length=30)
    koseler: list[tuple[float, float]] = Field(min_length=3, max_length=32)
    # ar_kose: ARCore/ARKit zemin düzleminde işaretlenen köşeler (rozet sayılır)
    # elle: AR desteklemeyen cihazda kullanıcının girdiği ölçüler (rozet sayılmaz)
    kaynak: Literal["ar_kose", "elle"] = "ar_kose"
    kamera_yuksekligi: float | None = Field(default=None, gt=0, lt=3)
    # Aynı AR oturumunda ölçülen odalar aynı kimliği taşır (istemcinin ürettiği UUID).
    oturum: str | None = Field(default=None, pattern=r"^[0-9a-f-]{8,36}$")


class KoseOnizlemeGirdi(Model):
    koseler: list[tuple[float, float]] = Field(min_length=3, max_length=32)


class KoseOnizlemeCikti(Model):
    olculen_net_m2: float
    guven_skoru: float


# --- İlan ---
IlanTip = Literal["satilik", "kiralik"]


class IlanGirdi(Model):
    mulk_id: int
    tip: IlanTip
    baslik: str = Field(min_length=5, max_length=140)
    aciklama: str | None = Field(default=None, max_length=5000)
    fiyat: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    beyan_net_m2: Decimal = Field(gt=0, max_digits=6, decimal_places=2)
    beyan_brut_m2: Decimal | None = Field(default=None, gt=0, max_digits=6, decimal_places=2)


class IlanGuncelle(Model):
    baslik: str | None = Field(default=None, min_length=5, max_length=140)
    aciklama: str | None = Field(default=None, max_length=5000)
    fiyat: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=2)
    beyan_net_m2: Decimal | None = Field(default=None, gt=0, max_digits=6, decimal_places=2)
    beyan_brut_m2: Decimal | None = Field(default=None, gt=0, max_digits=6, decimal_places=2)
    durum: Literal["aktif", "pasif", "satildi"] | None = None


class IlanOzet(Model):
    id: int
    mulk_id: int
    tip: str
    baslik: str
    fiyat: float
    beyan_net_m2: float
    olculen_net_m2: float | None
    m2_onayli: bool
    bodrum_uyarisi: bool
    durum: str
    adres: str
    enlem: float
    boylam: float
    oda_sayisi: str | None
    kapak_url: str | None
    olusturma_tarihi: datetime


class IlanDetay(IlanOzet):
    aciklama: str | None
    beyan_brut_m2: float | None
    kat_no: int | None
    bina_yasi: int | None
    ada: str | None
    parsel: str | None
    bodrum_itiraz: bool
    brut_dogrulanmadi: bool
    belge_dogrulandi: bool
    medya: list[MedyaCikti]
    olcumler: list[OlcumCikti]
    teklif_sayisi: int
    en_yuksek_teklif: float | None
    benim_ilanim: bool


class Sayfa(Model):
    toplam: int
    sayfa: int
    boyut: int
    kayitlar: list[IlanOzet]


# --- Değerleme ---
class Katki(Model):
    ozellik: str
    tl: float


class DegerlemeCikti(Model):
    ilan_id: int
    alt: float
    tahmin: float
    ust: float
    taban: float
    yontem: Literal["model", "emsal"]
    emsal_sayisi: int | None = None
    katkilar: list[Katki]
    uyari: str = "Bilgilendirme amaçlıdır, resmi değerleme değildir."


# --- Teklif ---
class TeklifGirdi(Model):
    ilan_id: int
    tutar: Decimal = Field(gt=0, max_digits=14, decimal_places=2)


class TeklifDurumGirdi(Model):
    durum: Literal["goruldu", "kabul", "ret", "geri_cekildi"]


class TeklifCikti(Model):
    id: int
    ilan_id: int
    tutar: float
    durum: str
    olusturma_tarihi: datetime
    alici_takma_ad: str
    benim: bool
    iletisim: str | None = None  # yalnızca kabul edilen teklifte karşı tarafın telefonu


# --- Not / Rapor / Etkileşim ---
class NotGirdi(Model):
    ilan_id: int
    metin: str = Field(min_length=1, max_length=2000)


class NotGuncelle(Model):
    metin: str = Field(min_length=1, max_length=2000)


class NotCikti(Model):
    id: int
    ilan_id: int
    metin: str
    olusturma_tarihi: datetime


class RaporGirdi(Model):
    ilan_id: int
    neden: Literal["m2_yanlis", "bodrum", "fotograf", "fiyat", "satilmis", "diger"]
    aciklama: str | None = Field(default=None, max_length=1000)


class Olay(Model):
    ilan_id: int
    olay_turu: Literal["ilan_acma", "galeri_durma", "oda_gezme", "not", "teklif", "favori"]
    etiket: str | None = Field(default=None, max_length=30)
    sure_sn: float | None = Field(default=None, ge=0, le=3600)


class OlayToplu(Model):
    olaylar: list[Olay] = Field(min_length=1, max_length=200)


# --- Belge ---
class BelgeCikti(Model):
    id: int
    mulk_id: int
    tur: str
    barkod: str | None
    belge_brut_m2: float | None
    dogrulandi_mi: bool
    durum: str
    yukleme_tarihi: datetime


class BelgeKarar(Model):
    durum: Literal["onaylandi", "reddedildi"]
    belge_brut_m2: Decimal | None = Field(default=None, gt=0, max_digits=6, decimal_places=2)


# --- İlan kontrol ajanı ---
class MevzuatAlinti(Model):
    kaynak: str
    baslik: str
    metin: str


class Bulgu(Model):
    kod: str
    ciddiyet: Literal["yuksek", "orta", "bilgi"]
    mesaj: str
    kaynaklar: list[MevzuatAlinti] = []


class AracIzi(Model):
    arac: str
    girdi: dict
    ozet: str


class IlanKontrolCikti(Model):
    ilan_id: int
    yontem: Literal["kural", "llm"]
    bulgular: list[Bulgu]
    aciklama: str
    iz: list[AracIzi] = []
