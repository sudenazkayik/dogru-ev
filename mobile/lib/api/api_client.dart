import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

import 'models.dart';

/// API adresi derleme sırasında verilir:
///   flutter run --dart-define=API_URL=http://192.168.1.20:8080
/// Varsayılan, Android emülatöründen bilgisayardaki docker compose'a erişir.
const apiUrl = String.fromEnvironment('API_URL', defaultValue: 'http://10.0.2.2:8080');

class ApiHatasi implements Exception {
  final String mesaj;
  final int? kod;
  final dynamic detay;
  ApiHatasi(this.mesaj, {this.kod, this.detay});
  @override
  String toString() => mesaj;
}

/// Oturum durumu + API çağrıları. Jetonlar cihazın güvenli deposunda (Keychain / Keystore) tutulur.
class Api extends ChangeNotifier {
  final Dio _dio = Dio(BaseOptions(
    baseUrl: apiUrl,
    connectTimeout: const Duration(seconds: 10),
    receiveTimeout: const Duration(seconds: 60),
  ));
  final _depo = const FlutterSecureStorage();
  String? _access;
  String? _refresh;
  Kullanici? ben;
  bool hazir = false;

  bool get girisYapildi => _access != null;

  Api() {
    _dio.interceptors.add(InterceptorsWrapper(
      onRequest: (o, h) {
        if (_access != null) o.headers['Authorization'] = 'Bearer $_access';
        h.next(o);
      },
      onError: (e, h) async {
        final istek = e.requestOptions;
        if (e.response?.statusCode == 401 && _refresh != null && istek.extra['yenilendi'] != true) {
          if (await _yenile()) {
            istek.extra['yenilendi'] = true;
            istek.headers['Authorization'] = 'Bearer $_access';
            try {
              return h.resolve(await _dio.fetch(istek));
            } on DioException catch (e2) {
              return h.next(e2);
            }
          }
        }
        h.next(e);
      },
    ));
  }

  /// Bilgisayarın IP'si değişince uygulamayı yeniden kurmadan adres giriş ekranından değiştirilir.
  String get sunucu => _dio.options.baseUrl;

  Future<void> sunucuAyarla(String adres) async {
    var a = adres.trim().replaceAll(RegExp(r'/+$'), '');
    if (!a.startsWith('http')) a = 'http://$a';
    if (!RegExp(r':\d+$').hasMatch(a)) a = '$a:8080';
    _dio.options.baseUrl = a;
    await _depo.write(key: 'sunucu', value: a);
    notifyListeners();
  }

  Future<void> baslat() async {
    _dio.options.baseUrl = await _depo.read(key: 'sunucu') ?? apiUrl;
    _access = await _depo.read(key: 'access');
    _refresh = await _depo.read(key: 'refresh');
    if (_access != null) {
      try {
        await benimBilgilerim();
      } catch (_) {
        await cikis();
      }
    }
    hazir = true;
    notifyListeners();
  }

  Future<bool> _yenile() async {
    try {
      final y = await Dio(BaseOptions(baseUrl: sunucu)).post('/auth/refresh', data: {'refresh_token': _refresh});
      await _jetonlariKaydet(y.data);
      return true;
    } catch (_) {
      await cikis();
      return false;
    }
  }

  Future<void> _jetonlariKaydet(Map<String, dynamic> j) async {
    _access = j['access_token'];
    _refresh = j['refresh_token'];
    await _depo.write(key: 'access', value: _access);
    await _depo.write(key: 'refresh', value: _refresh);
  }

  Future<void> cikis() async {
    _access = null;
    _refresh = null;
    ben = null;
    await _depo.delete(key: 'access');
    await _depo.delete(key: 'refresh');
    notifyListeners();
  }

  Future<T> _cagir<T>(Future<Response> Function() f, T Function(dynamic) donustur) async {
    try {
      final y = await f();
      return donustur(y.data);
    } on DioException catch (e) {
      final veri = e.response?.data;
      var mesaj = 'Sunucuya ulaşılamadı. İnternet bağlantınızı kontrol edin.';
      dynamic detay;
      if (veri is Map && veri['detail'] != null) {
        detay = veri['detail'];
        mesaj = detay is Map ? (detay['mesaj'] ?? detay.toString()) : detay.toString();
      }
      throw ApiHatasi(mesaj, kod: e.response?.statusCode, detay: detay);
    }
  }

