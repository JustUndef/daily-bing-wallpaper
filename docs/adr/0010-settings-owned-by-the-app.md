# 0010. Settings are owned by the app; the installer only installs

- **Status:** Proposed (v2). Narrows [0003](0003-inno-setup-installer.md) and
  replaces the initialization part of [0004](0004-json-config-in-appdata.md).
- **Date:** 2026-12-09

## Context

In v1 the installer has four wizard pages (folder, market, resolution,
count/set-latest) and two startup tasks. Their values travel through
`default_config.json` (hand-written JSON with hand-rolled escaping in Pascal
Script) and `--setup-user` (run via `ExecAsOriginalUser`) into each user's
`config.json`. After installation, most of these settings can only be changed
by editing JSON. All-users installs need special cases (empty folder means
"each user's own Pictures folder").

## Decision

- The app has a settings dialog (ADR 0012) for every user-facing setting:
  download folder, market, resolution preference, number of images, set
  wallpaper automatically, auto-download, start with Windows.
- On first run (no `config.json` for this user) the app writes defaults and
  opens the settings dialog.
- The installer has no custom wizard pages and writes no config. Its options are
  only: install mode, install folder, desktop shortcut, "launch now" on the
  finish page.
- `default_config.json` and `--setup-user` are removed. An existing
  `default_config.json` from v1 is deleted on upgrade.
- Changing the download folder offers to move existing wallpapers (only files
  matching ADR 0006's pattern) to the new folder.

## Consequences

- One place to change settings, at any time, for every user.
- Most Pascal Script in `installer.iss` goes away (JSON escaping, wizard pages,
  per-user setup call).
- Silent/unattended installs can no longer preset settings. If that is ever
  needed, add command-line parameters to the app rather than installer pages.

## Alternatives considered

- Keep the wizard pages and *also* add a settings dialog: two places that can
  disagree, and the installer pages still only apply to one user.
