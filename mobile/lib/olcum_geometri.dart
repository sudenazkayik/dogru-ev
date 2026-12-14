import 'dart:math' as math;

/// AR ölçüm geometrisi. Noktalar zemin düzleminde [x, z], metre.

/// Kameranın baktığı yönün (ekran ortası) y = [zeminY] düzlemiyle kesişimi.
/// [kamera]: kamera pozunun Matrix4 saklama dizisi (sütun düzeni); kamera -Z yönüne bakar.
/// Kamera ufka ya da yukarı bakıyorsa veya nokta [maxMesafe]'den uzaksa null.
({List<double> nokta, double mesafe})? zemindeHedef(List<double> kamera, double zeminY, {double maxMesafe = 8}) {
  final ox = kamera[12], oy = kamera[13], oz = kamera[14];
  final dx = -kamera[8], dy = -kamera[9], dz = -kamera[10];
  final boy = math.sqrt(dx * dx + dy * dy + dz * dz);
  if (boy == 0 || dy / boy > -0.05) return null;
  final t = (zeminY - oy) / dy;
  if (t <= 0 || t * boy > maxMesafe) return null;
  return (nokta: [ox + t * dx, oz + t * dz], mesafe: t * boy);
}

double mesafe(List<double> a, List<double> b) => math.sqrt(math.pow(a[0] - b[0], 2) + math.pow(a[1] - b[1], 2));

double poligonAlani(List<List<double>> k) {
  var t = 0.0;
  for (var i = 0; i < k.length; i++) {
    final a = k[i], b = k[(i + 1) % k.length];
    t += a[0] * b[1] - b[0] * a[1];
  }
  return t.abs() / 2;
}

/// Duvar modu: her duvar için duvar dibinde iki nokta (sırayla [a1, b1, a2, b2, ...]).
/// Köşe i, duvar i ile duvar i+1'in kesişimidir. Böylece eşyanın kapattığı köşeye dokunmak gerekmez.
/// Komşu iki duvar neredeyse paralelse (< 15°) kesişim güvenilmez olduğundan null döner.
List<List<double>>? duvarlardanKoseler(List<List<double>> noktalar) {
  final n = noktalar.length ~/ 2;
  if (n < 3 || noktalar.length.isOdd) return null;
  final koseler = <List<double>>[];
  for (var i = 0; i < n; i++) {
    final p = noktalar[2 * i], q = noktalar[2 * i + 1];
    final r = noktalar[2 * ((i + 1) % n)], s = noktalar[2 * ((i + 1) % n) + 1];
    final d1 = [q[0] - p[0], q[1] - p[1]], d2 = [s[0] - r[0], s[1] - r[1]];
    final capraz = d1[0] * d2[1] - d1[1] * d2[0];
    final l1 = mesafe(p, q), l2 = mesafe(r, s);
    if (l1 < 0.1 || l2 < 0.1 || (capraz / (l1 * l2)).abs() < math.sin(15 * math.pi / 180)) return null;
    final t = ((r[0] - p[0]) * d2[1] - (r[1] - p[1]) * d2[0]) / capraz;
    koseler.add([p[0] + t * d1[0], p[1] + t * d1[1]]);
  }
  // Köşe i, duvar i'nin sonudur; ilk köşe olarak son duvarla ilk duvarın kesişimini başa al.
  return [koseler.last, ...koseler.take(n - 1)];
}
