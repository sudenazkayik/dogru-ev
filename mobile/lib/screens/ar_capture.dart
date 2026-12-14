import 'dart:async';
import 'dart:math' as math;

import 'package:ar_flutter_plugin_2/ar_flutter_plugin.dart';
import 'package:ar_flutter_plugin_2/datatypes/config_planedetection.dart';
import 'package:ar_flutter_plugin_2/datatypes/hittest_result_types.dart';
import 'package:ar_flutter_plugin_2/managers/ar_anchor_manager.dart';
import 'package:ar_flutter_plugin_2/managers/ar_location_manager.dart';
import 'package:ar_flutter_plugin_2/managers/ar_object_manager.dart';
import 'package:ar_flutter_plugin_2/managers/ar_session_manager.dart';
import 'package:ar_flutter_plugin_2/models/ar_hittest_result.dart';
import 'package:flutter/material.dart';

import '../olcum_geometri.dart';

class ArSonuc {
  final List<List<double>> koseler; // metre, zemin düzleminde [x, z]
  final double? kameraYuksekligi;
  ArSonuc(this.koseler, this.kameraYuksekligi);
}

enum _Mod { kose, duvar }

const _kapanmaMesafesi = 0.2; // ilk noktaya bu kadar yakınsa oda kapanır (m)
const _uzakUyari = 4.0; // bundan uzak hedefte açı hatası büyür (m)

/// Ekran ortasındaki nişangâhla ölçüm. Kullanıcı zemine bir kez dokunur (zemin yüksekliği öğrenilir);
/// sonra nişangâhı köşeye getirip "Nokta ekle"ye basar. Parmak noktayı kapatmaz, dokunma isabeti gerekmez.
/// Hedef, kamera ışınının zemin düzlemiyle kesişimidir (eklentide ekran ortasından isabet testi yok).
/// Duvar modunda her duvarın dibinden iki nokta alınır, köşeler kesişimden hesaplanır (eşya köşeyi kapatınca).
class ArKoseEkrani extends StatefulWidget {
  const ArKoseEkrani({super.key});

  @override
  State<ArKoseEkrani> createState() => _ArKoseEkraniState();
}

class _ArKoseEkraniState extends State<ArKoseEkrani> {
  ARSessionManager? _oturum;
  Timer? _zamanlayici;
  final List<double> _zeminY = [];
  final List<List<double>> _noktalar = [];
  final List<double> _yukseklikler = [];
  ({List<double> nokta, double mesafe})? _hedef;
  _Mod _mod = _Mod.kose;

  double? get _zemin => _zeminY.isEmpty ? null : _zeminY.reduce((a, b) => a + b) / _zeminY.length;

  List<List<double>>? get _koseler => _mod == _Mod.kose
      ? (_noktalar.length >= 3 ? _noktalar : null)
      : duvarlardanKoseler(_noktalar);

  bool get _kapanacak =>
      _mod == _Mod.kose && _noktalar.length >= 3 && _hedef != null && mesafe(_hedef!.nokta, _noktalar.first) < _kapanmaMesafesi;

  @override
  void dispose() {
    _zamanlayici?.cancel();
    _oturum?.dispose();
    super.dispose();
  }

  void _olusturuldu(ARSessionManager oturum, ARObjectManager nesne, ARAnchorManager _, ARLocationManager __) {
    _oturum = oturum;
    oturum.onInitialize(showFeaturePoints: false, showPlanes: true, showWorldOrigin: false, handleTaps: true);
    nesne.onInitialize();
    oturum.onPlaneOrPointTap = _zemineDokunuldu;
    _zamanlayici = Timer.periodic(const Duration(milliseconds: 100), (_) => _hedefiGuncelle());
  }

