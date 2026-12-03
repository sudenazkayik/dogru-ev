import 'package:flutter/gestures.dart';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../api/api_client.dart';
import '../widgets/common.dart';
import 'legal_screen.dart';

/// Telefon numarası + SMS kodu ile giriş (FR-01). Yeni kullanıcıdan ad ve KVKK onayı alınır.
class GirisEkrani extends StatefulWidget {
  const GirisEkrani({super.key});

  @override
  State<GirisEkrani> createState() => _GirisEkraniState();
}

class _GirisEkraniState extends State<GirisEkrani> {
  final _telefon = TextEditingController();
  final _kod = TextEditingController();
  final _ad = TextEditingController();
  bool _kodGonderildi = false;
  bool _kayit = false;
  bool _kvkk = false;
  bool _yukleniyor = false;

  Future<void> _kodIste() async {
    setState(() => _yukleniyor = true);
    try {
      await context.read<Api>().otpGonder(_telefon.text);
      setState(() => _kodGonderildi = true);
    } catch (e) {
      if (mounted) hataGoster(context, e);
    } finally {
      if (mounted) setState(() => _yukleniyor = false);
    }
  }

  Future<void> _dogrula() async {
    if (_kayit && (_ad.text.trim().length < 2 || !_kvkk)) {
      hataGoster(context, 'Ad soyad girin ve aydınlatma metnini onaylayın.');
      return;
    }
    setState(() => _yukleniyor = true);
    try {
      await context.read<Api>().dogrula(_telefon.text, _kod.text,
          adSoyad: _kayit ? _ad.text.trim() : null, kvkk: _kayit && _kvkk);
    } on ApiHatasi catch (e) {
      if (e.kod == 409) {
        setState(() => _kayit = true);
      } else if (mounted) {
        hataGoster(context, e);
      }
    } finally {
      if (mounted) setState(() => _yukleniyor = false);
    }
  }

  Future<void> _sunucuDegistir() async {
    final api = context.read<Api>();
    final c = TextEditingController(text: api.sunucu);
    final tamam = await showDialog<bool>(
      context: context,
      builder: (d) => AlertDialog(
        title: const Text('Sunucu adresi'),
        content: TextField(
          controller: c,
          keyboardType: TextInputType.url,
          decoration: const InputDecoration(helperText: 'Bilgisayarın IP adresi, ör. 192.168.1.102'),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(d, false), child: const Text('Vazgeç')),
          FilledButton(onPressed: () => Navigator.pop(d, true), child: const Text('Kaydet')),
        ],
      ),
    );
    if (tamam == true && c.text.trim().isNotEmpty) await api.sunucuAyarla(c.text);
  }

  @override
  Widget build(BuildContext context) {
    final tema = Theme.of(context);
    return Scaffold(
      body: SafeArea(
        child: ListView(padding: const EdgeInsets.all(24), children: [
          const SizedBox(height: 40),
          Icon(Icons.verified_outlined, size: 64, color: tema.colorScheme.primary),
          const SizedBox(height: 12),
          Text('DoğruEv', textAlign: TextAlign.center, style: tema.textTheme.headlineMedium),
          Text('İlan sahibinin söylediğine değil, ölçtüğüne güvenin.',
              textAlign: TextAlign.center, style: tema.textTheme.bodyMedium),
          const SizedBox(height: 40),
          TextField(
            controller: _telefon,
            enabled: !_kodGonderildi,
            keyboardType: TextInputType.phone,
            decoration: const InputDecoration(
                labelText: 'Cep telefonu', hintText: '5XX XXX XX XX', prefixText: '+90 ', border: OutlineInputBorder()),
          ),
          if (_kodGonderildi) ...[
            const SizedBox(height: 16),
            TextField(
              controller: _kod,
              keyboardType: TextInputType.number,
              maxLength: 6,
              autofillHints: const [AutofillHints.oneTimeCode],
              decoration: const InputDecoration(labelText: 'SMS kodu', border: OutlineInputBorder()),
            ),
          ],
          if (_kayit) ...[
            const SizedBox(height: 8),
            Text('Hoş geldiniz! Hesabınızı oluşturalım.', style: tema.textTheme.titleMedium),
            const SizedBox(height: 8),
            TextField(
              controller: _ad,
              textCapitalization: TextCapitalization.words,
              decoration: const InputDecoration(labelText: 'Ad soyad', border: OutlineInputBorder()),
            ),
            CheckboxListTile(
              value: _kvkk,
              onChanged: (v) => setState(() => _kvkk = v ?? false),
              controlAffinity: ListTileControlAffinity.leading,
              contentPadding: EdgeInsets.zero,
              title: Text.rich(TextSpan(children: [
                TextSpan(
                  text: 'KVKK Aydınlatma Metni',
                  style: TextStyle(color: tema.colorScheme.primary, decoration: TextDecoration.underline),
                  recognizer: TapGestureRecognizer()
                    ..onTap = () => Navigator.push(
                        context, MaterialPageRoute(builder: (_) => const HukukiMetinEkrani(tur: HukukiMetin.kvkk))),
                ),
                const TextSpan(text: '\'ni okudum, kişisel verilerimin işlenmesini kabul ediyorum.'),
              ])),
            ),
          ],
          const SizedBox(height: 16),
          FilledButton(
            onPressed: _yukleniyor ? null : (_kodGonderildi ? _dogrula : _kodIste),
            child: _yukleniyor
                ? const SizedBox(height: 20, width: 20, child: CircularProgressIndicator(strokeWidth: 2))
                : Text(_kodGonderildi ? (_kayit ? 'Kayıt ol' : 'Giriş yap') : 'Kod gönder'),
          ),
          if (_kodGonderildi)
            TextButton(
              onPressed: _yukleniyor
                  ? null
                  : () => setState(() {
                        _kodGonderildi = false;
                        _kayit = false;
                        _kod.clear();
                      }),
              child: const Text('Numarayı değiştir'),
            ),
          const SizedBox(height: 24),
          TextButton.icon(
            onPressed: _sunucuDegistir,
            icon: const Icon(Icons.dns_outlined, size: 18),
            label: Text('Sunucu: ${context.watch<Api>().sunucu}'),
          ),
        ]),
      ),
    );
  }
}
