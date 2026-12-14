import 'dart:math' as math;

import 'package:dogruev/olcum_geometri.dart';
import 'package:flutter_test/flutter_test.dart';

/// Konumu (x, y, z) olan, yatayda [yaw] dönmüş ve [egim] kadar aşağı bakan kameranın sütun düzenli pozu.
List<double> kamera(double x, double y, double z, {double egim = 45, double yaw = 0}) {
  final e = egim * math.pi / 180, w = yaw * math.pi / 180;
  // İleri yön (-Z sütunu): yatay bileşen yaw'a göre, dikey bileşen aşağı.
  final ileri = [-math.sin(w) * math.cos(e), -math.sin(e), -math.cos(w) * math.cos(e)];
  return [1, 0, 0, 0, 0, 1, 0, 0, -ileri[0], -ileri[1], -ileri[2], 0, x, y, z, 1];
}

void main() {
  test('ekran ortası zeminle kesişir', () {
    final h = zemindeHedef(kamera(0, 1.5, 0, egim: 45), 0)!;
    expect(h.nokta[0], closeTo(0, 1e-9));
    expect(h.nokta[1], closeTo(-1.5, 1e-9)); // 45°: yükseklik kadar ileride
    expect(h.mesafe, closeTo(1.5 * math.sqrt2, 1e-9));
  });

  test('ufka bakarken ya da çok uzaktaysa hedef yok', () {
    expect(zemindeHedef(kamera(0, 1.5, 0, egim: 1), 0), isNull);
    expect(zemindeHedef(kamera(0, 1.5, 0, egim: 10), 0), isNull); // ~8,6 m > 8 m
  });

  test('duvar modu: eşya köşeyi kapatsa da 4x3 odayı bulur', () {
    // Her duvarın ortasına yakın iki nokta; köşelere hiç dokunulmuyor.
    final noktalar = [
      [1.0, 0.0], [3.0, 0.0], // alt duvar
      [4.0, 0.5], [4.0, 2.0], // sağ
      [3.5, 3.0], [0.5, 3.0], // üst
      [0.0, 2.5], [0.0, 1.0], // sol
    ];
    final k = duvarlardanKoseler(noktalar)!;
    expect(k.length, 4);
    expect(poligonAlani(k), closeTo(12, 1e-9));
    expect(k.first, [0.0, 0.0]);
  });

  test('paralel komşu duvarlar ve eksik nokta reddedilir', () {
    expect(duvarlardanKoseler([[0.0, 0.0], [1.0, 0.0], [2.0, 0.05], [3.0, 0.05], [0.0, 1.0], [0.0, 2.0]]), isNull);
    expect(duvarlardanKoseler([[0.0, 0.0], [1.0, 0.0], [1.0, 1.0]]), isNull);
  });
}
