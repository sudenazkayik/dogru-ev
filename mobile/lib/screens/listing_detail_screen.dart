import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:url_launcher/url_launcher.dart';

import '../api/api_client.dart';
import '../api/models.dart';
import '../widgets/common.dart';
import 'floor_plan.dart';
import 'moving_screen.dart';
import '../theme.dart';

class IlanDetayEkrani extends StatefulWidget {
  const IlanDetayEkrani({super.key, required this.ilanId});
  final int ilanId;

  @override
  State<IlanDetayEkrani> createState() => _IlanDetayEkraniState();
}

class _IlanDetayEkraniState extends State<IlanDetayEkrani> {
  late Future<IlanDetay> _ilan;
  late Future<List<Teklif>> _teklifler;
  late Future<Degerleme> _degerleme;
  late Future<List<Not>> _notlar;

  // Öneri motoru için davranış olayları (yalnızca rıza varsa gönderilir).
  final _acilis = DateTime.now();
  final List<Map<String, dynamic>> _olaylar = [];
  DateTime _sayfaBaslangic = DateTime.now();
  String? _sayfaEtiketi;

  late final Api _api;

  @override
  void initState() {
    super.initState();
    _api = context.read<Api>();
    _yukle();
  }

  void _yukle() {
    final api = _api;
    _ilan = api.ilan(widget.ilanId);
    _teklifler = api.ilanTeklifleri(widget.ilanId);
    _degerleme = api.degerleme(widget.ilanId);
    _notlar = api.notlarim(ilanId: widget.ilanId);
  }

  void _galeriSayfasi(String? etiket) {
    _galeriKaydet();
    _sayfaEtiketi = etiket;
    _sayfaBaslangic = DateTime.now();
  }

  void _galeriKaydet() {
    final sure = DateTime.now().difference(_sayfaBaslangic).inMilliseconds / 1000;
    if (_sayfaEtiketi != null && sure >= 1) {
      _olaylar.add({'ilan_id': widget.ilanId, 'olay_turu': 'galeri_durma', 'etiket': _sayfaEtiketi, 'sure_sn': sure});
    }
  }

  @override
  void dispose() {
    _galeriKaydet();
    final sure = DateTime.now().difference(_acilis).inMilliseconds / 1000;
    _olaylar.add({'ilan_id': widget.ilanId, 'olay_turu': 'ilan_acma', 'sure_sn': sure.clamp(0, 3600)});
    _api.olayGonder(_olaylar);
    super.dispose();
  }

