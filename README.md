# DoğruEv

Yapay zekâ ile metrekare doğrulama, şeffaf teklif ve açıklanabilir değerleme sunan mobil emlak uygulaması.
Tasarım belgeleri: `../Ek_Dokumanlar/Teknik_Dokuman.docx`, `../Ek_Dokumanlar/Kapsamli_Proje_Raporu.docx`.

```
dogruev/
├── backend/          FastAPI + SQLAlchemy + Alembic + Celery (Katman 2)
│   ├── app/api/      uç noktalar
│   ├── app/models.py veritabanı tabloları (ER diyagramı)
│   ├── alembic/      şema sürümleri
│   └── tests/        birim + entegrasyon testleri
├── ml/dogruev_ml/    yapay zekâ modülleri (Katman 3)
├── mobile/           Flutter uygulaması (Katman 1)
├── docker-compose.yml PostgreSQL+PostGIS, Redis, S3 deposu, API, işçi (Katman 4)
└── .github/workflows/ci.yml
```

## Çalıştırma

```bash
cp .env.example .env
docker compose up -d --build
```

- API deneme sayfası: http://localhost:8080/docs
- Geliştirmede SMS gönderilmez; giriş kodu API loglarında görünür: `docker compose logs -f api | grep SMS`
- Portlar bilerek 8080 (API) ve 5442 (PostgreSQL); 8000/5432/5433 başka projelerle çakışıyordu.

