import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:provider/provider.dart';

import '../api/api_client.dart';
import '../api/models.dart';
import '../widgets/common.dart';
import 'legal_screen.dart';
import 'listing_detail_screen.dart';
import 'moving_screen.dart';

/// Hesabım: tekliflerim, notlarım, öneri rızası ve KVKK hakları (veri indirme, hesap silme).
class HesabimEkrani extends StatelessWidget {
  const HesabimEkrani({super.key});

  @override
  Widget build(BuildContext context) {
    final api = context.watch<Api>();
    final ben = api.ben;
    void git(Widget w) => Navigator.push(context, MaterialPageRoute(builder: (_) => w));

    return Scaffold(
      appBar: AppBar(title: const Text('Hesabım')),
      body: ListView(children: [
        ListTile(
          leading: const CircleAvatar(child: Icon(Icons.person)),
          title: Text(ben?.adSoyad ?? ''),
          subtitle: Text(ben?.telefon ?? ''),
        ),
        const Divider(),
        ListTile(leading: const Icon(Icons.gavel), title: const Text('Tekliflerim'), onTap: () => git(const TekliflerimEkrani())),
        ListTile(
            leading: const Icon(Icons.sticky_note_2_outlined), title: const Text('Notlarım'), onTap: () => git(const NotlarimEkrani())),
        ListTile(
            leading: const Icon(Icons.local_shipping_outlined), title: const Text('Taşınma listesi'), onTap: () => git(const TasinmaEkrani())),
        const Divider(),
        SwitchListTile(
          secondary: const Icon(Icons.recommend_outlined),
          title: const Text('Kişiselleştirilmiş öneriler'),
          subtitle: const Text('İncelediğiniz ilanlar ve fotoğraflarda kalma süreniz, size uygun ilan önermek için '
              'kullanılır. Kapatırsanız toplanan veriler silinir.'),
          value: ben?.oneriRizasi ?? false,
          onChanged: (v) async {
            try {
              await api.hesapGuncelle(oneriRizasi: v);
            } catch (e) {
              if (context.mounted) hataGoster(context, e);
            }
          },
        ),
        ListTile(
          leading: const Icon(Icons.download_outlined),
          title: const Text('Verilerimi indir'),
          subtitle: const Text('Hakkınızda tuttuğumuz tüm veriler (KVKK md. 11)'),
          onTap: () async {
            try {
              final veri = await api.verilerimiIndir();
              final metin = const JsonEncoder.withIndent('  ').convert(veri);
              await Clipboard.setData(ClipboardData(text: metin));
              if (context.mounted) bilgiGoster(context, 'Verileriniz panoya kopyalandı.');
            } catch (e) {
              if (context.mounted) hataGoster(context, e);
            }
          },
        ),
        ListTile(
            leading: const Icon(Icons.privacy_tip_outlined),
            title: const Text('KVKK Aydınlatma Metni'),
            onTap: () => git(const HukukiMetinEkrani(tur: HukukiMetin.kvkk))),
        ListTile(
            leading: const Icon(Icons.article_outlined),
            title: const Text('Kullanım Koşulları'),
            onTap: () => git(const HukukiMetinEkrani(tur: HukukiMetin.kullanim))),
        const Divider(),
        ListTile(leading: const Icon(Icons.logout), title: const Text('Çıkış yap'), onTap: api.cikis),
        ListTile(
          leading: Icon(Icons.delete_forever, color: Theme.of(context).colorScheme.error),
          title: Text('Hesabımı sil', style: TextStyle(color: Theme.of(context).colorScheme.error)),
          onTap: () async {
            final onay = await showDialog<bool>(
              context: context,
              builder: (c) => AlertDialog(
                title: const Text('Hesabınız silinsin mi?'),
                content: const Text('Evleriniz, ölçümleriniz, ilanlarınız, fotoğraflarınız, notlarınız ve '
                    'açık teklifleriniz kalıcı olarak silinir. Bu işlem geri alınamaz.'),
                actions: [
                  TextButton(onPressed: () => Navigator.pop(c, false), child: const Text('Vazgeç')),
                  FilledButton(
                      style: FilledButton.styleFrom(backgroundColor: Theme.of(c).colorScheme.error),
                      onPressed: () => Navigator.pop(c, true),
                      child: const Text('Kalıcı olarak sil')),
                ],
              ),
            );
            if (onay != true) return;
            try {
              await api.hesabiSil();
            } catch (e) {
              if (context.mounted) hataGoster(context, e);
            }
          },
        ),
        const SizedBox(height: 24),
      ]),
    );
  }
}

class TekliflerimEkrani extends StatelessWidget {
  const TekliflerimEkrani({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Tekliflerim')),
      body: FutureBuilder<List<Teklif>>(
        future: context.read<Api>().tekliflerim(),
        builder: (context, snap) {
          if (snap.hasError) return BosDurum(ikon: Icons.error_outline, mesaj: '${snap.error}');
          if (!snap.hasData) return const Center(child: CircularProgressIndicator());
          if (snap.data!.isEmpty) return const BosDurum(ikon: Icons.gavel, mesaj: 'Henüz teklif vermediniz.');
          return ListView(children: [
            for (final t in snap.data!)
              ListTile(
                title: Text(tl(t.tutar)),
                subtitle: Text('${teklifDurumAdi[t.durum]}${t.iletisim != null ? ' · Satıcı: ${t.iletisim}' : ''}'),
                trailing: const Icon(Icons.chevron_right),
                onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => IlanDetayEkrani(ilanId: t.ilanId))),
              ),
          ]);
        },
      ),
    );
  }
}

class NotlarimEkrani extends StatelessWidget {
  const NotlarimEkrani({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Notlarım')),
      body: FutureBuilder<List<Not>>(
        future: context.read<Api>().notlarim(),
        builder: (context, snap) {
          if (snap.hasError) return BosDurum(ikon: Icons.error_outline, mesaj: '${snap.error}');
          if (!snap.hasData) return const Center(child: CircularProgressIndicator());
          if (snap.data!.isEmpty) {
            return const BosDurum(ikon: Icons.sticky_note_2_outlined, mesaj: 'İlanlara düştüğünüz notlar burada görünür.');
          }
          return ListView(children: [
            for (final n in snap.data!)
              ListTile(
                title: Text(n.metin),
                subtitle: Text('İlan #${n.ilanId}'),
                onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => IlanDetayEkrani(ilanId: n.ilanId))),
              ),
          ]);
        },
      ),
    );
  }
}
