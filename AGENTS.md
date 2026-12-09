# AGENTS.md

Windows-only Python tray app + CLI that downloads Bing's daily image. Scope: `VISION.md`.
Design decisions: `docs/adr/`. v2 restructure in progress on branch `v2`: `docs/plans/v2.md`.

## Commands

- Setup: `python -m venv .venv; .\.venv\Scripts\Activate; pip install -r requirements.txt pytest`
- Test (before every commit): `pytest`
- Run from source: `python bing_wallpaper.py --count 1`, `python bing_wallpaper_tray.py`
- Set `$env:APPDATA` to a temp folder when running from source, so the real config and logs stay untouched.
- Build exes: `.\bing_wallpaper.build.ps1 -BuildInstaller:$false` (needs MSVC; the installer also needs Inno Setup 6)

## Rules

- Python 3.10 (CI). Keep Win32 calls in small functions so tests can mock them.
- No admin rights at runtime; per-user data only (`%APPDATA%`, `HKCU`).
- `config.json` keys and the filename scheme `YYYY-MM-DD_<slug>.<ext>` are compatibility surfaces: add, never rename.
- Delete or move only files matching that filename scheme.
- Write config and images atomically (temp file + `os.replace`).
- Never parse localized command output (German Windows); use exit codes, XML or APIs.
- Bing `startdate` is UTC: for `de-DE`, today's image has yesterday's date. Filenames keep it; scheduling uses `fullstartdate`.
- Nuitka onefile: the install dir is `Path(sys.argv[0]).parent`, not `sys.executable`.
- Build options are duplicated in `bing_wallpaper.build.ps1`, `.github/workflows/build.yml` and `release.yml`; change all three.
- Import sibling modules as `from . import config` and call `config.X`: tests patch attributes on the module where they are defined.
- English for code, comments, UI and build output.

## Decisions and commits

- A change that alters an ADR gets a new, superseding ADR (template `docs/adr/0000-template.md`) and an entry in `docs/adr/README.md`.
- Small commits, imperative subject. Never commit `build/`, `dist/`, `installer_output/`.
