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

class ArSonuc {
  final List<List<double>> koseler; // metre, zemin düzleminde [x, z]
  final double? kameraYuksekligi;
  ArSonuc(this.koseler, this.kameraYuksekligi);
}

/// ARCore / ARKit ile zemin algılanır; kullanıcı oda köşelerine sırayla dokunur.
/// AR'nin dünya koordinatları metre cinsindendir, bu yüzden köşeler doğrudan oda poligonudur.
class ArKoseEkrani extends StatefulWidget {
  const ArKoseEkrani({super.key});

  @override
  State<ArKoseEkrani> createState() => _ArKoseEkraniState();
}

class _ArKoseEkraniState extends State<ArKoseEkrani> {
  ARSessionManager? _oturum;
  final List<List<double>> _koseler = [];
  final List<double> _zeminY = [];
  double? _kameraYuksekligi;
  String _ipucu = 'Telefonu zemine doğru tutup yavaşça gezdirin…';

  @override
  void dispose() {
    _oturum?.dispose();
    super.dispose();
  }

  void _olusturuldu(ARSessionManager oturum, ARObjectManager nesne, ARAnchorManager _, ARLocationManager __) {
    _oturum = oturum;
    oturum.onInitialize(showFeaturePoints: false, showPlanes: true, showWorldOrigin: false, handleTaps: true);
    nesne.onInitialize();
    oturum.onPlaneOrPointTap = _dokunuldu;
    setState(() => _ipucu = 'Zemin görününce odanın ilk köşesine dokunun.');
  }

  Future<void> _dokunuldu(List<ARHitTestResult> sonuclar) async {
    final zemin = sonuclar.where((s) => s.type == ARHitTestResultType.plane).toList();
    if (zemin.isEmpty) {
      setState(() => _ipucu = 'Zemin bulunamadı. Izgaranın göründüğü bir noktaya dokunun.');
      return;
    }
    final p = zemin.first.worldTransform.getTranslation();
    _zeminY.add(p.y);
    final kamera = await _oturum?.getCameraPose();
    if (kamera != null) {
      final ortZemin = _zeminY.reduce((a, b) => a + b) / _zeminY.length;
      _kameraYuksekligi = kamera.getTranslation().y - ortZemin;
    }
    setState(() {
      _koseler.add([p.x, p.z]);
      _ipucu = _koseler.length < 3
          ? '${_koseler.length}. köşe işaretlendi. Sıradaki köşeye dokunun.'
          : '${_koseler.length} köşe · yaklaşık ${_alan().toStringAsFixed(1)} m². Devam edin ya da "Bitir".';
    });
  }

  /// AR takibi kaydıysa yükseklik saçma çıkabilir; yalnızca makul değer gönderilir.
  double? _gecerliYukseklik() {
    final h = _kameraYuksekligi;
    return (h != null && h > 0.3 && h < 2.5) ? double.parse(h.toStringAsFixed(2)) : null;
  }

  double _alan() {
    var t = 0.0;
    for (var i = 0; i < _koseler.length; i++) {
      final a = _koseler[i], b = _koseler[(i + 1) % _koseler.length];
      t += a[0] * b[1] - b[0] * a[1];
    }
    return t.abs() / 2;
  }

  double _kenar(int i) {
    final a = _koseler[i], b = _koseler[(i + 1) % _koseler.length];
    return math.sqrt(math.pow(a[0] - b[0], 2) + math.pow(a[1] - b[1], 2));
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Köşeleri işaretleyin')),
      body: Stack(children: [
        ARView(onARViewCreated: _olusturuldu, planeDetectionConfig: PlaneDetectionConfig.horizontal),
        Positioned(
          left: 16,
          right: 16,
          top: 16,
          child: Card(
            child: Padding(
              padding: const EdgeInsets.all(12),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(_ipucu),
                if (_koseler.length >= 2)
                  Text('Son kenar: ${_kenar(_koseler.length - 2).toStringAsFixed(2)} m',
                      style: Theme.of(context).textTheme.bodySmall),
              ]),
            ),
          ),
        ),
      ]),
      bottomNavigationBar: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Row(children: [
            OutlinedButton.icon(
              onPressed: _koseler.isEmpty
                  ? null
                  : () => setState(() {
                        _koseler.removeLast();
                        _zeminY.removeLast();
                      }),
              icon: const Icon(Icons.undo),
              label: const Text('Geri al'),
            ),
            const Spacer(),
            FilledButton.icon(
              onPressed: _koseler.length < 3
                  ? null
                  : () => Navigator.pop(context, ArSonuc(List.of(_koseler), _gecerliYukseklik())),
              icon: const Icon(Icons.check),
              label: const Text('Bitir'),
            ),
          ]),
        ),
      ),
    );
  }
}
