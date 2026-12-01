import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:geolocator/geolocator.dart';
import 'package:image_picker/image_picker.dart';
import 'package:provider/provider.dart';

import '../api/api_client.dart';
import '../api/models.dart';
import '../widgets/common.dart';
import 'floor_plan.dart';
import 'listing_detail_screen.dart';
import 'measure_screen.dart';
import 'quick_measure_screen.dart';
import '../theme.dart';

class MulklerimEkrani extends StatefulWidget {
  const MulklerimEkrani({super.key});

  @override
  State<MulklerimEkrani> createState() => _MulklerimEkraniState();
}

class _MulklerimEkraniState extends State<MulklerimEkrani> {
  late Future<List<Mulk>> _mulkler;

  @override
  void initState() {
    super.initState();
    _mulkler = context.read<Api>().mulklerim();
  }

  void _yenile() => setState(() => _mulkler = context.read<Api>().mulklerim());

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Evlerim'), actions: [
        TextButton.icon(
          onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const HizliOlcumEkrani())),
          icon: const Icon(Icons.view_in_ar),
          label: const Text('Hızlı ölç'),
        ),
      ]),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: () async {
          final eklendi = await Navigator.push<bool>(context, MaterialPageRoute(builder: (_) => const MulkFormu()));
          if (eklendi == true) _yenile();
        },
        icon: const Icon(Icons.add_home_outlined),
        label: const Text('Ev ekle'),
      ),
      body: RefreshIndicator(
        onRefresh: () async => _yenile(),
        child: FutureBuilder<List<Mulk>>(
          future: _mulkler,
          builder: (context, snap) {
            if (snap.hasError) return ListView(children: [BosDurum(ikon: Icons.cloud_off, mesaj: '${snap.error}')]);
            if (!snap.hasData) return const Center(child: CircularProgressIndicator());
            if (snap.data!.isEmpty) {
              return ListView(children: const [
                BosDurum(
                    ikon: Icons.straighten,
                    mesaj: 'Evinizi ekleyin, odalarını telefonunuzla ölçün ve "Yapay Zekâ Onaylı m²" rozetli ilan verin.'),
              ]);
            }
            return ListView(children: [
              for (final m in snap.data!)
                Card(
                  margin: const EdgeInsets.symmetric(horizontal: 16, vertical: 6),
                  child: ListTile(
                    leading: const Icon(Icons.home_outlined),
                    title: Text(m.adres, maxLines: 1, overflow: TextOverflow.ellipsis),
                    subtitle: Text(m.toplamOlculenM2 == null
                        ? 'Henüz ölçülmedi'
                        : 'Ölçülen net alan: ${m2(m.toplamOlculenM2!)}'),
                    trailing: const Icon(Icons.chevron_right),
                    onTap: () async {
                      await Navigator.push(context, MaterialPageRoute(builder: (_) => MulkDetayEkrani(mulkId: m.id)));
                      _yenile();
                    },
                  ),
                ),
              const SizedBox(height: 80),
            ]);
          },
        ),
      ),
    );
  }
}

class MulkFormu extends StatefulWidget {
  const MulkFormu({super.key});

  @override
  State<MulkFormu> createState() => _MulkFormuState();
}

class _MulkFormuState extends State<MulkFormu> {
  final _form = GlobalKey<FormState>();
  final _adres = TextEditingController();
  final _kat = TextEditingController();
  final _yas = TextEditingController();
  final _ada = TextEditingController();
  final _parsel = TextEditingController();
  String? _oda = '3+1';
  Position? _konum;
  bool _yukleniyor = false;

  Future<void> _konumAl() async {
    try {
      var izin = await Geolocator.checkPermission();
      if (izin == LocationPermission.denied) izin = await Geolocator.requestPermission();
      if (izin == LocationPermission.denied || izin == LocationPermission.deniedForever) {
        if (mounted) hataGoster(context, 'Konum izni gerekli. Evin içindeyken konumu alın.');
        return;
      }
      final konum = await Geolocator.getCurrentPosition();
      setState(() => _konum = konum);
    } catch (e) {
      if (mounted) hataGoster(context, 'Konum alınamadı: $e');
    }
  }

