import 'package:flutter/material.dart';

enum HukukiMetin { kvkk, kullanim }

// TASLAK: Yayından önce bir hukukçu tarafından gözden geçirilmeli. Köşeli parantezli yerler doldurulmalı.
const _kvkk = '''
KİŞİSEL VERİLERİN KORUNMASI HAKKINDA AYDINLATMA METNİ

Veri sorumlusu: [Ünvan / Ad Soyad], [Adres], [E-posta]

6698 sayılı Kişisel Verilerin Korunması Kanunu ("KVKK") kapsamında, DoğruEv uygulamasını kullanırken işlenen kişisel verileriniz hakkında sizi bilgilendiririz.

1. İşlenen veriler
• Kimlik ve iletişim: ad soyad, cep telefonu, (isteğe bağlı) e-posta.
• Mülk bilgileri: adres, konum, ada/parsel, kat, bina yaşı, oda ölçümleri, fotoğraf ve panoramalar, yüklediğiniz tapu/iskân belgeleri.
• İşlem bilgileri: ilanlar, teklifler, kişisel notlar, bildirimler.
• Davranış verisi (yalnızca ayrıca açık rıza verirseniz): incelediğiniz ilanlar, fotoğraflarda kalma süresi.

2. İşleme amaçları
Hesabınızın oluşturulması ve güvenliği, ilanların yayınlanması, metrekare doğrulama, fiyat tahmini, teklif sürecinin yürütülmesi, kötüye kullanımın önlenmesi ve (rızanız varsa) size uygun ilan önerilmesi.

3. Hukuki sebepler
KVKK md. 5/2-c (sözleşmenin kurulması ve ifası), 5/2-f (meşru menfaat: dolandırıcılık ve yanıltıcı ilanların önlenmesi), 5/2-ç (hukuki yükümlülük) ve davranış verisi için 5/1 (açık rıza).

4. Aktarım
Verileriniz; barındırma, SMS ve harita hizmeti sağlayıcılarına yalnızca hizmetin gerektirdiği ölçüde ve [yurt içi / yurt dışı — sağlayıcıya göre belirtilecek] aktarılabilir. Yetkili kurumların talebi halinde mevzuat çerçevesinde paylaşılabilir. Teklif kabul edildiğinde, görüşme için telefon numaranız karşı tarafla paylaşılır.

5. Gizlilik önlemleri
Fotoğraflardaki yüzler yayından önce otomatik bulanıklaştırılır; fotoğrafların konum (EXIF) bilgisi silinir. Teklif listelerinde kimliğiniz gizlenir. Tüm iletişim şifreli (HTTPS) yapılır.

6. Saklama süresi
Hesabınız açık olduğu sürece; hesabınızı sildiğinizde kişisel verileriniz ve dosyalarınız silinir veya anonim hale getirilir. Davranış verisi, rızanızı geri çektiğiniz anda silinir.

7. Haklarınız (KVKK md. 11)
Verilerinizin işlenip işlenmediğini öğrenme, bilgi talep etme, düzeltme, silme, itiraz etme ve zararın giderilmesini isteme haklarına sahipsiniz. Uygulamadaki "Hesabım" ekranından verilerinizi indirebilir ve hesabınızı silebilirsiniz. Diğer talepleriniz için: [E-posta].
''';

const _kullanim = '''
KULLANIM KOŞULLARI (ÖZET)

• DoğruEv bir ilan ve bilgi platformudur; emlak aracılığı yapmaz, para veya kapora tahsil etmez.
• Teklifler bağlayıcı değildir; sözleşme yerine geçmez. Taraflar görüşmeyi kendi aralarında yürütür.
• "Yapay Zekâ Onaylı m²" rozeti telefonla yapılan ölçüme dayanır; resmi ölçüm veya ekspertiz değildir.
• Fiyat tahmini bilgilendirme amaçlıdır, resmi değerleme (SPK lisanslı ekspertiz) değildir.
• Bodrum/zemin altı uyarısı bir risk tahminidir, hüküm değildir; ilan sahibi itiraz edebilir.
• Gerçeği yansıtmayan ilanlar bildirilebilir; birden çok bildirim alan ilanlar incelemeye alınır.
• Başkasına ait mülk için ilan açılamaz, başkasına ait belge yüklenemez.

[Tam metin yayından önce hukukçu tarafından hazırlanacaktır.]
''';

class HukukiMetinEkrani extends StatelessWidget {
  const HukukiMetinEkrani({super.key, required this.tur});
  final HukukiMetin tur;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text(tur == HukukiMetin.kvkk ? 'KVKK Aydınlatma Metni' : 'Kullanım Koşulları')),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(20),
        child: SelectableText(tur == HukukiMetin.kvkk ? _kvkk.trim() : _kullanim.trim()),
      ),
    );
  }
}
