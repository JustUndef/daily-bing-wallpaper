# 0013. Separate settings from runtime state

- **Status:** Proposed (v2)
- **Date:** 2026-12-09

## Context

`config.json` mixes things the user chooses (folder, market) with things the
app records (`user_paused`, `last_manual_selection`). v2 adds more state
(`last_image_start` = Bing `fullstartdate` of the newest image, last attempt,
failure count). Both the tray and the
settings dialog write files; mixing both kinds in one file makes lost updates
between the two processes likely.

## Decision

- `config.json` holds only user settings. Written by the settings dialog (and
  by migration). The tray app only reads it.
- `state.json` (same folder) holds runtime state. Written only by the tray app
  process (and `--download`, which updates `last_image_start`).
- Migration moves `user_paused` and `last_manual_selection` from `config.json`
  to `state.json` and adds a `"version": 2` key to `config.json`. The obsolete
  `autostart` key is used once during migration (ADR 0009) and then removed.

## Consequences

- Each file has one writer, so no lock is needed beyond atomic replace.
- Downgrading to v1 after migration loses the pause flag (harmless).
