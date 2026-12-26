# Changelog

## 1.2.0 — unreleased

- Added music: five original tunes, chosen in the settings, with an on/off
  switch.
- Added an illustrated tutorial: the rules in 8 pages, then the coach and the
  tools in 11 pages.
- The game in progress is saved after each move and resumed at the next launch.
- Deals already won are no longer offered by level. They can still be replayed
  by number.
- Restart and Abandon ask for confirmation once a move has been played.
- The settings apply at once and are kept between launches. Before, the desktop
  version forgot them each time it closed.
- Added two resets in the settings: "Reset preferences" and "Reset all
  progress" (games, statistics and lessons).
- Fixed the Solution button, which could fail after a hint, and hints that could
  point to the wrong free cell or column.
- The whole game is always visible, whatever the size of the window: the page no
  longer scrolls, and the cards and the coach panel adapt to the room available.
- Deals saved by a version older than 1.1.1 no longer show French texts.
- Added `THIRD-PARTY-LICENSES.txt` with the licenses of the bundled components.
  The Windows build stops if this file is missing.
- The Windows build no longer includes unused packages found on the build
  computer (cryptography, setuptools, pywin32).

## 1.1.1 — 2026-12-24

- Fixed the ace of clubs disappearing from its foundation or from a free cell:
  its internal code (0) was mistaken for an empty slot.
- Full English translation of the interface, coach messages, lessons, tests,
  documentation and card indices.
- Added the MIT license.
- Windows builds now include `FreeCellCoach.exe.config` so downloaded ZIP
  archives can load the pythonnet/.NET assemblies marked as remote files.

## 1.1.0 — 2026-10-30

- New SVG/PNG cards from SVGCards (public domain), with figures by Byron
  Knoll and English indices.
- Coach fixes: solution moves are no longer counted as errors, light hints
  are limited to the relevant area, and preparation goals are concrete.
- Versioned SQLite migrations, automatic backups and seed database merging
  without overwriting games or statistics.
- pywebview desktop mode, WebView2 with browser fallback, single instance and
  PyInstaller packaging.
- Repository cleanup: caches removed, seed separated from the working
  database, benchmark/calibration scripts moved to `tools/`, dead imports
  removed.

## 1.0.0

- Initial version of FreeCell Coach.
