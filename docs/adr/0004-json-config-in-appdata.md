# 0004. JSON config file in %APPDATA%

- **Status:** Accepted (recorded retroactively). How the file is *initialized*
  changes with [0010](0010-settings-owned-by-the-app.md); its content is split
  by [0013](0013-separate-settings-and-state.md).
- **Date:** 2026-01-17

## Context

Settings were first stored in the registry, which is hard for users to inspect
or edit and awkward to share between the downloader and the tray app.

## Decision

Store per-user settings in `%APPDATA%\BingWallpaperDownloader\config.json`.
Missing keys fall back to built-in defaults. In v1 the installer writes its
choices to `default_config.json` next to the executables, and each user's
`config.json` is created from it on first run (or by `--setup-user`).

## Consequences

- Human-readable, easy to back up, easy to test.
- Two processes (downloader, tray) read and write the same file; writes must be
  atomic and must preserve unknown keys.
- Defaults are duplicated in both Python modules (`BUILTIN_DEFAULTS`) and partly
  in the installer. v2 removes this.
- Any setting the installer does not expose can only be changed by editing the
  JSON by hand (e.g. the download folder after install). This is the main
  usability problem v2 addresses.
