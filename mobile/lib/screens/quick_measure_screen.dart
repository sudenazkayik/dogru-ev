import 'dart:convert';
import 'dart:io';

import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:path_provider/path_provider.dart';
import 'package:provider/provider.dart';

import '../api/api_client.dart';
import '../widgets/common.dart';
import 'ar_capture.dart';

/// Hızlı ölç: ev eklemeden oda ölçer. Saha testi için kayıtlar telefonda tutulur ve
/// eval/saha_sablonu.csv biçiminde dışa aktarılır (eval/olcum_analizi.py ile analiz edilir).
class HizliOlcumEkrani extends StatefulWidget {
  const HizliOlcumEkrani({super.key});

  @override
  State<HizliOlcumEkrani> createState() => _HizliOlcumEkraniState();
}

class _HizliOlcumEkraniState extends State<HizliOlcumEkrani> {
  final _konut = TextEditingController(text: 'K1');
  final _olcen = TextEditingController(text: 'A');
  List<Map<String, dynamic>> _kayitlar = [];
  bool _mesgul = false;

  Future<File> get _dosya async => File('${(await getApplicationDocumentsDirectory()).path}/saha_olcumleri.json');

  @override
  void initState() {
    super.initState();
    _oku();
  }

  Future<void> _oku() async {
    final f = await _dosya;
    if (!await f.exists()) return;
    final j = jsonDecode(await f.readAsString()) as Map<String, dynamic>;
    if (!mounted) return;
    setState(() {
      _konut.text = j['konut'] ?? _konut.text;
      _olcen.text = j['olcen'] ?? _olcen.text;
      _kayitlar = (j['kayitlar'] as List).cast<Map<String, dynamic>>();
    });
  }

  Future<void> _yaz() async => (await _dosya)
      .writeAsString(jsonEncode({'konut': _konut.text, 'olcen': _olcen.text, 'kayitlar': _kayitlar}));

  double? _sayi(String s) => double.tryParse(s.trim().replaceAll(',', '.'));

