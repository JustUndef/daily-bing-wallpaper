# 0011. One executable with command-line modes

- **Status:** Proposed (v2)
- **Date:** 2026-12-09

## Context

v1 ships `BingWallpaperDownloader.exe` and `BingWallpaperTray.exe`. Each bundles
Python, config loading, folder resolution and defaults (duplicated in source).
The tray finds the downloader by path and runs it as a subprocess.

## Decision

Ship one executable, `DailyBingWallpaper.exe`, built from a Python package
`bingwallpaper/`. The product's display name (Start menu, Apps & features,
tray tooltip) becomes "Daily Bing Wallpaper", matching the repository name.
The `%APPDATA%\BingWallpaperDownloader` folder and the installer `AppId` do
not change, so existing data and upgrades keep working.

| Invocation | Behaviour |
|------------|-----------|
| `DailyBingWallpaper.exe` | Start the tray app (single instance). If already running, open its settings dialog instead of showing "already running". |
| `DailyBingWallpaper.exe --settings` | Settings dialog only (used by the tray, see 0012). |
| `DailyBingWallpaper.exe --download [options]` | One-shot download, same options as the v1 downloader CLI. No window. Exit code 0/1. |

Options of `--download` keep the v1 names (`--mkt`, `--count`, `--out`, `--res`,
`--mode`, `--name-mode`, `--set-latest`) so existing scripts only need the exe
name changed.

## Consequences

- One Nuitka build instead of two; smaller download and installer.
- No duplicated defaults or config code.
- Users who scheduled `BingWallpaperDownloader.exe` themselves must change the
  command. The installer removes the old exes on upgrade; the release notes
  must say this.
- Because the exe is windowed, `--download` cannot print to a console; results
  go to the log and the exit code. (Same as v1's windowed downloader build.)

## Alternatives considered

- Keep the name `BingWallpaperDownloader.exe` for the single exe: v1 users'
  custom tasks would then start the tray app instead of downloading, which is
  worse than failing visibly.
- `BingWallpaper.exe`: too close to Microsoft's own "Bing Wallpaper" app; could
  suggest an affiliation.
- A generic name such as `Wallpaper.exe`: unrecognisable in Task Manager and
  the startup list, likely to clash with other tools, and the app only uses
  Bing as a source anyway.
