import 'package:dogruev/api/models.dart';
import 'package:dogruev/screens/floor_plan.dart';
import 'package:dogruev/screens/legal_screen.dart';
import 'package:dogruev/theme.dart';
import 'package:dogruev/widgets/common.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:intl/date_symbol_data_local.dart';

void main() {
  setUpAll(() => initializeDateFormatting('tr_TR'));

  test('Türkçe para ve alan biçimi', () {
    expect(tl(3250000), contains('3.250.000'));
    expect(m2(92.5), '92,5 m²');
  });

  test('Ölçüm JSON çözümlemesi', () {
    final o = Olcum.fromJson({
      'id': 1, 'mulk_id': 2, 'oda_tipi': 'salon', 'kaynak': 'ar_kose', 'durum': 'tamam', 'hata': null,
      'olculen_net_m2': 24.6, 'guven_skoru': 0.95, 'bodrum_riski': null,
      'poligon': [[0, 0], [4, 0], [4, 6.15], [0, 6.15]],
    });
    expect(o.olculenNetM2, 24.6);
    expect(o.poligon.length, 4);
  });

  test('İlan kontrol raporu: bulgular ve ajan araç izi', () {
    final k = IlanKontrol.fromJson({
      'yontem': 'llm',
      'aciklama': 'Metinde net 130 m² yazıyor.',
      'bulgular': [
        {'kod': 'metin_m2_asiyor', 'ciddiyet': 'yuksek', 'mesaj': 'x', 'kaynaklar': []}
      ],
      'iz': [
        {'arac': 'oda_olcumleri', 'girdi': {}, 'ozet': '2 sonuç'},
        {'arac': 'mevzuat_ara', 'girdi': {'sorgu': 'net alan'}, 'ozet': '3 sonuç'},
      ],
    });
    expect(k.araclar, ['oda_olcumleri', 'mevzuat_ara']);
    expect(IlanKontrol.fromJson({'yontem': 'kural', 'aciklama': '', 'bulgular': []}).araclar, isEmpty);
  });

  test('Kroki grupları: aynı oturumdaki odalar birlikte, oturumsuzlar ayrı', () {
    Olcum oda(int id, String tip, String? oturum, List<List<num>> p) => Olcum.fromJson({
          'id': id, 'mulk_id': 1, 'oda_tipi': tip, 'kaynak': 'ar_kose', 'durum': 'tamam', 'hata': null,
          'olculen_net_m2': 10, 'guven_skoru': 0.9, 'bodrum_riski': null, 'poligon': p, 'oturum': oturum,
        });
    final kare = [[0, 0], [3, 0], [3, 3], [0, 3]];
    final g = krokiGruplari([
      oda(1, 'salon', 'a', kare),
      oda(2, 'mutfak', 'a', [[3, 0], [5, 0], [5, 3], [3, 3]]),
      oda(3, 'banyo', null, kare),
      oda(4, 'diger', null, [[0, 0], [1, 0]]), // çizilemez
    ]);
    expect(g.map((x) => x.map((o) => o.id).toList()).toList(), [[1, 2], [3]]);
  });

  testWidgets('Ev krokisi çizilir', (tester) async {
    Olcum oda(int id, String tip, List<List<num>> p) => Olcum.fromJson({
          'id': id, 'mulk_id': 1, 'oda_tipi': tip, 'kaynak': 'ar_kose', 'durum': 'tamam', 'hata': null,
          'olculen_net_m2': 12.5, 'guven_skoru': 0.9, 'bodrum_riski': null, 'poligon': p, 'oturum': 'a',
        });
    await tester.pumpWidget(MaterialApp(
        theme: acikTema,
        home: Scaffold(
            body: SizedBox(
                height: 240,
                child: KatPlani(olcumler: [
                  oda(1, 'salon', [[0, 0], [5, 0], [5, 4], [0, 4]]),
                  oda(2, 'balkon', [[5, 0], [6.2, 0], [6.2, 4], [5, 4]]),
                ])))));
    expect(tester.takeException(), isNull);
  });

  testWidgets('Kat planı ve hukuki metin çizilir', (tester) async {
    final olcum = Olcum.fromJson({
      'id': 1, 'mulk_id': 2, 'oda_tipi': 'salon', 'kaynak': 'ar_kose', 'durum': 'tamam', 'hata': null,
      'olculen_net_m2': 20, 'guven_skoru': 0.95, 'bodrum_riski': null,
      'poligon': [[0, 0], [4, 0], [4, 5], [0, 5]],
    });
    await tester.pumpWidget(MaterialApp(
        theme: acikTema, home: Scaffold(body: SizedBox(height: 200, child: KatPlani(olcumler: [olcum])))));
    expect(find.byType(KatPlani), findsOneWidget);

    await tester.pumpWidget(MaterialApp(theme: koyuTema, home: const HukukiMetinEkrani(tur: HukukiMetin.kvkk)));
    expect(find.textContaining('KVKK'), findsWidgets);
  });
}
