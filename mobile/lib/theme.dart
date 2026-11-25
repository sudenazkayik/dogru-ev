import 'package:flutter/material.dart';

/// DoğruEv renk paleti — 60/30/10 kuralı: %60 zemin, %30 yardımcı, %10 vurgu.
class Palet {
  static const espresso = Color(0xFF1A120E);
  static const kahve = Color(0xFF3A2418);
  static const karamel = Color(0xFF6B4A2E);
  static const latte = Color(0xFFA88462);
  static const kum = Color(0xFFD5C4AE);
  static const grafit = Color(0xFF4A4A46);

  /// Kartlar zeminin biraz açılmış tonu; zemin rolünün parçası sayılır (%60 içinde).
  static final kumAcik = Color.lerp(kum, Colors.white, 0.45)!;

  // Anlamsal renkler 60/30/10 dışındadır: "onaylı" ve "uyarı" kullanıcıya bilgi taşır,
  // bu yüzden paletle uyumlu ama ayırt edilebilir tonlarda tutuldu.
  static const onay = Color(0xFF3F6B3A);
  static const uyari = Color(0xFFB3641E);
}

ThemeData _tema(ColorScheme r, {required Color zemin, required Color kart, required Color bar, required Color barYazi}) {
  return ThemeData(
    useMaterial3: true,
    colorScheme: r,
    scaffoldBackgroundColor: zemin, // %60
    cardTheme: CardThemeData(color: kart, elevation: 0, shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16))),
    appBarTheme: AppBarTheme(backgroundColor: bar, foregroundColor: barYazi, centerTitle: false), // %30
    navigationBarTheme: NavigationBarThemeData(
      backgroundColor: bar, // %30
      indicatorColor: r.primary, // %10
      iconTheme: WidgetStateProperty.resolveWith(
          (s) => IconThemeData(color: s.contains(WidgetState.selected) ? r.onPrimary : barYazi)),
      labelTextStyle: WidgetStateProperty.all(TextStyle(color: barYazi, fontSize: 12)),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        backgroundColor: r.primary, // %10
        foregroundColor: r.onPrimary,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(24)),
        padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 14),
      ),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: kart,
      border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
    ),
    dividerColor: Palet.grafit.withValues(alpha: 0.4),
  );
}

final acikTema = _tema(
  const ColorScheme(
    brightness: Brightness.light,
    primary: Palet.karamel, // vurgu
    onPrimary: Colors.white,
    secondary: Palet.kahve, // yardımcı
    onSecondary: Palet.kum,
    tertiary: Palet.latte,
    onTertiary: Palet.espresso,
    error: Color(0xFF9A2B1F),
    onError: Colors.white,
    surface: Palet.kum, // zemin
    onSurface: Palet.espresso,
    onSurfaceVariant: Palet.grafit,
    outline: Palet.grafit,
    primaryContainer: Palet.latte,
    onPrimaryContainer: Palet.espresso,
    surfaceContainerHighest: Palet.latte,
  ),
  zemin: Palet.kum,
  kart: Palet.kumAcik,
  bar: Palet.kahve,
  barYazi: Palet.kum,
);

final koyuTema = _tema(
  const ColorScheme(
    brightness: Brightness.dark,
    primary: Palet.latte, // vurgu
    onPrimary: Palet.espresso,
    secondary: Palet.kahve, // yardımcı
    onSecondary: Palet.kum,
    tertiary: Palet.karamel,
    onTertiary: Palet.kum,
    error: Color(0xFFE38B7E),
    onError: Palet.espresso,
    surface: Palet.espresso, // zemin
    onSurface: Palet.kum,
    onSurfaceVariant: Palet.latte,
    outline: Palet.grafit,
    primaryContainer: Palet.karamel,
    onPrimaryContainer: Palet.kum,
    surfaceContainerHighest: Palet.kahve,
  ),
  zemin: Palet.espresso,
  kart: Palet.kahve,
  bar: Palet.kahve,
  barYazi: Palet.kum,
);
