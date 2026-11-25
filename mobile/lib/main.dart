import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:intl/date_symbol_data_local.dart';
import 'package:provider/provider.dart';

import 'api/api_client.dart';
import 'screens/explore_screen.dart';
import 'screens/login_screen.dart';
import 'screens/map_screen.dart';
import 'screens/my_properties_screen.dart';
import 'screens/profile_screen.dart';
import 'theme.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await initializeDateFormatting('tr_TR');
  final api = Api();
  runApp(ChangeNotifierProvider.value(value: api..baslat(), child: const DogruEvApp()));
}

class DogruEvApp extends StatelessWidget {
  const DogruEvApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'DoğruEv',
      debugShowCheckedModeBanner: false,
      locale: const Locale('tr', 'TR'),
      supportedLocales: const [Locale('tr', 'TR')],
      localizationsDelegates: const [
        GlobalMaterialLocalizations.delegate,
        GlobalWidgetsLocalizations.delegate,
        GlobalCupertinoLocalizations.delegate,
      ],
      theme: acikTema,
      darkTheme: koyuTema,
      home: Consumer<Api>(builder: (context, api, _) {
        if (!api.hazir) return const Scaffold(body: Center(child: CircularProgressIndicator()));
        return api.girisYapildi ? const AnaSayfa() : const GirisEkrani();
      }),
    );
  }
}

class AnaSayfa extends StatefulWidget {
  const AnaSayfa({super.key});

  @override
  State<AnaSayfa> createState() => _AnaSayfaState();
}

class _AnaSayfaState extends State<AnaSayfa> {
  int _sekme = 0;

  static const _ekranlar = [KesfetEkrani(), HaritaEkrani(), MulklerimEkrani(), HesabimEkrani()];

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: IndexedStack(index: _sekme, children: _ekranlar),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _sekme,
        onDestinationSelected: (i) => setState(() => _sekme = i),
        destinations: const [
          NavigationDestination(icon: Icon(Icons.home_outlined), selectedIcon: Icon(Icons.home), label: 'Keşfet'),
          NavigationDestination(icon: Icon(Icons.map_outlined), selectedIcon: Icon(Icons.map), label: 'Harita'),
          NavigationDestination(
              icon: Icon(Icons.straighten_outlined), selectedIcon: Icon(Icons.straighten), label: 'Evim'),
          NavigationDestination(icon: Icon(Icons.person_outline), selectedIcon: Icon(Icons.person), label: 'Hesabım'),
        ],
      ),
    );
  }
}