Testler (gerçek PostGIS ve Redis'e karşı):

```bash
docker compose run --rm api pytest -q
```

Mobil uygulama (Flutter 3.24+). **İlk kurulumda** Android/iOS platform klasörlerini üretin:

```bash
cd mobile
flutter create --org tr.edu.trakya --project-name dogruev --platforms android,ios .
```

Sonra şu izinleri ekleyin:

- `android/app/src/main/AndroidManifest.xml` (`<application>` dışına):
  `<uses-permission android:name="android.permission.CAMERA"/>`,
  `<uses-permission android:name="android.permission.ACCESS_FINE_LOCATION"/>`,
  `<uses-permission android:name="android.permission.INTERNET"/>`;
  `<application>` içine `<meta-data android:name="com.google.ar.core" android:value="optional"/>`
  (AR'siz telefonlar da uygulamayı kurabilsin, elle ölçüme düşsün). Geliştirmede HTTP için `android:usesCleartextTraffic="true"`.
- `android/app/build.gradle.kts`: `minSdk = 28` (`ar_flutter_plugin_2` en az Android 9 ister).
- `ios/Runner/Info.plist`: `NSCameraUsageDescription`, `NSLocationWhenInUseUsageDescription`, `NSPhotoLibraryUsageDescription`.

> Not: Mobil kod bu oturumda derlenmedi (Flutter SDK indirilemedi). İlk `flutter analyze` küçük
> düzeltmeler isteyebilir; özellikle `ar_flutter_plugin_2` eklentisinin API'si (`lib/screens/ar_capture.dart`)
> gerçek sürümle karşılaştırılmalı ve `pubspec.yaml`'daki `any` sürümü sabitlenmeli.

```bash
flutter pub get
flutter run --dart-define=API_URL=http://<bilgisayarın-yerel-IP'si>:8080
```

Android emülatöründe varsayılan adres `http://10.0.2.2:8080` olduğundan `--dart-define` gerekmez.
Gerçek telefonda fotoğrafların görünmesi için `.env` içindeki `S3_PUBLIC_ENDPOINT` da bilgisayarın IP'si olmalı.

## Ölçüm nasıl çalışıyor?

| Yol | Durum | Rozet |
|---|---|---|
| **AR köşe modu** — ARCore/ARKit zemini algılar, kullanıcı köşelere dokunur; köşeler metre cinsinden poligondur | Çalışıyor, model gerektirmez | Evet |
| **Panorama modu** — LGT-Net/HorizonNet zemin sınırını bulur, kamera yüksekliğiyle metreye çevrilir | Geometri ve kuyruk hazır; **eğitilmiş model ağırlığı yok** | Evet (model gelince) |
| **Elle giriş** — AR desteklemeyen telefonlar için en × boy | Çalışıyor | **Hayır** |

Eğitim ve doğrulama planı, saha testi protokolü ve telefona kurulum: [`docs/EGITIM_VE_DOGRULAMA.md`](docs/EGITIM_VE_DOGRULAMA.md).

Panorama modelini devreye almak: modeli ZInD + kendi verinizle eğitin, ONNX'e aktarın
(girdi `(1,3,512,1024)`, çıktı `y_bon (1,2,1024)` radyan), dosyayı sunucuya koyup `LAYOUT_MODEL_YOLU` verin.

Değerleme: eğitilmiş model yokken yakın emsal ilanların m² fiyatından açıklamalı aralık üretilir.
Yeterli ilan birikince `python ml/train_valuation.py ilanlar.csv ml/models/degerleme.txt` ile LightGBM eğitilir;
test MAPE'si ≤ %15 ise `DEGERLEME_MODEL_YOLU` ile devreye alınır (katkılar TreeSHAP ile hesaplanır).

Balkon ve teras ölçümleri net alana katılmaz (Planlı Alanlar İmar Yönetmeliği md. 4/1-ğ-3); ilan
sahibi bunları brüt alanda gösterebilir.

## İlan kontrol ajanı (LLM + RAG)

`POST /listings/{id}/check` (mobilde ilan sahibi menüsü > "İlanımı kontrol et") ilan metnini ölçümle,
belgelerle ve mevzuatla karşılaştırır.

| Parça | Dosya | Görevi |
|---|---|---|
| Kural katmanı | `backend/app/ajan.py` `kural_bulgulari` | Metindeki m², oda sayısı ve "ters dubleks/bodrum" ifadelerini ölçüm ve kayıtlarla karşılaştırır; bulguyu ve ciddiyetini **kod** belirler |
| RAG | `backend/app/rag.py`, `backend/app/mevzuat/*.md` | İmar yönetmeliği, Kat Mülkiyeti Kanunu ve ilan doğrulama kurallarında BM25 araması; her bulguya dayandığı madde eklenir |
| Ajan (LLM) | `backend/app/ajan.py` `_ajan` | `mevzuat_ara` aracını çağırarak bulguları ilan sahibine açıklar, kuralların yakalamadığı metin çelişkilerini "bilgi" olarak ekler. Sayıları ve ciddiyeti değiştiremez |

LLM'siz (`LLM_SAGLAYICI=kural`) da çalışır; LLM hata verirse kural açıklamasına düşer. Korumalar (`llm_degerlendir`): açıklamada girdide ya da getirilen maddede olmayan bir sayı varsa LLM yanıtı atılır; bulgu yoksa açıklamayı kod yazar. Yerel model: `brew install ollama && ollama pull qwen2.5:7b`, `.env`'de `LLM_SAGLAYICI=openai_uyumlu`, `LLM_URL=http://host.docker.internal:11434/v1`, `LLM_MODEL=qwen2.5:7b`. Ölçüm: `eval/llm_degerlendirme.py`. Bir modele bağlamak için
`.env.example`'daki `LLM_*` ayarlarına bakın. Mevzuat derlemi (`app/mevzuat/`) yayından önce hukukçuya
kontrol ettirilmeli; Taşınmaz Ticareti Hakkında Yönetmelik madde metni derleme eklenmeli (şu an Bakanlık duyurusunun özeti var).

## Değerlendirme ve grafikler

```bash
sh eval/calistir.sh ../Gorseller        # testler + RAG/ajan metrikleri + ölçüm simülasyonu grafikleri
python3 docs/sekiller.py ../Gorseller   # sprint Gantt'ı, ajan akış şeması, örnek rapor kartı
python3 eval/demo_kontrol.py > ../Gorseller/ornek_dogrulama_raporu.json   # çalışan API'ye uçtan uca demo
```

| Dosya | İçerik |
|---|---|
| `backend/tests/veri/rag_altin.json` | 24 altın sorgu (4'ü eş anlamlı); `test_degerlendirme.py` Recall@3 ≥ 0,85 ve MRR ≥ 0,75 ister |
| `backend/tests/veri/ajan_senaryolari.json` | 23 ilan senaryosu; `bilinen_sinir` olanlar kural katmanının bilerek kaçırdıkları (LLM'e bırakılır) |
| `backend/tests/degerlendirme.py` | Metrikler (testler ve grafikler aynı kodu kullanır) |
| `eval/olcum_analizi.py` | Saha testi: `python eval/olcum_analizi.py saha.csv` → MAE, MAPE, Bland-Altman, önerilen `M2_TOLERANS` (şablon: `eval/saha_sablonu.csv`) |
| `eval/grafikler.py` | Grafikler; ölçüm grafikleri **simülasyondur**, saha verisi değildir |

## Tasarım

Renkler `mobile/lib/theme.dart` içinde, 60/30/10 kuralıyla:

| Rol | Açık tema | Koyu tema |
|---|---|---|
| %60 zemin | `#D5C4AE` | `#1A120E` |
| %30 yardımcı (üst bar, alt menü) | `#3A2418` | `#3A2418` |
| %10 vurgu (ana butonlar, seçim) | `#6B4A2E` | `#A88462` |
| İkincil metin / çizgi | `#4A4A46` | `#4A4A46` |

Tüm metin/zemin eşleşmeleri WCAG AA kontrast oranını (≥ 4,5:1) geçer. "Onaylı m²" yeşili ve bodrum uyarısı
turuncusu anlam taşıdıkları için 60/30/10 dışında, paletle uyumlu tonlarda tutuldu.

## Yayından önce yapılması gerekenler

Kod tarafı hazır; aşağıdakiler kod dışı ya da veri/sözleşme gerektiren işler:

**Zorunlu**
- [ ] **SMS sağlayıcısı sözleşmesi** (OTP için). `.env`: `SMS_SAGLAYICI=http`, `SMS_HTTP_URL`, `SMS_HTTP_TOKEN`; sağlayıcının istek gövdesi farklıysa `backend/app/sms.py` içindeki `_http_gonder` uyarlanır.
- [ ] **Sunucu**: bir VPS / bulut + alan adı + HTTPS (ör. Caddy veya Nginx + Let's Encrypt) API'nin önüne.
- [ ] Üretim `.env`: `ORTAM=uretim`, güçlü `JWT_SECRET`, gerçek S3 anahtarları, `CORS_ORIGINS`.
- [ ] Günlük `pg_dump` yedeği ve ayda bir geri yükleme denemesi (Teknik doküman 6.7).
- [ ] **KVKK metinleri** hukukçu onayından geçmeli; `mobile/lib/screens/legal_screen.dart` içindeki köşeli parantezli alanlar (veri sorumlusu, iletişim) doldurulmalı. VERBİS kaydı gerekip gerekmediği kontrol edilmeli.
- [ ] Harita karoları: OSM'nin ücretsiz sunucusu ticari yoğun kullanım için uygun değil; MapTiler/Stadia gibi bir sağlayıcı ile `--dart-define=HARITA_URL=...`.
- [ ] Google Play geliştirici hesabı (25 USD), uygulama imzalama anahtarı, mağaza metinleri ve gizlilik politikası URL'si.
- [ ] **Gerçek cihazda AR testi** (ARCore destekli Android). AR ölçümü yalnızca fiziksel cihazda denenebilir.

**Ürün kalitesi için**
- [ ] Saha testi: 10 evde AR ölçümü ile lazermetre karşılaştırması (H1 hedefi: hata < %5); sonuca göre `M2_TOLERANS` ayarı.
- [ ] Panorama modeli eğitimi (İP5 + İP7) ve bodrum riski / oda tipi sınıflandırıcıları (İP8). Şu an bodrum riski alanı boş kalır, uyarı gösterilmez.
- [ ] Cihaz bütünlüğü doğrulaması (Play Integrity / App Attest): AR köşeleri istemcide üretildiği için kötü niyetli biri API'ye sahte köşe gönderebilir. Bu, rozetin güvenilirliği için önemli.
- [ ] e-Devlet barkod doğrulamasının kurumlara açık bir API'si yok; belgeler şimdilik yönetici tarafından e-Devlet "Belge Doğrulama" ekranında elle kontrol edilip `/admin/documents/{id}` ile onaylanıyor.
- [ ] Hata izleme (Sentry vb.) ve basit bir yönetici paneli (şu an yönetici işlemleri yalnızca API üzerinden).
- [ ] Bildirimler (FCM/APNs): yeni teklif geldiğinde satıcıya bildirim.