  Future<void> _olc() async {
    final api = context.read<Api>();
    final ar = await Navigator.push<ArSonuc>(context, MaterialPageRoute(builder: (_) => const ArKoseEkrani()));
    if (ar == null || !mounted) return;
    setState(() => _mesgul = true);
    try {
      final alan = await api.olcumOnizle(ar.koseler);
      if (!mounted) return;
      final konut = _konut.text.trim();
      final sonrakiOda = _kayitlar
              .where((k) => k['konut_id'] == konut)
              .map((k) => k['oda_id'] as int)
              .fold(0, (a, b) => a > b ? a : b) +
          1;
      final oda = TextEditingController(text: '$sonrakiOda');
      final lazer = TextEditingController();
      final kaydet = await showDialog<bool>(
        context: context,
        builder: (c) => AlertDialog(
          icon: const Icon(Icons.straighten, size: 40),
          title: Text(m2(alan)),
          content: Column(mainAxisSize: MainAxisSize.min, children: [
            TextField(
                controller: oda, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'Oda no')),
            TextField(
                controller: lazer,
                keyboardType: const TextInputType.numberWithOptions(decimal: true),
                decoration: const InputDecoration(labelText: 'Lazer ölçüsü m² (isteğe bağlı)')),
          ]),
          actions: [
            TextButton(onPressed: () => Navigator.pop(c, false), child: const Text('Kaydetme')),
            FilledButton(onPressed: () => Navigator.pop(c, true), child: const Text('Kaydet')),
          ],
        ),
      );
      if (kaydet != true) return;
      setState(() => _kayitlar.add({
            'konut_id': konut,
            'oda_id': int.tryParse(oda.text.trim()) ?? sonrakiOda,
            'olcen': _olcen.text.trim(),
            'yontem': 'ar_kose',
            'lazer_m2': _sayi(lazer.text),
            'olculen_m2': alan,
          }));
      await _yaz();
    } catch (e) {
      if (mounted) hataGoster(context, e);
    } finally {
      if (mounted) setState(() => _mesgul = false);
    }
  }

  Future<void> _lazerDuzenle(Map<String, dynamic> k) async {
    final c = TextEditingController(text: k['lazer_m2']?.toString() ?? '');
    final tamam = await showDialog<bool>(
      context: context,
      builder: (d) => AlertDialog(
        title: Text('${k['konut_id']} · Oda ${k['oda_id']}'),
        content: TextField(
            controller: c,
            autofocus: true,
            keyboardType: const TextInputType.numberWithOptions(decimal: true),
            decoration: const InputDecoration(labelText: 'Lazer ölçüsü m²')),
        actions: [
          TextButton(onPressed: () => Navigator.pop(d, false), child: const Text('Vazgeç')),
          FilledButton(onPressed: () => Navigator.pop(d, true), child: const Text('Kaydet')),
        ],
      ),
    );
    if (tamam != true) return;
    setState(() => k['lazer_m2'] = _sayi(c.text));
    await _yaz();
  }

  Future<void> _sil(Map<String, dynamic> k) async {
    setState(() => _kayitlar.remove(k));
    await _yaz();
  }

  Future<void> _disaAktar() async {
    String h(Object? v) => v == null ? '' : '$v';
    final satirlar = [
      'konut_id,oda_id,olcen,yontem,lazer_m2,olculen_m2',
      for (final k in _kayitlar)
        [k['konut_id'], k['oda_id'], k['olcen'], k['yontem'], k['lazer_m2'], k['olculen_m2']].map(h).join(','),
    ];
    final tarih = DateTime.now().toIso8601String().substring(0, 10);
    try {
      final yer = await FilePicker.saveFile(
          fileName: 'saha_$tarih.csv', bytes: utf8.encode('${satirlar.join('\n')}\n'), mimeType: 'text/csv');
      if (yer != null && mounted) bilgiGoster(context, '${_kayitlar.length} ölçüm dışa aktarıldı.');
    } catch (e) {
      if (mounted) hataGoster(context, e);
    }
  }

  String _ozet(Map<String, dynamic> k) {
    final olculen = (k['olculen_m2'] as num).toDouble();
    final lazer = (k['lazer_m2'] as num?)?.toDouble();
    if (lazer == null) return 'Ölçülen ${m2(olculen)} · lazer girmek için dokunun';
    final fark = (olculen - lazer) / lazer * 100;
    return 'Ölçülen ${m2(olculen)} · Lazer ${m2(lazer)} · ${fark >= 0 ? '+' : ''}${fark.toStringAsFixed(1)}%';
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Hızlı ölç'), actions: [
        IconButton(
            tooltip: 'CSV dışa aktar',
            icon: const Icon(Icons.file_download_outlined),
            onPressed: _kayitlar.isEmpty ? null : _disaAktar),
      ]),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: _mesgul ? null : _olc,
        icon: const Icon(Icons.view_in_ar),
        label: const Text('Odayı ölç'),
      ),
      body: ListView(padding: const EdgeInsets.fromLTRB(16, 8, 16, 96), children: [
        const Text('Ev eklemeden oda ölçer. Kayıtlar yalnızca bu telefonda tutulur ve rozet kazandırmaz.'),
        Row(children: [
          Expanded(
              child: TextField(
                  controller: _konut, onChanged: (_) => _yaz(), decoration: const InputDecoration(labelText: 'Konut kodu'))),
          const SizedBox(width: 16),
          Expanded(
              child: TextField(
                  controller: _olcen, onChanged: (_) => _yaz(), decoration: const InputDecoration(labelText: 'Ölçen'))),
        ]),
        if (_mesgul) const Padding(padding: EdgeInsets.symmetric(vertical: 16), child: LinearProgressIndicator()),
        const SizedBox(height: 8),
        for (final k in _kayitlar.reversed)
          Card(
            child: ListTile(
              title: Text('${k['konut_id']} · Oda ${k['oda_id']} · ${k['olcen']}'),
              subtitle: Text(_ozet(k)),
              onTap: () => _lazerDuzenle(k),
              trailing: IconButton(tooltip: 'Sil', icon: const Icon(Icons.delete_outline), onPressed: () => _sil(k)),
            ),
          ),
      ]),
    );
  }
}
