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
