import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../api/models.dart';

/// Kroki grupları: aynı AR oturumunda ölçülen odalar ortak koordinattadır ve birlikte çizilir;
/// oturumu olmayan (ayrı ölçülmüş ya da elle girilmiş) her oda kendi grubudur.
List<List<Olcum>> krokiGruplari(List<Olcum> olcumler) {
  final gruplar = <String, List<Olcum>>{};
  for (final o in olcumler.where((o) => o.poligon.length >= 3)) {
    gruplar.putIfAbsent(o.oturum ?? 'tek-${o.id}', () => []).add(o);
  }
  return gruplar.values.toList();
}

/// Ev krokisi (FR-05): duvarlar kalın çizgi, her odada adı ve m², kenarlarda metre, köşede ölçek çubuğu.
/// Aynı oturumdaki odalar evdeki gerçek yerlerinde; farklı gruplar yan yana dizilir.
class KatPlani extends StatelessWidget {
  const KatPlani({super.key, required this.olcumler});
  final List<Olcum> olcumler;

  @override
  Widget build(BuildContext context) {
    final gruplar = krokiGruplari(olcumler);
    if (gruplar.isEmpty) return const Center(child: Text('Çizilebilir oda poligonu yok.'));
    return CustomPaint(
      painter: _KrokiCizici(gruplar, Theme.of(context).colorScheme),
      child: const SizedBox.expand(),
    );
  }
}

String _metre(double v) => v.toStringAsFixed(v < 10 ? 2 : 1).replaceAll('.', ',');

class _KrokiCizici extends CustomPainter {
  _KrokiCizici(this.gruplar, this.renk);
  final List<List<Olcum>> gruplar;
  final ColorScheme renk;

  void _yazi(Canvas canvas, String metin, Offset merkez, double boyut, Color renk, {bool kalin = false}) {
    final tp = TextPainter(
      text: TextSpan(
          text: metin, style: TextStyle(color: renk, fontSize: boyut, fontWeight: kalin ? FontWeight.w600 : null)),
      textAlign: TextAlign.center,
      textDirection: TextDirection.ltr,
    )..layout();
    tp.paint(canvas, merkez - Offset(tp.width / 2, tp.height / 2));
  }

  @override
  void paint(Canvas canvas, Size boyut) {
    const bosluk = 1.0; // gruplar arası (m)
    const kenarPay = 16.0, olcekCubugu = 22.0;
    final kutular = [
      for (final g in gruplar)
        () {
          final p = [for (final o in g) ...o.poligon];
          final xs = p.map((n) => n[0]), ys = p.map((n) => n[1]);
          return (minX: xs.reduce(math.min), minY: ys.reduce(math.min),
              g: xs.reduce(math.max) - xs.reduce(math.min), y: ys.reduce(math.max) - ys.reduce(math.min));
        }()
    ];
    final toplamGenislik = kutular.fold<double>(0, (t, k) => t + k.g + bosluk) - bosluk;
    final maxYukseklik = kutular.map((k) => k.y).reduce(math.max);
    final olcek = math.min((boyut.width - 2 * kenarPay) / math.max(toplamGenislik, 0.5),
        (boyut.height - 2 * kenarPay - olcekCubugu) / math.max(maxYukseklik, 0.5));

    final duvar = Paint()
      ..color = renk.onSurface
      ..style = PaintingStyle.stroke
      ..strokeJoin = StrokeJoin.miter;
    var x0 = kenarPay;
    for (var gi = 0; gi < gruplar.length; gi++) {
      final k = kutular[gi];
      Offset o(List<double> p) => Offset(x0 + (p[0] - k.minX) * olcek, kenarPay + (p[1] - k.minY) * olcek);
      for (final oda in gruplar[gi]) {
        final noktalar = oda.poligon.map(o).toList();
        final yol = Path()..addPolygon(noktalar, true);
        final balkon = oda.odaTipi == 'balkon';
        canvas.drawPath(yol, Paint()..color = balkon ? renk.surfaceContainerHighest : renk.primaryContainer);
        canvas.drawPath(yol, duvar..strokeWidth = balkon ? 1.5 : 3);
        // Kenar uzunlukları: kısa kenarlarda yazı sığmaz, atlanır.
        for (var i = 0; i < oda.poligon.length; i++) {
          final a = oda.poligon[i], b = oda.poligon[(i + 1) % oda.poligon.length];
          final uzunluk = math.sqrt(math.pow(a[0] - b[0], 2) + math.pow(a[1] - b[1], 2));
          if (uzunluk * olcek < 36) continue;
          _yazi(canvas, _metre(uzunluk), (o(a) + o(b)) / 2, 9, renk.onSurfaceVariant);
        }
        final merkez = noktalar.reduce((t, p) => t + p) / noktalar.length.toDouble();
        _yazi(canvas, '${odaTipleri[oda.odaTipi] ?? 'Oda'}\n${_metre(oda.olculenNetM2 ?? 0)} m²', merkez, 11,
            renk.onPrimaryContainer,
            kalin: true);
      }
      x0 += (k.g + bosluk) * olcek;
    }

    // Ölçek çubuğu: 1 m (oda küçük görünüyorsa 2 ya da 5 m).
    final metre = [1.0, 2.0, 5.0].firstWhere((m) => m * olcek >= 30, orElse: () => 5.0);
    final y = boyut.height - 8;
    final cubuk = Paint()
      ..color = renk.onSurface
      ..strokeWidth = 2;
    canvas.drawLine(Offset(kenarPay, y), Offset(kenarPay + metre * olcek, y), cubuk);
    canvas.drawLine(Offset(kenarPay, y - 4), Offset(kenarPay, y), cubuk);
    canvas.drawLine(Offset(kenarPay + metre * olcek, y - 4), Offset(kenarPay + metre * olcek, y), cubuk);
    _yazi(canvas, '${metre.toStringAsFixed(0)} m', Offset(kenarPay + metre * olcek + 16, y - 4), 10, renk.onSurface);
  }

  @override
  bool shouldRepaint(covariant _KrokiCizici eski) => eski.gruplar != gruplar;
}
