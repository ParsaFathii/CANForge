// CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
// Copyright © 2026 Parsa Fathi
// SPDX-License-Identifier: Apache-2.0

import 'package:flutter/material.dart';

/// Central color palette for the CANForge Flutter client.
///
/// The accent family is emerald/teal (no indigo/blue primaries); dark
/// surfaces follow the `#0B1220` scaffold family.
abstract final class CanForgeColors {
  // Brand accents (emerald / teal).
  static const Color emerald = Color(0xFF10B981);
  static const Color emeraldDark = Color(0xFF059669);
  static const Color emeraldSoft = Color(0x2610B981);
  static const Color teal = Color(0xFF14B8A6);
  static const Color tealSoft = Color(0x2614B8A6);

  // Semantic colors.
  static const Color amber = Color(0xFFF59E0B);
  static const Color red = Color(0xFFEF4444);
  static const Color slate = Color(0xFF8CA0BE);

  // Dark surfaces.
  static const Color darkScaffold = Color(0xFF0B1220);
  static const Color darkSurface = Color(0xFF121C2E);
  static const Color darkSurfaceHigh = Color(0xFF1A2740);
  static const Color darkBorder = Color(0xFF24324D);
  static const Color darkText = Color(0xFFE6EDF7);
  static const Color darkTextDim = Color(0xFF8CA0BE);

  // Light surfaces.
  static const Color lightScaffold = Color(0xFFF4F7FB);
  static const Color lightSurface = Color(0xFFFFFFFF);
  static const Color lightBorder = Color(0xFFDCE4F0);
  static const Color lightText = Color(0xFF0F172A);
  static const Color lightTextDim = Color(0xFF5B6B84);
}

