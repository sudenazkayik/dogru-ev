# Yapay zekâ tarafı: ne eğitilir, nasıl doğrulanır, telefona nasıl kurulur

Kısa cevap: Sürüm 1'de **hiçbir modeli sıfırdan eğitmiyoruz**. Metrekareyi AR köşe modu ölçer; bu geometridir,
eğitim gerektirmez, ama **sahada doğrulanması** gerekir. Eğitim (ince ayar) gerektiren tek parça panorama modudur
ve Sürüm 1'den sonra gelir. Dil modeli eğitilmez; istem, RAG ve kod korumalarıyla kullanılır ve ölçülür.

| Parça | Eğitim | Doğrulama | Ne zaman |
|---|---|---|---|
| AR köşe modu (`ml/dogruev_ml/layout.py: kose_olcumu`) | Yok | Saha testi: lazer metre ile karşılaştırma (`eval/olcum_analizi.py`) | Sprint 3 |
| Panorama modu (HorizonNet / LGT-Net, `LayoutModel`) | Hazır ağırlıktan ince ayar | Etiketli test panoramalarında alan hatası + saha testi | Sürüm 1 sonrası (veri Sprint 3'te toplanır) |
| İlan kontrol ajanı (LLM) | Yok (ince ayar yok) | `eval/llm_degerlendirme.py` + insan kontrolü | Sprint 1–2 |
| Mevzuat RAG'ı | Yok (BM25; Sprint 2'de hazır gömme modeli) | `backend/tests/veri/rag_altin.json` | Sprint 2 |
| Değerleme (LightGBM) | İlan verisi birikince | Test MAPE ≤ %15 | Kapsam dışı |

## 1. AR köşe modunun doğrulanması (Sprint 3)

AR, köşeleri metre cinsinden verir; alan, poligon alanıdır. Hata kaynakları: köşeye yanlış dokunma (cm düzeyi),
ARCore/ARKit ölçek kayması (%), eşyaların köşeyi kapatması. Simülasyon (Gorseller/03–04) bu hataların konut
düzeyinde ~%1 toplam hata verdiğini varsayıyor; **bu varsayım sahada sınanacak.**

Protokol:
1. 10 konut, en az 40 oda (2 yedek konut). Farklı oda tipleri: küçük banyo, L salon, eşyalı yatak odası.
2. Her oda için referans: lazer metre ile duvar diplerinden ölçü, net alan hesabı (L odalar parçalara bölünür).
3. Her oda AR köşe moduyla 3 kez, 3 farklı kişi tarafından ölçülür (tekrarlanabilirlik).
4. Veri `eval/saha_sablonu.csv` biçiminde girilir: `konut_id, oda_id, olcen, yontem, lazer_m2, olculen_m2`.
5. Analiz: `python eval/olcum_analizi.py saha.csv` → oda MAE/MAPE, konut MAPE, Bland-Altman, önerilen `M2_TOLERANS`.

Kabul: konut düzeyinde MAPE < %5. `M2_TOLERANS`, konut düzeyindeki alt uyum sınırının mutlak değerine ayarlanır.
Not edilecekler: oda büyüklüğü, eşya yoğunluğu, ışık, telefon modeli (hata bunlarla ilişkilendirilir).

## 2. Panorama modelinin eğitimi (Sürüm 1 sonrası)

Uygulama arayüzü hazır: model ONNX olarak `LAYOUT_MODEL_YOLU` ile verilir. Girdi `(1,3,512,1024)` RGB panorama,
çıktı `y_bon (1,2,1024)` radyan (tavan ve zemin sınırı). Geometri (`panorama_olcumu`) modelden bağımsız ve testli.

1. **Başlangıç ağırlığı:** HorizonNet'in (Sun vd., 2019) resmî deposunda yayımlanan, ZInD (Cruz vd., 2021) üzerinde
   eğitilmiş ağırlık. Lisanslar kontrol edilir: HorizonNet kodu açık lisanslı; ZInD verisi Zillow'un akademik
   kullanım sözleşmesiyle alınır.
2. **Kendi verimiz:** Saha testindeki konutlarda her odanın ortasından telefonla 360° panorama çekilir (aynı oda
   lazerle de ölçülmüş olur). Hedef: 20 konut, ~100 oda. Köşeler HorizonNet'in etiket biçiminde işaretlenir.
3. **Bölme:** eğitim/doğrulama/test **konut bazında** ayrılır (aynı evin odaları iki kümeye düşmez); test %20.
4. **İnce ayar:** önce ZInD ağırlığıyla doğrudan test (sıfır ayar), sonra kendi verimizle ince ayar. Donanım:
   Mac (MPS) ya da Colab GPU. Veri artırma: Pano Stretch, yatay kaydırma, ışık değişimi.
5. **Ölçütler:** literatürle kıyas için 2D/3D IoU; bizim asıl ölçütümüz **oda alanı MAPE** (Örnek vd., 2022:
   piksel ölçütleri 3B hatayı gizleyebilir) ve lazere karşı Bland-Altman. Kamera yüksekliği AR ile ölçülür;
   2 cm yükseklik hatası ~%2,7 alan hatası doğurur (Gorseller/06).