  Future<void> _kaydet() async {
    if (!_form.currentState!.validate()) return;
    if (_konum == null) {
      hataGoster(context, 'Önce evin konumunu alın.');
      return;
    }
    setState(() => _yukleniyor = true);
    try {
      await context.read<Api>().mulkOlustur({
        'adres': _adres.text.trim(),
        'enlem': _konum!.latitude,
        'boylam': _konum!.longitude,
        if (_kat.text.isNotEmpty) 'kat_no': int.parse(_kat.text),
        if (_yas.text.isNotEmpty) 'bina_yasi': int.parse(_yas.text),
        if (_ada.text.isNotEmpty) 'ada': _ada.text,
        if (_parsel.text.isNotEmpty) 'parsel': _parsel.text,
        'oda_sayisi': _oda,
      });
      if (mounted) Navigator.pop(context, true);
    } catch (e) {
      if (mounted) hataGoster(context, e);
    } finally {
      if (mounted) setState(() => _yukleniyor = false);
    }
  }

  String? _tamsayi(String? v) => (v == null || v.isEmpty || int.tryParse(v) != null) ? null : 'Sayı girin';

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Ev ekle')),
      body: Form(
        key: _form,
        child: ListView(padding: const EdgeInsets.all(16), children: [
          TextFormField(
            controller: _adres,
            maxLines: 2,
            decoration: const InputDecoration(labelText: 'Açık adres', border: OutlineInputBorder()),
            validator: (v) => (v == null || v.trim().length < 5) ? 'Adresi girin' : null,
          ),
          const SizedBox(height: 12),
          OutlinedButton.icon(
            onPressed: _konumAl,
            icon: Icon(_konum == null ? Icons.my_location : Icons.check_circle),
            label: Text(_konum == null
                ? 'Evin konumunu al'
                : 'Konum alındı (${_konum!.latitude.toStringAsFixed(4)}, ${_konum!.longitude.toStringAsFixed(4)})'),
          ),
          const SizedBox(height: 12),
          DropdownButtonFormField<String>(
            initialValue: _oda,
            decoration: const InputDecoration(labelText: 'Oda sayısı', border: OutlineInputBorder()),
            items: [
              for (final o in ['stüdyo', '1+0', '1+1', '2+1', '3+1', '4+1', '5+1', '6+1'])
                DropdownMenuItem(value: o, child: Text(o == 'stüdyo' ? 'Stüdyo' : o)),
            ],
            onChanged: (v) => setState(() => _oda = v),
          ),
          const SizedBox(height: 12),
          Row(children: [
            Expanded(
                child: TextFormField(
                    controller: _kat,
                    validator: _tamsayi,
                    keyboardType: const TextInputType.numberWithOptions(signed: true),
                    decoration: const InputDecoration(labelText: 'Kat', helperText: 'Bodrum: -1', border: OutlineInputBorder()))),
            const SizedBox(width: 12),
            Expanded(
                child: TextFormField(
                    controller: _yas,
                    validator: _tamsayi,
                    keyboardType: TextInputType.number,
                    decoration: const InputDecoration(labelText: 'Bina yaşı', border: OutlineInputBorder()))),
          ]),
          const SizedBox(height: 12),
          Row(children: [
            Expanded(
                child: TextFormField(
                    controller: _ada, decoration: const InputDecoration(labelText: 'Ada (isteğe bağlı)', border: OutlineInputBorder()))),
            const SizedBox(width: 12),
            Expanded(
                child: TextFormField(
                    controller: _parsel,
                    decoration: const InputDecoration(labelText: 'Parsel (isteğe bağlı)', border: OutlineInputBorder()))),
          ]),
          const SizedBox(height: 24),
          FilledButton(onPressed: _yukleniyor ? null : _kaydet, child: const Text('Kaydet')),
        ]),
      ),
    );
  }
}

class MulkDetayEkrani extends StatefulWidget {
  const MulkDetayEkrani({super.key, required this.mulkId});
  final int mulkId;

  @override
  State<MulkDetayEkrani> createState() => _MulkDetayEkraniState();
}