  // --- Kimlik ---
  Future<void> otpGonder(String telefon) => _cagir(() => _dio.post('/auth/otp', data: {'telefon': telefon}), (_) {});

  /// Yeni kullanıcı ad/KVKK onayı olmadan doğrularsa ApiHatasi(kod: 409) fırlatır.
  Future<void> dogrula(String telefon, String kod, {String? adSoyad, bool kvkk = false}) async {
    final j = await _cagir(
        () => _dio.post('/auth/verify', data: {
              'telefon': telefon,
              'kod': kod,
              if (adSoyad != null) 'ad_soyad': adSoyad,
              'kvkk_onay': kvkk,
            }),
        (d) => d as Map<String, dynamic>);
    await _jetonlariKaydet(j);
    await benimBilgilerim();
    notifyListeners();
  }

  // --- Hesabım ---
  Future<Kullanici> benimBilgilerim() async {
    ben = await _cagir(() => _dio.get('/me'), (d) => Kullanici.fromJson(d));
    return ben!;
  }

  Future<void> hesapGuncelle({String? adSoyad, String? eposta, bool? oneriRizasi}) async {
    ben = await _cagir(
        () => _dio.patch('/me', data: {
              if (adSoyad != null) 'ad_soyad': adSoyad,
              if (eposta != null) 'eposta': eposta,
              if (oneriRizasi != null) 'oneri_rizasi': oneriRizasi,
            }),
        (d) => Kullanici.fromJson(d));
    notifyListeners();
  }

  Future<Map<String, dynamic>> verilerimiIndir() =>
      _cagir(() => _dio.get('/me/export'), (d) => d as Map<String, dynamic>);

  Future<void> hesabiSil() async {
    await _cagir(() => _dio.delete('/me'), (_) {});
    await cikis();
  }

  // --- Mülk ve ölçüm ---
  Future<List<Mulk>> mulklerim() =>
      _cagir(() => _dio.get('/properties'), (d) => (d as List).map((m) => Mulk.fromJson(m)).toList());

  Future<Mulk> mulk(int id) => _cagir(() => _dio.get('/properties/$id'), (d) => Mulk.fromJson(d));

  Future<Mulk> mulkOlustur(Map<String, dynamic> veri) =>
      _cagir(() => _dio.post('/properties', data: veri), (d) => Mulk.fromJson(d));

  Future<Medya> fotoYukle(int mulkId, String dosyaYolu, String etiket) => _cagir(
      () async => _dio.post('/properties/$mulkId/media',
          data: FormData.fromMap({
            'etiket': etiket,
            'dosya': await MultipartFile.fromFile(dosyaYolu,
                filename: 'foto.jpg', contentType: DioMediaType('image', 'jpeg')),
          })),
      (d) => Medya.fromJson(d));

  Future<List<Olcum>> olcumler(int mulkId) => _cagir(
      () => _dio.get('/measurements', queryParameters: {'mulk_id': mulkId}),
      (d) => (d as List).map((o) => Olcum.fromJson(o)).toList());

  Future<Olcum> koseOlcumu(int mulkId, String odaTipi, List<List<double>> koseler,
          {required String kaynak, double? kameraYuksekligi, String? oturum}) =>
      _cagir(
          () => _dio.post('/measurements/corners', data: {
                'mulk_id': mulkId,
                'oda_tipi': odaTipi,
                'koseler': koseler,
                'kaynak': kaynak,
                if (kameraYuksekligi != null) 'kamera_yuksekligi': kameraYuksekligi,
                if (oturum != null) 'oturum': oturum,
              }),
          (d) => Olcum.fromJson(d));

  /// Hızlı ölç: sunucudaki aynı hesap ve doğrulama, mülke kaydetmeden. Döndürür: net m².
  Future<double> olcumOnizle(List<List<double>> koseler) => _cagir(
      () => _dio.post('/measurements/corners/preview', data: {'koseler': koseler}),
      (d) => (d['olculen_net_m2'] as num).toDouble());

  Future<void> olcumSil(int id) => _cagir(() => _dio.delete('/measurements/$id'), (_) {});

