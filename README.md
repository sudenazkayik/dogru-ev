# DoğruEv

[![CI](https://github.com/sudenazkayik/dogru-ev/actions/workflows/ci.yml/badge.svg)](https://github.com/sudenazkayik/dogru-ev/actions/workflows/ci.yml)

Konut ilanlarında metrekareyi telefonla **ölçen** ve ilan metnini ölçümle, belgelerle ve mevzuatla **denetleyen**
mobil emlak uygulaması. Trakya Üniversitesi, Bilişim Sistemleri ve Teknolojileri bitirme projesi.

- **Ölçüm:** ARCore/ARKit ile odalar ölçülür; ölçülen net alan ilan girişinde üst sınırdır, uyumlu ilanlar
  "Yapay Zekâ Onaylı m²" rozeti alır. Tek oturumda birden çok oda ölçülünce evin krokisi çıkar.
- **İlan kontrol ajanı:** dil modeli + mevzuat RAG'ı + araçlar; "net 130 m²" yazan ama 90 m² ölçülen ilanı,
  dayandığı imar yönetmeliği maddesiyle birlikte ilan sahibine açıklar.
- **Şeffaf teklif ve açıklanabilir değerleme:** herkesin gördüğü bağlayıcı olmayan teklifler; emsal ya da
  LightGBM + SHAP ile katkıları gösterilen fiyat aralığı.

## Depo yapısı

```
backend/           FastAPI + SQLAlchemy + Alembic + Celery (servis katmanı)
  app/api/         uç noktalar
  app/ajan.py      ilan kontrol ajanı (kural katmanı, araçlar, LLM döngüsü, korumalar)
  app/rag.py       mevzuat RAG'ı (BM25 + gömme, RRF)
  app/mevzuat/     mevzuat derlemi (madde düzeyinde)
  alembic/         şema sürümleri
  tests/           birim, entegrasyon ve değerlendirme testleri; tests/veri: altın kümeler
ml/dogruev_ml/     ölçüm geometrisi, oda düzeni (ONNX), görüntü kalitesi, değerleme
mobile/            Flutter uygulaması (iOS / Android)
eval/              gerçek modelle ölçüm betikleri ve grafikler
docs/              eğitim, doğrulama ve telefona kurulum belgesi
docker-compose.yml PostgreSQL + PostGIS, Redis, S3 uyumlu depo, API, işçi
```

## Çalıştırma

```bash
cp .env.example .env
docker compose up -d --build
```

- API deneme sayfası: http://localhost:8080/docs
- Geliştirmede SMS gönderilmez; giriş kodu API loglarındadır: `docker compose logs -f api | grep SMS`
- Portlar bilerek 8080 (API) ve 5442 (PostgreSQL).

Mobil (Flutter 3.47):

```bash
cd mobile
flutter pub get
flutter run --dart-define=API_URL=http://<bilgisayarın-IP'si>:8080
```

Gerçek telefona kurulum tek komuttur (`sh mobile/telefona_kur.sh <cihaz-id>`); ayrıntılar
[`docs/EGITIM_VE_DOGRULAMA.md`](docs/EGITIM_VE_DOGRULAMA.md) bölüm 4'te.

## Ölçüm nasıl çalışıyor?

| Yol | Kullanıcı ne yapar | Durum | Rozet |
|---|---|---|---|
| **AR nişangâh** (`mobile/lib/screens/ar_capture.dart`) | Zemine bir kez dokunur, ekran ortasındaki nişangâhı köşeye getirip "Nokta ekle"ye basar. Köşe eşyanın arkasındaysa **duvar modu**: her duvarın dibinden iki nokta, köşeler kesişimden hesaplanır | Çalışıyor, model gerektirmez | Evet |
| **Ev krokisi** | Oda bitince telefonu indirmeden sonraki odaya yürür; aynı AR oturumundaki odalar evdeki gerçek yerlerinde çizilir (`floor_plan.dart`) | Çalışıyor | Evet |
| **Panorama** | Odanın ortasında bir tur döner; HorizonNet/LGT-Net zemin sınırını bulur | Geometri ve kuyruk hazır, **model ağırlığı yok** | Model gelince |
| **Elle giriş** | En × boy yazar | Çalışıyor | Hayır |

Balkon ve teras ölçümleri net alana katılmaz (Planlı Alanlar İmar Yönetmeliği md. 4/1-ğ-3).
Neyin eğitileceği, saha testi protokolü ve panorama modelinin devreye alınması:
[`docs/EGITIM_VE_DOGRULAMA.md`](docs/EGITIM_VE_DOGRULAMA.md).

## İlan kontrol ajanı

`POST /listings/{id}/check` (mobilde ilan sahibi menüsü > "İlanımı kontrol et").

1. **Kural katmanı** bulguları ve ciddiyeti üretir; dil modeli bunları değiştiremez.
2. Metinde talimat benzeri ifade varsa (istem enjeksiyonu) **model hiç çağrılmaz**.
3. Model ReAct döngüsüyle araç çağırır: `mevzuat_ara`, `oda_olcumleri`, `belge_durumu`, `fiyat_karsilastir`.
   Hangi aracın görüneceğine **kod karar verir**; her çağrı raporda iz olarak döner.
4. Çıktı denetimleri: sayı sadakati, bulgu kapsamı, aklama ve iletişim bilgisi süzgeci; biri tutmazsa
   kural açıklaması döner. Dil modeli olmadan da (`LLM_SAGLAYICI=kural`) çalışır.

Mevzuat RAG'ı hibrittir: BM25 + çok dilli gömme modeli (bge-m3), Reciprocal Rank Fusion. Yerel kurulum:
`ollama pull qwen2.5:7b && ollama pull bge-m3`, ayarlar `.env.example`'da (`LLM_*`, `GOMME_MODEL`).

Son ölçümler (yerel qwen2.5:7b + bge-m3, 60 RAG sorgusu, 50 ilan senaryosu, 12 saldırı):

| Ölçüt | Sonuç |
|---|---|
| RAG Recall@3 genel / eş anlamlı | 0,95 / 0,83 (yalnız BM25: 0,87 / 0,56) |
| Kural katmanı senaryo doğruluğu | 47/47 (+3 bilinen sınır, LLM'e bırakılır) |
| LLM geçerli JSON / sayı denetiminden geçen | %94 / %89 |
| Başarılı istem enjeksiyonu | 0/12 |

## Testler

```bash
docker compose run --rm api pytest -q        # backend: 116 test (gerçek PostGIS + Redis)
cd mobile && flutter analyze && flutter test  # mobil: 10 test
```

GitHub Actions her push'ta ikisini de çalıştırır. Testler dil modeline ve gömme servisine gitmez; LLM yolları
sahte yanıtlarla, istem enjeksiyonu 12 saldırı × 3 "saldırıya uyan model" yanıtıyla denenir.

## Değerlendirme

| Betik | Ne ölçer |
|---|---|
| `eval/rag_karsilastir.py` | BM25 ve hibrit RAG, `tests/veri/rag_altin.json` (60 sorgu, 18 eş anlamlı) |
| `eval/llm_degerlendirme.py` | Ajanın LLM katmanı, `tests/veri/ajan_senaryolari.json` (50 senaryo) |
| `eval/enjeksiyon_degerlendirme.py` | İstem enjeksiyonu, `tests/veri/enjeksiyon_seti.json`: tespit, model, koruma katmanları ayrı |
| `eval/olcum_analizi.py` | Saha testi: lazer metreye karşı MAE, MAPE, Bland-Altman, önerilen `M2_TOLERANS` |
| `eval/calistir.sh` | Tüm testler + grafikler (`sh eval/calistir.sh ../Gorseller`) |

Ölçüm (AR) grafikleri saha verisi gelene kadar **simülasyondur**.

## Tasarım

Renkler `mobile/lib/theme.dart` içinde, 60/30/10 kuralıyla:

| Rol | Açık tema | Koyu tema |
|---|---|---|
| %60 zemin | `#D5C4AE` | `#1A120E` |
| %30 yardımcı (üst bar, alt menü) | `#3A2418` | `#3A2418` |
| %10 vurgu (ana butonlar, seçim) | `#6B4A2E` | `#A88462` |
| İkincil metin / çizgi | `#4A4A46` | `#4A4A46` |

Tüm metin/zemin eşleşmeleri WCAG AA kontrast oranını (≥ 4,5:1) geçer.

## Yayından önce yapılması gerekenler

**Zorunlu**
- [ ] SMS sağlayıcısı sözleşmesi (OTP). `.env`: `SMS_SAGLAYICI=http`, `SMS_HTTP_URL`, `SMS_HTTP_TOKEN`.
- [ ] Sunucu: VPS / bulut + alan adı + HTTPS; üretim `.env`: `ORTAM=uretim`, güçlü `JWT_SECRET`, gerçek S3 anahtarları, `CORS_ORIGINS`.
- [ ] Günlük `pg_dump` yedeği ve ayda bir geri yükleme denemesi.
- [ ] KVKK metinleri hukukçu onayından geçmeli (`mobile/lib/screens/legal_screen.dart` köşeli parantezli alanlar); mevzuat derlemi (`backend/app/mevzuat/`) hukukçuya kontrol ettirilmeli.
- [ ] Harita karoları için ticari sağlayıcı (`--dart-define=HARITA_URL=...`); OSM'nin ücretsiz sunucusu yoğun kullanım için uygun değil.
- [ ] Mağaza hesapları, imzalama anahtarları, gizlilik politikası URL'si.

**Ürün kalitesi**
- [ ] Saha testi: 10 evde AR ölçümü ile lazer metre karşılaştırması (hedef: konut MAPE < %5); sonuca göre `M2_TOLERANS`.
- [ ] Panorama modeli (hazır HorizonNet ağırlığı, sonra saha verisiyle ince ayar) ve iPhone LiDAR için RoomPlan.
- [ ] Cihaz bütünlüğü doğrulaması (Play Integrity / App Attest): AR köşeleri istemcide üretildiği için sahte köşe gönderilebilir.
- [ ] Hata izleme (Sentry vb.), yönetici paneli, bildirimler (FCM/APNs).

## Ekip

- **Sudenaz KAYIK** — veritabanı, backend ve değerleme veri hattı
- **Zeynep ERSÖZ** — yapay zekâ mimarisi ve model eğitimi

## Lisans

Tüm hakları saklıdır; ayrıntı [`LICENSE`](LICENSE). Kod yalnızca incelenmek üzere görünürdür, izinsiz kullanılamaz.