class _MulkDetayEkraniState extends State<MulkDetayEkrani> {
  late Future<(Mulk, List<Olcum>, List<IlanOzet>)> _veri;

  @override
  void initState() {
    super.initState();
    _yukle();
  }

  void _yukle() {
    final api = context.read<Api>();
    _veri = () async {
      final m = await api.mulk(widget.mulkId);
      final o = await api.olcumler(widget.mulkId);
      final ilanlar = (await api.ilanlarim()).where((i) => i.mulkId == widget.mulkId).toList();
      return (m, o, ilanlar);
    }();
  }

  void _yenile() => setState(_yukle);

  Future<void> _fotoEkle() async {
    final api = context.read<Api>();
    final etiket = await showModalBottomSheet<String>(
      context: context,
      builder: (c) => SafeArea(
        child: ListView(shrinkWrap: true, children: [
          const ListTile(title: Text('Fotoğraf hangi odaya ait?')),
          for (final e in {...odaTipleri, 'cephe': 'Bina cephesi', 'manzara': 'Manzara'}.entries)
            ListTile(title: Text(e.value), onTap: () => Navigator.pop(c, e.key)),
        ]),
      ),
    );
    if (etiket == null) return;
    final foto = await ImagePicker().pickImage(source: ImageSource.camera, maxWidth: 2560, imageQuality: 90);
    if (foto == null) return;
    try {
      final medya = await api.fotoYukle(widget.mulkId, foto.path, etiket);
      if (!mounted) return;
      bilgiGoster(context, medya.uyarilar.isEmpty ? 'Fotoğraf yüklendi.' : medya.uyarilar.join(' '));
    } catch (e) {
      if (mounted) hataGoster(context, e);
    }
  }

  Future<void> _belgeEkle() async {
    final api = context.read<Api>();
    final tur = await showModalBottomSheet<String>(
      context: context,
      builder: (c) => SafeArea(
        child: Column(mainAxisSize: MainAxisSize.min, children: [
          const ListTile(
              title: Text('e-Devlet\'ten aldığınız barkodlu belgeyi PDF olarak yükleyin.'),
              subtitle: Text('Belge yalnızca doğrulama için kullanılır, ilanda yayınlanmaz.')),
          ListTile(title: const Text('Tapu'), onTap: () => Navigator.pop(c, 'tapu')),
          ListTile(title: const Text('Yapı kullanma izni (iskân)'), onTap: () => Navigator.pop(c, 'iskan')),
        ]),
      ),
    );
    if (tur == null) return;
    final secim = await FilePicker.pickFiles(type: FileType.custom, allowedExtensions: ['pdf']);
    final yol = secim.isEmpty ? null : secim.single.path;
    if (yol == null || !mounted) return;
    final barkodKontrol = TextEditingController();
    final barkod = await showDialog<String>(
      context: context,
      builder: (c) => AlertDialog(
        title: const Text('Belge barkod numarası'),
        content: TextField(controller: barkodKontrol, decoration: const InputDecoration(hintText: 'Belgenin altındaki barkod no')),
        actions: [FilledButton(onPressed: () => Navigator.pop(c, barkodKontrol.text.trim()), child: const Text('Yükle'))],
      ),
    );
    try {
      await api.belgeYukle(widget.mulkId, tur, yol, barkod);
      if (mounted) bilgiGoster(context, 'Belge yüklendi; incelendikten sonra ilanınızda "Belge doğrulandı" görünür.');
    } catch (e) {
      if (mounted) hataGoster(context, e);
    }
  }

