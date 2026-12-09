# AGENTS.md

Guidance for AI coding agents (and humans) working in this repository.
Read [VISION.md](VISION.md) for *why* the project exists and
[docs/adr/](docs/adr/) for *why* it is built the way it is.

## What this is

A Windows-only, open-source alternative to the Microsoft Bing Wallpaper app.
It downloads Bing's image of the day (up to 4K) into a local folder and sets
it as the desktop background. Python, compiled to standalone executables with
Nuitka, shipped with an Inno Setup installer.

**Current state:** v1.2.x. A v2 restructure is planned in
[docs/plans/v2.md](docs/plans/v2.md); the architecture decisions it relies on
are ADRs 0008-0013 (status *Proposed*). Until v2 lands, the code below is
what actually ships.

## Layout (v1)

| Path | Role |
|------|------|
| `bing_wallpaper.py` | Downloader. CLI (`argparse`), Bing `HPImageArchive` API, resolution fallback, dedupe, atomic writes, sets wallpaper. Built as `BingWallpaperDownloader.exe`. |
| `bing_wallpaper_tray.py` | Tray app (pystray). Browse wallpapers, toggle the per-user scheduled task via `schtasks`, run downloads, `--setup-user` hook for the installer. Built as `BingWallpaperTray.exe`. |
| `logger.py` | Shared logging to `%APPDATA%\BingWallpaperDownloader\logs`, 7-day retention. |
| `installer.iss` | Inno Setup script: wizard pages for settings, writes `default_config.json`, calls `--setup-user`, uninstall cleanup. |
| `bing_wallpaper.build.ps1` | Local build: venv, Nuitka onefile for both exes, optional signing, Inno Setup. |
| `test_*.py` | pytest suites for both modules. |
| `.github/workflows/` | `tests.yml` (Windows), `lint.yml`, `build.yml`, `release.yml` (on `v*` tags). |

Runtime files per user: `%APPDATA%\BingWallpaperDownloader\config.json` and
`logs\`. Wallpapers default to `<Pictures>\BingWallpapers` (resolved through
`SHGetKnownFolderPath`, so OneDrive redirection works).

## Commands

```powershell
# setup
python -m venv .venv; .\.venv\Scripts\Activate; pip install -r requirements.txt pytest

# tests (must pass before any commit)
pytest

# run from source
python bing_wallpaper.py --count 1 --set-latest
python bing_wallpaper_tray.py

# full build (exes + installer); needs MSVC build tools and Inno Setup 6
.\bing_wallpaper.build.ps1
.\bing_wallpaper.build.ps1 -BuildInstaller:$false
```

CI runs on Python 3.10; don't use newer syntax/stdlib features than that.

## Rules

- **Windows only.** `ctypes.windll`, `os.startfile`, `schtasks` are fine. Tests
  run on `windows-latest`; keep Win32 calls mockable.
- **Never require admin rights** for normal operation. Everything per user
  lives under `%APPDATA%` / `HKCU`.
- **Don't break existing users' data.** `config.json` keys are a compatibility
  surface: add keys with defaults, never rename or repurpose silently. Wallpaper
  filenames (`YYYY-MM-DD_<slug>.<ext>`) are relied on by sorting, dedupe and the
  uninstaller's delete pattern.
- **Never delete user files broadly.** Only touch files matching the app's own
  naming pattern (see ADR 0006 and the uninstaller).
- **Write files atomically** (`tmp` + `os.replace`) for config and images.
- **Nuitka onefile quirk:** `sys.executable` points into a temp extraction dir;
  use `sys.argv[0]` to find the real install folder. Data files must be added
  with `--include-data-files` in *both* `bing_wallpaper.build.ps1` and the
  workflows.
- **Localized Windows:** never parse localized command output (e.g. `schtasks
  /FO LIST` says "Bereit" on German Windows). Use XML/exit codes/APIs.
- **Build config is duplicated** in `bing_wallpaper.build.ps1`, `build.yml` and
  `release.yml`. Change all three together.
- **`BUILTIN_DEFAULTS` is duplicated** in both Python modules (v1). Keep them in
  sync; v2 removes the duplication.
- User-facing strings are English. Some downloader console output and the
  build script are still German; don't add more, fix opportunistically.
- Version number: `MyAppVersion` in `installer.iss` (release workflow injects it
  from the git tag).

## Decisions

Significant design choices are recorded as ADRs in `docs/adr/` (format in
`docs/adr/0000-template.md`). When a change alters one of them, add a new ADR
that supersedes the old one instead of rewriting history, and update the index
in `docs/adr/README.md`.

## Commits

Small, focused commits with an imperative subject line. Don't commit build
output (`build/`, `dist/`, `installer_output/`) or local test data
(`test_appdata/`, `test_config.json`).
