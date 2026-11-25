import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';

/// Taşınma kontrol listesi (FR-14). İş ortağı anlaşmaları yapılana kadar resmi kaynaklara yönlendirir.
class TasinmaEkrani extends StatefulWidget {
  const TasinmaEkrani({super.key});

  @override
  State<TasinmaEkrani> createState() => _TasinmaEkraniState();
}

class _Madde {
  final String baslik;
  final String aciklama;
  final String? link;
  bool tamam = false;
  _Madde(this.baslik, this.aciklama, [this.link]);
}

class _TasinmaEkraniState extends State<TasinmaEkrani> {
  final _maddeler = [
    _Madde('Tapu devri randevusu', 'Tapu işlemleri için Web Tapu üzerinden başvuru ve randevu.',
        'https://webtapu.tkgm.gov.tr'),
    _Madde('Zorunlu deprem sigortası (DASK)', 'Poliçe yeni malik adına yapılmalı; tapu devrinde istenir.',
        'https://www.dask.gov.tr'),
    _Madde('Elektrik, su, doğalgaz aboneliği', 'Eski abonelikleri kapatıp yeni abonelik açın. '
        'Pek çok dağıtım şirketi e-Devlet üzerinden işlem yapar.', 'https://www.turkiye.gov.tr'),
    _Madde('Adres değişikliği bildirimi', 'Taşındıktan sonra 20 iş günü içinde e-Devlet\'ten bildirilmelidir.',
        'https://www.turkiye.gov.tr'),
    _Madde('İnternet aboneliği nakli', 'Altyapı uygunluğunu yeni adres için sorgulayın.'),
    _Madde('Nakliye firması', 'En az üç firmadan yazılı teklif alın; sigortalı taşıma isteyin.'),
  ];

  @override
  Widget build(BuildContext context) {
    final biten = _maddeler.where((m) => m.tamam).length;
    return Scaffold(
      appBar: AppBar(title: const Text('Taşınma listesi')),
      body: ListView(children: [
        Padding(
          padding: const EdgeInsets.all(16),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text('$biten / ${_maddeler.length} tamamlandı'),
            const SizedBox(height: 8),
            LinearProgressIndicator(value: biten / _maddeler.length),
          ]),
        ),
        for (final m in _maddeler)
          CheckboxListTile(
            value: m.tamam,
            onChanged: (v) => setState(() => m.tamam = v ?? false),
            title: Text(m.baslik),
            subtitle: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(m.aciklama),
              if (m.link != null)
                TextButton.icon(
                  style: TextButton.styleFrom(padding: EdgeInsets.zero),
                  onPressed: () => launchUrl(Uri.parse(m.link!), mode: LaunchMode.externalApplication),
                  icon: const Icon(Icons.open_in_new, size: 16),
                  label: const Text('Resmi siteye git'),
                ),
            ]),
          ),
      ]),
    );
  }
}
