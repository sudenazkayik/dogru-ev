import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:latlong2/latlong.dart';
import 'package:provider/provider.dart';

import '../api/api_client.dart';
import '../api/models.dart';
import '../widgets/common.dart';
import 'listing_detail_screen.dart';
import '../theme.dart';

/// OSM'nin ücretsiz karo sunucusu yoğun ticari kullanım için uygun değildir; üretimde bir karo sağlayıcısı
/// (MapTiler, Stadia vb.) adresi verilir:  --dart-define=HARITA_URL=https://.../{z}/{x}/{y}.png?key=...
const _haritaUrl = String.fromEnvironment('HARITA_URL', defaultValue: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png');

/// İlanları OpenStreetMap üzerinde gösterir; harita kaydırıldıkça görünen alandaki ilanlar yüklenir (FR-13).
class HaritaEkrani extends StatefulWidget {
  const HaritaEkrani({super.key});

  @override
  State<HaritaEkrani> createState() => _HaritaEkraniState();
}

class _HaritaEkraniState extends State<HaritaEkrani> {
  final _harita = MapController();
  List<IlanOzet> _ilanlar = [];
  Timer? _bekle;

  void _alanDegisti(MapCamera kamera) {
    _bekle?.cancel();
    _bekle = Timer(const Duration(milliseconds: 400), () async {
      final b = kamera.visibleBounds;
      try {
        final ilanlar = await context.read<Api>().ilanlar({
          'bbox': '${b.west},${b.south},${b.east},${b.north}',
          'boyut': 100,
        });
        if (mounted) setState(() => _ilanlar = ilanlar);
      } catch (e) {
        if (mounted) hataGoster(context, e);
      }
    });
  }

  @override
  void dispose() {
    _bekle?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final renk = Theme.of(context).colorScheme;
    return Scaffold(
      appBar: AppBar(title: const Text('Harita')),
      body: FlutterMap(
        mapController: _harita,
        options: MapOptions(
          initialCenter: const LatLng(41.015, 28.979),
          initialZoom: 11,
          onMapReady: () => _alanDegisti(_harita.camera),
          onPositionChanged: (kamera, _) => _alanDegisti(kamera),
        ),
        children: [
          TileLayer(
            urlTemplate: _haritaUrl,
            userAgentPackageName: 'tr.edu.trakya.dogruev',
          ),
          MarkerLayer(markers: [
            for (final i in _ilanlar)
              Marker(
                point: LatLng(i.enlem, i.boylam),
                width: 96,
                height: 36,
                child: GestureDetector(
                  onTap: () =>
                      Navigator.push(context, MaterialPageRoute(builder: (_) => IlanDetayEkrani(ilanId: i.id))),
                  child: Container(
                    alignment: Alignment.center,
                    decoration: BoxDecoration(
                      color: i.m2Onayli ? Palet.onay : renk.primary,
                      borderRadius: BorderRadius.circular(18),
                      boxShadow: const [BoxShadow(blurRadius: 4, color: Colors.black26)],
                    ),
                    child: Text(_kisa(i.fiyat),
                        style: TextStyle(
                            color: i.m2Onayli ? Colors.white : renk.onPrimary, fontWeight: FontWeight.bold)),
                  ),
                ),
              ),
          ]),
          const RichAttributionWidget(attributions: [TextSourceAttribution('OpenStreetMap katkıcıları')]),
        ],
      ),
    );
  }

  String _kisa(double fiyat) {
    if (fiyat >= 1e6) return '${(fiyat / 1e6).toStringAsFixed(fiyat >= 1e7 ? 0 : 1)} Mn ₺';
    if (fiyat >= 1e3) return '${(fiyat / 1e3).toStringAsFixed(0)} B ₺';
    return tl(fiyat);
  }
}
