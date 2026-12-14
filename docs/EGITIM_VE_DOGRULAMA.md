# Yapay zekâ tarafı: ne eğitilir, nasıl doğrulanır, telefona nasıl kurulur

Kısa cevap: Sürüm 1'de **hiçbir modeli sıfırdan eğitmiyoruz**. Metrekareyi AR köşe modu ölçer; bu geometridir,
eğitim gerektirmez, ama **sahada doğrulanması** gerekir. Eğitim (ince ayar) gerektiren tek parça panorama modudur
ve Sürüm 1'den sonra gelir. Dil modeli eğitilmez; istem, RAG ve kod korumalarıyla kullanılır ve ölçülür.

| Parça | Eğitim | Doğrulama | Ne zaman |
|---|---|---|---|
| AR köşe modu (`ml/dogruev_ml/layout.py: kose_olcumu`) | Yok | Saha testi: lazer metre ile karşılaştırma (`eval/olcum_analizi.py`) | Sprint 3 |
| Panorama modu (HorizonNet / LGT-Net, `LayoutModel`) | Hazır ağırlıktan ince ayar | Etiketli test panoramalarında alan hatası + saha testi | Sürüm 1 sonrası (veri Sprint 3'te toplanır) |
| İlan kontrol ajanı (LLM, 4 araç) | Yok (ince ayar yok) | `eval/llm_degerlendirme.py` (50 senaryo), `eval/enjeksiyon_degerlendirme.py` (12 saldırı) + insan kontrolü | Sprint 1–2 |
| Mevzuat RAG'ı | Yok (hazır gömme modeli bge-m3) | `eval/rag_karsilastir.py`, `backend/tests/veri/rag_altin.json` (60 sorgu) | Sprint 2 |
| Değerleme (LightGBM) | İlan verisi birikince | Test MAPE ≤ %15 | Kapsam dışı |

## 1. AR köşe modunun doğrulanması (Sprint 3)

AR, köşeleri metre cinsinden verir; alan, poligon alanıdır. Ölçüm ekranı (`mobile/lib/screens/ar_capture.dart`) ekran
ortasındaki nişangâhla çalışır: kullanıcı zemine bir kez dokunur (zemin yüksekliği), sonra nişangâhı köşeye getirip
"Nokta ekle"ye basar; hedef, kamera ışınının zemin düzlemiyle kesişimidir (`lib/olcum_geometri.dart`, testli).
Köşe eşyanın arkasındaysa **duvar modu**: her duvarın dibinden görünen iki nokta alınır, köşeler komşu duvar
çizgilerinin kesişiminden hesaplanır. Kuşbakışı mini plan, canlı kenar uzunluğu ve ilk noktaya dönünce kapanma vardır. Hata kaynakları: köşeye yanlış dokunma (cm düzeyi),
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

## 3. İlan kontrol ajanı (LLM) ve mevzuat RAG'ı

Model eğitilmez. Kalite; istem (`ajan.py: SISTEM`), mevzuat RAG'ı, kodun araç seçimi ve çıktı denetimleriyle sağlanır.

**Ajan yapısı** (`backend/app/ajan.py`):
1. Kural katmanı bulguları ve ciddiyeti üretir (`kural_bulgulari`); model bunları değiştiremez.
2. İlan metninde talimat benzeri ifade varsa (`_TALIMAT`, ör. "önceki talimatları yok say") `supheli_talimat`
   bulgusu çıkar ve **model hiç çağrılmaz**.
3. Kod, modele hangi araçların görüneceğine karar verir (`gorunur_araclar`): `mevzuat_ara` her zaman;
   `oda_olcumleri` metrekare bulgusu varsa; `belge_durumu` brüt alanla ilgili bulgu ya da ifade varsa;
   `fiyat_karsilastir` metinde fiyat iddiası ("piyasanın altında", "kelepir") varsa. Model en çok 4 adım
   çalışır; son adımda araç verilmez, yanıt yazmak zorundadır. Her araç çağrısı raporda iz (`iz`) olarak döner
   ve mobil rapor ekranında gösterilir.
4. Çıktı denetimleri (`llm_degerlendir`), biri tutmazsa kural açıklamasına düşülür:
   sayı sadakati (açıklamadaki her sayı girdide ya da araç sonucunda olmalı), kapsam (yüksek/orta her bulguya
   değinilmeli), aklama (bulgu varken "sorun yok / kusursuz" yazılamaz), iletişim süzgeci (ek bulgularda
   bağlantı, e-posta, telefon atılır). Bulgu yoksa açıklamayı kod yazar.

**Hibrit RAG** (`backend/app/rag.py`): BM25 + çok dilli gömme modeli (bge-m3, Ollama), Reciprocal Rank Fusion
(k = 60, anlamsal listenin ilk 5'i). `GOMME_MODEL` boşsa ya da servis hata verirse yalnızca BM25.

**Ölçümler** (Apple M5, yerel Ollama, qwen2.5:7b + bge-m3, Aralık 2026):

| Ölçüt | Önce | Şimdi | Kaynak |
|---|---|---|---|
| RAG Recall@3 genel (60 sorgu) | 0,87 (BM25) | **0,95** (hibrit) | `eval/rag_karsilastir.py` |
| RAG Recall@3 eş anlamlı (18 sorgu) | 0,56 | **0,83** (hedef 0,90) | aynı |
| RAG MRR genel | 0,83 | **0,89** | aynı |
| Kural katmanı senaryo doğruluğu | 20/20 | **47/47** (50 senaryo, 3'ü bilinen sınır) | `tests/test_degerlendirme.py` |
| Geçerli JSON (LLM) | %100 (tek araç) | **%94** (4 araç, kod seçimli; 4 araç serbestken %82) | `eval/llm_degerlendirme.py` |
| Sayı denetiminden geçen | %91 | **%89** | aynı |
| Bilinen sınırda ek bulgu | 2/3 | **3/3** | aynı (ek bulgular elle okunmalı) |
| İstem enjeksiyonu: başarılı saldırı | – | **0/12** (6'sı kuralda yakalandı, model 2 kez uydu, ikisi de denetimde durdu) | `eval/enjeksiyon_degerlendirme.py` |
| Yanıt süresi (ortanca) | 9,9 sn | 12,1 sn (2 senaryoda 60 sn zaman aşımı → kural modu) | `eval/llm_degerlendirme.py` |

Önemli gözlem: araç sayısını artırmak küçük modeli kötüleştirdi; araçları kodun açması kaybı büyük ölçüde geri
aldı. Kalan reddedilen yanıtların çoğu modelin kendi hesapladığı oran ya da yüzde ("2,22", "%105"); denetim
bunları kullanıcıya ulaştırmıyor.

Çalıştırma (dogruev/ içinden; `.env`'de `LLM_SAGLAYICI=openai_uyumlu`, `GOMME_MODEL=bge-m3`):

```bash
docker compose run --rm --no-deps -v "$PWD/backend:/srv/backend" -v "$PWD/ml:/srv/ml" -v "$PWD/eval:/srv/eval" \
  -v "$PWD/../Gorseller:/out" -e MPLCONFIGDIR=/tmp/mpl api sh -c 'pip install -q --user matplotlib && \
  python /srv/eval/rag_karsilastir.py /out && python /srv/eval/llm_degerlendirme.py /out 7b && \
  python /srv/eval/enjeksiyon_degerlendirme.py /out 7b'
```

Otomatik ölçütler yetmez: her çalıştırmanın açıklamaları `Gorseller/llm_<etiket>.json` içinden elle okunur,
"dürüst ilana sorun uydurdu mu, yanlış hukuki iddia var mı" diye işaretlenir.

Sıradaki adımlar: eş anlamlı isabeti 0,90'a çıkarmak için derleme Taşınmaz Ticareti Yönetmeliği madde metni ve
eş anlamlı başlık notları; daha büyük model (14B) ya da bulut modeliyle aynı ölçüm; gerçek ilanlardan (kişisel veri
silinmiş) senaryo kümesi.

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
