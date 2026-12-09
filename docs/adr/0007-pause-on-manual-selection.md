# 0007. Pause automatic wallpaper changes after a manual selection

- **Status:** Accepted (recorded retroactively)
- **Date:** 2026-01-16

## Context

A user who flips back to an older wallpaper in the tray menu does not want the
next scheduled download to replace it immediately.

## Decision

Selecting an older wallpaper sets `user_paused=true`. While paused, downloads
still happen but the downloader does not change the desktop background.
"Resume Auto-Update" in the tray clears the flag and jumps to the newest image.

## Consequences

- Downloads keep the archive complete while the user's choice is respected.
- The flag is runtime state stored in the settings file (see
  [0013](0013-separate-settings-and-state.md) for moving it).