6. **Kabul:** test konutlarında konut MAPE < %5 ve AR köşe modundan kötü değil. Geçmezse panorama modu
   "rozet vermeyen" yardımcı ölçüm olarak kalır.
7. **Yayına alma:** ONNX'e aktarma, `LAYOUT_MODEL_YOLU`, sunucuda `onnxruntime` ile çalışır (bağımlılık hazır).

## 3. İlan kontrol ajanı (LLM)

Model eğitilmez. Kalite üç şeyle sağlanır: istem (`ajan.py: SISTEM`), mevzuat RAG'ı ve koddaki korumalar
(`llm_degerlendir`): açıklamadaki her sayı girdide ya da getirilen maddede olmalı, olmazsa yanıt atılır; bulgu
yoksa açıklamayı kod yazar. Model seçimi ölçümle yapılır:

```bash
# dogruev/ içinden; .env'de LLM_SAGLAYICI=openai_uyumlu
docker compose run --rm --no-deps -e LLM_MODEL=qwen2.5:7b -v "$PWD/backend:/srv/backend" -v "$PWD/ml:/srv/ml" \
  -v "$PWD/eval:/srv/eval" -v "$PWD/../Gorseller:/out" -e MPLCONFIGDIR=/tmp/mpl api \
  sh -c 'pip install -q --user matplotlib && python /srv/eval/llm_degerlendirme.py /out 7b'
```

Otomatik ölçütler (geçerli JSON, araç kullanımı, sayı denetimi) yetmez: her çalıştırmanın açıklamaları
`Gorseller/llm_<etiket>.json` içinden elle okunur, "dürüst ilana sorun uydurdu mu, yanlış hukuki iddia var mı"
diye işaretlenir.

## 4. Telefona kurulum

API bilgisayarda çalışır; telefon aynı Wi-Fi'da olmalı (kurum ağı cihazları yalıtıyorsa telefonun kişisel erişim
noktası). Kurulum tek komut: `sh mobile/telefona_kur.sh` bağlı cihazları listeler, `sh mobile/telefona_kur.sh <cihaz-id>`
bilgisayarın IP'sini bulur, `.env`'deki `S3_PUBLIC_ENDPOINT`'i ayarlar, API'yi başlatır ve uygulamayı kurar.
IP sonradan değişirse yeniden kurmak gerekmez: giriş ekranının altındaki "Sunucu" düğmesinden yeni IP girilir
(önce `sh mobile/telefona_kur.sh` parametresiz çalıştırılır; `.env`i günceller ve adresi yazar).

Bilgisayar hazırlığı (bir kez, bu Mac'te yapıldı): `brew install openjdk@21`, `brew install --cask android-commandlinetools`,
SDK paketleri `platform-tools`, `platforms;android-36`, `build-tools;36.0.0`, `ndk;28.2.13676358`,
`flutter config --android-sdk /opt/homebrew/share/android-commandlinetools --jdk-dir <openjdk@21>`.

**Android (ARCore destekli telefon):**
1. Ayarlar → Telefon hakkında → Yapım numarasına 7 kez dokun → Geliştirici seçenekleri → USB hata ayıklama.
2. Kabloyla bağla, telefondaki "USB hata ayıklamasına izin ver" sorusunu onayla; `flutter devices` telefonu görmeli.
3. `sh mobile/telefona_kur.sh <cihaz-id>`. Kablosuz dağıtım için APK: `flutter build apk --release
   --dart-define=API_URL=http://<IP>:8080` → `mobile/build/app/outputs/flutter-apk/app-release.apk`.

**iPhone (ARKit, iPhone 6s ve sonrası):**
1. Bir kez: `open mobile/ios/Runner.xcworkspace` → Runner → Signing & Capabilities → Team: kendi Apple ID'niz.
   Bundle Identifier başka biriyle çakışırsa sonuna ek yapın (ör. `tr.edu.trakya.dogruev.zeynep`). Ücretsiz
   hesapta imza 7 gün geçerlidir; süre dolunca betiği yeniden çalıştırmak yeter.
2. iPhone'u kabloyla bağla, "Bu bilgisayara güven" de; Ayarlar → Gizlilik ve Güvenlik → Geliştirici Modu'nu aç.
3. `sh mobile/telefona_kur.sh <cihaz-id>`. İlk açılışta Ayarlar → Genel → VPN ve Cihaz Yönetimi'nden geliştiriciye
   güven; uygulama yerel ağ izni sorduğunda izin ver.

Bilinen risk: `ar_flutter_plugin_2` gerçek cihazda hiç denenmedi (`lib/screens/ar_capture.dart`). İlk cihaz denemesi
Sprint 1'in işi; sorun çıkarsa AR ekranı eklentinin örnek uygulamasıyla karşılaştırılır.
