// API'nin döndürdüğü veri yapıları. Alan adları backend/app/schemas.py ile aynıdır.

double _d(dynamic v) => (v as num).toDouble();
double? _dn(dynamic v) => v == null ? null : (v as num).toDouble();

class Kullanici {
  final int id;
  final String adSoyad;
  final String telefon;
  final String? eposta;
  final String rol;
  final bool oneriRizasi;

  Kullanici.fromJson(Map<String, dynamic> j)
      : id = j['id'],
        adSoyad = j['ad_soyad'],
        telefon = j['telefon'],
        eposta = j['eposta'],
        rol = j['rol'],
        oneriRizasi = j['oneri_rizasi'];
}

class Mulk {
  final int id;
  final String adres;
  final double enlem;
  final double boylam;
  final int? katNo;
  final int? binaYasi;
  final String? odaSayisi;
  final double? toplamOlculenM2;

  Mulk.fromJson(Map<String, dynamic> j)
      : id = j['id'],
        adres = j['adres'],
        enlem = _d(j['enlem']),
        boylam = _d(j['boylam']),
        katNo = j['kat_no'],
        binaYasi = j['bina_yasi'],
        odaSayisi = j['oda_sayisi'],
        toplamOlculenM2 = _dn(j['toplam_olculen_m2']);
}

class Olcum {
  final int id;
  final int mulkId;
  final String? odaTipi;
  final String kaynak;
  final String durum;
  final String? hata;
  final double? olculenNetM2;
  final double? guvenSkoru;
  final double? bodrumRiski;
  final List<List<double>> poligon;
  final String? oturum; // aynı AR oturumundaki odalar ortak koordinattadır (kroki)

  Olcum.fromJson(Map<String, dynamic> j)
      : id = j['id'],
        mulkId = j['mulk_id'],
        odaTipi = j['oda_tipi'],
        kaynak = j['kaynak'],
        durum = j['durum'],
        hata = j['hata'],
        olculenNetM2 = _dn(j['olculen_net_m2']),
        guvenSkoru = _dn(j['guven_skoru']),
        bodrumRiski = _dn(j['bodrum_riski']),
        poligon = ((j['poligon'] as List?) ?? []).map((p) => (p as List).map((e) => _d(e)).toList()).toList(),
        oturum = j['oturum'];
}

class Medya {
  final int id;
  final String tur;
  final String? etiket;
  final String? url;
  final List<String> uyarilar;

  Medya.fromJson(Map<String, dynamic> j)
      : id = j['id'],
        tur = j['tur'],
        etiket = j['etiket'],
        url = j['url'],
        uyarilar = List<String>.from(j['uyarilar'] ?? const []);
}

class IlanOzet {
  final int id;
  final int mulkId;
  final String tip;
  final String baslik;
  final double fiyat;
  final double beyanNetM2;
  final double? olculenNetM2;
  final bool m2Onayli;
  final bool bodrumUyarisi;
  final String durum;
  final String adres;
  final double enlem;
  final double boylam;
  final String? odaSayisi;
  final String? kapakUrl;

  IlanOzet.fromJson(Map<String, dynamic> j)
      : id = j['id'],
        mulkId = j['mulk_id'],
        tip = j['tip'],
        baslik = j['baslik'],
        fiyat = _d(j['fiyat']),
        beyanNetM2 = _d(j['beyan_net_m2']),
        olculenNetM2 = _dn(j['olculen_net_m2']),
        m2Onayli = j['m2_onayli'],
        bodrumUyarisi = j['bodrum_uyarisi'],
        durum = j['durum'],
        adres = j['adres'],
        enlem = _d(j['enlem']),
        boylam = _d(j['boylam']),
        odaSayisi = j['oda_sayisi'],
        kapakUrl = j['kapak_url'];
}

class IlanDetay extends IlanOzet {
  final String? aciklama;
  final double? beyanBrutM2;
  final int? katNo;
  final int? binaYasi;
  final bool bodrumItiraz;
  final bool brutDogrulanmadi;
  final bool belgeDogrulandi;
  final List<Medya> medya;
  final List<Olcum> olcumler;
  final int teklifSayisi;
  final double? enYuksekTeklif;
  final bool benimIlanim;