/// Application themes.
abstract final class CanForgeTheme {
  /// Dark professional theme (default).
  static ThemeData dark() {
    const text = CanForgeColors.darkText;
    const textDim = CanForgeColors.darkTextDim;
    final scheme = ColorScheme.dark(
      primary: CanForgeColors.emerald,
      onPrimary: Colors.white,
      secondary: CanForgeColors.teal,
      onSecondary: Colors.white,
      surface: CanForgeColors.darkSurface,
      onSurface: text,
      error: CanForgeColors.red,
      onError: Colors.white,
    );
    return ThemeData(
      useMaterial3: true,
      colorScheme: scheme,
      scaffoldBackgroundColor: CanForgeColors.darkScaffold,
      canvasColor: CanForgeColors.darkScaffold,
      cardColor: CanForgeColors.darkSurface,
      dividerColor: CanForgeColors.darkBorder,
      hintColor: textDim,
      appBarTheme: const AppBarTheme(
        backgroundColor: Color(0xFF0E1728),
        foregroundColor: text,
        elevation: 0,
        scrolledUnderElevation: 0,
        centerTitle: false,
        titleTextStyle: TextStyle(
          color: text,
          fontSize: 19,
          fontWeight: FontWeight.w700,
          letterSpacing: 0.2,
        ),
        iconTheme: IconThemeData(color: text),
        actionsIconTheme: IconThemeData(color: text),
      ),
      navigationBarTheme: const NavigationBarThemeData(
        backgroundColor: Color(0xFF0E1728),
        indicatorColor: CanForgeColors.emeraldSoft,
        height: 64,
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: CanForgeColors.darkSurfaceHigh,
        hintStyle: TextStyle(fontSize: 13, color: textDim),
        contentPadding:
            const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: const BorderSide(color: CanForgeColors.darkBorder),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: const BorderSide(color: CanForgeColors.darkBorder),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide:
              const BorderSide(color: CanForgeColors.emerald, width: 1.6),
        ),
        errorBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: const BorderSide(color: CanForgeColors.red),
        ),
        focusedErrorBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: const BorderSide(color: CanForgeColors.red, width: 1.6),
        ),
      ),
      snackBarTheme: const SnackBarThemeData(
        behavior: SnackBarBehavior.floating,
        backgroundColor: CanForgeColors.darkSurfaceHigh,
        contentTextStyle: TextStyle(color: text, fontSize: 14),
        actionTextColor: CanForgeColors.emerald,
      ),
      dividerTheme: const DividerThemeData(
        color: CanForgeColors.darkBorder,
        thickness: 1,
        space: 1,
      ),
    );
  }

  /// Light theme with the same emerald/teal accent family.
  static ThemeData light() {
    const text = CanForgeColors.lightText;
    const textDim = CanForgeColors.lightTextDim;
    final scheme = ColorScheme.light(
      primary: CanForgeColors.emeraldDark,
      onPrimary: Colors.white,
      secondary: CanForgeColors.teal,
      onSecondary: Colors.white,
      surface: CanForgeColors.lightSurface,
      onSurface: text,
      error: CanForgeColors.red,
      onError: Colors.white,
    );
    return ThemeData(
      useMaterial3: true,
      colorScheme: scheme,
      scaffoldBackgroundColor: CanForgeColors.lightScaffold,
      canvasColor: CanForgeColors.lightScaffold,
      cardColor: CanForgeColors.lightSurface,
      dividerColor: CanForgeColors.lightBorder,
      hintColor: textDim,
      appBarTheme: const AppBarTheme(
        backgroundColor: Color(0xFFEAF0F8),
        foregroundColor: text,
        elevation: 0,
        scrolledUnderElevation: 0,
        centerTitle: false,
        titleTextStyle: TextStyle(
          color: text,
          fontSize: 19,
          fontWeight: FontWeight.w700,
          letterSpacing: 0.2,
        ),
        iconTheme: IconThemeData(color: text),
        actionsIconTheme: IconThemeData(color: text),
      ),
      navigationBarTheme: const NavigationBarThemeData(
        backgroundColor: Color(0xFFEAF0F8),
        indicatorColor: CanForgeColors.emeraldSoft,
        height: 64,
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: Colors.white,
        hintStyle: TextStyle(fontSize: 13, color: textDim),
        contentPadding:
            const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: const BorderSide(color: CanForgeColors.lightBorder),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: const BorderSide(color: CanForgeColors.lightBorder),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide:
              const BorderSide(color: CanForgeColors.emeraldDark, width: 1.6),
        ),
        errorBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: const BorderSide(color: CanForgeColors.red),
        ),
        focusedErrorBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: const BorderSide(color: CanForgeColors.red, width: 1.6),
        ),
      ),
      snackBarTheme: const SnackBarThemeData(
        behavior: SnackBarBehavior.floating,
        backgroundColor: Color(0xFF1E2A3F),
        contentTextStyle:
            TextStyle(color: CanForgeColors.darkText, fontSize: 14),
        actionTextColor: CanForgeColors.emerald,
      ),
      dividerTheme: const DividerThemeData(
        color: CanForgeColors.lightBorder,
        thickness: 1,
        space: 1,
      ),
    );
  }

  /// Monospace text style for hex dumps, CAN ids and payload bytes.
  static TextStyle mono({
    double fontSize = 13,
    Color? color,
    FontWeight fontWeight = FontWeight.w500,
  }) {
    return TextStyle(
      fontFamily: 'monospace',
      fontFamilyFallback: const <String>[
        'Courier New',
        'DejaVu Sans Mono',
        'Menlo',
        'Courier',
      ],
      fontSize: fontSize,
      color: color,
      fontWeight: fontWeight,
      height: 1.3,
    );
  }

  /// Returns [color] with a reduced alpha, without deprecated color APIs.
  static Color soften(Color color, [double alpha = 0.14]) =>
      color.withValues(alpha: alpha);

  /// Standard panel decoration used across all screens.
  static BoxDecoration panel(BuildContext context) => BoxDecoration(
        color: Theme.of(context).colorScheme.surface,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: Theme.of(context).dividerColor),
      );
}
