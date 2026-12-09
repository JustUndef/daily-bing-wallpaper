# 0011. One executable with command-line modes

- **Status:** Proposed (v2)
- **Date:** 2026-12-09

## Context

v1 ships `BingWallpaperDownloader.exe` and `BingWallpaperTray.exe`. Each bundles
Python, config loading, folder resolution and defaults (duplicated in source).
The tray finds the downloader by path and runs it as a subprocess.

## Decision

Ship one executable, `BingWallpaper.exe`, built from a Python package
`bingwallpaper/`:

| Invocation | Behaviour |
|------------|-----------|
| `BingWallpaper.exe` | Start the tray app (single instance). If already running, open its settings dialog instead of showing "already running". |
| `BingWallpaper.exe --settings` | Settings dialog only (used by the tray, see 0012). |
| `BingWallpaper.exe --download [options]` | One-shot download, same options as the v1 downloader CLI. No window. Exit code 0/1. |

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
