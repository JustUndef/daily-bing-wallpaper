# 0005. Per-user install mode and per-user scheduled task

- **Status:** Accepted (recorded retroactively). To be superseded by
  [0008](0008-tray-app-is-the-runtime.md) and
  [0009](0009-autostart-via-hkcu-run.md) when v2 ships.
- **Date:** 2026-12-02 (v1.2.0)

## Context

Up to v1.1.2 the installer always required admin rights and registered one
machine-wide scheduled task `BingWallpaperDownloader`. That task ran in the
context of whoever installed the app, broke for other users, and admin rights
are unnecessary for an app that only writes to the user's profile.

## Decision

- Installer offers "only for me" (no admin, `%LOCALAPPDATA%\Programs`) or "for
  all users" (admin, Program Files).
- Each user gets their own scheduled task `BingWallpaperDownloader_<USERNAME>`
  (daily 09:00 + 1 minute after logon, `LeastPrivilege`), created without admin
  rights from task XML by the tray app.
- The installer runs `BingWallpaperTray.exe --setup-user` as the original
  (non-elevated) user to create that user's config and task. Other users get
  theirs on first start of the tray app.
- Tray autostart is a separate installer option (Startup-folder shortcut).

## Consequences

- Works without admin; correct per user.
- Two independent autostart mechanisms (task and tray shortcut) that do
  overlapping things; the installer exposes all four combinations.
- About 200 lines in the tray app to create, query, enable and disable tasks,
  including workarounds for localized `schtasks` output and its encoding.
- The installer must clean up tasks of every user on uninstall (PowerShell
  `Unregister-ScheduledTask` with a wildcard).