  @override
  Widget build(BuildContext context) {
    final api = context.read<Api>();
    return Scaffold(
      appBar: AppBar(title: const Text('Evim')),
      body: FutureBuilder(
        future: _veri,
        builder: (context, snap) {
          if (snap.hasError) return BosDurum(ikon: Icons.error_outline, mesaj: '${snap.error}');
          if (!snap.hasData) return const Center(child: CircularProgressIndicator());
          final (mulk, olcumler, ilanlar) = snap.data!;
          final tamam = olcumler.where((o) => o.durum == 'tamam').toList();
          return ListView(padding: const EdgeInsets.only(bottom: 32), children: [
            ListTile(title: Text(mulk.adres), subtitle: Text([mulk.odaSayisi, if (mulk.katNo != null) '${mulk.katNo}. kat'].whereType<String>().join(' · '))),
            Card(
              margin: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
              child: Column(children: [
                ListTile(
                  leading: const Icon(Icons.square_foot),
                  title: const Text('Oda ölçümleri'),
                  subtitle: Text(mulk.toplamOlculenM2 == null
                      ? 'Her odayı ayrı ölçün.'
                      : 'Onaylı toplam net alan: ${m2(mulk.toplamOlculenM2!)}'),
                  trailing: FilledButton.tonal(
                    onPressed: () async {
                      final olculdu = await Navigator.push<bool>(
                          context, MaterialPageRoute(builder: (_) => OlcumEkrani(mulkId: mulk.id)));
                      if (olculdu == true) _yenile();
                    },
                    child: const Text('Oda ölç'),
                  ),
                ),
                if (tamam.isNotEmpty) SizedBox(height: 180, child: KatPlani(olcumler: tamam)),
                for (final o in olcumler)
                  ListTile(
                    dense: true,
                    leading: Icon(o.kaynak == 'elle' ? Icons.edit_note : Icons.verified,
                        color: o.kaynak == 'elle' ? null : Palet.onay),
                    title: Text(odaTipleri[o.odaTipi] ?? o.odaTipi ?? 'Oda'),
                    subtitle: o.durum == 'hata'
                        ? Text(o.hata ?? 'Hata', style: TextStyle(color: Theme.of(context).colorScheme.error))
                        : Text(o.kaynak == 'elle' ? 'Elle girildi (rozete sayılmaz)' : 'Kamerayla ölçüldü'),
                    trailing: Row(mainAxisSize: MainAxisSize.min, children: [
                      if (o.olculenNetM2 != null) Text(m2(o.olculenNetM2!)),
                      IconButton(
                        icon: const Icon(Icons.delete_outline),
                        onPressed: () async {
                          await api.olcumSil(o.id);
                          _yenile();
                        },
                      ),
                    ]),
                  ),
              ]),
            ),
            Card(
              margin: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
              child: Column(children: [
                ListTile(leading: const Icon(Icons.photo_camera_outlined), title: const Text('Fotoğraf ekle'), onTap: _fotoEkle),
                ListTile(
                    leading: const Icon(Icons.description_outlined), title: const Text('Tapu / iskân belgesi yükle'), onTap: _belgeEkle),
              ]),
            ),
            Card(
              margin: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
              child: Column(children: [
                for (final i in ilanlar)
                  ListTile(
                    leading: const Icon(Icons.campaign_outlined),
                    title: Text(i.baslik),
                    subtitle: Text('${tl(i.fiyat)} · ${i.durum}'),
                    trailing: i.m2Onayli ? Icon(Icons.verified, color: Palet.onay) : null,
                    onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => IlanDetayEkrani(ilanId: i.id))),
                  ),
                if (!ilanlar.any((i) => i.durum == 'aktif' || i.durum == 'incelemede'))
                  ListTile(
                    leading: const Icon(Icons.add_circle_outline),
                    title: const Text('İlan ver'),
                    onTap: () async {
                      final ilan = await Navigator.push<IlanDetay>(
                          context, MaterialPageRoute(builder: (_) => IlanFormu(mulk: mulk)));
                      if (ilan != null) _yenile();
                    },
                  ),
              ]),
            ),
          ]);
        },
      ),
    );
  }
}

/// İlan oluşturma (FR-04): beyan edilen net alan, ölçülen alanı toleranstan fazla aşamaz.
class IlanFormu extends StatefulWidget {
  const IlanFormu({super.key, required this.mulk});
  final Mulk mulk;

  @override
  State<IlanFormu> createState() => _IlanFormuState();
}

