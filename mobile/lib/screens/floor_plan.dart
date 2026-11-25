import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../api/models.dart';

/// Basit kat planı (FR-05, MVP): her odanın ölçülen poligonu aynı ölçekle yan yana çizilir.
/// Odalar arası gerçek konum (kapı hizalama) bir sonraki sürümde eklenecek (Teknik doküman 8.5).
class KatPlani extends StatelessWidget {
  const KatPlani({super.key, required this.olcumler});
  final List<Olcum> olcumler;

  @override
  Widget build(BuildContext context) {
    final cizilebilir = olcumler.where((o) => o.poligon.length >= 3).toList();
    if (cizilebilir.isEmpty) return const Center(child: Text('Çizilebilir oda poligonu yok.'));
    return CustomPaint(
      painter: _PlanCizici(cizilebilir, Theme.of(context).colorScheme),
      child: const SizedBox.expand(),
    );
  }
}

class _PlanCizici extends CustomPainter {
  _PlanCizici(this.odalar, this.renk);
  final List<Olcum> odalar;
  final ColorScheme renk;

  @override
  void paint(Canvas canvas, Size boyut) {
    const bosluk = 0.6; // metre
    // Her odayı kendi sınır kutusunun köşesine taşı ve yan yana diz.
    final kutular = <(List<Offset>, double, double)>[];
    for (final o in odalar) {
      final xs = o.poligon.map((p) => p[0]);
      final ys = o.poligon.map((p) => p[1]);
      final minX = xs.reduce(math.min), minY = ys.reduce(math.min);
      final noktalar = o.poligon.map((p) => Offset(p[0] - minX, p[1] - minY)).toList();
      kutular.add((noktalar, xs.reduce(math.max) - minX, ys.reduce(math.max) - minY));
    }
    final toplamGenislik = kutular.fold<double>(0, (t, k) => t + k.$2 + bosluk) - bosluk;
    final maxYukseklik = kutular.map((k) => k.$3).reduce(math.max);
    final olcek = math.min((boyut.width - 24) / toplamGenislik, (boyut.height - 40) / maxYukseklik);

    final dolgu = Paint()..color = renk.primaryContainer;
    final cizgi = Paint()
      ..color = renk.primary
      ..style = PaintingStyle.stroke
      ..strokeWidth = 2;
    var x = 12.0;
    for (var i = 0; i < kutular.length; i++) {
      final (noktalar, genislik, yukseklik) = kutular[i];
      final yol = Path()..addPolygon(noktalar.map((p) => Offset(x + p.dx * olcek, 12 + p.dy * olcek)).toList(), true);
      canvas.drawPath(yol, dolgu);
      canvas.drawPath(yol, cizgi);
      final yazi = TextPainter(
        text: TextSpan(
          text: '${odaTipleri[odalar[i].odaTipi] ?? 'Oda'}\n${odalar[i].olculenNetM2?.toStringAsFixed(1)} m²',
          style: TextStyle(color: renk.onPrimaryContainer, fontSize: 11),
        ),
        textAlign: TextAlign.center,
        textDirection: TextDirection.ltr,
      )..layout(maxWidth: math.max(40, genislik * olcek));
      yazi.paint(canvas,
          Offset(x + (genislik * olcek - yazi.width) / 2, 12 + (yukseklik * olcek - yazi.height) / 2));
      x += (genislik + bosluk) * olcek;
    }
  }

  @override
  bool shouldRepaint(covariant _PlanCizici eski) => eski.odalar != odalar;
}
