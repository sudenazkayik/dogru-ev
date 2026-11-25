import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../api/models.dart';
import '../theme.dart';

final _tl = NumberFormat.currency(locale: 'tr_TR', symbol: '₺', decimalDigits: 0);
final _m2 = NumberFormat('#,##0.#', 'tr_TR');

String tl(num deger) => _tl.format(deger);
String m2(num deger) => '${_m2.format(deger)} m²';

void hataGoster(BuildContext context, Object hata) {
  if (!context.mounted) return;
  ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(hata.toString())));
}

void bilgiGoster(BuildContext context, String mesaj) {
  if (!context.mounted) return;
  ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(mesaj)));
}

class OnayliRozet extends StatelessWidget {
  const OnayliRozet({super.key, this.kucuk = false});
  final bool kucuk;

  @override
  Widget build(BuildContext context) {
    return Chip(
      visualDensity: kucuk ? VisualDensity.compact : null,
      avatar: const Icon(Icons.verified, color: Colors.white, size: 18),
      label: const Text('Yapay Zekâ Onaylı m²', style: TextStyle(color: Colors.white)),
      backgroundColor: Palet.onay,
      side: BorderSide.none,
    );
  }
}

class BodrumUyari extends StatelessWidget {
  const BodrumUyari({super.key, this.itiraz = false});
  final bool itiraz;

  @override
  Widget build(BuildContext context) {
    return Chip(
      avatar: Icon(Icons.warning_amber, color: Palet.uyari, size: 18),
      label: Text(itiraz ? 'Bodrum riski (sahibi itiraz etti)' : 'Bodrum / zemin altı riski'),
      backgroundColor: Palet.uyari.withValues(alpha: 0.18),
      side: BorderSide.none,
    );
  }
}

class IlanKarti extends StatelessWidget {
  const IlanKarti({super.key, required this.ilan, required this.onTap});
  final IlanOzet ilan;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final tema = Theme.of(context);
    return Card(
      clipBehavior: Clip.antiAlias,
      margin: const EdgeInsets.symmetric(horizontal: 16, vertical: 6),
      child: InkWell(
        onTap: onTap,
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          AspectRatio(
            aspectRatio: 16 / 9,
            child: ilan.kapakUrl == null
                ? Container(
                    color: tema.colorScheme.surfaceContainerHighest,
                    child: const Icon(Icons.home_work_outlined, size: 48))
                : Image.network(ilan.kapakUrl!, fit: BoxFit.cover,
                    errorBuilder: (_, __, ___) => const Icon(Icons.broken_image_outlined)),
          ),
          Padding(
            padding: const EdgeInsets.all(12),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(tl(ilan.fiyat) + (ilan.tip == 'kiralik' ? ' / ay' : ''),
                  style: tema.textTheme.titleLarge?.copyWith(fontWeight: FontWeight.bold)),
              const SizedBox(height: 4),
              Text(ilan.baslik, maxLines: 1, overflow: TextOverflow.ellipsis),
              Text(
                  '${ilan.odaSayisi ?? ''}  ·  ${m2(ilan.m2Onayli ? ilan.olculenNetM2! : ilan.beyanNetM2)} net  ·  ${ilan.adres}',
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: tema.textTheme.bodySmall),
              if (ilan.m2Onayli || ilan.bodrumUyarisi)
                Wrap(spacing: 8, children: [
                  if (ilan.m2Onayli) const OnayliRozet(kucuk: true),
                  if (ilan.bodrumUyarisi) const BodrumUyari(),
                ]),
            ]),
          ),
        ]),
      ),
    );
  }
}

class BosDurum extends StatelessWidget {
  const BosDurum({super.key, required this.ikon, required this.mesaj, this.eylem});
  final IconData ikon;
  final String mesaj;
  final Widget? eylem;

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(32),
        child: Column(mainAxisSize: MainAxisSize.min, children: [
          Icon(ikon, size: 56, color: Theme.of(context).colorScheme.outline),
          const SizedBox(height: 12),
          Text(mesaj, textAlign: TextAlign.center),
          if (eylem != null) ...[const SizedBox(height: 16), eylem!],
        ]),
      ),
    );
  }
}
