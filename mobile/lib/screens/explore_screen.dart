import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../api/api_client.dart';
import '../api/models.dart';
import '../widgets/common.dart';
import 'listing_detail_screen.dart';

/// Ana sayfa: öneriler ve filtreli ilan listesi.
class KesfetEkrani extends StatefulWidget {
  const KesfetEkrani({super.key});

  @override
  State<KesfetEkrani> createState() => _KesfetEkraniState();
}

class _KesfetEkraniState extends State<KesfetEkrani> {
  String? _tip;
  bool _sadeceOnayli = false;
  String _siralama = 'yeni';
  late Future<(List<IlanOzet>, List<IlanOzet>)> _veri;

  @override
  void initState() {
    super.initState();
    _yukle();
  }

  void _yukle() {
    final api = context.read<Api>();
    _veri = () async {
      final sonuc = await Future.wait([
        api.oneriler().catchError((_) => <IlanOzet>[]),
        api.ilanlar({
          if (_tip != null) 'tip': _tip,
          if (_sadeceOnayli) 'sadece_onayli': true,
          'siralama': _siralama,
          'boyut': 50,
        }),
      ]);
      return (sonuc[0], sonuc[1]);
    }();
  }

  Future<void> _yenile() async {
    setState(_yukle);
    await _veri;
  }

  void _ac(IlanOzet ilan) =>
      Navigator.push(context, MaterialPageRoute(builder: (_) => IlanDetayEkrani(ilanId: ilan.id)));

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Keşfet')),
      body: RefreshIndicator(
        onRefresh: _yenile,
        child: FutureBuilder(
          future: _veri,
          builder: (context, snap) {
            if (snap.connectionState != ConnectionState.done) {
              return const Center(child: CircularProgressIndicator());
            }
            if (snap.hasError) {
              return ListView(children: [
                BosDurum(
                    ikon: Icons.cloud_off,
                    mesaj: snap.error.toString(),
                    eylem: FilledButton(onPressed: _yenile, child: const Text('Tekrar dene'))),
              ]);
            }
            final (oneriler, ilanlar) = snap.data!;
            return ListView(children: [
              _filtreler(),
              if (oneriler.isNotEmpty) ...[
                const Padding(
                  padding: EdgeInsets.fromLTRB(16, 8, 16, 0),
                  child: Text('Size önerilenler', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 16)),
                ),
                SizedBox(
                  height: 300,
                  child: ListView(
                    scrollDirection: Axis.horizontal,
                    children: [
                      for (final i in oneriler.take(10))
                        SizedBox(width: 300, child: IlanKarti(ilan: i, onTap: () => _ac(i))),
                    ],
                  ),
                ),
              ],
              const Padding(
                padding: EdgeInsets.fromLTRB(16, 8, 16, 0),
                child: Text('Tüm ilanlar', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 16)),
              ),
              if (ilanlar.isEmpty)
                const BosDurum(ikon: Icons.search_off, mesaj: 'Bu filtrelere uyan ilan yok.')
              else
                for (final i in ilanlar) IlanKarti(ilan: i, onTap: () => _ac(i)),
              const SizedBox(height: 24),
            ]);
          },
        ),
      ),
    );
  }

  Widget _filtreler() {
    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
      child: Row(children: [
        for (final (deger, ad) in [(null, 'Tümü'), ('satilik', 'Satılık'), ('kiralik', 'Kiralık')])
          Padding(
            padding: const EdgeInsets.only(right: 8),
            child: ChoiceChip(
              label: Text(ad),
              selected: _tip == deger,
              onSelected: (_) => setState(() {
                _tip = deger;
                _yukle();
              }),
            ),
          ),
        FilterChip(
          avatar: const Icon(Icons.verified, size: 18),
          label: const Text('Onaylı m²'),
          selected: _sadeceOnayli,
          onSelected: (v) => setState(() {
            _sadeceOnayli = v;
            _yukle();
          }),
        ),
        const SizedBox(width: 8),
        DropdownButton<String>(
          value: _siralama,
          underline: const SizedBox(),
          items: const [
            DropdownMenuItem(value: 'yeni', child: Text('En yeni')),
            DropdownMenuItem(value: 'fiyat_artan', child: Text('Fiyat (artan)')),
            DropdownMenuItem(value: 'fiyat_azalan', child: Text('Fiyat (azalan)')),
          ],
          onChanged: (v) => setState(() {
            _siralama = v!;
            _yukle();
          }),
        ),
      ]),
    );
  }
}