class _IlanFormuState extends State<IlanFormu> {
  final _form = GlobalKey<FormState>();
  final _baslik = TextEditingController();
  final _aciklama = TextEditingController();
  final _fiyat = TextEditingController();
  late final _net = TextEditingController(text: widget.mulk.toplamOlculenM2?.toStringAsFixed(2) ?? '');
  final _brut = TextEditingController();
  String _tip = 'satilik';
  bool _yukleniyor = false;

  double? _sayi(String s) => double.tryParse(s.replaceAll('.', '').replaceAll(',', '.'));

  Future<void> _kaydet() async {
    if (!_form.currentState!.validate()) return;
    setState(() => _yukleniyor = true);
    try {
      final ilan = await context.read<Api>().ilanOlustur({
        'mulk_id': widget.mulk.id,
        'tip': _tip,
        'baslik': _baslik.text.trim(),
        'aciklama': _aciklama.text.trim(),
        'fiyat': _sayi(_fiyat.text),
        'beyan_net_m2': double.parse(_net.text.replaceAll(',', '.')),
        if (_brut.text.isNotEmpty) 'beyan_brut_m2': double.parse(_brut.text.replaceAll(',', '.')),
      });
      if (mounted) Navigator.pop(context, ilan);
    } catch (e) {
      if (mounted) hataGoster(context, e);
    } finally {
      if (mounted) setState(() => _yukleniyor = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final olculen = widget.mulk.toplamOlculenM2;
    return Scaffold(
      appBar: AppBar(title: const Text('İlan ver')),
      body: Form(
        key: _form,
        child: ListView(padding: const EdgeInsets.all(16), children: [
          SegmentedButton<String>(
            segments: const [
              ButtonSegment(value: 'satilik', label: Text('Satılık')),
              ButtonSegment(value: 'kiralik', label: Text('Kiralık')),
            ],
            selected: {_tip},
            onSelectionChanged: (s) => setState(() => _tip = s.first),
          ),
          const SizedBox(height: 12),
          TextFormField(
            controller: _baslik,
            decoration: const InputDecoration(labelText: 'Başlık', border: OutlineInputBorder()),
            validator: (v) => (v == null || v.trim().length < 5) ? 'En az 5 karakter' : null,
          ),
          const SizedBox(height: 12),
          TextFormField(
            controller: _fiyat,
            keyboardType: TextInputType.number,
            decoration: InputDecoration(
                labelText: _tip == 'kiralik' ? 'Aylık kira (₺)' : 'Fiyat (₺)', border: const OutlineInputBorder()),
            validator: (v) => (_sayi(v ?? '') ?? 0) > 0 ? null : 'Fiyat girin',
          ),
          const SizedBox(height: 12),
          TextFormField(
            controller: _net,
            keyboardType: const TextInputType.numberWithOptions(decimal: true),
            decoration: InputDecoration(
              labelText: 'Net alan (m²)',
              border: const OutlineInputBorder(),
              helperText: olculen == null
                  ? 'Ev ölçülmedi; ilan rozetsiz yayınlanır.'
                  : 'Ölçülen: ${m2(olculen)}. Bundan fazlasını giremezsiniz (%3 tolerans).',
            ),
            validator: (v) {
              final d = double.tryParse((v ?? '').replaceAll(',', '.'));
              if (d == null || d <= 0) return 'Net alanı girin';
              if (olculen != null && d > olculen * 1.03 + 1e-9) {
                return 'Ölçülen alanı aşıyor. En fazla ${(olculen * 1.03).toStringAsFixed(1)} m²';
              }
              return null;
            },
          ),
          const SizedBox(height: 12),
          TextFormField(
            controller: _brut,
            keyboardType: const TextInputType.numberWithOptions(decimal: true),
            decoration: const InputDecoration(labelText: 'Brüt alan (m², isteğe bağlı)', border: OutlineInputBorder()),
          ),
          const SizedBox(height: 12),
          TextFormField(
            controller: _aciklama,
            maxLines: 5,
            decoration: const InputDecoration(labelText: 'Açıklama', border: OutlineInputBorder()),
          ),
          const SizedBox(height: 24),
          FilledButton(onPressed: _yukleniyor ? null : _kaydet, child: const Text('Yayınla')),
        ]),
      ),
    );
  }
}