  Future<void> _yenile() async {
    setState(_yukle);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: FutureBuilder<IlanDetay>(
        future: _ilan,
        builder: (context, snap) {
          if (snap.hasError) {
            return Scaffold(appBar: AppBar(), body: BosDurum(ikon: Icons.error_outline, mesaj: snap.error.toString()));
          }
          if (!snap.hasData) return const Center(child: CircularProgressIndicator());
          final ilan = snap.data!;
          return RefreshIndicator(
            onRefresh: _yenile,
            child: CustomScrollView(slivers: [
              SliverAppBar(
                expandedHeight: ilan.medya.isEmpty ? null : 280,
                pinned: true,
                actions: [
                  if (!ilan.benimIlanim)
                    IconButton(
                        tooltip: 'Gerçeği yansıtmıyor',
                        icon: const Icon(Icons.flag_outlined),
                        onPressed: () => _bildir(ilan)),
                ],
                flexibleSpace: ilan.medya.isEmpty ? null : FlexibleSpaceBar(background: _galeri(ilan)),
              ),
              SliverList.list(children: [
                _ozet(ilan),
                if (ilan.olcumler.isNotEmpty) _olcumler(ilan),
                _degerlemeKarti(),
                _teklifBolumu(ilan),
                if (!ilan.benimIlanim) _notBolumu(ilan),
                if (ilan.benimIlanim) _sahipIslemleri(ilan),
                const SizedBox(height: 32),
              ]),
            ]),
          );
        },
      ),
    );
  }

  Widget _galeri(IlanDetay ilan) {
    final fotolar = ilan.medya.where((m) => m.url != null).toList();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_sayfaEtiketi == null && fotolar.isNotEmpty) _galeriSayfasi(fotolar.first.etiket);
    });
    return PageView.builder(
      itemCount: fotolar.length,
      onPageChanged: (i) => _galeriSayfasi(fotolar[i].etiket),
      itemBuilder: (_, i) => Image.network(fotolar[i].url!,
          fit: BoxFit.cover, errorBuilder: (_, __, ___) => const Center(child: Icon(Icons.broken_image_outlined))),
    );
  }

  Widget _ozet(IlanDetay ilan) {
    final tema = Theme.of(context);
    final netAlan = ilan.m2Onayli ? ilan.olculenNetM2! : ilan.beyanNetM2;
    return Padding(
      padding: const EdgeInsets.all(16),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text(tl(ilan.fiyat) + (ilan.tip == 'kiralik' ? ' / ay' : ''),
            style: tema.textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.bold)),
        const SizedBox(height: 4),
        Text(ilan.baslik, style: tema.textTheme.titleMedium),
        Text(ilan.adres, style: tema.textTheme.bodySmall),
        const SizedBox(height: 8),
        Wrap(spacing: 8, runSpacing: 4, children: [
          if (ilan.m2Onayli) const OnayliRozet(),
          if (ilan.bodrumUyarisi) BodrumUyari(itiraz: ilan.bodrumItiraz),
          if (ilan.belgeDogrulandi)
            const Chip(avatar: Icon(Icons.description_outlined, size: 18), label: Text('Belge doğrulandı')),
          if (ilan.brutDogrulanmadi)
            const Chip(avatar: Icon(Icons.help_outline, size: 18), label: Text('Brüt alan doğrulanmadı')),
        ]),
        const SizedBox(height: 8),
        Table(children: [
          _satir('Net alan', m2(netAlan) + (ilan.m2Onayli ? ' (ölçüldü)' : ' (beyan)')),
          if (ilan.beyanBrutM2 != null) _satir('Brüt alan', m2(ilan.beyanBrutM2!)),
          if (ilan.odaSayisi != null) _satir('Oda', ilan.odaSayisi!),
          if (ilan.katNo != null) _satir('Kat', '${ilan.katNo}'),
          if (ilan.binaYasi != null) _satir('Bina yaşı', '${ilan.binaYasi}'),
        ]),
        if (!ilan.m2Onayli && ilan.olculenNetM2 == null)
          Padding(
            padding: const EdgeInsets.only(top: 8),
            child: Text('Bu ilanın metrekaresi ölçülmedi; alan ilan sahibinin beyanıdır.',
                style: tema.textTheme.bodySmall?.copyWith(color: tema.colorScheme.error)),
          ),
        if (ilan.aciklama != null && ilan.aciklama!.isNotEmpty) ...[
          const SizedBox(height: 12),
          Text(ilan.aciklama!),
        ],
      ]),
    );
  }

  TableRow _satir(String a, String b) => TableRow(children: [
        Padding(padding: const EdgeInsets.symmetric(vertical: 3), child: Text(a)),
        Padding(
            padding: const EdgeInsets.symmetric(vertical: 3),
            child: Text(b, style: const TextStyle(fontWeight: FontWeight.w600))),
      ]);

  Widget _olcumler(IlanDetay ilan) {
    return Card(
      margin: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
      child: ExpansionTile(
        leading: const Icon(Icons.square_foot),
        title: const Text('Oda ölçümleri ve kat planı'),
        subtitle: Text('${ilan.olcumler.length} oda'),
        children: [
          SizedBox(height: 220, child: KatPlani(olcumler: ilan.olcumler)),
          for (final o in ilan.olcumler)
            ListTile(
              dense: true,
              title: Text(odaTipleri[o.odaTipi] ?? o.odaTipi ?? 'Oda'),
              trailing: Text(m2(o.olculenNetM2 ?? 0)),
              subtitle: o.guvenSkoru == null ? null : Text('Güven: %${(o.guvenSkoru! * 100).round()}'),
            ),
        ],
      ),
    );
  }

  Widget _degerlemeKarti() {
    return Card(
      margin: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: FutureBuilder<Degerleme>(
          future: _degerleme,
          builder: (context, snap) {
            final tema = Theme.of(context);
            if (snap.hasError) {
              return ListTile(
                  contentPadding: EdgeInsets.zero,
                  leading: const Icon(Icons.insights),
                  title: const Text('Fiyat tahmini'),
                  subtitle: Text(snap.error.toString()));
            }
            if (!snap.hasData) return const LinearProgressIndicator();
            final d = snap.data!;
            return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Row(children: [
                const Icon(Icons.insights),
                const SizedBox(width: 8),
                Text('Tahmini değer', style: tema.textTheme.titleMedium),
              ]),
              const SizedBox(height: 8),
              Text('${tl(d.alt)} – ${tl(d.ust)}',
                  style: tema.textTheme.titleLarge?.copyWith(fontWeight: FontWeight.bold)),
              const SizedBox(height: 8),
              Text(
                  d.yontem == 'emsal'
                      ? 'Yakındaki ${d.emsalSayisi} benzer ilanın ortalaması: ${tl(d.taban)}'
                      : 'Bölge ortalaması: ${tl(d.taban)}',
                  style: tema.textTheme.bodySmall),
              for (final k in d.katkilar)
                if (k.tl.abs() >= 1)
                  Text('${k.ozellik}: ${k.tl >= 0 ? '+' : '−'}${tl(k.tl.abs())}',
                      style: TextStyle(color: k.tl >= 0 ? Palet.onay : tema.colorScheme.error)),
              const SizedBox(height: 8),
              Text(d.uyari, style: tema.textTheme.bodySmall?.copyWith(fontStyle: FontStyle.italic)),
            ]);
          },
        ),
      ),
    );
  }

  Widget _teklifBolumu(IlanDetay ilan) {
    final api = context.read<Api>();
    return Card(
      margin: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: FutureBuilder<List<Teklif>>(
          future: _teklifler,
          builder: (context, snap) {
            final teklifler = snap.data ?? [];
            return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Row(children: [
                const Icon(Icons.gavel),
                const SizedBox(width: 8),
                Expanded(child: Text('Açık teklifler', style: Theme.of(context).textTheme.titleMedium)),
                if (!ilan.benimIlanim) FilledButton(onPressed: () => _teklifVer(ilan), child: const Text('Teklif ver')),
              ]),
              const Text('Teklifler bağlayıcı değildir; kimlikler gizlidir.', style: TextStyle(fontSize: 12)),
              if (snap.connectionState != ConnectionState.done) const LinearProgressIndicator(),
              if (snap.connectionState == ConnectionState.done && teklifler.isEmpty)
                const Padding(padding: EdgeInsets.only(top: 8), child: Text('Henüz teklif yok.')),
              for (final t in teklifler)
                ListTile(
                  contentPadding: EdgeInsets.zero,
                  title: Text(tl(t.tutar)),
                  subtitle: Text('${t.benim ? 'Sizin teklifiniz' : t.aliciTakmaAd} · ${teklifDurumAdi[t.durum]}'),
                  trailing: _teklifEylemleri(ilan, t, api),
                ),
            ]);
          },
        ),
      ),
    );
  }

  Widget? _teklifEylemleri(IlanDetay ilan, Teklif t, Api api) {
    Future<void> degistir(String durum) async {
      try {
        await api.teklifDurumu(t.id, durum);
        setState(() => _teklifler = api.ilanTeklifleri(widget.ilanId));
      } catch (e) {
        if (mounted) hataGoster(context, e);
      }
    }

    if (t.iletisim != null) {
      return IconButton(
          tooltip: 'Ara', icon: const Icon(Icons.phone), onPressed: () => launchUrl(Uri.parse('tel:${t.iletisim}')));
    }
    final acik = t.durum == 'beklemede' || t.durum == 'goruldu';
    if (ilan.benimIlanim && acik) {
      return Row(mainAxisSize: MainAxisSize.min, children: [
        IconButton(tooltip: 'Reddet', icon: const Icon(Icons.close), onPressed: () => degistir('ret')),
        IconButton(tooltip: 'Görüşmeye açığım', icon: const Icon(Icons.check), onPressed: () => degistir('kabul')),
      ]);
    }
    if (t.benim && acik) {
      return TextButton(onPressed: () => degistir('geri_cekildi'), child: const Text('Geri çek'));
    }
    return null;
  }

  Future<void> _teklifVer(IlanDetay ilan) async {
    final kontrol = TextEditingController();
    final tutar = await showDialog<double>(
      context: context,
      builder: (c) => AlertDialog(
        title: const Text('Teklif ver'),
        content: Column(mainAxisSize: MainAxisSize.min, children: [
          TextField(
            controller: kontrol,
            autofocus: true,
            keyboardType: TextInputType.number,
            decoration: InputDecoration(labelText: 'Tutar (₺)', helperText: 'İlan fiyatı: ${tl(ilan.fiyat)}'),
          ),
          const SizedBox(height: 8),
          const Text(
              'Teklif bağlayıcı değildir, para alınmaz. Satıcı kabul ederse telefon numaralarınız '
              'karşılıklı paylaşılır.',
              style: TextStyle(fontSize: 12)),
        ]),
        actions: [
          TextButton(onPressed: () => Navigator.pop(c), child: const Text('Vazgeç')),
          FilledButton(
              onPressed: () => Navigator.pop(c, double.tryParse(kontrol.text.replaceAll('.', '').replaceAll(',', '.'))),
              child: const Text('Gönder')),
        ],
      ),
    );
    if (tutar == null || tutar <= 0 || !mounted) return;
    final api = context.read<Api>();
    try {
      await api.teklifVer(ilan.id, tutar);
      setState(() => _teklifler = api.ilanTeklifleri(widget.ilanId));
      if (mounted) bilgiGoster(context, 'Teklifiniz iletildi.');
    } catch (e) {
      if (mounted) hataGoster(context, e);
    }
  }

  Widget _notBolumu(IlanDetay ilan) {
    final api = context.read<Api>();
    return Card(
      margin: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: FutureBuilder<List<Not>>(
          future: _notlar,
          builder: (context, snap) {
            return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Row(children: [
                const Icon(Icons.sticky_note_2_outlined),
                const SizedBox(width: 8),
                Expanded(child: Text('Notlarım', style: Theme.of(context).textTheme.titleMedium)),
                IconButton(icon: const Icon(Icons.add), onPressed: () => _notEkle(api)),
              ]),
              const Text('Yalnızca siz görürsünüz.', style: TextStyle(fontSize: 12)),
              for (final n in snap.data ?? <Not>[])
                ListTile(
                  contentPadding: EdgeInsets.zero,
                  title: Text(n.metin),
                  trailing: IconButton(
                      icon: const Icon(Icons.delete_outline),
                      onPressed: () async {
                        await api.notSil(n.id);
                        setState(() => _notlar = api.notlarim(ilanId: widget.ilanId));
                      }),
                ),
            ]);
          },
        ),
      ),
    );
  }

  Future<void> _notEkle(Api api) async {
    final kontrol = TextEditingController();
    final metin = await showDialog<String>(
      context: context,
      builder: (c) => AlertDialog(
        title: const Text('Not ekle'),
        content: TextField(
            controller: kontrol,
            autofocus: true,
            maxLines: 3,
            decoration: const InputDecoration(hintText: 'Balkon küçük, kombi yeni...')),
        actions: [
          TextButton(onPressed: () => Navigator.pop(c), child: const Text('Vazgeç')),
          FilledButton(onPressed: () => Navigator.pop(c, kontrol.text.trim()), child: const Text('Kaydet')),
        ],
      ),
    );
    if (metin == null || metin.isEmpty) return;
    try {
      await api.notEkle(widget.ilanId, metin);
      setState(() => _notlar = api.notlarim(ilanId: widget.ilanId));
    } catch (e) {
      if (mounted) hataGoster(context, e);
    }
  }

  Future<void> _bildir(IlanDetay ilan) async {
    const nedenler = {
      'm2_yanlis': 'Metrekare yanlış',
      'bodrum': 'Bodrum / zemin altı gizlenmiş',
      'fotograf': 'Fotoğraflar bu eve ait değil',
      'fiyat': 'Fiyat yanıltıcı',
      'satilmis': 'Ev satılmış / kiralanmış',
      'diger': 'Diğer',
    };
    final neden = await showModalBottomSheet<String>(
      context: context,
      builder: (c) => SafeArea(
        child: Column(mainAxisSize: MainAxisSize.min, children: [
          const ListTile(title: Text('Bu ilan gerçeği yansıtmıyor çünkü:')),
          for (final e in nedenler.entries) ListTile(title: Text(e.value), onTap: () => Navigator.pop(c, e.key)),
        ]),
      ),
    );
    if (neden == null || !mounted) return;
    try {
      await context.read<Api>().bildir(ilan.id, neden, null);
      if (mounted) bilgiGoster(context, 'Bildiriminiz alındı. Teşekkürler.');
    } catch (e) {
      if (mounted) hataGoster(context, e);
    }
  }

  Future<void> _kontrolGoster(IlanDetay ilan) async {
    final IlanKontrol sonuc;
    try {
      sonuc = await context.read<Api>().ilanKontrol(ilan.id);
    } catch (e) {
      if (mounted) hataGoster(context, e);
      return;
    }
    if (!mounted) return;
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (context) => DraggableScrollableSheet(
        expand: false,
        initialChildSize: 0.7,
        builder: (context, kaydir) => ListView(
          controller: kaydir,
          padding: const EdgeInsets.fromLTRB(16, 0, 16, 24),
          children: [
            Text('İlan kontrolü', style: Theme.of(context).textTheme.titleLarge),
            const SizedBox(height: 8),
            Text(sonuc.aciklama),
            const SizedBox(height: 8),
            for (final b in sonuc.bulgular) _bulguKarti(b),
            if (sonuc.araclar.isNotEmpty)
              Wrap(spacing: 6, runSpacing: 6, children: [
                for (final a in sonuc.araclar)
                  Chip(
                    visualDensity: VisualDensity.compact,
                    avatar: const Icon(Icons.manage_search, size: 16),
                    label: Text(const {
                          'mevzuat_ara': 'Mevzuat',
                          'oda_olcumleri': 'Oda ölçümleri',
                          'belge_durumu': 'Belge',
                          'fiyat_karsilastir': 'Emsal fiyat',
                        }[a] ??
                        a),
                  ),
              ]),
            const SizedBox(height: 8),
            Text(
              sonuc.yontem == 'llm'
                  ? 'Açıklama yapay zekâ tarafından mevzuata dayanılarak yazıldı; bulgular ölçüm kurallarından gelir.'
                  : 'Bulgular ölçüm kurallarından gelir; maddeler mevzuat derleminden alınmıştır.',
              style: Theme.of(context).textTheme.bodySmall,
            ),
          ],
        ),
      ),
    );
  }

  Widget _bulguKarti(Bulgu b) {
    final (ikon, renk) = switch (b.ciddiyet) {
      'yuksek' => (Icons.error_outline, Theme.of(context).colorScheme.error),
      'orta' => (Icons.warning_amber_rounded, Palet.uyari),
      _ => (Icons.info_outline, Theme.of(context).colorScheme.primary),
    };
    return Card(
      child: ExpansionTile(
        leading: Icon(ikon, color: renk),
        title: Text(b.mesaj),
        shape: const Border(),
        children: [
          for (final k in b.kaynaklar)
            ListTile(
              title: Text(k.baslik),
              subtitle: Text('${k.metin}\n\n${k.kaynak}'),
              isThreeLine: true,
            ),
        ],
      ),
    );
  }

  Widget _sahipIslemleri(IlanDetay ilan) {
    final api = context.read<Api>();
    Future<void> islem(Future<void> Function() f, String mesaj) async {
      try {
        await f();
        if (mounted) bilgiGoster(context, mesaj);
        _yenile();
      } catch (e) {
        if (mounted) hataGoster(context, e);
      }
    }

    return Card(
      margin: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
      child: Column(children: [
        const ListTile(leading: Icon(Icons.manage_accounts_outlined), title: Text('İlan sahibi işlemleri')),
        ListTile(
          leading: const Icon(Icons.fact_check_outlined),
          title: const Text('İlanımı kontrol et'),
          subtitle: const Text('Açıklamanızı ölçümle ve mevzuatla karşılaştırır.'),
          onTap: () => _kontrolGoster(ilan),
        ),
        if (ilan.bodrumUyarisi && !ilan.bodrumItiraz)
          ListTile(
            leading: const Icon(Icons.report_gmailerrorred),
            title: const Text('Bodrum uyarısına itiraz et'),
            subtitle: const Text('İtirazınız, yüklediğiniz belgelerle birlikte incelenir.'),
            onTap: () => islem(() => api.bodrumItiraz(ilan.id), 'İtirazınız alındı.'),
          ),
        if (ilan.durum == 'aktif')
          ListTile(
            leading: const Icon(Icons.pause_circle_outline),
            title: const Text('Yayından kaldır'),
            onTap: () => islem(() => api.ilanGuncelle(ilan.id, {'durum': 'pasif'}), 'İlan yayından kaldırıldı.'),
          ),
        if (ilan.durum == 'pasif')
          ListTile(
            leading: const Icon(Icons.play_circle_outline),
            title: const Text('Yeniden yayınla'),
            onTap: () => islem(() => api.ilanGuncelle(ilan.id, {'durum': 'aktif'}), 'İlan yayında.'),
          ),
        if (ilan.durum != 'satildi')
          ListTile(
            leading: const Icon(Icons.sell_outlined),
            title: Text(ilan.tip == 'kiralik' ? 'Kiralandı olarak işaretle' : 'Satıldı olarak işaretle'),
            onTap: () async {
              await islem(() => api.ilanGuncelle(ilan.id, {'durum': 'satildi'}), 'Tebrikler!');
              if (mounted) {
                Navigator.push(context, MaterialPageRoute(builder: (_) => const TasinmaEkrani()));
              }
            },
          ),
        if (ilan.durum != 'incelemede')
          ListTile(
            leading: Icon(Icons.delete_outline, color: Theme.of(context).colorScheme.error),
            title: Text('İlanı sil', style: TextStyle(color: Theme.of(context).colorScheme.error)),
            onTap: () async {
              final evet = await showDialog<bool>(
                context: context,
                builder: (c) => AlertDialog(
                  title: const Text('İlan silinsin mi?'),
                  content: const Text('İlan, gelen teklifler ve notlar kalıcı olarak silinir. Geri alınamaz. '
                      'Geçici olarak gizlemek için "Yayından kaldır"ı kullanın.'),
                  actions: [
                    TextButton(onPressed: () => Navigator.pop(c, false), child: const Text('Vazgeç')),
                    FilledButton(onPressed: () => Navigator.pop(c, true), child: const Text('Sil')),
                  ],
                ),
              );
              if (evet != true) return;
              try {
                await api.ilanSil(ilan.id);
                if (!mounted) return;
                bilgiGoster(context, 'İlan silindi.');
                Navigator.pop(context);
              } catch (e) {
                if (mounted) hataGoster(context, e);
              }
            },
          ),
      ]),
    );
  }
}
