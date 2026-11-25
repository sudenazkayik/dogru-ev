import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../api/api_client.dart';
import '../api/models.dart';
import '../widgets/common.dart';
import 'ar_capture.dart';

/// "Evimi Ölç": oda seçilir, AR ile köşeler işaretlenir ya da (AR yoksa) ölçüler elle girilir.
class OlcumEkrani extends StatefulWidget {
  const OlcumEkrani({super.key, required this.mulkId});
  final int mulkId;

  @override
  State<OlcumEkrani> createState() => _OlcumEkraniState();
}

class _OlcumEkraniState extends State<OlcumEkrani> {
  String _odaTipi = 'salon';
  bool _gonderiliyor = false;

  Future<void> _gonder(List<List<double>> koseler, String kaynak, {double? kameraYuksekligi}) async {
    setState(() => _gonderiliyor = true);
    try {
      final olcum = await context
          .read<Api>()
          .koseOlcumu(widget.mulkId, _odaTipi, koseler, kaynak: kaynak, kameraYuksekligi: kameraYuksekligi);
      if (!mounted) return;
      await showDialog(
        context: context,
        builder: (c) => AlertDialog(
          icon: Icon(kaynak == 'ar_kose' ? Icons.verified : Icons.edit_note, size: 40),
          title: Text('${odaTipleri[_odaTipi]}: ${m2(olcum.olculenNetM2!)}'),
          content: Text(kaynak == 'ar_kose'
              ? 'Ölçüm kaydedildi. Tüm odaları ölçünce ilanınız "Yapay Zekâ Onaylı m²" rozeti alır.'
              : 'Elle girilen ölçü kaydedildi. Elle girilen ölçüler onaylı m² rozeti kazandırmaz.'),
          actions: [FilledButton(onPressed: () => Navigator.pop(c), child: const Text('Tamam'))],
        ),
      );
      if (mounted) Navigator.pop(context, true);
    } catch (e) {
      if (mounted) hataGoster(context, e);
    } finally {
      if (mounted) setState(() => _gonderiliyor = false);
    }
  }

  Future<void> _arIleOlc() async {
    final sonuc = await Navigator.push<ArSonuc>(context, MaterialPageRoute(builder: (_) => const ArKoseEkrani()));
    if (sonuc != null) await _gonder(sonuc.koseler, 'ar_kose', kameraYuksekligi: sonuc.kameraYuksekligi);
  }

  Future<void> _elleGir() async {
    final en = TextEditingController(), boy = TextEditingController();
    final tamam = await showDialog<bool>(
      context: context,
      builder: (c) => AlertDialog(
        title: const Text('Ölçüleri elle girin'),
        content: Column(mainAxisSize: MainAxisSize.min, children: [
          const Text('Dikdörtgen oda için iç duvardan duvara ölçüler (metre).'),
          TextField(
              controller: en,
              keyboardType: const TextInputType.numberWithOptions(decimal: true),
              decoration: const InputDecoration(labelText: 'En (m)')),
          TextField(
              controller: boy,
              keyboardType: const TextInputType.numberWithOptions(decimal: true),
              decoration: const InputDecoration(labelText: 'Boy (m)')),
        ]),
        actions: [
          TextButton(onPressed: () => Navigator.pop(c, false), child: const Text('Vazgeç')),
          FilledButton(onPressed: () => Navigator.pop(c, true), child: const Text('Kaydet')),
        ],
      ),
    );
    if (tamam != true) return;
    final e = double.tryParse(en.text.replaceAll(',', '.'));
    final b = double.tryParse(boy.text.replaceAll(',', '.'));
    if (e == null || b == null || e <= 0 || b <= 0) {
      if (mounted) hataGoster(context, 'Geçerli ölçüler girin.');
      return;
    }
    await _gonder([
      [0, 0],
      [e, 0],
      [e, b],
      [0, b]
    ], 'elle');
  }

  @override
  Widget build(BuildContext context) {
    final tema = Theme.of(context);
    return Scaffold(
      appBar: AppBar(title: const Text('Evimi ölç')),
      body: AbsorbPointer(
        absorbing: _gonderiliyor,
        child: ListView(padding: const EdgeInsets.all(16), children: [
          Text('Hangi odayı ölçüyorsunuz?', style: tema.textTheme.titleMedium),
          const SizedBox(height: 8),
          Wrap(spacing: 8, runSpacing: 8, children: [
            for (final e in odaTipleri.entries)
              ChoiceChip(label: Text(e.value), selected: _odaTipi == e.key, onSelected: (_) => setState(() => _odaTipi = e.key)),
          ]),
          const SizedBox(height: 24),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Row(children: [
                  Icon(Icons.view_in_ar, color: tema.colorScheme.primary),
                  const SizedBox(width: 8),
                  Text('Kamerayla ölç (önerilen)', style: tema.textTheme.titleMedium),
                ]),
                const SizedBox(height: 8),
                const Text('1. Telefonu zemine doğru tutup yavaşça gezdirin; zemin algılanınca ızgara görünür.\n'
                    '2. Odanın köşelerine sırayla dokunun (saat yönünde veya tersine).\n'
                    '3. Eşyalar köşeyi kapatıyorsa, duvarın zeminle birleştiği en yakın noktaya dokunun.\n'
                    '4. Tüm köşeler bitince "Bitir"e basın.'),
                const SizedBox(height: 12),
                FilledButton.icon(
                  onPressed: _arIleOlc,
                  icon: const Icon(Icons.camera_alt_outlined),
                  label: const Text('Ölçüme başla'),
                ),
              ]),
            ),
          ),
          const SizedBox(height: 8),
          Card(
            child: ListTile(
              leading: const Icon(Icons.edit_note),
              title: const Text('Telefonum AR desteklemiyor'),
              subtitle: const Text('Ölçüleri elle girin. Elle girilen ölçüler onaylı rozet kazandırmaz.'),
              onTap: _elleGir,
            ),
          ),
          if (_gonderiliyor) const Padding(padding: EdgeInsets.all(16), child: LinearProgressIndicator()),
        ]),
      ),
    );
  }
}