  /// Dokunmalar yalnızca zemin yüksekliğini ayarlar; her dokunuş ortalamaya katılır.
  void _zemineDokunuldu(List<ARHitTestResult> sonuclar) {
    final zemin = sonuclar.where((s) => s.type == ARHitTestResultType.plane);
    if (zemin.isEmpty) return;
    setState(() => _zeminY.add(zemin.first.worldTransform.getTranslation().y));
  }

  Future<void> _hedefiGuncelle() async {
    final zemin = _zemin;
    final poz = await _oturum?.getCameraPose();
    if (!mounted || zemin == null || poz == null) return;
    setState(() => _hedef = zemindeHedef(poz.storage, zemin));
    final h = poz.getTranslation().y - zemin;
    if (h > 0.3 && h < 2.5) _yukseklikler.add(h);
  }

  void _noktaEkle() {
    final h = _hedef;
    if (h == null) return;
    if (_kapanacak) return _bitir();
    setState(() => _noktalar.add(h.nokta));
  }

  void _bitir() {
    final k = _koseler;
    if (k == null) return;
    // Yükseklik, ölçüm boyunca alınan değerlerin ortancası: tek bir takip sıçraması sonucu bozmaz.
    double? yukseklik;
    if (_yukseklikler.isNotEmpty) {
      final s = List.of(_yukseklikler)..sort();
      yukseklik = double.parse(s[s.length ~/ 2].toStringAsFixed(2));
    }
    Navigator.pop(context, ArSonuc(List.of(k), yukseklik));
  }

  String get _ipucu {
    if (_zemin == null) return 'Telefonu zemine doğru tutup gezdirin. Izgara görününce zemine bir kez dokunun.';
    if (_hedef == null) return 'Nişangâhı zemine indirin (ufka değil, yere bakın).';
    if (_kapanacak) return 'İlk noktaya geldiniz: "Odayı kapat"a basın.';
    if (_mod == _Mod.kose) {
      return _noktalar.isEmpty
          ? 'Nişangâhı bir köşeye getirip "Nokta ekle"ye basın.'
          : '${_noktalar.length} köşe. Sıradaki köşeye ilerleyin; bitirmek için ilk köşeye dönün.';
    }
    final duvar = _noktalar.length ~/ 2 + 1;
    return _noktalar.length.isEven
        ? '$duvar. duvar: duvarın dibinde görünen bir noktayı işaretleyin (köşe olması gerekmez).'
        : '$duvar. duvar: aynı duvarın dibinde, ilk noktadan en az 50 cm uzakta ikinci noktayı işaretleyin.';
  }