  Future<void> belgeYukle(int mulkId, String tur, String dosyaYolu, String? barkod) => _cagir(
      () async => _dio.post('/documents',
          data: FormData.fromMap({
            'mulk_id': mulkId,
            'tur': tur,
            if (barkod != null && barkod.isNotEmpty) 'barkod': barkod,
            'dosya': await MultipartFile.fromFile(dosyaYolu,
                filename: 'belge.pdf', contentType: DioMediaType('application', 'pdf')),
          })),
      (_) {});

  // --- İlanlar ---
  Future<List<IlanOzet>> ilanlar(Map<String, dynamic> filtre) => _cagir(
      () => _dio.get('/listings', queryParameters: filtre),
      (d) => (d['kayitlar'] as List).map((i) => IlanOzet.fromJson(i)).toList());

  Future<List<IlanOzet>> ilanlarim() =>
      _cagir(() => _dio.get('/listings/mine'), (d) => (d as List).map((i) => IlanOzet.fromJson(i)).toList());

  Future<IlanDetay> ilan(int id) => _cagir(() => _dio.get('/listings/$id'), (d) => IlanDetay.fromJson(d));

  Future<IlanDetay> ilanOlustur(Map<String, dynamic> veri) =>
      _cagir(() => _dio.post('/listings', data: veri), (d) => IlanDetay.fromJson(d));

  Future<IlanDetay> ilanGuncelle(int id, Map<String, dynamic> veri) =>
      _cagir(() => _dio.patch('/listings/$id', data: veri), (d) => IlanDetay.fromJson(d));

  Future<void> bodrumItiraz(int id) => _cagir(() => _dio.post('/listings/$id/basement-objection'), (_) {});

  Future<void> ilanSil(int id) => _cagir(() => _dio.delete('/listings/$id'), (_) {});

  Future<IlanKontrol> ilanKontrol(int id) =>
      _cagir(() => _dio.post('/listings/$id/check'), (d) => IlanKontrol.fromJson(d));

  Future<Degerleme> degerleme(int ilanId) => _cagir(() => _dio.get('/valuation/$ilanId'), (d) => Degerleme.fromJson(d));

  Future<List<IlanOzet>> oneriler() =>
      _cagir(() => _dio.get('/recommendations'), (d) => (d as List).map((i) => IlanOzet.fromJson(i)).toList());

  // --- Teklif, not, bildirim, olay ---
  Future<List<Teklif>> ilanTeklifleri(int ilanId) =>
      _cagir(() => _dio.get('/listings/$ilanId/offers'), (d) => (d as List).map((t) => Teklif.fromJson(t)).toList());

  Future<List<Teklif>> tekliflerim() =>
      _cagir(() => _dio.get('/offers/mine'), (d) => (d as List).map((t) => Teklif.fromJson(t)).toList());

  Future<Teklif> teklifVer(int ilanId, double tutar) =>
      _cagir(() => _dio.post('/offers', data: {'ilan_id': ilanId, 'tutar': tutar}), (d) => Teklif.fromJson(d));

  Future<Teklif> teklifDurumu(int id, String durum) =>
      _cagir(() => _dio.patch('/offers/$id', data: {'durum': durum}), (d) => Teklif.fromJson(d));

  Future<List<Not>> notlarim({int? ilanId}) => _cagir(
      () => _dio.get('/notes', queryParameters: {if (ilanId != null) 'ilan_id': ilanId}),
      (d) => (d as List).map((n) => Not.fromJson(n)).toList());

  Future<void> notEkle(int ilanId, String metin) =>
      _cagir(() => _dio.post('/notes', data: {'ilan_id': ilanId, 'metin': metin}), (_) {});

  Future<void> notSil(int id) => _cagir(() => _dio.delete('/notes/$id'), (_) {});

  Future<void> bildir(int ilanId, String neden, String? aciklama) =>
      _cagir(() => _dio.post('/reports', data: {'ilan_id': ilanId, 'neden': neden, 'aciklama': aciklama}), (_) {});

  /// Rıza yoksa hiç gönderilmez (KVKK: veri minimizasyonu).
  Future<void> olayGonder(List<Map<String, dynamic>> olaylar) async {
    if (ben?.oneriRizasi != true || olaylar.isEmpty) return;
    try {
      await _dio.post('/events', data: {'olaylar': olaylar});
    } catch (_) {
      // Olaylar kritik değildir; hata kullanıcıya gösterilmez.
    }
  }
}