  IlanDetay.fromJson(super.j)
      : aciklama = j['aciklama'],
        beyanBrutM2 = _dn(j['beyan_brut_m2']),
        katNo = j['kat_no'],
        binaYasi = j['bina_yasi'],
        bodrumItiraz = j['bodrum_itiraz'],
        brutDogrulanmadi = j['brut_dogrulanmadi'],
        belgeDogrulandi = j['belge_dogrulandi'],
        medya = (j['medya'] as List).map((m) => Medya.fromJson(m)).toList(),
        olcumler = (j['olcumler'] as List).map((o) => Olcum.fromJson(o)).toList(),
        teklifSayisi = j['teklif_sayisi'],
        enYuksekTeklif = _dn(j['en_yuksek_teklif']),
        benimIlanim = j['benim_ilanim'],
        super.fromJson();
}

class Katki {
  final String ozellik;
  final double tl;
  Katki.fromJson(Map<String, dynamic> j)
      : ozellik = j['ozellik'],
        tl = _d(j['tl']);
}

class Degerleme {
  final double alt;
  final double tahmin;
  final double ust;
  final double taban;
  final String yontem;
  final int? emsalSayisi;
  final List<Katki> katkilar;
  final String uyari;

  Degerleme.fromJson(Map<String, dynamic> j)
      : alt = _d(j['alt']),
        tahmin = _d(j['tahmin']),
        ust = _d(j['ust']),
        taban = _d(j['taban']),
        yontem = j['yontem'],
        emsalSayisi = j['emsal_sayisi'],
        katkilar = (j['katkilar'] as List).map((k) => Katki.fromJson(k)).toList(),
        uyari = j['uyari'];
}

/// İlan kontrol ajanının bir bulgusu ve dayandığı mevzuat maddesi.
class Bulgu {
  final String kod;
  final String ciddiyet; // yuksek | orta | bilgi
  final String mesaj;
  final List<({String kaynak, String baslik, String metin})> kaynaklar;

  Bulgu.fromJson(Map<String, dynamic> j)
      : kod = j['kod'],
        ciddiyet = j['ciddiyet'],
        mesaj = j['mesaj'],
        kaynaklar = [
          for (final k in j['kaynaklar'] as List)
            (kaynak: k['kaynak'] as String, baslik: k['baslik'] as String, metin: k['metin'] as String)
        ];
}

class IlanKontrol {
  final String yontem; // kural | llm
  final String aciklama;
  final List<Bulgu> bulgular;
  final List<String> araclar; // ajanın çağırdığı araçlar, sırayla

  IlanKontrol.fromJson(Map<String, dynamic> j)
      : yontem = j['yontem'],
        aciklama = j['aciklama'],
        bulgular = (j['bulgular'] as List).map((b) => Bulgu.fromJson(b)).toList(),
        araclar = [for (final i in (j['iz'] as List? ?? const [])) i['arac'] as String];
}

class Teklif {
  final int id;
  final int ilanId;
  final double tutar;
  final String durum;
  final DateTime olusturma;
  final String aliciTakmaAd;
  final bool benim;
  final String? iletisim;

  Teklif.fromJson(Map<String, dynamic> j)
      : id = j['id'],
        ilanId = j['ilan_id'],
        tutar = _d(j['tutar']),
        durum = j['durum'],
        olusturma = DateTime.parse(j['olusturma_tarihi']),
        aliciTakmaAd = j['alici_takma_ad'],
        benim = j['benim'],
        iletisim = j['iletisim'];
}

class Not {
  final int id;
  final int ilanId;
  final String metin;
  final DateTime olusturma;

  Not.fromJson(Map<String, dynamic> j)
      : id = j['id'],
        ilanId = j['ilan_id'],
        metin = j['metin'],
        olusturma = DateTime.parse(j['olusturma_tarihi']);
}

const teklifDurumAdi = {
  'beklemede': 'Beklemede',
  'goruldu': 'Görüldü',
  'kabul': 'Kabul edildi',
  'ret': 'Reddedildi',
  'suresi_doldu': 'Süresi doldu',
  'geri_cekildi': 'Geri çekildi',
};

const odaTipleri = {
  'salon': 'Salon',
  'yatak_odasi': 'Yatak odası',
  'mutfak': 'Mutfak',
  'banyo': 'Banyo',
  'balkon': 'Balkon',
  'koridor': 'Koridor',
  'diger': 'Diğer',
};