  @override
  Widget build(BuildContext context) {
    final hedef = _hedef;
    final son = _noktalar.isEmpty ? null : _noktalar.last;
    final k = _koseler;
    final renk = _kapanacak ? Colors.lightGreenAccent : (hedef == null ? Colors.white54 : Colors.white);
    return Scaffold(
      appBar: AppBar(title: const Text('Odayı ölçün')),
      body: Stack(children: [
        ARView(onARViewCreated: _olusturuldu, planeDetectionConfig: PlaneDetectionConfig.horizontal),
        Center(child: IgnorePointer(child: Icon(Icons.add_circle_outline, size: 44, color: renk))),
        Positioned(
          left: 12,
          right: 12,
          top: 12,
          child: Card(
            child: Padding(
              padding: const EdgeInsets.all(12),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                if (_noktalar.isEmpty)
                  SegmentedButton<_Mod>(
                    segments: const [
                      ButtonSegment(value: _Mod.kose, label: Text('Köşe'), icon: Icon(Icons.crop_square)),
                      ButtonSegment(value: _Mod.duvar, label: Text('Duvar'), icon: Icon(Icons.view_week_outlined)),
                    ],
                    selected: {_mod},
                    onSelectionChanged: (s) => setState(() => _mod = s.first),
                  ),
                const SizedBox(height: 6),
                Text(_ipucu),
                if (hedef != null)
                  Text(
                    [
                      if (son != null && (_mod == _Mod.kose || _noktalar.length.isOdd))
                        '${_mod == _Mod.kose ? 'Kenar' : 'Aralık'}: ${mesafe(son, hedef.nokta).toStringAsFixed(2)} m',
                      'Uzaklık: ${hedef.mesafe.toStringAsFixed(1)} m${hedef.mesafe > _uzakUyari ? ' — yaklaşın' : ''}',
                      if (k != null) 'Alan: ${poligonAlani(k).toStringAsFixed(1)} m²',
                    ].join(' · '),
                    style: Theme.of(context).textTheme.bodySmall,
                  ),
              ]),
            ),
          ),
        ),
        if (_noktalar.isNotEmpty)
          Positioned(
            right: 12,
            bottom: 12,
            child: Card(
              child: SizedBox.square(
                dimension: 140,
                child: CustomPaint(painter: _MiniPlan(_noktalar, hedef?.nokta, _mod == _Mod.duvar, k)),
              ),
            ),
          ),
      ]),
      bottomNavigationBar: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Row(children: [
            IconButton.outlined(
              tooltip: 'Son noktayı geri al',
              onPressed: _noktalar.isEmpty ? null : () => setState(_noktalar.removeLast),
              icon: const Icon(Icons.undo),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: FilledButton.icon(
                onPressed: hedef == null ? null : _noktaEkle,
                icon: Icon(_kapanacak ? Icons.check_circle : Icons.add_location_alt),
                label: Text(_kapanacak ? 'Odayı kapat' : 'Nokta ekle'),
              ),
            ),
            const SizedBox(width: 12),
            OutlinedButton(onPressed: k == null ? null : _bitir, child: const Text('Bitir')),
          ]),
        ),
      ),
    );
  }
}

/// Kuşbakışı plan: işaretlenen noktalar, hedefe canlı çizgi ve (duvar modunda) hesaplanan köşeler.
class _MiniPlan extends CustomPainter {
  _MiniPlan(this.noktalar, this.hedef, this.duvarModu, this.koseler);
  final List<List<double>> noktalar;
  final List<double>? hedef;
  final bool duvarModu;
  final List<List<double>>? koseler;

  @override
  void paint(Canvas canvas, Size size) {
    final hepsi = [...noktalar, if (hedef != null) hedef!, ...?koseler];
    final xs = hepsi.map((p) => p[0]), zs = hepsi.map((p) => p[1]);
    final minX = xs.reduce(math.min), minZ = zs.reduce(math.min);
    final olcek = (size.width - 20) / math.max(1.0, math.max(xs.reduce(math.max) - minX, zs.reduce(math.max) - minZ));
    Offset o(List<double> p) => Offset(10 + (p[0] - minX) * olcek, 10 + (p[1] - minZ) * olcek);

    final cizgi = Paint()
      ..color = Colors.brown
      ..strokeWidth = 2;
    if (koseler != null) {
      final yol = Path()..addPolygon(koseler!.map(o).toList(), true);
      canvas.drawPath(yol, Paint()..color = Colors.brown.withValues(alpha: 0.2));
      canvas.drawPath(yol, cizgi..style = PaintingStyle.stroke);
    }
    final adim = duvarModu ? 2 : 1;
    for (var i = 0; i + 1 < noktalar.length; i += adim) {
      canvas.drawLine(o(noktalar[i]), o(noktalar[i + 1]), cizgi);
    }
    if (hedef != null && (!duvarModu || noktalar.length.isOdd)) {
      canvas.drawLine(o(noktalar.last), o(hedef!), Paint()
        ..color = Colors.orange
        ..strokeWidth = 1.5);
    }
    for (final p in noktalar) {
      canvas.drawCircle(o(p), 3.5, Paint()..color = Colors.brown);
    }
    if (hedef != null) canvas.drawCircle(o(hedef!), 4, Paint()..color = Colors.orange);
  }

  @override
  bool shouldRepaint(_MiniPlan eski) => true;
}
